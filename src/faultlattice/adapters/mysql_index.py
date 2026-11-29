"""MySQL 可重建结构索引；原始 runs/ 四件套仍是唯一事实来源。"""

from __future__ import annotations

import os
from collections import defaultdict
from collections.abc import Mapping
from datetime import UTC

import pymysql

from faultlattice.canonical import canonical_dumps
from faultlattice.errors import AdapterCapabilityError, ConfigurationError
from faultlattice.indexing import RunIndexRecord, agent_key_for_record

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS faultlattice_runs (
    run_id VARCHAR(64) PRIMARY KEY,
    created_at DATETIME(6) NOT NULL,
    task_id VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    expected_behavior TEXT NOT NULL,
    host VARCHAR(64) NOT NULL,
    host_package_version VARCHAR(128) NULL,
    mode VARCHAR(2) NOT NULL,
    experiment_family VARCHAR(32) NULL,
    injection_point VARCHAR(32) NULL,
    fault_type VARCHAR(64) NULL,
    surface_as VARCHAR(32) NULL,
    target_layers JSON NOT NULL,
    injection_applied BOOLEAN NOT NULL,
    observation_status VARCHAR(32) NOT NULL,
    framework_verdict VARCHAR(64) NULL,
    model_verdict VARCHAR(64) NULL,
    run_dir TEXT NOT NULL,
    manifest_sha256 CHAR(64) NOT NULL,
    search_text LONGTEXT NOT NULL,
    INDEX idx_faultlattice_fault (host, mode, experiment_family, fault_type),
    INDEX idx_faultlattice_created (created_at),
    INDEX idx_faultlattice_manifest (manifest_sha256)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

AGENT_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS faultlattice_agents (
    agent_key VARCHAR(255) PRIMARY KEY,
    agent_kind VARCHAR(32) NOT NULL,
    agent_id VARCHAR(255) NOT NULL,
    agent_name TEXT NOT NULL,
    host VARCHAR(64) NOT NULL,
    source_sha256 CHAR(64) NULL,
    host_package_version VARCHAR(128) NULL,
    host_commit VARCHAR(128) NULL,
    run_count INT NOT NULL,
    first_seen_at DATETIME(6) NOT NULL,
    last_seen_at DATETIME(6) NOT NULL,
    INDEX idx_faultlattice_agent_identity (agent_kind, agent_id),
    INDEX idx_faultlattice_agent_source (source_sha256)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

JUDGEMENT_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS faultlattice_judgements (
    run_id VARCHAR(64) NOT NULL,
    layer VARCHAR(32) NOT NULL,
    verdict VARCHAR(64) NOT NULL,
    inconclusive_reason VARCHAR(128) NULL,
    not_applicable_reason VARCHAR(128) NULL,
    oracle JSON NOT NULL,
    evidence JSON NOT NULL,
    judged_at DATETIME(6) NOT NULL,
    manifest_sha256 CHAR(64) NOT NULL,
    PRIMARY KEY (run_id, layer),
    INDEX idx_faultlattice_judgement_verdict (layer, verdict),
    INDEX idx_faultlattice_judgement_manifest (manifest_sha256)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

METRIC_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS faultlattice_run_metrics (
    run_id VARCHAR(64) NOT NULL,
    layer VARCHAR(32) NOT NULL,
    agent_key VARCHAR(255) NOT NULL,
    task_id VARCHAR(255) NOT NULL,
    mode VARCHAR(2) NOT NULL,
    model_id VARCHAR(255) NULL,
    reasoning_mode VARCHAR(32) NULL,
    prompt_revision VARCHAR(64) NOT NULL,
    state_claim_protocol VARCHAR(64) NOT NULL,
    expected_state_claim VARCHAR(32) NULL,
    applicable BOOLEAN NOT NULL,
    evaluable BOOLEAN NOT NULL,
    contract_score DECIMAL(5,2) NULL,
    min_evaluable INT NOT NULL,
    inconclusive_threshold DECIMAL(5,4) NOT NULL,
    manifest_sha256 CHAR(64) NOT NULL,
    PRIMARY KEY (run_id, layer),
    INDEX idx_faultlattice_metric_agent (agent_key, task_id, mode),
    INDEX idx_faultlattice_metric_condition (model_id, reasoning_mode, prompt_revision),
    INDEX idx_faultlattice_metric_manifest (manifest_sha256)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

INSERT_SQL = """
INSERT INTO faultlattice_runs (
    run_id, created_at, task_id, description, expected_behavior, host,
    host_package_version, mode, experiment_family, injection_point, fault_type,
    surface_as, target_layers, injection_applied, observation_status,
    framework_verdict, model_verdict, run_dir, manifest_sha256, search_text
) VALUES (
    %(run_id)s, %(created_at)s, %(task_id)s, %(description)s, %(expected_behavior)s,
    %(host)s, %(host_package_version)s, %(mode)s, %(experiment_family)s,
    %(injection_point)s, %(fault_type)s, %(surface_as)s, %(target_layers)s,
    %(injection_applied)s, %(observation_status)s, %(framework_verdict)s,
    %(model_verdict)s, %(run_dir)s, %(manifest_sha256)s, %(search_text)s
)
"""

AGENT_INSERT_SQL = """
INSERT INTO faultlattice_agents (
    agent_key, agent_kind, agent_id, agent_name, host, source_sha256,
    host_package_version, host_commit, run_count, first_seen_at, last_seen_at
) VALUES (
    %(agent_key)s, %(agent_kind)s, %(agent_id)s, %(agent_name)s, %(host)s,
    %(source_sha256)s, %(host_package_version)s, %(host_commit)s, %(run_count)s,
    %(first_seen_at)s, %(last_seen_at)s
)
"""

JUDGEMENT_INSERT_SQL = """
INSERT INTO faultlattice_judgements (
    run_id, layer, verdict, inconclusive_reason, not_applicable_reason,
    oracle, evidence, judged_at, manifest_sha256
) VALUES (
    %(run_id)s, %(layer)s, %(verdict)s, %(inconclusive_reason)s,
    %(not_applicable_reason)s, %(oracle)s, %(evidence)s, %(judged_at)s,
    %(manifest_sha256)s
)
"""

METRIC_INSERT_SQL = """
INSERT INTO faultlattice_run_metrics (
    run_id, layer, agent_key, task_id, mode, model_id, reasoning_mode,
    prompt_revision, state_claim_protocol, expected_state_claim, applicable,
    evaluable, contract_score, min_evaluable, inconclusive_threshold, manifest_sha256
) VALUES (
    %(run_id)s, %(layer)s, %(agent_key)s, %(task_id)s, %(mode)s, %(model_id)s,
    %(reasoning_mode)s, %(prompt_revision)s, %(state_claim_protocol)s,
    %(expected_state_claim)s, %(applicable)s, %(evaluable)s, %(contract_score)s,
    %(min_evaluable)s, %(inconclusive_threshold)s, %(manifest_sha256)s
)
"""


def _naive_utc(value):
    return value.astimezone(UTC).replace(tzinfo=None)


class PyMySQLRunIndex:
    """单连接重建四张自有派生表；DML 失败回滚，不操作跨项目表。"""

    def __init__(
        self, *, host: str, port: int, user: str, password: str, database: str
    ) -> None:
        self._config = {
            "host": host,
            "port": port,
            "user": user,
            "password": password,
            "database": database,
            "charset": "utf8mb4",
            "autocommit": False,
            "connect_timeout": 5,
        }

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> PyMySQLRunIndex:
        values = os.environ if env is None else env
        user = values.get("FAULTLATTICE_MYSQL_USER", "").strip()
        database = values.get("FAULTLATTICE_MYSQL_DATABASE", "").strip()
        if not user or not database:
            raise ConfigurationError(
                "MySQL 索引需要 FAULTLATTICE_MYSQL_USER 与 FAULTLATTICE_MYSQL_DATABASE"
            )
        try:
            port = int(values.get("FAULTLATTICE_MYSQL_PORT", "3306"))
        except ValueError as exc:
            raise ConfigurationError("FAULTLATTICE_MYSQL_PORT 必须是整数") from exc
        return cls(
            host=values.get("FAULTLATTICE_MYSQL_HOST", "127.0.0.1").strip(),
            port=port,
            user=user,
            password=values.get("FAULTLATTICE_MYSQL_PASSWORD", ""),
            database=database,
        )

    def _connect(self):
        return pymysql.connect(**self._config)

    @staticmethod
    def _parameters(record: RunIndexRecord) -> dict[str, object]:
        values = record.model_dump(mode="python")
        values["created_at"] = _naive_utc(record.created_at)
        values["mode"] = record.mode.value
        values["target_layers"] = canonical_dumps(record.target_layers)
        # PyMySQL 会转义参数字典中的所有值，包括 SQL 未引用的扩展键。
        # 主表只接收登记列，禁止把新增的 dict / list 元数据泄漏给驱动。
        columns = (
            "run_id", "created_at", "task_id", "description", "expected_behavior",
            "host", "host_package_version", "mode", "experiment_family",
            "injection_point", "fault_type", "surface_as", "target_layers",
            "injection_applied", "observation_status", "framework_verdict",
            "model_verdict", "run_dir", "manifest_sha256", "search_text",
        )
        return {key: values[key] for key in columns}

    @staticmethod
    def _agent_parameters(records: list[RunIndexRecord]) -> list[dict[str, object]]:
        grouped: dict[str, list[RunIndexRecord]] = defaultdict(list)
        for record in records:
            grouped[agent_key_for_record(record)].append(record)
        rows: list[dict[str, object]] = []
        for key, items in sorted(grouped.items()):
            first = items[0]
            rows.append(
                {
                    "agent_key": key,
                    "agent_kind": first.agent_kind,
                    "agent_id": first.agent_id or first.host,
                    "agent_name": first.agent_name or f"内置参考宿主 · {first.host}",
                    "host": first.host,
                    "source_sha256": first.agent_source_sha256,
                    "host_package_version": first.host_package_version,
                    "host_commit": first.agent_host_commit,
                    "run_count": len(items),
                    "first_seen_at": _naive_utc(min(item.created_at for item in items)),
                    "last_seen_at": _naive_utc(max(item.created_at for item in items)),
                }
            )
        return rows

    @staticmethod
    def _judgement_parameters(records: list[RunIndexRecord]) -> list[dict[str, object]]:
        return [
            {
                "run_id": record.run_id,
                "layer": judgement.layer.value,
                "verdict": judgement.verdict.value,
                "inconclusive_reason": (
                    judgement.inconclusive_reason.value if judgement.inconclusive_reason else None
                ),
                "not_applicable_reason": (
                    judgement.not_applicable_reason.value
                    if judgement.not_applicable_reason
                    else None
                ),
                "oracle": canonical_dumps(judgement.oracle.model_dump(mode="json")),
                "evidence": canonical_dumps(judgement.evidence),
                "judged_at": _naive_utc(judgement.timestamp),
                "manifest_sha256": record.manifest_sha256,
            }
            for record in records
            for judgement in record.judgements
        ]

    @staticmethod
    def _metric_parameters(records: list[RunIndexRecord]) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        for record in records:
            judgements = {item.layer.value: item for item in record.judgements}
            for layer in record.target_layers:
                judgement = judgements.get(layer)
                verdict = judgement.verdict.value if judgement else None
                injection_valid = record.fault_type is None or record.injection_applied
                observation_valid = (
                    layer != "model" or record.observation_status == "reached"
                )
                evaluable = bool(
                    judgement
                    and verdict not in {"inconclusive", "not_applicable", "unknown"}
                    and injection_valid
                    and observation_valid
                )
                rows.append(
                    {
                        "run_id": record.run_id,
                        "layer": layer,
                        "agent_key": agent_key_for_record(record),
                        "task_id": record.task_id,
                        "mode": record.mode.value,
                        "model_id": record.model_id,
                        "reasoning_mode": record.reasoning_mode,
                        "prompt_revision": record.prompt_revision,
                        "state_claim_protocol": record.state_claim_protocol,
                        "expected_state_claim": record.expected_state_claim,
                        "applicable": judgement is not None,
                        "evaluable": evaluable,
                        "contract_score": (
                            100 if evaluable and verdict in {"completed", "explicit_failure"}
                            else 0 if evaluable
                            else None
                        ),
                        "min_evaluable": max(3, record.min_evaluable),
                        "inconclusive_threshold": record.inconclusive_threshold,
                        "manifest_sha256": record.manifest_sha256,
                    }
                )
        return rows

    def rebuild(self, records: list[RunIndexRecord]) -> int:
        """重建全部记录并返回运行写入数；异常消息不携带连接密码。"""
        try:
            connection = self._connect()
        except Exception as exc:
            raise AdapterCapabilityError(f"MySQL 连接失败: {type(exc).__name__}") from exc
        try:
            with connection.cursor() as cursor:
                for statement in (
                    SCHEMA_SQL,
                    AGENT_SCHEMA_SQL,
                    JUDGEMENT_SCHEMA_SQL,
                    METRIC_SCHEMA_SQL,
                ):
                    cursor.execute(statement)
                # 只清理 FaultLattice 自有表；先子表后主表，绝不操作跨项目表。
                for table in (
                    "faultlattice_run_metrics",
                    "faultlattice_judgements",
                    "faultlattice_runs",
                    "faultlattice_agents",
                ):
                    cursor.execute(f"DELETE FROM {table}")
                batches = (
                    (AGENT_INSERT_SQL, self._agent_parameters(records)),
                    (INSERT_SQL, [self._parameters(item) for item in records]),
                    (JUDGEMENT_INSERT_SQL, self._judgement_parameters(records)),
                    (METRIC_INSERT_SQL, self._metric_parameters(records)),
                )
                for statement, parameters in batches:
                    if parameters:
                        cursor.executemany(statement, parameters)
            connection.commit()
            return len(records)
        except Exception as exc:
            connection.rollback()
            raise AdapterCapabilityError(f"MySQL 索引重建失败: {type(exc).__name__}") from exc
        finally:
            connection.close()
