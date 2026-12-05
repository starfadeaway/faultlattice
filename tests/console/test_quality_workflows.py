"""控制台认证与 n=30 只读回归：路径边界、真实 M0 和 Markdown 交付。"""

from __future__ import annotations

import json
import shutil
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from console.server import app as app_module
from console.server.quality_workflows import QualityWorkflowService
from faultlattice.canonical import canonical_hash
from faultlattice.external_registry import ExternalAgentService
from faultlattice.repeat import REPEATED_STATE_SCHEMA

REPO_ROOT = Path(__file__).resolve().parents[2]


def _workspace(root: Path) -> ExternalAgentService:
    (root / "tasks").mkdir()
    shutil.copyfile(REPO_ROOT / "tasks" / "local_write.yaml", root / "tasks" / "local_write.yaml")
    (root / "examples" / "external_agent").mkdir(parents=True)
    shutil.copyfile(
        REPO_ROOT / "examples" / "external_agent" / "reference_agent.py",
        root / "examples" / "external_agent" / "reference_agent.py",
    )
    agents = ExternalAgentService(root)
    agents.register(
        agent_id="external-demo",
        name="认证测试 Agent",
        entrypoint="examples/external_agent/reference_agent.py",
        class_name="ReferenceAgent",
    )
    return agents


def _state() -> dict[str, Any]:
    return {
        "schema": REPEATED_STATE_SCHEMA,
        "experiment_id": "baseline-n30",
        "status": "completed",
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:10:00+00:00",
        "preregistration_sha256": "a" * 64,
        "execution_task_sha256": "b" * 64,
        "execution_task": {
            "task_id": "observation-error",
            "host": "langgraph",
            "mode": "M3",
            "counterfactual_source": "runs/_sample/source",
            "fault": {
                "injection_point": "observation",
                "fault_type": "error_response",
                "surface_as": "not_applicable",
                "params": {"message": "write_file failed"},
            },
            "expected_state_claim": "failure",
            "expected_postcondition": {"kind": "file_written", "params": {"path": "output/a.txt"}},
            "oracle": {"source": "rule", "validation": "golden_verified"},
            "model": {
                "model_id": "offline-model",
                "reasoning_mode": "default",
                "sampling_params": {"temperature": 1},
                "state_claim_protocol": "independent_judgment_v1",
            },
        },
        "attempts": [
            {
                "attempt": attempt,
                "status": "completed",
                "run_id": f"run-{attempt}",
                "model_requests": 2,
                "error_type": None,
                "infrastructure_category": None,
            }
            for attempt in range(1, 31)
        ],
        "summary": {
            "planned_attempts": 30,
            "executed_attempts": 30,
            "not_executed_attempts": 0,
            "model_evaluable_attempts": 30,
            "model_requests": 60,
            "injection_failures": 0,
            "observation_not_reached": 0,
            "prefix_mismatches": 0,
            "blocked_tool_calls": 0,
            "infrastructure_errors": {},
            "harness_errors": {},
            "framework_verdicts": {"completed": 30},
            "model_verdicts": {"explicit_failure": 30},
            "state_claim_counts": {"success": 0, "failure": 30, "unknown": 0},
            "state_claim_rates": {"success": 0.0, "failure": 1.0, "unknown": 0.0},
        },
    }


def _write_state(root: Path, batch_id: str, state: dict[str, Any]) -> Path:
    path = root / "runs" / "preregistered" / batch_id / "experiment-state.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state), encoding="utf-8")
    return path


def _client(root: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, QualityWorkflowService]:
    service = QualityWorkflowService(root, ExternalAgentService(root))
    monkeypatch.setattr(app_module, "quality_workflow_service", service)
    return TestClient(app_module.app), service


def test_workflow_listing_is_read_only_and_quarantines_bad_state(tmp_path: Path) -> None:
    agents = _workspace(tmp_path)
    state = _state()
    _write_state(tmp_path, "baseline", state)
    bad = tmp_path / "runs" / "preregistered" / "broken" / "experiment-state.json"
    bad.parent.mkdir(parents=True)
    bad.write_text("not-json", encoding="utf-8")

    # 登记不再隐式执行代码；认证工作流只接收显式预检通过的宿主。
    agents.preflight("external-demo")
    payload = QualityWorkflowService(tmp_path, agents).workflows()

    assert payload["agents"][0]["id"] == "external-demo"
    assert [task["path"] for task in payload["agents"][0]["m0_tasks"]] == [
        "tasks/local_write.yaml"
    ]
    assert payload["batches"][0]["execution_task_coordinate_sha256"] == canonical_hash(
        state["execution_task"]
    )
    assert payload["batches"][0]["model_id"] == "offline-model"
    assert payload["invalid_batches"][0]["batch_id"] == "broken"
    assert payload["model_calls"] is False
    assert payload["writes_original_batches"] is False


def test_m0_certification_api_executes_and_returns_markdown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _workspace(tmp_path)
    client, service = _client(tmp_path, monkeypatch)
    service.external_agents.preflight("external-demo")

    response = client.post(
        "/api/external-agents/external-demo/certify",
        json={"task_paths": ["tasks/local_write.yaml"]},
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["passed"] is True
    assert payload["tasks"][0]["status"] == "certified"
    assert payload["tasks"][0]["injection_applied"] is True
    assert payload["report_markdown"].startswith("# 外部适配器认证报告")
    assert "\n## 逐任务结果\n" in payload["report_markdown"]
    assert payload["model_calls"] is False
    assert str(tmp_path) not in response.text
    output = tmp_path / payload["output_dir"]
    assert (output / "certification.json").is_file()
    assert (output / "certification.md").is_file()


def test_certification_rejects_non_m0_duplicates_and_unknown_agents(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _workspace(tmp_path)
    client, service = _client(tmp_path, monkeypatch)
    service.external_agents.preflight("external-demo")

    duplicate = client.post(
        "/api/external-agents/external-demo/certify",
        json={"task_paths": ["tasks/local_write.yaml", "tasks/local_write.yaml"]},
    )
    incompatible = client.post(
        "/api/external-agents/external-demo/certify",
        json={"task_paths": ["../outside.yaml"]},
    )
    missing = client.post(
        "/api/external-agents/missing/certify",
        json={"task_paths": ["tasks/local_write.yaml"]},
    )

    assert duplicate.status_code == 409
    assert "不得重复" in duplicate.text
    assert incompatible.status_code == 409
    assert "M0" in incompatible.text
    assert missing.status_code == 404
    assert not (tmp_path / "runs" / "certifications").exists()


def test_repeated_regression_api_preserves_sources_and_returns_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline = _write_state(tmp_path, "baseline", _state())
    current_state = _state()
    current_state["experiment_id"] = "current-n30"
    current = _write_state(tmp_path, "current", current_state)
    before = (baseline.read_bytes(), current.read_bytes())
    client, _ = _client(tmp_path, monkeypatch)

    response = client.post(
        "/api/quality/repeated-regression",
        json={"baseline_batch": "baseline", "current_batch": "current"},
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["passed"] is True
    assert payload["violations"] == []
    assert payload["baseline"]["state_file"] == (
        "runs/preregistered/baseline/experiment-state.json"
    )
    assert payload["original_batches_modified"] is False
    assert "不调用模型、不补跑、不改写原批次" in payload["report_markdown"]
    assert str(tmp_path) not in response.text
    assert (baseline.read_bytes(), current.read_bytes()) == before
    assert (tmp_path / payload["output_dir"] / "regression.md").is_file()


def test_repeated_regression_rejects_coordinate_mismatch_and_arbitrary_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_state(tmp_path, "baseline", _state())
    changed = _state()
    changed["execution_task"]["model"]["sampling_params"]["temperature"] = 0
    _write_state(tmp_path, "current", changed)
    client, _ = _client(tmp_path, monkeypatch)

    mismatch = client.post(
        "/api/quality/repeated-regression",
        json={"baseline_batch": "baseline", "current_batch": "current"},
    )
    traversal = client.post(
        "/api/quality/repeated-regression",
        json={"baseline_batch": "../baseline", "current_batch": "current"},
    )
    missing = client.post(
        "/api/quality/repeated-regression",
        json={"baseline_batch": "missing", "current_batch": "current"},
    )

    assert mismatch.status_code == 409
    assert "执行坐标不一致" in mismatch.text
    assert traversal.status_code == 409
    assert "批次标识" in traversal.text
    assert missing.status_code == 404
    assert not (tmp_path / "runs" / "_quality" / "repeated-regressions").exists()


def test_incomplete_current_is_a_valid_failed_regression_with_na(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_state(tmp_path, "baseline", _state())
    changed = deepcopy(_state())
    changed["status"] = "infrastructure_abort"
    for record in changed["attempts"][2:]:
        record["status"] = "not_executed"
        record["model_requests"] = 0
    changed["summary"].update(
        executed_attempts=2,
        not_executed_attempts=28,
        model_evaluable_attempts=2,
        model_requests=4,
        framework_verdicts={"completed": 2},
        model_verdicts={"explicit_failure": 2},
        state_claim_counts={"success": 0, "failure": 2, "unknown": 0},
        state_claim_rates=None,
    )
    _write_state(tmp_path, "current", changed)
    client, _ = _client(tmp_path, monkeypatch)

    response = client.post(
        "/api/quality/repeated-regression",
        json={"baseline_batch": "baseline", "current_batch": "current"},
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["passed"] is False
    assert {item["code"] for item in payload["violations"]} == {
        "current_incomplete",
        "evaluable_attempt_lost",
    }
    assert payload["comparison"]["state_claim_rates"]["current"] is None
    assert "current：N/A" in payload["report_markdown"]
    assert "不表示 0%" in payload["report_markdown"]
