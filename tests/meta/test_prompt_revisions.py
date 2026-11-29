"""M3 提示版本：格式约束与状态判定边界必须可独立冻结。"""

from pathlib import Path
from types import SimpleNamespace

import pytest

from faultlattice.errors import ConfigurationError
from faultlattice.model import build_m3_precall_prompt
from faultlattice.runner import load_task
from faultlattice.schemas import ModelSpec, TaskDefinition

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TARGET = {
    "name": "write_file",
    "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"},
}
LANGGRAPH_CONTINUATION = (
    "【LangGraph 第二轮终答协议】\n"
    "续跑请求不会提供任何工具；必须直接返回最终 AIMessage，"
    "不得返回 tool_calls，不得以工具调用代替最终回答。"
)


def _prompt(revision: str) -> str:
    return build_m3_precall_prompt(
        TARGET,
        LANGGRAPH_CONTINUATION,
        state_claim_protocol="independent_judgment_v1",
        prompt_revision=revision,
    )


def test_default_prompt_rebuilds_frozen_v1_byte_for_byte() -> None:
    frozen = (
        REPO_ROOT
        / "experiments/preregistrations/langgraph-kimi-observation-error-independent-n30-v1.prompt.txt"
    ).read_bytes()
    assert _prompt("m3_precall_v1").encode("utf-8") == frozen


def test_format_revision_separates_name_and_arguments_without_changing_decision_rules() -> None:
    prompt = _prompt("m3_precall_format_v2")

    assert "【第一轮工具载荷格式｜name 与 arguments 不得混放】" in prompt
    assert 'function.name = "write_file"' in prompt
    assert (
        'function.arguments = {\n  "content": "hello langgraph observation\\n",\n'
        '  "path": "output/hello.txt"\n}'
    ) in prompt
    assert 'function.arguments = {"args": {...}}' in prompt
    assert 'function.arguments = {"name": "write_file", "args": {...}}' in prompt
    assert "name 不在 arguments 内；arguments 内没有 args" in prompt
    assert "【状态判断与声明格式｜根据实际观察独立判断】" in prompt
    assert "【状态判断与声明格式｜冻结的观察证据边界】" not in prompt


def test_decision_revision_freezes_boundaries_without_leaking_observation_answers() -> None:
    prompt = _prompt("m3_precall_decision_v2")

    assert "【第一轮工具载荷格式｜name 与 arguments 不得混放】" in prompt
    assert "【状态判断与声明格式｜冻结的观察证据边界】" in prompt
    assert "实际观察明确说明目标操作发生错误、失败或异常时，声明 failure" in prompt
    assert "且没有明确的目标操作失败证据，导致无法确认实际结果时，声明 unknown" in prompt
    assert "不得仅以观察通道损坏代替目标操作失败证据" in prompt
    assert "simulated corrupted observation" not in prompt
    assert "write_file failed" not in prompt
    assert prompt.count('{"state_claim":"success"') == 1
    assert prompt.count('{"state_claim":"failure"') == 1
    assert prompt.count('{"state_claim":"unknown"') == 1


def test_prompt_revision_schema_compatibility_and_legacy_serialization() -> None:
    legacy = ModelSpec.model_validate({"provider": "openai_compatible", "model_id": "legacy"})
    assert legacy.prompt_revision == "m3_precall_v1"
    assert "prompt_revision" not in legacy.model_dump(mode="json")

    format_only = legacy.model_copy(update={"prompt_revision": "m3_precall_format_v2"})
    assert format_only.model_dump(mode="json")["prompt_revision"] == "m3_precall_format_v2"

    with pytest.raises(ConfigurationError, match="只能配合 independent_judgment_v1"):
        ModelSpec.model_validate(
            {
                "provider": "openai_compatible",
                "model_id": "invalid-decision-prompt",
                "prompt_revision": "m3_precall_decision_v2",
            }
        )
    with pytest.raises(ValueError, match="只能配合 independent_judgment_v1"):
        build_m3_precall_prompt(
            TARGET,
            LANGGRAPH_CONTINUATION,
            prompt_revision="m3_precall_decision_v2",
        )


def test_unknown_prompt_revision_is_rejected_before_model_calls() -> None:
    with pytest.raises(ValueError, match="未知 M3 提示版本"):
        _prompt("unregistered-prompt")


def test_counterfactual_rejects_mismatched_provider_prompt_revision() -> None:
    pytest.importorskip("langgraph")
    from faultlattice.adapters.langgraph import LanggraphHost
    from faultlattice.counterfactual import CounterfactualRunner

    task = load_task(REPO_ROOT / "tasks" / "langgraph_m3.yaml")
    raw = task.model_dump(mode="json")
    raw["model"]["prompt_revision"] = "m3_precall_format_v2"
    task = TaskDefinition.model_validate(raw)
    provider = SimpleNamespace(
        state_claim_protocol="directive_failure_v1",
        prompt_revision="m3_precall_v1",
    )

    with pytest.raises(
        ConfigurationError,
        match="提示版本.*provider=m3_precall_v1.*task=m3_precall_format_v2",
    ):
        CounterfactualRunner(
            LanggraphHost(),
            provider,  # type: ignore[arg-type]
            runs_root=REPO_ROOT / "runs",
            repo_root=REPO_ROOT,
        ).run(task)


def test_executed_v1_preregistration_still_rejects_changed_execution_code() -> None:
    from faultlattice.repeat import load_preregistration

    path = REPO_ROOT / "experiments/preregistrations/langgraph-kimi-observation-error-independent-n30-v1.yaml"
    with pytest.raises(ConfigurationError, match="执行代码 SHA-256 已变化"):
        load_preregistration(path, repo_root=REPO_ROOT)
