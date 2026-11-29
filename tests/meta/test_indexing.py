"""运行索引提取只读四件套，并排除套件状态与公开样例目录。"""

import json
import shutil
from pathlib import Path

import pytest

from faultlattice.errors import ArtifactError
from faultlattice.indexing import collect_run_records, load_run_index_record

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SAMPLE = REPO_ROOT / "runs" / "_sample" / "20261124T124335-94ebab0a"


def test_public_sample_becomes_structured_record_without_changing_source() -> None:
    before = {path.name: path.read_bytes() for path in SAMPLE.iterdir() if path.is_file()}
    record = load_run_index_record(SAMPLE)
    assert record.run_id == SAMPLE.name
    assert record.task_id == "local_write"
    assert record.host == "local_controlled"
    assert record.mode.value == "M0"
    assert record.injection_point == "tool_args"
    assert record.fault_type == "invalid_args"
    assert record.surface_as == "raise_exception"
    assert record.framework_verdict == "explicit_failure"
    assert record.model_verdict is None
    assert len(record.manifest_sha256) == 64
    assert "预注册预期" in record.search_text
    assert before == {path.name: path.read_bytes() for path in SAMPLE.iterdir() if path.is_file()}


def test_collect_skips_auxiliary_and_failed_runs_but_rejects_damaged_complete_run(
    tmp_path: Path,
) -> None:
    runs = tmp_path / "runs"
    shutil.copytree(SAMPLE, runs / SAMPLE.name)
    shutil.copytree(SAMPLE, runs / "_sample" / SAMPLE.name)
    (runs / "suites").mkdir()
    (runs / "_index").mkdir()
    (runs / "_quality").mkdir()
    (runs / "empty-output").mkdir()
    failed = runs / "20261129T000000-failed"
    shutil.copytree(SAMPLE, failed)
    (failed / "oracle.jsonl").unlink()
    (failed / "report.md").unlink()
    manifest_path = failed / "run.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["run_id"] = failed.name
    manifest["execution_status"] = "harness_failed"
    manifest["oracle_sha256"] = None
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    skipped = []
    records = collect_run_records(runs, skipped=skipped)
    assert [record.run_id for record in records] == [SAMPLE.name]
    assert {item.run_dir: item.reason for item in skipped} == {
        "empty-output": "empty_or_initializing",
        failed.name: "harness_failed",
    }
    assert all(item.run_dir not in {"_sample", "suites", "_index", "_quality"} for item in skipped)

    (runs / SAMPLE.name / "report.md").unlink()
    with pytest.raises(ArtifactError, match="report.md"):
        collect_run_records(runs)


def test_index_skip_summary_is_visible_in_cli_output(capsys: pytest.CaptureFixture[str]) -> None:
    from faultlattice.cli import _echo_index_skips
    from faultlattice.indexing import RunIndexSkip

    _echo_index_skips([
        RunIndexSkip(run_dir="empty-output", reason="empty_or_initializing"),
        RunIndexSkip(run_dir="failed-run", reason="harness_failed"),
    ])

    output = capsys.readouterr().out
    assert "2 个目录" in output
    assert "空目录／初始化中=1" in output
    assert "Harness 失败审计=1" in output
    assert "empty-output：empty_or_initializing" in output
    assert "failed-run：harness_failed" in output


def test_cli_env_loader_uses_installed_package_not_repository_launcher(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import faultlattice.cli as cli

    calls: list[Path] = []
    monkeypatch.setattr("faultlattice.env.load_env", lambda path: calls.append(path))
    cli._load_local_env()
    assert calls == [cli._repo_root() / ".env"]


def test_recursive_collection_enriches_external_agent_and_rejects_duplicate_run_id(
    tmp_path: Path,
) -> None:
    from faultlattice.errors import ConfigurationError

    runs = tmp_path / "runs"
    nested = runs / "preregistered" / "cell-a" / SAMPLE.name
    shutil.copytree(SAMPLE, nested)
    suite = runs / "suites" / "batch-a"
    suite.mkdir(parents=True)
    (suite / "suite.json").write_text(
        json.dumps(
            {
                "source_kind": "external_agent",
                "external_agent": {
                    "id": "agent-a",
                    "name": "被测 Agent A",
                    "source_sha256": "a" * 64,
                    "host_commit": "commit-a",
                },
                "tasks": [{"task_id": "local_write", "run_id": SAMPLE.name}],
            }
        ),
        encoding="utf-8",
    )

    assert collect_run_records(runs) == []
    records = collect_run_records(runs, recursive=True)
    assert len(records) == 1
    assert records[0].agent_kind == "external_agent"
    assert records[0].agent_id == "agent-a"
    assert records[0].agent_source_sha256 == "a" * 64
    assert records[0].judgements[0].verdict.value == "explicit_failure"
    assert records[0].expected_postcondition

    shutil.copytree(SAMPLE, runs / SAMPLE.name)
    with pytest.raises(ConfigurationError, match="重复 run_id"):
        collect_run_records(runs, recursive=True)


def test_samples_require_explicit_opt_in_even_when_recursive(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    shutil.copytree(SAMPLE, runs / "_sample" / SAMPLE.name)

    assert collect_run_records(runs, recursive=True) == []
    records = collect_run_records(runs, recursive=True, include_samples=True)
    assert [record.run_id for record in records] == [SAMPLE.name]
