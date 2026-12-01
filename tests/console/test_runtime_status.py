"""运行环境状态使用只读探针，失败信息不得泄露本机凭据或堆栈。"""

import json
from pathlib import Path

import pytest

from console.server.runtime_status import RuntimeStatusService


def _services(snapshot: dict[str, object]) -> dict[str, dict[str, str]]:
    services = snapshot["services"]
    assert isinstance(services, dict)
    return services


def test_unconfigured_mysql_and_missing_lancedb_are_explicit(tmp_path: Path) -> None:
    snapshot = RuntimeStatusService(tmp_path, env={}).snapshot()
    services = _services(snapshot)
    assert snapshot["status"] == "ok"
    assert services["backend"]["status"] == "connected"
    assert services["mysql"]["status"] == "not_configured"
    assert services["lancedb"]["status"] == "not_built"


def test_mysql_probe_success_and_sanitized_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = {
        "FAULTLATTICE_MYSQL_USER": "private-user",
        "FAULTLATTICE_MYSQL_DATABASE": "private-database",
        "FAULTLATTICE_MYSQL_PASSWORD": "private-password",
    }
    service = RuntimeStatusService(tmp_path, env=env)
    observed: list[str] = []

    def succeed(values: object) -> None:
        observed.append(str(values))

    monkeypatch.setattr(service, "_probe_mysql", succeed)
    connected = _services(service.snapshot())["mysql"]
    assert connected["status"] == "connected"
    assert observed and "private-password" in observed[0]
    assert "private-password" not in json.dumps(connected, ensure_ascii=False)

    def fail(_values: object) -> None:
        raise RuntimeError("private-password secret stack")

    monkeypatch.setattr(service, "_probe_mysql", fail)
    unavailable = _services(service.snapshot())["mysql"]
    assert unavailable["status"] == "unavailable"
    assert "private-password" not in json.dumps(unavailable, ensure_ascii=False)
    assert "secret stack" not in json.dumps(unavailable, ensure_ascii=False)


def test_lancedb_v2_readiness_and_legacy_rebuild_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    index_root = tmp_path / "runs" / "_index" / "lancedb"
    index_root.mkdir(parents=True)
    metadata = index_root / "index-metadata.json"
    service = RuntimeStatusService(tmp_path, env={})
    metadata.write_text(json.dumps({"schema_version": 1}), encoding="utf-8")
    assert _services(service.snapshot())["lancedb"]["status"] == "needs_rebuild"

    metadata.write_text(
        json.dumps({"schema_version": 2, "record_count": 4}), encoding="utf-8"
    )
    opened: list[Path] = []
    monkeypatch.setattr(service, "_open_lance_table", lambda path: opened.append(path))
    ready = _services(service.snapshot())["lancedb"]
    assert ready["status"] == "ready"
    assert "4" in ready["detail"]
    assert opened == [index_root]


def test_lancedb_open_failure_does_not_expose_local_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    index_root = tmp_path / "runs" / "_index" / "lancedb"
    index_root.mkdir(parents=True)
    (index_root / "index-metadata.json").write_text(
        json.dumps({"schema_version": 2, "record_count": 0}), encoding="utf-8"
    )
    service = RuntimeStatusService(tmp_path, env={})

    def fail(_path: Path) -> None:
        raise OSError(f"cannot read {tmp_path / 'private-location'}")

    monkeypatch.setattr(service, "_open_lance_table", fail)
    unavailable = _services(service.snapshot())["lancedb"]
    assert unavailable["status"] == "unavailable"
    assert "private-location" not in json.dumps(unavailable, ensure_ascii=False)


def test_explicit_lancedb_rebuild_uses_formal_scope_and_returns_health(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    from faultlattice.adapters.lance_similarity import LanceSimilarityStore
    from faultlattice.adapters.openai_embedding import OpenAIEmbeddingProvider
    from faultlattice.indexing import EmbeddingSpec

    provider = SimpleNamespace(spec=EmbeddingSpec())
    monkeypatch.setattr(OpenAIEmbeddingProvider, "from_env", lambda _env=None: provider)
    observed: dict[str, object] = {}

    def fake_rebuild(
        store: LanceSimilarityStore, records: list[object], _provider: object
    ) -> int:
        observed["record_count"] = len(records)
        store.root.mkdir(parents=True, exist_ok=True)
        (store.root / "index-metadata.json").write_text(
            json.dumps({"schema_version": 2, "record_count": len(records)}), encoding="utf-8"
        )
        return len(records)

    monkeypatch.setattr(LanceSimilarityStore, "rebuild", fake_rebuild)
    service = RuntimeStatusService(tmp_path, env={})
    monkeypatch.setattr(service, "_open_lance_table", lambda _path: None)

    result = service.rebuild_lancedb()

    assert result["record_count"] == 0
    assert result["skipped_count"] == 0
    assert result["scope"] == {
        "runs_root": "runs/",
        "recursive": True,
        "include_samples": False,
        "original_artifacts_modified": False,
    }
    assert result["model_id"] == "BAAI/bge-m3"
    health = result["health"]
    assert isinstance(health, dict)
    assert _services(health)["lancedb"]["status"] == "ready"
    assert observed == {"record_count": 0}


def test_lancedb_public_error_hides_workspace_path(tmp_path: Path) -> None:
    service = RuntimeStatusService(tmp_path, env={})
    secret_path = tmp_path / "private" / "artifact.json"
    assert service.public_error(RuntimeError(f"cannot read {secret_path}")) == (
        f"cannot read <workspace>{Path('/private/artifact.json')}"
    )
