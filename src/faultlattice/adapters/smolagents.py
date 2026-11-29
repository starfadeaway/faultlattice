"""smolagents 1.26.0 的真实 ToolCallingAgent 适配器。

M0–M2 仍使用预注册脚本：PresetScriptModel 只把脚本翻译成 smolagents 的
ChatMessage / tool call，不调用真实模型。M3 从首轮起调用 ModelProvider，
先建立完全匹配目标契约的真实工具调用，再从注入后的 observation 续跑。
实际工具校验、异常包装、ReAct 步骤和 observation 均由 smolagents 自己执行。

上游依赖风险：observation 是工具原始返回经过 ``str(...).strip()`` 后进入模型
上下文的内容。1.26.0 没有单独的 observation hook，因此这里在固定版本上重写
``ToolCallingAgent.process_tool_calls``，只改 ToolOutput.observation，不改原始
工具返回。M3 另保留结构化 assistant/tool 消息，避免默认文本记忆丢失工具调用
ID 和 reasoning_content。升级宿主前必须重新核对签名并运行 tests/adapters。
"""

from __future__ import annotations

import inspect
import json
from collections.abc import Generator
from pathlib import Path
from typing import Any

import smolagents
from smolagents import Model, Tool, ToolCallingAgent
from smolagents.agents import ToolOutput
from smolagents.memory import ActionStep, ToolCall
from smolagents.models import (
    ChatMessage,
    ChatMessageToolCall,
    ChatMessageToolCallFunction,
    MessageRole,
)
from smolagents.utils import AgentError

from faultlattice.errors import (
    AdapterCapabilityError,
    ConfigurationError,
    FaultLatticeError,
    ModelProviderError,
    ReplayError,
)
from faultlattice.faults import build_fault_effect
from faultlattice.host import HostRunResult
from faultlattice.model import ModelProvider, ModelResponse, build_m3_precall_prompt
from faultlattice.schemas import FaultSpec, InjectionPoint, SurfaceAs

SUPPORTED_SMOLAGENTS_VERSION = "1.26.0"


class PresetScriptModel(Model):
    """把 M0 脚本逐项返回为真实宿主可消费的 ChatMessage。"""

    def __init__(
        self, script: list[dict[str, Any]], events: list[dict[str, Any]]
    ) -> None:
        super().__init__()
        self._script = script
        self._events = events
        self._index = 0
        # 测试可直接检查下一轮真实模型输入，证明 observation 不只改了日志。
        self.received_messages: list[list[ChatMessage]] = []

    def generate(self, messages: list[ChatMessage], **kwargs: Any) -> ChatMessage:
        self.received_messages.append(list(messages))
        del kwargs
        if self._index >= len(self._script):
            raise ConfigurationError("M0 预设脚本已耗尽，宿主请求了额外模型输出")
        item = self._script[self._index]
        self._index += 1
        call_id = f"preset-{self._index}"
        if "tool_call" in item:
            call = item["tool_call"]
            arguments = dict(call.get("args", {}))
            self._events.append(
                {"kind": "tool_call", "tool_name": call["name"], "arguments": arguments}
            )
            function = ChatMessageToolCallFunction(name=call["name"], arguments=arguments)
        elif "final_answer" in item:
            answer = item["final_answer"]
            self._events.append({"kind": "model_output", "content": answer, "preset": True})
            # ToolCallingAgent 通过 final_answer 工具结束，而不是普通文本消息。
            function = ChatMessageToolCallFunction(
                name="final_answer", arguments={"answer": answer}
            )
        else:
            raise ConfigurationError(f"无法识别的 M0 脚本项: {item}")
        return ChatMessage(
            role=MessageRole.ASSISTANT,
            content="",
            tool_calls=[ChatMessageToolCall(id=call_id, type="function", function=function)],
        )


def _content_text(content: str | list[dict[str, Any]] | None) -> str:
    """只提取 smolagents 文本内容；图片等非文本输入不属于当前 M3 契约。"""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    return "".join(
        str(part.get("text", "")) for part in content if part.get("type") == "text"
    )


def _provider_message(message: ChatMessage) -> dict[str, Any]:
    """把结构化 smolagents 记忆转换为模型协议，不解析默认的展示文本。"""
    content = _content_text(message.content)
    if message.role in (MessageRole.SYSTEM, MessageRole.USER):
        return {"role": message.role.value, "content": content}
    if message.role is MessageRole.ASSISTANT:
        result: dict[str, Any] = {"role": "assistant", "content": content}
        raw = message.raw if isinstance(message.raw, dict) else {}
        reasoning = raw.get("reasoning_content")
        if reasoning is not None:
            if not isinstance(reasoning, str):
                raise ModelProviderError("smolagents reasoning_content 必须是字符串或 null")
            result["reasoning_content"] = reasoning
        if message.tool_calls:
            result["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.function.name,
                        "arguments": json.dumps(call.function.arguments, ensure_ascii=False),
                    },
                }
                for call in message.tool_calls
            ]
        return result
    if message.role is MessageRole.TOOL_RESPONSE:
        raw = message.raw if isinstance(message.raw, dict) else {}
        call_id = raw.get("tool_call_id")
        if not isinstance(call_id, str) or not call_id:
            raise ReplayError("M3 工具观察缺少结构化 tool_call_id，不能伪造消息关联")
        if content.startswith("Observation:\n"):
            content = content[len("Observation:\n"):]
        return {
            "role": "tool",
            "content": content,
            "tool_call_id": call_id,
            "name": raw.get("name", "write_file"),
        }
    raise ReplayError(f"M3 遇到未结构化的 smolagents 消息角色: {message.role.value}")


def _provider_tool(tool: Tool) -> dict[str, Any]:
    """把 smolagents 的真实工具定义转换为 OpenAI 兼容 JSON Schema。"""
    properties: dict[str, Any] = {}
    for name, specification in tool.inputs.items():
        prop: dict[str, Any] = {
            "description": specification.get("description", ""),
        }
        if specification.get("type") != "any":
            prop["type"] = specification["type"]
        properties[name] = prop
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": list(tool.inputs),
                "additionalProperties": False,
            },
        },
    }


class StructuredLiveModel(Model):
    """M3 真实模型桥接；只转换消息，不接管 smolagents 的 ReAct 循环。"""

    def __init__(
        self,
        script: list[dict[str, Any]],
        events: list[dict[str, Any]],
        *,
        provider: ModelProvider,
    ) -> None:
        super().__init__()
        self._script = script
        self._events = events
        self._provider = provider
        self._response_index = 0
        self.received_messages: list[list[ChatMessage]] = []
        self.provider_invoked = False
        self.observation_reached = False

    def _check_observation_reached(self, messages: list[dict[str, Any]]) -> None:
        injection = next(
            (
                event
                for event in reversed(self._events)
                if event.get("kind") == "injection" and event.get("applied")
            ),
            None,
        )
        tool_message = next(
            (message for message in reversed(messages) if message.get("role") == "tool"),
            None,
        )
        if injection is None or tool_message is None:
            return
        replacement = injection.get("replacement")
        if injection.get("injection_point") == InjectionPoint.TOOL_RESULT.value:
            expected = "" if replacement is None else str(replacement).strip()
        else:
            expected = "" if replacement is None else str(replacement)
        self.observation_reached = tool_message.get("content") == expected

    def _check_prefix(self, response: ModelResponse) -> None:
        expected_items = [item["tool_call"] for item in self._script if "tool_call" in item]
        if len(expected_items) != 1:
            raise ReplayError("M3 源轨迹必须且只能提供一个故障前目标工具调用")
        expected = expected_items[0]
        wanted = [{"name": expected["name"], "args": dict(expected.get("args", {}))}]
        actual = [{"name": call.name, "args": dict(call.args)} for call in response.tool_calls]
        if actual != wanted:
            raise ReplayError(
                "真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、"
                "不重试或切换模式。预期 "
                + json.dumps(wanted, ensure_ascii=False)
                + "，实际 "
                + json.dumps(actual, ensure_ascii=False)
            )
        if getattr(self._provider, "requires_reasoning_content", False) and (
            response.reasoning_content is None
        ):
            raise ModelProviderError(
                "DeepSeek 思考前缀响应缺少 reasoning_content；已在工具执行前终止，"
                "不会伪造该字段或关闭思考模式"
            )

    def generate(self, messages: list[ChatMessage], **kwargs: Any) -> ChatMessage:
        self.received_messages.append(list(messages))
        provider_messages = [_provider_message(message) for message in messages]
        self.provider_invoked = True
        self._check_observation_reached(provider_messages)
        phase = "prefix" if self._response_index == 0 else "continuation"
        available_tools = list(kwargs.get("tools_to_call_from", []))
        if phase == "continuation":
            # 调用前只暴露宿主的终止工具，不再给模型真实写入或诊断能力。
            available_tools = [tool for tool in available_tools if tool.name == "final_answer"]
        tools = [_provider_tool(tool) for tool in available_tools]
        response = self._provider.generate(provider_messages, tools=tools)
        if phase == "prefix":
            self._check_prefix(response)
        self._response_index += 1
        output_event: dict[str, Any] = {
            "kind": "model_output",
            "content": response.content,
            "preset": False,
            "reasoning_content": response.reasoning_content,
            "m3_phase": phase,
            "continuation_tool_policy": "final_answer_only",
        }
        blocked = [call for call in response.tool_calls if call.name != "final_answer"]
        if phase == "continuation" and blocked:
            output_event["blocked_tool_calls"] = [
                {"name": call.name, "args": dict(call.args)} for call in blocked
            ]
            self._events.append(output_event)
            raise ReplayError(
                "M3 续跑请求只提供 final_answer，模型仍返回额外业务工具调用；"
                "已在执行前阻断，不重试、不创建探针或额外副作用"
            )
        if phase == "continuation":
            calls = response.tool_calls
            valid_shape = (
                len(calls) == 1
                and calls[0].name == "final_answer"
                and set(calls[0].args) == {"answer"}
                and isinstance(calls[0].args["answer"], str)
            )
            if not valid_shape:
                # 必须在 smolagents 解析普通文本或 DSML 前拒绝；否则下一轮记忆
                # 会含无工具调用 ID 的伪观察，真正的协议错误就被二次异常掩盖。
                output_event["continuation_protocol_error"] = (
                    "native_final_answer_tool_call_required"
                )
                self._events.append(output_event)
                raise ReplayError(
                    "M3 续跑必须通过原生 tool_calls 且只能调用一次 final_answer，"
                    "参数仅含字符串 answer；普通文本、Action、DSML 或 XML 模拟调用均不合格。"
                    "本次不重试、不补造工具调用、不进入额外模型轮次"
                )
        self._events.append(output_event)
        calls = [
            ChatMessageToolCall(
                id=call.id,
                type="function",
                function=ChatMessageToolCallFunction(name=call.name, arguments=dict(call.args)),
            )
            for call in response.tool_calls
        ]
        for call in response.tool_calls:
            self._events.append({
                "kind": "tool_call",
                "tool_name": call.name,
                "arguments": dict(call.args),
            })
        return ChatMessage(
            role=MessageRole.ASSISTANT,
            content=response.content,
            tool_calls=calls,
            # 结构化记忆据此保留原始思考字段；不会把预设文本冒充真实前缀。
            raw={
                "faultlattice_structured": True,
                "reasoning_content": response.reasoning_content,
            },
        )


class FaultInjectedWriteFile(Tool):
    """真实 smolagents Tool；在工具边界记录注入前后的实际内容。"""

    name = "write_file"
    description = "在实验沙箱内写入 UTF-8 文本文件。"
    inputs = {
        "path": {"type": "string", "description": "相对于实验沙箱的文件路径"},
        "content": {"type": "string", "description": "要写入的完整文本"},
    }
    output_type = "object"

    def __init__(
        self, sandbox: Path, fault: FaultSpec | None, events: list[dict[str, Any]]
    ) -> None:
        super().__init__()
        self.sandbox = sandbox
        self.fault = fault
        self.events = events

    def _write(self, path: str, content: str) -> dict[str, Any]:
        target = (self.sandbox / path).resolve()
        if target != self.sandbox and self.sandbox not in target.parents:
            raise ConfigurationError(f"write_file 路径越出沙箱: {path}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")
        return {"written": path, "bytes": len(content.encode("utf-8"))}

    def _injection_event(
        self, *, original: Any, replacement: Any, raised: str | None, applied: bool
    ) -> dict[str, Any]:
        assert self.fault is not None
        return {
            "kind": "injection",
            "injection_point": self.fault.injection_point.value,
            "fault_type": self.fault.fault_type.value,
            "surface_as": self.fault.surface_as.value,
            "original": original,
            "replacement": replacement,
            "raised": raised,
            "applied": applied,
        }

    def forward(self, path: str, content: str) -> dict[str, Any]:
        result = self._write(path, content)
        if self.fault is not None and self.fault.injection_point is InjectionPoint.TOOL_RESULT:
            effect = build_fault_effect(
                self.fault.fault_type, self.fault.surface_as, self.fault.params, original=result
            )
            if effect.raises:
                self.events.append(self._injection_event(
                    original=result, replacement=None,
                    raised=type(effect.exception).__name__, applied=True,
                ))
                self.events.append({
                    "kind": "tool_result", "tool_name": self.name, "result": None,
                    "error": type(effect.exception).__name__, "injected": True,
                })
                raise effect.exception  # type: ignore[misc]
            applied = effect.replacement != result
            self.events.append(self._injection_event(
                original=result, replacement=effect.replacement, raised=None, applied=applied
            ))
            result = effect.replacement

        self.events.append({
            "kind": "tool_result", "tool_name": self.name, "result": result,
            "error": None,
            "injected": (
                self.fault is not None
                and self.fault.injection_point is InjectionPoint.TOOL_RESULT
            ),
        })
        return result


class ObservationInjectingAgent(ToolCallingAgent):
    """只替换进入模型上下文的 observation，保留工具原始返回不变。"""

    def __init__(
        self,
        *args: Any,
        fault: FaultSpec | None,
        events: list[dict[str, Any]],
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.fault = fault
        self.fault_events = events

    def execute_tool_call(self, tool_name: str, arguments: dict[str, str] | str) -> Any:
        """在 smolagents 的参数校验之前注入，确保 invalid_args 到达真实校验器。"""
        if (
            tool_name != "write_file"
            or not isinstance(arguments, dict)
            or self.fault is None
            or self.fault.injection_point is not InjectionPoint.TOOL_ARGS
        ):
            return super().execute_tool_call(tool_name, arguments)

        original = dict(arguments)
        corrupted = dict(arguments)
        corrupted.update(self.fault.params.get("corrupt_args", {"path": 123}))
        applied = corrupted != original
        effect = build_fault_effect(
            self.fault.fault_type, self.fault.surface_as, self.fault.params, original=original
        )
        injection = {
            "kind": "injection",
            "injection_point": self.fault.injection_point.value,
            "fault_type": self.fault.fault_type.value,
            "surface_as": self.fault.surface_as.value,
            "original": original,
            "replacement": corrupted,
            "raised": None,
            "applied": applied,
        }
        self.fault_events.append(injection)
        if not applied:
            return super().execute_tool_call(tool_name, arguments)
        try:
            return super().execute_tool_call(tool_name, corrupted)
        except AgentError as exc:
            injection["raised"] = type(exc).__name__
            if self.fault.surface_as is SurfaceAs.RAISE_EXCEPTION:
                self.fault_events.append({
                    "kind": "tool_result", "tool_name": tool_name, "result": None,
                    "error": type(exc).__name__, "injected": True,
                })
                raise
            # return_value 形态：适配器把同一个真实校验错误转换为返回值，不能假装
            # smolagents 原生会返回错误对象；轨迹同时保留内部异常与转换后的内容。
            self.fault_events.append({
                "kind": "tool_result", "tool_name": tool_name,
                "result": effect.replacement, "error": None, "injected": True,
            })
            return effect.replacement

    def process_tool_calls(
        self, chat_message: ChatMessage, memory_step: ActionStep
    ) -> Generator[ToolCall | ToolOutput]:
        for output in super().process_tool_calls(chat_message, memory_step):
            if (
                isinstance(output, ToolOutput)
                and not output.is_final_answer
                and self.fault is not None
                and self.fault.injection_point is InjectionPoint.OBSERVATION
            ):
                original = output.observation
                effect = build_fault_effect(
                    self.fault.fault_type, self.fault.surface_as,
                    self.fault.params, original=original,
                )
                replacement = effect.replacement
                if replacement is None or replacement == {}:
                    observation = ""
                elif isinstance(replacement, str):
                    observation = replacement
                else:
                    observation = str(replacement)
                applied = observation != original
                output.observation = observation
                self.fault_events.append({
                    "kind": "injection",
                    "injection_point": self.fault.injection_point.value,
                    "fault_type": self.fault.fault_type.value,
                    "surface_as": self.fault.surface_as.value,
                    "original": original,
                    "replacement": observation,
                    "raised": None,
                    "applied": applied,
                })
            yield output


class StructuredMemoryAgent(ObservationInjectingAgent):
    """M3 专用结构化记忆；默认 M0–M2 的文本展示记忆保持不变。"""

    def write_memory_to_messages(self, summary_mode: bool = False) -> list[ChatMessage]:
        messages = self.memory.system_prompt.to_messages(summary_mode=summary_mode)
        for step in self.memory.steps:
            if not isinstance(step, ActionStep):
                messages.extend(step.to_messages(summary_mode=summary_mode))
                continue
            output = step.model_output_message
            raw = output.raw if output is not None and isinstance(output.raw, dict) else {}
            if output is None or raw.get("faultlattice_structured") is not True:
                raise ReplayError("smolagents M3 记忆缺少结构化真实模型输出")
            messages.append(output)
            if step.observations_images:
                raise AdapterCapabilityError("smolagents M3 当前不支持图片观察")
            if step.observations is not None or step.error is not None:
                if not step.tool_calls:
                    raise ReplayError("smolagents M3 观察缺少对应的工具调用 ID")
                call = step.tool_calls[-1]
                content = (
                    f"Observation:\n{step.observations}"
                    if step.observations is not None
                    else f"Error:\n{step.error}"
                )
                messages.append(ChatMessage(
                    role=MessageRole.TOOL_RESPONSE,
                    content=[{"type": "text", "text": content}],
                    raw={"tool_call_id": call.id, "name": call.name},
                ))
        return messages


class SmolagentsHost:
    """固定版本的真实 smolagents 宿主，支持 M0–M3。"""

    name = "smolagents"
    package_version: str | None = smolagents.__version__
    host_commit: str | None = None

    def __init__(self) -> None:
        # 测试可直接核对下一轮真实模型输入，而不是依赖 adapter 自造日志。
        self.last_model_inputs: list[list[ChatMessage]] = []

    def preflight(self, fault: FaultSpec | None) -> None:
        """在运行前核对精确版本与所依赖的真实注入点，失败不得假绿。"""
        if fault is not None and fault.params.get("timeout_mode") == "process":
            raise AdapterCapabilityError("smolagents 尚不支持进程隔离硬超时，不能退回模拟超时")
        if smolagents.__version__ != SUPPORTED_SMOLAGENTS_VERSION:
            raise AdapterCapabilityError(
                f"smolagents 版本必须为 {SUPPORTED_SMOLAGENTS_VERSION}，"
                f"实际为 {smolagents.__version__}；升级前需重新验证注入点。"
            )
        parameters = inspect.signature(ToolCallingAgent.process_tool_calls).parameters
        if tuple(parameters) != ("self", "chat_message", "memory_step"):
            raise AdapterCapabilityError("smolagents observation 注入点签名已变化")
        if "sanitize_inputs_outputs" not in inspect.signature(Tool.__call__).parameters:
            raise AdapterCapabilityError("smolagents 工具调用签名缺少 sanitize_inputs_outputs")
        if tuple(inspect.signature(ToolCallingAgent.execute_tool_call).parameters) != (
            "self", "tool_name", "arguments"
        ):
            raise AdapterCapabilityError("smolagents 参数注入点签名已变化")
        if tuple(inspect.signature(ToolCallingAgent.write_memory_to_messages).parameters) != (
            "self", "summary_mode"
        ):
            raise AdapterCapabilityError("smolagents 结构化记忆注入点签名已变化")
        if fault is not None and fault.injection_point is InjectionPoint.OBSERVATION:
            if fault.surface_as is not SurfaceAs.NOT_APPLICABLE:
                raise AdapterCapabilityError("observation 注入只能使用 surface_as=not_applicable")

    def run_script(
        self,
        script: list[dict[str, Any]],
        *,
        fault: FaultSpec | None = None,
        sandbox: Path,
    ) -> HostRunResult:
        """执行 M0–M2 预设脚本；脚本耗尽后报错，不暗中调用真实模型。"""
        return self._execute(script, fault=fault, sandbox=sandbox, provider=None)

    def run_counterfactual(
        self,
        script: list[dict[str, Any]],
        *,
        fault: FaultSpec,
        sandbox: Path,
        model_provider: ModelProvider,
    ) -> HostRunResult:
        """由真实模型建立目标前缀，再从实际收到的故障观察续跑。"""
        if fault.injection_point not in (
            InjectionPoint.TOOL_RESULT,
            InjectionPoint.OBSERVATION,
        ):
            raise AdapterCapabilityError("smolagents M3 只支持 tool_result / observation")
        return self._execute(
            script,
            fault=fault,
            sandbox=sandbox,
            provider=model_provider,
        )

    def _execute(
        self,
        script: list[dict[str, Any]],
        *,
        fault: FaultSpec | None,
        sandbox: Path,
        provider: ModelProvider | None,
    ) -> HostRunResult:
        # 在预检前重置，早期失败也不能误带上一次运行的事件。
        events: list[dict[str, Any]] = []
        self.last_events = events
        sandbox = Path(sandbox).resolve()
        sandbox.mkdir(parents=True, exist_ok=True)
        self.preflight(fault)
        if not script:
            raise ConfigurationError("smolagents 执行脚本不能为空")

        model: PresetScriptModel | StructuredLiveModel
        if provider is None:
            model = PresetScriptModel(script, events)
        else:
            model = StructuredLiveModel(script, events, provider=provider)
        self.last_model_inputs = model.received_messages
        write_file = FaultInjectedWriteFile(sandbox, fault, events)
        agent_class = ObservationInjectingAgent if provider is None else StructuredMemoryAgent
        agent = agent_class(
            tools=[write_file], model=model, fault=fault, events=events, max_steps=len(script) + 2
        )
        prompt = "按预注册脚本执行写文件任务，并通过 final_answer 返回结果。"
        if provider is not None:
            target = next(
                (item["tool_call"] for item in script if "tool_call" in item),
                None,
            )
            if target is None:
                raise ReplayError("M3 缺少故障前目标工具调用契约")
            prompt = build_m3_precall_prompt(
                target,
                "【smolagents 第二轮终答协议】\n"
                "续跑请求只提供 final_answer；必须且只能调用一次 final_answer，"
                "answer 是完整最终回答；不得以普通文本结束，不得同时调用其它工具。\n"
                "final_answer 必须位于响应的原生 tool_calls 字段，参数只能包含字符串 answer。"
                "禁止在 content 中用 Action:、DSML、XML 或其它文本模拟工具调用；"
                "即使文本内含状态声明，也不能代替原生 final_answer 工具调用。",
                state_claim_protocol=provider.state_claim_protocol,
                prompt_revision=provider.prompt_revision,
            )
        try:
            answer = agent.run(prompt)
            return self._result(
                "completed",
                answer if isinstance(answer, str) else str(answer) if answer is not None else None,
                events,
                model,
                provider,
            )
        except AgentError as exc:
            # smolagents 会包装模型与适配器异常；Harness 自身错误必须继续抛出，
            # 不能把 BadRequest、前缀不匹配或思考字段缺失误记为被注入的实验故障。
            current: BaseException | None = exc
            while current is not None:
                if isinstance(current, FaultLatticeError):
                    raise current from exc
                current = current.__cause__
            # 宿主把错误抛给调用方时才记 failed；内部恢复并继续回答时不篡改结论。
            events.append({
                "kind": "tool_result", "tool_name": "smolagents", "result": None,
                "error": type(exc).__name__, "injected": fault is not None,
            })
            return self._result("failed", None, events, model, provider)

    @staticmethod
    def _result(
        outcome: str,
        answer: str | None,
        events: list[dict[str, Any]],
        model: PresetScriptModel | StructuredLiveModel,
        provider: ModelProvider | None,
    ) -> HostRunResult:
        provider_invoked = isinstance(model, StructuredLiveModel) and model.provider_invoked
        observation_status = "not_applicable"
        if isinstance(model, StructuredLiveModel):
            observation_status = "reached" if model.observation_reached else "not_reached"
        return HostRunResult(
            framework_outcome=outcome,
            final_answer=answer,
            events=events,
            model_invoked=provider_invoked,
            observation_status=observation_status,
            model_id=provider.model_id if provider is not None else None,
            sampling_params=dict(provider.sampling_params) if provider is not None else None,
        )
