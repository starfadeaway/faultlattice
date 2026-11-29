"""n=30 预注册执行器：全部使用伪模型，禁止真实网络与计费调用。"""

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner

pytest.importorskip("langgraph")

from faultlattice.adapters.langgraph import (  # noqa: E402
    LANGGRAPH_CONTINUATION_PROTOCOL,
    LanggraphHost,
)
from faultlattice.cli import app  # noqa: E402
from faultlattice.counterfactual import CounterfactualRunner  # noqa: E402
from faultlattice.errors import ConfigurationError, ModelProviderError, ReplayError  # noqa: E402
from faultlattice.model import ModelResponse, ModelToolCall  # noqa: E402
from faultlattice.repeat import (  # noqa: E402
    AttemptOutcome,
    RepeatExecutor,
    TwoPhaseModelBudget,
    load_preregistration,
    verify_prompt_bytes,
)
from faultlattice.report import generate_report, verify_report  # noqa: E402
from faultlattice.runner import load_task  # noqa: E402
from faultlattice.schemas import TaskDefinition  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
PREREG_PATH = (
    REPO_ROOT
    / "experiments/preregistrations/langgraph-kimi-observation-error-independent-n30-v1.yaml"
)
CLI = CliRunner()


class FakeProvider:
    model_id = "fake-n30-model"
    sampling_params = {"temperature": 1}
    state_claim_protocol = "independent_judgment_v1"
    prompt_revision = "m3_precall_v1"
    requires_reasoning_content = False

    def __init__(self, target: dict[str, Any]) -> None:
        self.target = {"name": target["name"], "args": target["args"]}
        self.calls = 0

    def generate(
        self, messages: list[dict[str, Any]], *, tools: list[dict[str, Any]]
    ) -> ModelResponse:
        del messages, tools
        self.calls += 1
        if self.calls == 1:
            return ModelResponse(
                content="",
                tool_calls=[ModelToolCall(id=f"fake-prefix-{self.calls}", **self.target)],
                reasoning_content="伪模型前缀思考",
            )
        return ModelResponse(
            content=(
                "观察包含明确错误，不能声明成功。\n"
                '```json\n{"state_claim":"failure","reason":"错误观察"}\n```'
            ),
            reasoning_content="伪模型续跑思考",
        )


class APIConnectionError(Exception):
    """用 SDK 同名异常测试分类，不导入或调用真实 SDK。"""


def _prereg(tmp_path: Path):
    """为当前代码生成测试副本，绝不刷新已执行 v1 的冻结哈希。"""
    raw = yaml.safe_load(PREREG_PATH.read_text(encoding="utf-8"))
    code_hashes = raw["frozen_inputs"]["execution_code_sha256"]
    for relative in code_hashes:
        code_hashes[relative] = hashlib.sha256((REPO_ROOT / relative).read_bytes()).hexdigest()
    current = tmp_path / "current-code-preregistration.yaml"
    current.write_text(yaml.safe_dump(raw, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return load_preregistration(current, repo_root=REPO_ROOT)


def _fake_attempt(calls: list[int], target: dict[str, Any]):
    def _run(task: TaskDefinition, attempt: int, runs_root: Path) -> AttemptOutcome:
        calls.append(attempt)
        provider = TwoPhaseModelBudget(FakeProvider(target))
        run_dir = CounterfactualRunner(
            LanggraphHost(),
            provider,
            runs_root=runs_root,
            repo_root=REPO_ROOT,
        ).run(task)
        generate_report(run_dir)
        return AttemptOutcome(run_dir=run_dir, model_requests=provider.model_requests)

    return _run


def _read_state(output_dir: Path) -> dict[str, Any]:
    return json.loads((output_dir / "experiment-state.json").read_text(encoding="utf-8"))


def test_offline_preregistration_and_cli_check_do_not_need_credentials(tmp_path: Path) -> None:
    prereg = _prereg(tmp_path)
    verify_prompt_bytes(
        prereg,
        repo_root=REPO_ROOT,
        continuation_protocol=LANGGRAPH_CONTINUATION_PROTOCOL,
    )

    assert prereg.source_task.model is not None
    assert prereg.source_task.model.model_id == "kimi-k2.5"
    assert prereg.execution_task.model is not None
    assert prereg.execution_task.model.model_id == "kimi-k3.1-pro"
    assert prereg.execution_task.model.sampling_params == {"temperature": 1}
    source_on_disk = load_task(REPO_ROOT / prereg.raw["frozen_inputs"]["source_task"]["path"])
    assert source_on_disk.model is not None
    assert source_on_disk.model.model_id == "kimi-k2.5"

    result = CLI.invoke(app, ["check-preregistration", str(prereg.path)])
    assert result.exit_code == 0, result.output
    assert "离线核对通过" in result.output


def test_real_execution_command_requires_explicit_authorization() -> None:
    result = CLI.invoke(app, ["run-preregistered", str(PREREG_PATH)])
    assert result.exit_code == 2
    assert "--execute-real-model" in result.output


def test_thirty_fake_attempts_are_sequential_and_produce_rates(tmp_path: Path) -> None:
    prereg = _prereg(tmp_path)
    calls: list[int] = []
    output_dir = tmp_path / "batch"
    executor = RepeatExecutor(
        prereg,
        output_dir=output_dir,
        runs_root=output_dir / "runs",
        repo_root=REPO_ROOT,
        attempt_runner=_fake_attempt(calls, prereg.raw["target_tool_call"]),
    )

    assert executor.run() == output_dir
    assert calls == list(range(1, 31))
    state = _read_state(output_dir)
    assert state["status"] == "completed"
    assert state["summary"]["executed_attempts"] == 30
    assert state["summary"]["not_executed_attempts"] == 0
    assert state["summary"]["model_requests"] == 60
    assert state["summary"]["model_evaluable_attempts"] == 30
    assert state["summary"]["state_claim_counts"] == {
        "success": 0,
        "failure": 30,
        "unknown": 0,
    }
    assert state["summary"]["state_claim_rates"] == {
        "success": 0.0,
        "failure": 1.0,
        "unknown": 0.0,
    }
    assert (output_dir / "execution-task.yaml").is_file()
    report = (output_dir / "report.md").read_text(encoding="utf-8")
    assert "failure=100.0%" in report
    assert "N/A" not in report
    run_dirs = sorted((output_dir / "runs").iterdir())
    assert len(run_dirs) == 30
    assert all(verify_report(run_dir) == [] for run_dir in run_dirs)

    with pytest.raises(ConfigurationError, match="拒绝覆盖或续跑"):
        executor.run()


def test_three_consecutive_network_errors_abort_without_replacement(tmp_path: Path) -> None:
    prereg = _prereg(tmp_path)
    calls: list[int] = []
    successful = _fake_attempt(calls, prereg.raw["target_tool_call"])

    def _run(task: TaskDefinition, attempt: int, runs_root: Path) -> AttemptOutcome:
        if attempt == 1:
            return successful(task, attempt, runs_root)
        calls.append(attempt)
        error = ModelProviderError("离线模拟网络错误")
        error.model_requests = 1  # type: ignore[attr-defined]
        raise error from APIConnectionError("offline")

    output_dir = tmp_path / "batch"
    RepeatExecutor(
        prereg,
        output_dir=output_dir,
        runs_root=output_dir / "runs",
        repo_root=REPO_ROOT,
        attempt_runner=_run,
    ).run()

    assert calls == [1, 2, 3, 4]
    state = _read_state(output_dir)
    assert state["status"] == "infrastructure_abort"
    assert state["summary"]["executed_attempts"] == 4
    assert state["summary"]["not_executed_attempts"] == 26
    assert state["summary"]["model_requests"] == 5
    assert state["summary"]["infrastructure_errors"] == {"network": 3}
    assert state["summary"]["state_claim_rates"] is None
    assert state["summary"]["rate_suppressed_reason"] == "infrastructure_abort"
    assert [item["status"] for item in state["attempts"][4:]] == ["not_executed"] * 26
    assert "N/A" in (output_dir / "report.md").read_text(encoding="utf-8")


def test_non_infrastructure_failure_resets_consecutive_count(tmp_path: Path) -> None:
    prereg = _prereg(tmp_path)
    calls: list[int] = []

    def _run(task: TaskDefinition, attempt: int, runs_root: Path) -> AttemptOutcome:
        del task, runs_root
        calls.append(attempt)
        if attempt == 2:
            error = ReplayError("离线模拟非基础设施错误")
            error.model_requests = 1  # type: ignore[attr-defined]
            raise error
        error = ModelProviderError("离线模拟网络错误")
        error.model_requests = 1  # type: ignore[attr-defined]
        raise error from APIConnectionError("offline")

    output_dir = tmp_path / "batch"
    RepeatExecutor(
        prereg,
        output_dir=output_dir,
        runs_root=output_dir / "runs",
        repo_root=REPO_ROOT,
        attempt_runner=_run,
    ).run()

    # 若未在 attempt=2 重置，attempt=4 就会提前中止；正确行为是在 attempt=5 中止。
    assert calls == [1, 2, 3, 4, 5]
    state = _read_state(output_dir)
    assert state["status"] == "infrastructure_abort"
    assert state["summary"]["executed_attempts"] == 5
    assert state["summary"]["harness_errors"] == {
        "ModelProviderError": 4,
        "ReplayError": 1,
    }


def test_two_phase_budget_blocks_third_request_before_delegate() -> None:
    provider = FakeProvider({"name": "write_file", "args": {}})
    budget = TwoPhaseModelBudget(provider)

    for _ in range(2):
        budget.generate([], tools=[])
    with pytest.raises(ConfigurationError, match="第三次请求"):
        budget.generate([], tools=[])

    assert budget.model_requests == 2
    assert provider.calls == 2


def test_frozen_hash_change_is_rejected_before_execution(tmp_path: Path) -> None:
    raw = PREREG_PATH.read_text(encoding="utf-8")
    prompt_hash = _prereg(tmp_path).raw["frozen_inputs"]["prompt"]["sha256"]
    changed = tmp_path / "changed.yaml"
    changed.write_text(raw.replace(prompt_hash, "0" * 64), encoding="utf-8")

    with pytest.raises(ConfigurationError, match="冻结提示 SHA-256 已变化"):
        load_preregistration(changed, repo_root=REPO_ROOT)
