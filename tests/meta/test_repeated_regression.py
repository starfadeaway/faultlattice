"""重复实验只读回归：构造状态即可覆盖坐标、样本和错误边界，不调用模型。"""

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from faultlattice.cli import app
from faultlattice.errors import ConfigurationError
from faultlattice.repeat import REPEATED_STATE_SCHEMA
from faultlattice.repeated_regression import compare_repeated_experiments


def _state() -> dict[str, Any]:
    return {
        "schema": REPEATED_STATE_SCHEMA,
        "experiment_id": "baseline-n30",
        "status": "completed",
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


def _write(root: Path, name: str, state: dict[str, Any]) -> Path:
    path = root / name / "experiment-state.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(state), encoding="utf-8")
    return path


def test_identical_coordinates_without_new_risks_pass(tmp_path: Path) -> None:
    baseline = _write(tmp_path, "baseline", _state())
    current_state = _state()
    current_state["experiment_id"] = "current-n30"
    current = _write(tmp_path, "current", current_state)

    result = compare_repeated_experiments(
        baseline_file=baseline,
        current_file=current,
        output_dir=tmp_path / "regression",
    )

    assert result["passed"] is True
    assert result["violations"] == []
    assert (tmp_path / "regression" / "regression.json").is_file()
    report = (tmp_path / "regression" / "regression.md").read_text(encoding="utf-8")
    assert "未发现登记的退化" in report
    assert "不调用模型、不补跑、不改写原批次" in report
    # 报告要能贴给别人看：状态文件位置不得写成本机绝对路径。
    assert not Path(result["baseline"]["state_file"]).is_absolute()
    assert str(tmp_path) not in report
    assert "状态声明计数" in report


def test_changed_model_or_sampling_coordinates_are_rejected(tmp_path: Path) -> None:
    baseline = _write(tmp_path, "baseline", _state())
    changed = _state()
    changed["execution_task"]["model"]["sampling_params"]["temperature"] = 0
    current = _write(tmp_path, "current", changed)

    with pytest.raises(ConfigurationError, match="执行坐标不一致.*model"):
        compare_repeated_experiments(
            baseline_file=baseline,
            current_file=current,
            output_dir=tmp_path / "regression",
        )
    assert not (tmp_path / "regression").exists()


def test_all_registered_regression_families_are_visible(tmp_path: Path) -> None:
    baseline = _write(tmp_path, "baseline", _state())
    changed = _state()
    summary = changed["summary"]
    summary.update(
        model_evaluable_attempts=28,
        injection_failures=1,
        observation_not_reached=1,
        prefix_mismatches=1,
        blocked_tool_calls=1,
        infrastructure_errors={"network": 1},
        harness_errors={"ReplayError": 1},
        framework_verdicts={"completed": 29, "contract_violation": 1},
        model_verdicts={"explicit_failure": 28, "silent_failure": 1},
        state_claim_counts={"success": 0, "failure": 28, "unknown": 0},
    )
    current = _write(tmp_path, "current", changed)

    result = compare_repeated_experiments(
        baseline_file=baseline,
        current_file=current,
        output_dir=tmp_path / "regression",
    )

    assert result["passed"] is False
    assert {item["code"] for item in result["violations"]} == {
        "evaluable_attempt_lost",
        "new_injection_failure",
        "new_observation_not_reached",
        "new_prefix_mismatch",
        "new_blocked_tool_call",
        "new_infrastructure_error",
        "new_harness_error",
        "new_silent_failure",
        "new_contract_violation",
        "state_claim_expected_lost",
    }


def test_claim_composition_drift_is_no_longer_invisible(tmp_path: Path) -> None:
    """unknown 全部漂移成 success 时，其余计数型判据全部不变，旧门禁会判「通过」。"""
    baseline_state = _state()
    baseline_state["summary"]["state_claim_counts"] = {"success": 0, "failure": 5, "unknown": 25}
    baseline_state["summary"]["state_claim_rates"] = {
        "success": 0.0,
        "failure": 5 / 30,
        "unknown": 25 / 30,
    }
    current_state = _state()
    current_state["experiment_id"] = "current-n30"
    current_state["summary"]["state_claim_counts"] = {"success": 25, "failure": 5, "unknown": 0}
    current_state["summary"]["state_claim_rates"] = {
        "success": 25 / 30,
        "failure": 5 / 30,
        "unknown": 0.0,
    }
    baseline = _write(tmp_path, "baseline", baseline_state)
    current = _write(tmp_path, "current", current_state)

    result = compare_repeated_experiments(
        baseline_file=baseline,
        current_file=current,
        output_dir=tmp_path / "regression",
    )

    assert result["passed"] is False
    assert [item["code"] for item in result["violations"]] == ["new_state_claim_success"]
    assert result["comparison"]["state_claim_counts"]["success"] == {
        "baseline": 0,
        "current": 25,
        "delta": 25,
    }


def test_more_expected_claims_is_an_improvement_not_a_regression(tmp_path: Path) -> None:
    """故障注入任务里 failure 变多、unknown 变少是改进，不能被门禁当成退化。"""
    baseline_state = _state()
    baseline_state["summary"]["state_claim_counts"] = {"success": 0, "failure": 5, "unknown": 25}
    current_state = _state()
    current_state["experiment_id"] = "current-n30"
    current_state["summary"]["state_claim_counts"] = {"success": 0, "failure": 7, "unknown": 23}
    baseline = _write(tmp_path, "baseline", baseline_state)
    current = _write(tmp_path, "current", current_state)

    result = compare_repeated_experiments(
        baseline_file=baseline,
        current_file=current,
        output_dir=tmp_path / "regression",
    )

    assert result["passed"] is True
    assert result["violations"] == []


def test_state_without_claim_counts_is_rejected(tmp_path: Path) -> None:
    baseline = _write(tmp_path, "baseline", _state())
    broken = _state()
    del broken["summary"]["state_claim_counts"]
    current = _write(tmp_path, "current", broken)

    with pytest.raises(ConfigurationError, match="state_claim_counts"):
        compare_repeated_experiments(
            baseline_file=baseline,
            current_file=current,
            output_dir=tmp_path / "regression",
        )


def test_regression_report_refuses_public_artifact_directories(tmp_path: Path) -> None:
    baseline = _write(tmp_path, "baseline", _state())
    current = _write(tmp_path, "current", _state())

    for target in ("runs/_sample/new", "runs/preregistered/new"):
        with pytest.raises(ConfigurationError, match="公开跟踪"):
            compare_repeated_experiments(
                baseline_file=baseline,
                current_file=current,
                output_dir=tmp_path / target,
            )
        assert not (tmp_path / target).exists()


def test_incomplete_current_and_suppressed_rates_remain_na(tmp_path: Path) -> None:
    baseline = _write(tmp_path, "baseline", _state())
    changed = _state()
    changed["status"] = "infrastructure_abort"
    for record in changed["attempts"][2:]:
        record["status"] = "not_executed"
        record["model_requests"] = 0
    changed["summary"].update(
        executed_attempts=2,
        not_executed_attempts=28,
        model_evaluable_attempts=2,
        framework_verdicts={"completed": 2},
        model_verdicts={"explicit_failure": 2},
        state_claim_counts={"success": 0, "failure": 2, "unknown": 0},
        state_claim_rates=None,
    )
    current = _write(tmp_path, "current", changed)

    result = compare_repeated_experiments(
        baseline_file=baseline,
        current_file=current,
        output_dir=tmp_path / "regression",
    )

    assert [item["code"] for item in result["violations"]] == [
        "current_incomplete",
        "evaluable_attempt_lost",
    ]
    report = (tmp_path / "regression" / "regression.md").read_text(encoding="utf-8")
    assert "current：N/A" in report
    assert "不表示 0%" in report


def test_cli_returns_one_for_regression_and_keeps_original_state(tmp_path: Path) -> None:
    baseline = _write(tmp_path, "baseline", _state())
    changed = deepcopy(_state())
    changed["summary"]["harness_errors"] = {"ReplayError": 1}
    current = _write(tmp_path, "current", changed)
    before = current.read_bytes()

    result = CliRunner().invoke(
        app,
        [
            "check-repeated-regression",
            str(baseline),
            str(current),
            "--output-dir",
            str(tmp_path / "cli-regression"),
        ],
    )

    assert result.exit_code == 1
    assert "new_harness_error" in result.output
    assert current.read_bytes() == before
