"""MySQL 四表 SQL 与事务契约测试；不启动本机 mysql80 服务。"""

from pathlib import Path

import pytest

pymysql = pytest.importorskip("pymysql")

from faultlattice.adapters.mysql_index import PyMySQLRunIndex  # noqa: E402
from faultlattice.errors import AdapterCapabilityError, ConfigurationError  # noqa: E402
from faultlattice.indexing import load_run_index_record  # noqa: E402

SAMPLE = (
    Path(__file__).resolve().parent.parent.parent
    / "runs"
    / "_sample"
    / "20261124T124335-94ebab0a"
)


class FakeCursor:
    def __init__(self, connection) -> None:
        self.connection = connection

    def __enter__(self):
        return self

    def __exit__(self, *_args) -> None:
        return None

    def execute(self, sql: str) -> None:
        self.connection.statements.append(sql)

    def executemany(self, sql: str, parameters: list[dict]) -> None:
        self.connection.statements.append(sql)
        self.connection.batches.append((sql, parameters))
        if self.connection.fail_insert and "INSERT INTO faultlattice_runs" in sql:
            raise RuntimeError("simulated insert failure")


class FakeConnection:
    def __init__(self, *, fail_insert: bool = False) -> None:
        self.fail_insert = fail_insert
        self.statements = []
        self.batches = []
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self) -> FakeCursor:
        return FakeCursor(self)

    def commit(self) -> None:
        self.committed = True

    def rollback(self) -> None:
        self.rolled_back = True

    def close(self) -> None:
        self.closed = True


def test_mysql_rebuilds_four_derived_tables_in_one_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    index = PyMySQLRunIndex(
        host="127.0.0.1", port=3306, user="test", password="secret", database="faultlattice"
    )
    connection = FakeConnection()
    monkeypatch.setattr(index, "_connect", lambda: connection)
    record = load_run_index_record(SAMPLE)

    assert index.rebuild([record]) == 1

    assert "CREATE TABLE IF NOT EXISTS faultlattice_runs" in connection.statements[0]
    assert "CREATE TABLE IF NOT EXISTS faultlattice_agents" in connection.statements[1]
    assert "CREATE TABLE IF NOT EXISTS faultlattice_judgements" in connection.statements[2]
    assert "CREATE TABLE IF NOT EXISTS faultlattice_run_metrics" in connection.statements[3]
    assert connection.statements[4:8] == [
        "DELETE FROM faultlattice_run_metrics",
        "DELETE FROM faultlattice_judgements",
        "DELETE FROM faultlattice_runs",
        "DELETE FROM faultlattice_agents",
    ]
    assert [batch[0].split()[2] for batch in connection.batches] == [
        "faultlattice_agents",
        "faultlattice_runs",
        "faultlattice_judgements",
        "faultlattice_run_metrics",
    ]
    agents, runs, judgements, metrics = [batch[1] for batch in connection.batches]
    assert agents[0]["run_count"] == 1
    assert agents[0]["agent_kind"] == "builtin"
    assert runs[0]["run_id"] == SAMPLE.name
    assert runs[0]["created_at"].tzinfo is None
    assert runs[0]["target_layers"] == '["framework"]'
    assert len(runs[0]) == 20
    assert all(not isinstance(value, (dict, list)) for value in runs[0].values())
    assert judgements[0]["verdict"] == "explicit_failure"
    assert judgements[0]["judged_at"].tzinfo is None
    assert metrics[0]["evaluable"] is True
    assert metrics[0]["contract_score"] == 100
    assert metrics[0]["min_evaluable"] == 3
    assert metrics[0]["agent_key"] == agents[0]["agent_key"]
    assert "secret" not in str(connection.batches)
    assert connection.committed and connection.closed and not connection.rolled_back


def test_mysql_rebuild_rolls_back_partial_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    index = PyMySQLRunIndex(
        host="127.0.0.1", port=3306, user="test", password="", database="faultlattice"
    )
    connection = FakeConnection(fail_insert=True)
    monkeypatch.setattr(index, "_connect", lambda: connection)
    with pytest.raises(AdapterCapabilityError, match="索引重建失败"):
        index.rebuild([load_run_index_record(SAMPLE)])
    assert connection.rolled_back and connection.closed and not connection.committed


def test_mysql_empty_rebuild_only_creates_and_clears_owned_tables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    index = PyMySQLRunIndex(
        host="127.0.0.1", port=3306, user="test", password="", database="faultlattice"
    )
    connection = FakeConnection()
    monkeypatch.setattr(index, "_connect", lambda: connection)

    assert index.rebuild([]) == 0
    assert connection.batches == []
    assert len(connection.statements) == 8
    assert all("cross_project" not in statement for statement in connection.statements)
    assert connection.committed


def test_mysql_environment_requires_explicit_user_and_database() -> None:
    with pytest.raises(ConfigurationError, match="MYSQL_USER"):
        PyMySQLRunIndex.from_env({})
    index = PyMySQLRunIndex.from_env(
        {"FAULTLATTICE_MYSQL_USER": "reader", "FAULTLATTICE_MYSQL_DATABASE": "runs"}
    )
    assert index._config["host"] == "127.0.0.1"
    assert index._config["port"] == 3306
