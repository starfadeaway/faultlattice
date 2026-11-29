"""Agent 对比只读取冻结四件套，并严格分开坐标、版本与 Harness 状态。"""

from __future__ import annotations

import shutil
import time
from copy import deepcopy
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from console.server import app as app_module
from console.server.agent_comparison import AgentComparisonService
from console.server.experiments import ExperimentService

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def _service(root: Path) -> ExperimentService:
    (root / "tasks").mkdir(parents=True)
    shutil.copyfile(REPO_ROOT / "tasks" / "local_write.yaml", root / "tasks" / "local_write.yaml")
    (root / "experiments").mkdir()
    (root / "experiments" / "suites.yaml").write_text(
        yaml.safe_dump(
            {
                "suites": [
                    {
                        "id": "local-suite",
                        "name": "本地自动测试",
                        "version": 1,
                        "description": "生成真实四件套供只读比较。",
                        "tasks": ["tasks/local_write.yaml"],
                    }
                ]
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return ExperimentService(root)


def _completed_run(service: ExperimentService) -> dict:
    batch_id = service.start_suite("local-suite")["batch_id"]
    for _ in range(500):
        state = service.get(batch_id)
        if state["status"] != "running":
            assert state["status"] == "completed", state["error"]
            return state
        time.sleep(0.02)
    raise AssertionError("测试运行未及时完成")


def _external_copy(state: dict, agent_id: str = "agent-b") -> dict:
    copied = deepcopy(state)
    copied["batch_id"] += "-external"
    copied["source_kind"] = "external_agent"
    copied["external_agent"] = {
        "id": agent_id,
        "name": "被测 Agent B",
        "source_sha256": "b" * 64,
        "host_name": "agent-b",
        "host_package_version": "1.2.3",
        "host_commit": "commit-b",
    }
    return copied


def test_same_coordinate_scores_agents_without_ranking_insufficient_samples(
    tmp_path: Path,
) -> None:
    runner = _service(tmp_path)
    first = _completed_run(runner)
    second = _external_copy(_completed_run(runner))

    result = AgentComparisonService(tmp_path).compare([first, second])

    assert result.matched_conditions == 1
    assert result.rankable_conditions == 0
    assert len(result.comparisons) == 1
    comparison = result.comparisons[0]
    assert comparison.coordinate.task_id == "local_write"
    assert comparison.coordinate.fault is not None
    assert comparison.coordinate.expected_postcondition
    assert comparison.coordinate.expected_behavior
    assert comparison.layer == "framework"
    condition = comparison.conditions[0]
    assert condition.comparable is True
    assert condition.rankable is False
    assert "门槛" in (condition.ranking_reason or "")
    assert len(condition.results) == 2
    for score in condition.results:
        assert score.score == 100.0
        assert score.coverage == 100.0
        assert score.evaluable == 1
        assert score.min_evaluable == 3
        assert score.rate_stability == "below_min_evaluable"
        assert score.rank_eligible is False
        assert score.verdict_counts["explicit_failure"] == 1
        assert score.harness_errors == 0
    assert {item.kind for item in result.agents} == {"builtin", "external_agent"}


def test_harness_error_is_not_scored_as_agent_behavior(tmp_path: Path) -> None:
    runner = _service(tmp_path)
    first = _completed_run(runner)
    second = _external_copy(_completed_run(runner))
    second["tasks"][0]["status"] = "failed"
    second["tasks"][0]["error"] = "AdapterCapabilityError: simulated"

    condition = (
        AgentComparisonService(tmp_path)
        .compare([first, second])
        .comparisons[0]
        .conditions[0]
    )
    failed = next(item for item in condition.results if item.agent.kind == "external_agent")
    assert failed.harness_errors == 1
    assert failed.executions == 1
    assert failed.applicable == 0
    assert failed.evaluable == 0
    assert failed.score is None
    assert failed.coverage is None
    assert condition.rankable is False
    assert "Harness 错误" in (condition.ranking_reason or "")


def test_duplicate_run_is_not_counted_twice(tmp_path: Path) -> None:
    runner = _service(tmp_path)
    state = _completed_run(runner)

    result = AgentComparisonService(tmp_path).compare([state, deepcopy(state)])

    assert result.excluded_tasks["duplicate_run_ids"] == 1
    assert result.warnings
    condition = result.comparisons[0].conditions[0]
    assert condition.comparable is False
    assert condition.results[0].executions == 1


def test_agent_comparison_api_uses_current_history(
    tmp_path: Path, monkeypatch
) -> None:
    runner = _service(tmp_path)
    state = _completed_run(runner)
    comparison = AgentComparisonService(tmp_path)
    monkeypatch.setattr(app_module, "experiment_service", runner)
    monkeypatch.setattr(app_module, "agent_comparison_service", comparison)

    response = TestClient(app_module.app).get("/api/agents/compare")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["metric"] == "oracle_contract_compliance"
    assert payload["score_rule"]["explicit_failure"] == 100
    assert payload["comparisons"][0]["coordinate"]["task_id"] == state["tasks"][0]["task_id"]
