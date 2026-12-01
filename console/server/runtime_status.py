"""控制台当前运行环境状态；所有外部检查均为只读且不得泄露凭据。"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path


class RuntimeStatusService:
    """分别报告后端、MySQL 与本地 LanceDB 的真实当前状态。"""

    def __init__(self, root: Path, *, env: Mapping[str, str] | None = None) -> None:
        self.root = Path(root)
        self._env = env

    @staticmethod
    def _service(status: str, label: str, detail: str) -> dict[str, str]:
        return {"status": status, "label": label, "detail": detail}

    @staticmethod
    def _probe_mysql(values: Mapping[str, str]) -> None:
        import pymysql

        connection = pymysql.connect(
            host=values.get("FAULTLATTICE_MYSQL_HOST", "127.0.0.1").strip(),
            port=int(values.get("FAULTLATTICE_MYSQL_PORT", "3306")),
            user=values.get("FAULTLATTICE_MYSQL_USER", "").strip(),
            password=values.get("FAULTLATTICE_MYSQL_PASSWORD", ""),
            database=values.get("FAULTLATTICE_MYSQL_DATABASE", "").strip(),
            charset="utf8mb4",
            autocommit=True,
            connect_timeout=3,
            read_timeout=3,
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                if cursor.fetchone() != (1,):
                    raise RuntimeError("MySQL 只读探针返回了意外结果")
        finally:
            connection.close()

    def _open_lance_table(self, index_root: Path) -> None:
        import lancedb

        database = lancedb.connect(str(index_root))
        database.open_table("fault_runs")

    def _mysql_status(self) -> dict[str, str]:
        values = os.environ if self._env is None else self._env
        if not values.get("FAULTLATTICE_MYSQL_USER", "").strip() or not values.get(
            "FAULTLATTICE_MYSQL_DATABASE", ""
        ).strip():
            return self._service(
                "not_configured",
                "MySQL",
                "未配置必要的数据库用户或数据库名；文件实验与原始四件套不受影响。",
            )
        try:
            self._probe_mysql(values)
        except Exception:
            # 第三方驱动异常可能包含主机、用户名或 SQL；公开响应只返回固定说明。
            return self._service(
                "unavailable",
                "MySQL",
                "已配置，但当前只读连接或 SELECT 1 失败；请检查本机服务、端口与凭据。",
            )
        return self._service(
            "connected", "MySQL", "当前配置已通过只读 SELECT 1；未重建或修改任何数据表。"
        )

    def _lancedb_status(self) -> dict[str, str]:
        index_root = self.root / "runs" / "_index" / "lancedb"
        metadata_path = index_root / "index-metadata.json"
        if not metadata_path.is_file():
            return self._service(
                "not_built",
                "LanceDB",
                "本地 v2 相似故障索引尚未构建；这不是网络服务，也不会自动调用 embedding。",
            )
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError):
            return self._service(
                "needs_rebuild",
                "LanceDB",
                "本地索引元数据缺失或损坏，需要显式重建；健康检查没有修改索引。",
            )
        if not isinstance(metadata, dict) or metadata.get("schema_version") != 2:
            return self._service(
                "needs_rebuild",
                "LanceDB",
                "本地索引不是当前 v2 结构，需要显式重建；健康检查没有修改索引。",
            )
        try:
            self._open_lance_table(index_root)
        except Exception:
            # LanceDB 异常可能带本机绝对路径，公开响应不转发原始堆栈。
            return self._service(
                "unavailable",
                "LanceDB",
                "v2 元数据存在，但 fault_runs 表当前无法只读打开；请检查本地索引。",
            )
        record_count = metadata.get("record_count", "未知")
        return self._service(
            "ready",
            "LanceDB",
            f"本地 v2 索引与 fault_runs 表可只读打开，登记 {record_count} 条运行。",
        )

    def public_error(self, exc: BaseException) -> str:
        """为索引写接口隐藏本机绝对路径；凭据由具体 provider 先行脱敏。"""
        return str(exc).replace(str(self.root), "<workspace>")

    def rebuild_lancedb(self) -> dict[str, object]:
        """仅由显式用户动作触发：递归正式 runs，覆盖重建本地 v2 派生索引。"""
        from faultlattice.adapters.lance_similarity import LanceSimilarityStore
        from faultlattice.adapters.openai_embedding import OpenAIEmbeddingProvider
        from faultlattice.indexing import RunIndexSkip, collect_run_records

        provider = OpenAIEmbeddingProvider.from_env(self._env)
        skipped: list[RunIndexSkip] = []
        records = collect_run_records(
            self.root / "runs",
            skipped=skipped,
            recursive=True,
            include_samples=False,
        )
        index_root = self.root / "runs" / "_index" / "lancedb"
        record_count = LanceSimilarityStore(index_root, provider.spec).rebuild(records, provider)
        skipped_by_reason: dict[str, int] = {}
        for item in skipped:
            skipped_by_reason[item.reason] = skipped_by_reason.get(item.reason, 0) + 1
        return {
            "record_count": record_count,
            "skipped_count": len(skipped),
            "skipped_by_reason": skipped_by_reason,
            "scope": {
                "runs_root": "runs/",
                "recursive": True,
                "include_samples": False,
                "original_artifacts_modified": False,
            },
            "model_id": provider.spec.model_id,
            "health": self.snapshot(),
        }

    def snapshot(self) -> dict[str, object]:
        return {
            "status": "ok",
            "project": "FaultLattice",
            "checked_at": datetime.now(UTC).isoformat(),
            "services": {
                "backend": self._service(
                    "connected", "后端服务", "FastAPI 正在响应；该状态不代表外部依赖均可用。"
                ),
                "mysql": self._mysql_status(),
                "lancedb": self._lancedb_status(),
            },
        }
