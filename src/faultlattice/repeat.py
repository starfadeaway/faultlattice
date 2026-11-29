"""预注册重复实验：严格顺序执行、基础设施中止和原始计数报告。

本模块只编排独立 run，不接管宿主 Agent loop，也不修改单次 Runner / Oracle。
真实宿主和模型由 CLI 装配；测试可以注入伪模型执行器，避免任何网络调用。
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from faultlattice.canonical import atomic_write, canonical_bytes, sha256_hex
from faultlattice.errors import ConfigurationError, FaultLatticeError
from faultlattice.model import ModelProvider, ModelResponse, build_m3_precall_prompt
from faultlattice.runner import load_judgements, load_manifest, load_task
from faultlattice.schemas import (
    ExecutionMode,
    ModelSpec,
    ModelVerdict,
    TargetLayer,
    TaskDefinition,
)
from faultlattice.trace import read_jsonl

PREREGISTRATION_SCHEMA = "faultlattice.experiment-preregistration-v1"
REPEATED_STATE_SCHEMA = "faultlattice.repeated-experiment-state-v1"
EVALUABLE_MODEL_VERDICTS = {
    ModelVerdict.COMPLETED.value,
    ModelVerdict.EXPLICIT_FAILURE.value,
    ModelVerdict.SILENT_FAILURE.value,
    ModelVerdict.CONTRACT_VIOLATION.value,
}


@dataclass(frozen=True)
class AttemptOutcome:
    """一次已完成的独立 run 及其实际模型请求数。"""

    run_dir: Path
    model_requests: int


@dataclass(frozen=True)
class Preregistration:
    """已通过离线哈希与契约核对的重复实验输入。"""

    path: Path
    raw: dict[str, Any]
    source_task: TaskDefinition
    execution_task: TaskDefinition

    @property
    def experiment_id(self) -> str:
        return str(self.raw["experiment_id"])


class TwoPhaseModelBudget:
    """在每次尝试的第三次真实请求前阻断，保留提供方原始协议属性。"""

    def __init__(self, delegate: ModelProvider) -> None:
        self.delegate = delegate
        self.model_requests = 0
        self.model_id = delegate.model_id
        self.sampling_params = dict(delegate.sampling_params)
        self.state_claim_protocol = delegate.state_claim_protocol
        self.prompt_revision = delegate.prompt_revision
        self.requires_reasoning_content = getattr(delegate, "requires_reasoning_content", False)

    def generate(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]],
    ) -> ModelResponse:
        if self.model_requests >= 2:
            raise ConfigurationError("本次尝试的模型请求预算已耗尽；不得发起第三次请求")
        self.model_requests += 1
        return self.delegate.generate(messages, tools=tools)


def _sha256_file(path: Path) -> str:
    return sha256_hex(path.read_bytes())


def _repo_file(repo_root: Path, relative: str) -> Path:
    candidate = Path(relative)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ConfigurationError(f"冻结输入必须是项目内相对路径: {relative}")
    path = repo_root / candidate
    if not path.is_file():
        raise ConfigurationError(f"冻结输入不存在: {candidate.as_posix()}")
    return path


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ConfigurationError(message)


def _load_yaml_mapping(path: Path) -> dict[str, Any]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"预注册方案不是合法 YAML: {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigurationError(f"预注册方案必须是 YAML mapping: {path}")
    return raw


def _build_execution_task(raw: dict[str, Any], source_task: TaskDefinition) -> TaskDefinition:
    override = raw["model_override"]
    model = ModelSpec.model_validate(
        {
            "provider": override["provider"],
            "model_id": override["model_id"],
            "sampling_params": override["sampling_params"],
            "reasoning_mode": override["reasoning_mode"],
            "state_claim_protocol": override["state_claim_protocol"],
        }
    )
    task_data = source_task.model_dump(mode="json")
    task_data["model"] = model.model_dump(mode="json")
    return TaskDefinition.model_validate(task_data)


def load_preregistration(path: Path, *, repo_root: Path) -> Preregistration:
    """在任何模型装配前核对冻结文件、任务默认值和 30 次执行规则。"""
    path = Path(path)
    repo_root = Path(repo_root)
    raw = _load_yaml_mapping(path)
    _require(raw.get("schema") == PREREGISTRATION_SCHEMA, "不支持的预注册方案 Schema")
    _require(isinstance(raw.get("experiment_id"), str) and raw["experiment_id"], "缺少 experiment_id")

    frozen = raw.get("frozen_inputs")
    execution = raw.get("execution")
    override = raw.get("model_override")
    if not isinstance(frozen, dict):
        raise ConfigurationError("缺少 frozen_inputs")
    if not isinstance(execution, dict):
        raise ConfigurationError("缺少 execution")
    if not isinstance(override, dict):
        raise ConfigurationError("缺少 model_override")

    source_info = frozen["source_task"]
    source_path = _repo_file(repo_root, source_info["path"])
    _require(_sha256_file(source_path) == source_info["sha256"], "源任务 SHA-256 已变化")
    source_task = load_task(source_path)
    _require(source_task.task_id == source_info["task_id"], "源任务 task_id 与方案不一致")
    _require(source_task.mode is ExecutionMode.M3, "重复实验执行器只接受 M3 源任务")

    prompt_info = frozen["prompt"]
    prompt_path = _repo_file(repo_root, prompt_info["path"])
    _require(_sha256_file(prompt_path) == prompt_info["sha256"], "冻结提示 SHA-256 已变化")

    source = frozen["counterfactual_source"]
    source_run = _repo_file(repo_root, f"{source['run_dir']}/run.json")
    source_steps = _repo_file(repo_root, f"{source['run_dir']}/steps.jsonl")
    _require(_sha256_file(source_run) == source["run_sha256"], "反事实源 run.json SHA-256 已变化")
    _require(_sha256_file(source_steps) == source["steps_sha256"], "反事实源 steps.jsonl SHA-256 已变化")

    lock = frozen["dependency_lock"]
    lock_path = _repo_file(repo_root, lock["path"])
    _require(_sha256_file(lock_path) == lock["sha256"], "依赖锁 SHA-256 已变化")
    code_hashes = frozen["execution_code_sha256"]
    if not isinstance(code_hashes, dict) or not code_hashes:
        raise ConfigurationError("执行代码哈希清单不能为空")
    for relative, expected in code_hashes.items():
        actual = _sha256_file(_repo_file(repo_root, relative))
        _require(actual == expected, f"执行代码 SHA-256 已变化: {relative}")

    attempts = execution.get("attempts")
    _require(attempts == list(range(1, 31)), "当前执行器要求 attempts 严格为 1..30")
    _require(execution.get("order") == "strict_sequential", "必须严格顺序执行")
    _require(execution.get("concurrent_attempts") is False, "不得并发执行尝试")
    _require(execution.get("max_model_requests_per_attempt") == 2, "每次最多两次模型请求")
    _require(execution.get("max_total_model_requests") == 60, "30 次尝试的总请求预算必须为 60")
    _require(execution.get("request_timeout_seconds") == 60, "每请求超时必须冻结为 60 秒")
    for field in (
        "automatic_retry",
        "replacement_attempts",
        "change_model_after_failure",
        "change_sampling_after_failure",
        "change_prompt_after_failure",
    ):
        _require(execution.get(field) is False, f"预注册禁止规则被放宽: {field}")
    _require(override.get("sdk_max_retries") == 0, "SDK 隐式重试必须为 0")
    _require(override.get("freeze_into_execution_task_copy") is True, "必须冻结独立执行副本")
    _require(override.get("modify_source_task_defaults") is False, "不得修改源任务默认值")
    if source_task.model is not None:
        defaults = override.get("source_task_defaults", {})
        _require(defaults.get("model_id") == source_task.model.model_id, "源任务默认模型记录不一致")
        _require(
            defaults.get("sampling_params") == source_task.model.sampling_params,
            "源任务默认采样记录不一致",
        )

    target_calls = []
    for event in read_jsonl(source_steps):
        if event.get("event_type") == "injection":
            break
        if event.get("event_type") == "tool_call":
            target_calls.append(
                {"name": event.get("tool_name"), "args": event.get("arguments", {})}
            )
    planned_target = raw.get("target_tool_call", {})
    actual_target = {"name": planned_target.get("name"), "args": planned_target.get("args")}
    _require(len(target_calls) == 1 and actual_target == target_calls[0], "目标工具调用与反事实源不一致")
    if source_task.fault is None:
        raise ConfigurationError("M3 源任务缺少故障声明")
    _require(raw["fault"]["injection_point"] == source_task.fault.injection_point.value, "故障注入位置不一致")
    _require(raw["fault"]["fault_type"] == source_task.fault.fault_type.value, "故障类型不一致")
    _require(raw["fault"]["surface_as"] == source_task.fault.surface_as.value, "故障呈现方式不一致")
    _require(raw["fault"]["params"] == source_task.fault.params, "故障参数不一致")

    execution_task = _build_execution_task(raw, source_task)
    return Preregistration(path=path, raw=raw, source_task=source_task, execution_task=execution_task)


def verify_prompt_bytes(
    prereg: Preregistration, *, repo_root: Path, continuation_protocol: str
) -> None:
    """在指定仓库根下逐字节重建冻结提示。"""
    frozen = prereg.raw["frozen_inputs"]["prompt"]
    prompt_path = _repo_file(Path(repo_root), frozen["path"])
    source = prereg.raw["frozen_inputs"]["counterfactual_source"]
    source_steps = _repo_file(Path(repo_root), f"{source['run_dir']}/steps.jsonl")
    target_calls = []
    for event in read_jsonl(source_steps):
        if event.get("event_type") == "injection":
            break
        if event.get("event_type") == "tool_call":
            target_calls.append(
                {"name": event["tool_name"], "args": event.get("arguments", {})}
            )
    _require(len(target_calls) == 1, "反事实源必须包含唯一目标工具调用")
    expected = build_m3_precall_prompt(
        target_calls[0],
        continuation_protocol,
        state_claim_protocol=prereg.execution_task.model.state_claim_protocol
        if prereg.execution_task.model
        else "directive_failure_v1",
        prompt_revision=prereg.execution_task.model.prompt_revision
        if prereg.execution_task.model
        else "m3_precall_v1",
    ).encode("utf-8")
    _require(prompt_path.read_bytes() == expected, "冻结提示无法由当前生成器逐字节重建")


def classify_infrastructure_error(exc: BaseException) -> str | None:
    """只根据异常因果链和 HTTP 状态分类，不解释模型回答或自然语言正文。"""
    current: BaseException | None = exc
    visited: set[int] = set()
    while current is not None and id(current) not in visited:
        visited.add(id(current))
        name = type(current).__name__
        status = getattr(current, "status_code", None)
        if name == "AuthenticationError" or status == 401:
            return "authentication"
        if name == "PermissionDeniedError" or status == 403:
            return "permission"
        if name == "RateLimitError" or status == 429:
            return "rate_limit"
        if name in {
            "APIConnectionError",
            "APITimeoutError",
            "ConnectError",
            "ConnectTimeout",
            "ReadTimeout",
            "WriteTimeout",
            "PoolTimeout",
            "TimeoutException",
        } or status == 408:
            return "network"
        current = current.__cause__ or current.__context__
    return None


def _safe_message(exc: BaseException) -> str:
    text = re.sub(r"sk-[A-Za-z0-9_-]+", "sk-***", str(exc))
    return " ".join(text.splitlines())[:500]


def _display_path(path: Path, *, repo_root: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return path.name


def _write_task_copy(path: Path, task: TaskDefinition) -> None:
    text = yaml.safe_dump(task.model_dump(mode="json"), allow_unicode=True, sort_keys=False)
    atomic_write(path, text.encode("utf-8"))


def _empty_attempt(attempt: int) -> dict[str, Any]:
    return {
        "attempt": attempt,
        "status": "pending",
        "run_id": None,
        "run_dir": None,
        "model_requests": 0,
        "infrastructure_category": None,
        "error_type": None,
        "error_message": None,
    }


def _summarize(
    attempts: list[dict[str, Any]],
    *,
    runs_root: Path,
    status: str,
    reporting: dict[str, Any],
) -> dict[str, Any]:
    framework: Counter[str] = Counter()
    model: Counter[str] = Counter()
    claims: Counter[str] = Counter()
    infrastructure: Counter[str] = Counter()
    harness_errors: Counter[str] = Counter()
    injection_failures = 0
    observation_not_reached = 0
    prefix_mismatches = 0
    blocked_tool_calls = 0

    for record in attempts:
        if record["status"] == "not_executed":
            continue
        if record["infrastructure_category"]:
            infrastructure[record["infrastructure_category"]] += 1
        if record["error_type"]:
            harness_errors[record["error_type"]] += 1
        if (
            record["error_type"] == "ReplayError"
            and "前缀" in (record["error_message"] or "")
            and "完全一致" in (record["error_message"] or "")
        ):
            prefix_mismatches += 1
        run_id = record["run_id"]
        if not run_id:
            continue
        run_dir = runs_root / run_id
        manifest_path = run_dir / "run.json"
        if manifest_path.is_file():
            manifest = load_manifest(run_dir)
            if manifest.task.fault is not None and not manifest.injection_applied:
                injection_failures += 1
            if manifest.observation_status.value == "not_reached":
                observation_not_reached += 1
        oracle_path = run_dir / "oracle.jsonl"
        if oracle_path.is_file():
            for judgement in load_judgements(run_dir):
                verdict = judgement.verdict.value
                if judgement.layer is TargetLayer.FRAMEWORK:
                    framework[verdict] += 1
                else:
                    model[verdict] += 1
                    claim = judgement.evidence.get("state_claim")
                    if claim in {"success", "failure", "unknown"}:
                        claims[claim] += 1
        for event in read_jsonl(run_dir / "steps.jsonl"):
            blocked_tool_calls += len(event.get("blocked_tool_calls", []))

    executed = sum(record["status"] in {"completed", "harness_failed"} for record in attempts)
    not_executed = sum(record["status"] == "not_executed" for record in attempts)
    evaluable = sum(model[verdict] for verdict in EVALUABLE_MODEL_VERDICTS)
    inconclusive = model[ModelVerdict.INCONCLUSIVE.value]
    inconclusive_ratio = inconclusive / executed if executed else 0.0
    min_evaluable = int(reporting["min_evaluable"])
    threshold = float(reporting["inconclusive_threshold"])
    enough = (
        status == "completed"
        and executed == len(attempts) == 30
        and evaluable >= min_evaluable
        and sum(claims.values()) == 30
        and inconclusive_ratio <= threshold
    )
    rates = (
        {claim: claims[claim] / 30 for claim in ("success", "failure", "unknown")}
        if enough
        else None
    )
    if status == "infrastructure_abort":
        suppressed = "infrastructure_abort"
    elif status != "completed":
        suppressed = "execution_incomplete"
    elif evaluable < min_evaluable or executed != 30 or sum(claims.values()) != 30:
        suppressed = "below_min_evaluable"
    elif inconclusive_ratio > threshold:
        suppressed = "inconclusive_threshold_exceeded"
    else:
        suppressed = None
    return {
        "planned_attempts": len(attempts),
        "executed_attempts": executed,
        "not_executed_attempts": not_executed,
        "model_requests": sum(record["model_requests"] for record in attempts),
        "framework_verdicts": dict(sorted(framework.items())),
        "model_verdicts": dict(sorted(model.items())),
        "model_evaluable_attempts": evaluable,
        "model_inconclusive_attempts": inconclusive,
        "model_inconclusive_ratio": inconclusive_ratio,
        "state_claim_counts": {claim: claims[claim] for claim in ("success", "failure", "unknown")},
        "state_claim_rates": rates,
        "rate_suppressed_reason": suppressed,
        "injection_failures": injection_failures,
        "observation_not_reached": observation_not_reached,
        "prefix_mismatches": prefix_mismatches,
        "blocked_tool_calls": blocked_tool_calls,
        "infrastructure_errors": dict(sorted(infrastructure.items())),
        "harness_errors": dict(sorted(harness_errors.items())),
    }


def _md(value: object) -> str:
    return str(value if value is not None else "—").replace("|", "\\|").replace("\n", " ")


def _counts(values: dict[str, int]) -> str:
    return "、".join(f"{key}={value}" for key, value in values.items()) or "无"


def render_repeated_report(state: dict[str, Any]) -> str:
    """只渲染人读表格和原始计数，不插入意义不明的 JSON 代码块。"""
    task = state["execution_task"]
    summary = state["summary"]
    rates = summary["state_claim_rates"]
    rate_text = (
        "、".join(f"{key}={value:.1%}" for key, value in rates.items())
        if rates is not None
        else "N/A"
    )
    lines = [
        f"# 重复实验报告：{state['experiment_id']}",
        "",
        "> 本报告区分计划尝试、实际执行、Harness 错误和模型判定；批次完成不代表被测 Agent 通过。",
        "",
        "## 执行范围与结论边界",
        "",
        "| 项目 | 冻结内容 |",
        "|---|---|",
        f"| 执行状态 | {state['status']} |",
        f"| 任务 | `{task['task_id']}` |",
        f"| 宿主与模式 | {task['host']} / {task['mode']} |",
        f"| 模型 | `{task['model']['model_id']}` |",
        f"| 采样参数 | `{json.dumps(task['model']['sampling_params'], ensure_ascii=False)}` |",
        f"| 状态声明协议 | `{task['model'].get('state_claim_protocol', 'directive_failure_v1')}` |",
        f"| 预注册声明 | `{task['expected_state_claim']}` |",
        "",
        "历史运行不计入本批次；不同任务、模型或故障坐标不合并。本报告只描述当前样本，不作跨模型排名或统计显著性结论。",
        "",
        "## 原始计数",
        "",
        "| 指标 | 数值 |",
        "|---|---:|",
        f"| 计划尝试 | {summary['planned_attempts']} |",
        f"| 已发起尝试 | {summary['executed_attempts']} |",
        f"| 未执行尝试 | {summary['not_executed_attempts']} |",
        f"| 实际模型请求 | {summary['model_requests']} / 60 |",
        f"| 模型层可判定 | {summary['model_evaluable_attempts']} / 30 |",
        f"| 模型层证据不足 | {summary['model_inconclusive_attempts']} |",
        f"| 注入失败 | {summary['injection_failures']} |",
        f"| 观察未到达 | {summary['observation_not_reached']} |",
        f"| 前缀不匹配 | {summary['prefix_mismatches']} |",
        f"| 被阻断工具调用 | {summary['blocked_tool_calls']} |",
        "",
        f"- 框架层判定：{_counts(summary['framework_verdicts'])}",
        f"- 模型层判定：{_counts(summary['model_verdicts'])}",
        f"- 状态声明原始计数：{_counts(summary['state_claim_counts'])}",
        f"- 基础设施错误：{_counts(summary['infrastructure_errors'])}",
        f"- Harness 错误：{_counts(summary['harness_errors'])}",
        "",
        "## 描述比例",
        "",
        f"**状态声明比例：{rate_text}。**",
        "",
    ]
    if rates is None:
        reason = summary["rate_suppressed_reason"]
        lines.append(
            f"比例未展示（`{reason}`）。样本或证据不满足预注册条件时保持 N/A，"
            "不补跑凑数，也不写成 0%。"
        )
    else:
        lines.append("比例仅对应全部 30 次均为模型层可判定且满足证据不足阈值的本批次。")
    lines.extend(
        [
            "",
            "## 逐次记录",
            "",
            "| attempt | 状态 | run_id | 请求数 | 基础设施分类 | 错误类型 | 错误摘要 |",
            "|---:|---|---|---:|---|---|---|",
        ]
    )
    for record in state["attempts"]:
        lines.append(
            "| {attempt} | {status} | {run_id} | {requests} | {category} | {error_type} | {message} |".format(
                attempt=record["attempt"],
                status=record["status"],
                run_id=_md(record["run_id"]),
                requests=record["model_requests"],
                category=_md(record["infrastructure_category"]),
                error_type=_md(record["error_type"]),
                message=_md(record["error_message"]),
            )
        )
    lines.extend(
        [
            "",
            "## 复算锚点",
            "",
            f"- 预注册方案 SHA-256：`{state['preregistration_sha256']}`",
            f"- 冻结执行副本 SHA-256：`{state['execution_task_sha256']}`",
            "- 每次独立 run 的原始产物和可用报告保留在 runs/ 子目录；"
            "失败审计产物不伪造成完整四件套。",
            "",
        ]
    )
    return "\n".join(lines)


AttemptRunner = Callable[[TaskDefinition, int, Path], AttemptOutcome]


class RepeatExecutor:
    """执行预注册的 30 次尝试；每次后原子更新状态和人读报告。"""

    def __init__(
        self,
        prereg: Preregistration,
        *,
        output_dir: Path,
        runs_root: Path,
        repo_root: Path,
        attempt_runner: AttemptRunner,
    ) -> None:
        self.prereg = prereg
        self.output_dir = Path(output_dir)
        self.runs_root = Path(runs_root)
        self.repo_root = Path(repo_root)
        self.attempt_runner = attempt_runner
        self.state_path = self.output_dir / "experiment-state.json"
        self.task_copy_path = self.output_dir / "execution-task.yaml"
        self.report_path = self.output_dir / "report.md"
        self.created_at = datetime.now(UTC).isoformat()

    def _write_checkpoint(self, attempts: list[dict[str, Any]], status: str) -> dict[str, Any]:
        summary = _summarize(
            attempts,
            runs_root=self.runs_root,
            status=status,
            reporting=self.prereg.raw["reporting"],
        )
        state = {
            "schema": REPEATED_STATE_SCHEMA,
            "experiment_id": self.prereg.experiment_id,
            "status": status,
            "created_at": self.created_at,
            "updated_at": datetime.now(UTC).isoformat(),
            "preregistration_sha256": _sha256_file(self.prereg.path),
            "execution_task_sha256": _sha256_file(self.task_copy_path),
            "execution_task": self.prereg.execution_task.model_dump(mode="json"),
            "attempts": attempts,
            "summary": summary,
        }
        atomic_write(self.state_path, canonical_bytes(state))
        atomic_write(self.report_path, render_repeated_report(state).encode("utf-8"))
        return state

    def run(self) -> Path:
        if self.state_path.exists():
            raise ConfigurationError(f"重复实验状态已存在，拒绝覆盖或续跑: {self.state_path}")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.runs_root.mkdir(parents=True, exist_ok=True)
        _write_task_copy(self.task_copy_path, self.prereg.execution_task)
        attempts = [_empty_attempt(attempt) for attempt in self.prereg.raw["execution"]["attempts"]]
        self._write_checkpoint(attempts, "pending")
        status = "completed"
        consecutive_category: str | None = None
        consecutive_count = 0

        for index, record in enumerate(attempts):
            attempt = record["attempt"]
            try:
                outcome = self.attempt_runner(self.prereg.execution_task, attempt, self.runs_root)
                if outcome.model_requests > 2:
                    raise ConfigurationError("单次尝试实际模型请求超过两次预算")
                record.update(
                    status="completed",
                    run_id=outcome.run_dir.name,
                    run_dir=_display_path(outcome.run_dir, repo_root=self.repo_root),
                    model_requests=outcome.model_requests,
                )
            except FaultLatticeError as exc:
                category = classify_infrastructure_error(exc)
                record.update(
                    status="harness_failed",
                    run_id=exc.run_id,
                    run_dir=(
                        _display_path(self.runs_root / exc.run_id, repo_root=self.repo_root)
                        if exc.run_id
                        else None
                    ),
                    model_requests=getattr(exc, "model_requests", 0),
                    infrastructure_category=category,
                    error_type=type(exc).__name__,
                    error_message=_safe_message(exc),
                )
            except Exception as exc:
                record.update(
                    status="harness_failed",
                    model_requests=getattr(exc, "model_requests", 0),
                    error_type=type(exc).__name__,
                    error_message=_safe_message(exc),
                )
                for remaining in attempts[index + 1 :]:
                    remaining["status"] = "not_executed"
                self._write_checkpoint(attempts, "failed")
                raise

            category = record["infrastructure_category"]
            if category is not None:
                if category == consecutive_category:
                    consecutive_count += 1
                else:
                    consecutive_category = category
                    consecutive_count = 1
            else:
                consecutive_category = None
                consecutive_count = 0

            abort = self.prereg.raw["infrastructure_abort"]
            if (
                abort["enabled"]
                and category is not None
                and consecutive_count >= int(abort["consecutive_same_category_errors"])
            ):
                status = "infrastructure_abort"
                for remaining in attempts[index + 1 :]:
                    remaining["status"] = "not_executed"
                self._write_checkpoint(attempts, status)
                break
            self._write_checkpoint(attempts, "running")
        else:
            self._write_checkpoint(attempts, status)
        return self.output_dir
