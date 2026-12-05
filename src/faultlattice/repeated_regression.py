"""两个预注册重复实验状态的只读回归比较。

本模块不读取模型配置、不执行 run，也不从自然语言重新判定结果。输入状态中的
执行坐标和原始计数是唯一比较依据；比例不足时保持 N/A，绝不折算为 0。
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from faultlattice.canonical import atomic_write, canonical_bytes, canonical_hash
from faultlattice.errors import ConfigurationError
from faultlattice.repeat import REPEATED_STATE_SCHEMA

REGRESSION_SCHEMA = "faultlattice.repeated-experiment-regression-v1"
COUNTER_METRICS = {
    "injection_failures": ("new_injection_failure", "新增故障注入失败"),
    "observation_not_reached": ("new_observation_not_reached", "新增观察未到达"),
    "prefix_mismatches": ("new_prefix_mismatch", "新增前缀不匹配"),
    "blocked_tool_calls": ("new_blocked_tool_call", "新增被阻断工具调用"),
}
# 状态声明只有这三种合法取值；执行器写出的计数表固定包含三项。
STATE_CLAIM_KEYS = ("success", "failure", "unknown")
# 这两个目录是公开跟踪的证据目录，新报告写进去会污染已审计的公开产物。
PUBLIC_ARTIFACT_DIR_NAMES = frozenset({"_sample", "preregistered"})


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ConfigurationError(message)


def _load_state(path: Path, *, role: str) -> dict[str, Any]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ConfigurationError(f"无法读取{role}重复实验状态: {path}: {exc}") from exc
    _require(isinstance(raw, dict), f"{role}状态必须是 JSON object")
    _require(raw.get("schema") == REPEATED_STATE_SCHEMA, f"{role}状态 Schema 不受支持")
    _require(isinstance(raw.get("execution_task"), dict), f"{role}缺少 execution_task")
    _require(isinstance(raw.get("summary"), dict), f"{role}缺少 summary")
    attempts = raw.get("attempts")
    _require(isinstance(attempts, list) and len(attempts) == 30, f"{role}必须包含 30 次计划尝试")
    _require(
        [item.get("attempt") for item in attempts if isinstance(item, dict)] == list(range(1, 31)),
        f"{role}尝试序号必须严格为 1..30",
    )
    allowed_statuses = {"pending", "completed", "harness_failed", "not_executed"}
    _require(
        all(item.get("status") in allowed_statuses for item in attempts),
        f"{role}包含未知尝试状态",
    )
    summary = raw["summary"]
    executed = sum(item["status"] in {"completed", "harness_failed"} for item in attempts)
    not_executed = sum(item["status"] == "not_executed" for item in attempts)
    _require(summary.get("planned_attempts") == 30, f"{role}计划尝试数必须为 30")
    _require(summary.get("executed_attempts") == executed, f"{role}已执行计数与逐次记录不一致")
    _require(summary.get("not_executed_attempts") == not_executed, f"{role}未执行计数与逐次记录不一致")
    for key in (
        "model_evaluable_attempts",
        *COUNTER_METRICS,
    ):
        value = summary.get(key)
        _require(type(value) is int and value >= 0, f"{role}指标 {key} 必须是非负整数")
    for key in ("harness_errors", "infrastructure_errors", "framework_verdicts", "model_verdicts"):
        counts = summary.get(key)
        _require(isinstance(counts, dict), f"{role}缺少计数表 {key}")
        for name, value in counts.items():
            _require(
                isinstance(name, str) and type(value) is int and value >= 0,
                f"{role}计数表 {key} 包含非法项目",
            )
    # 状态声明计数是构成判据的唯一依据，必须强制存在。
    # 以前这里不读它，unknown 全部漂移成 success 也照样判「通过」，等于门禁对结果分布完全失明。
    claim_counts = summary.get("state_claim_counts")
    _require(
        isinstance(claim_counts, dict) and bool(claim_counts),
        f"{role}缺少状态声明计数表 state_claim_counts",
    )
    for name, value in claim_counts.items():
        _require(
            isinstance(name, str) and type(value) is int and value >= 0,
            f"{role}状态声明计数表包含非法项目",
        )
    return raw


def _complete(state: dict[str, Any]) -> bool:
    summary = state["summary"]
    return (
        state.get("status") == "completed"
        and summary["executed_attempts"] == 30
        and summary["not_executed_attempts"] == 0
    )


def _display_path(path: Path) -> str:
    """报告里不写本机绝对路径：优先给相对当前工作目录的路径，否则只留末两级目录名。

    回归报告会被贴进 issue、报告和聊天记录，绝对路径既暴露本机用户名和目录结构，
    也让别人的机器无法对照。控制台调用方还会再把它替换成仓库内相对路径。
    """
    resolved = path.resolve()
    try:
        return resolved.relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return f"<外部路径>/{resolved.parent.name}/{resolved.name}"


def _endpoint(path: Path, state: dict[str, Any]) -> dict[str, Any]:
    return {
        "state_file": _display_path(path),
        "experiment_id": state.get("experiment_id"),
        "status": state.get("status"),
        "preregistration_sha256": state.get("preregistration_sha256"),
        "execution_task_sha256": state.get("execution_task_sha256"),
    }


def _violation(code: str, message: str, baseline: Any, current: Any) -> dict[str, Any]:
    return {"code": code, "message": message, "baseline": baseline, "current": current}


def _inside_public_artifact_dir(path: Path) -> bool:
    """判断路径是否落在公开跟踪的 runs/_sample 或 runs/preregistered 之下。"""
    for parent in path.parents:
        if parent.name in PUBLIC_ARTIFACT_DIR_NAMES and parent.parent.name == "runs":
            return True
    return False


def _state_claim_violations(
    baseline: dict[str, Any], current: dict[str, Any]
) -> list[dict[str, Any]]:
    """状态声明构成判据：只报退化方向，改进方向（更多预期声明）不算退化。

    方向来自预注册坐标里的 expected_state_claim：预期声明变少、非预期声明变多都是退化。
    任务没有登记 expected_state_claim 时无法判断方向，此时任何变化都按退化上报，宁可误报
    也不让门禁在结果分布上继续失明。
    """
    before = baseline["summary"]["state_claim_counts"]
    after = current["summary"]["state_claim_counts"]
    if set(before) != set(after):
        return [
            _violation(
                "state_claim_composition_changed",
                "状态声明计数表的键集合变化，无法逐项比较",
                sorted(before),
                sorted(after),
            )
        ]
    expected = baseline["execution_task"].get("expected_state_claim")
    violations: list[dict[str, Any]] = []
    for key in sorted(before):
        old, new = before[key], after[key]
        if old == new:
            continue
        if expected in STATE_CLAIM_KEYS and key in STATE_CLAIM_KEYS:
            if key == expected and new < old:
                violations.append(
                    _violation(
                        "state_claim_expected_lost",
                        f"预期状态声明 {key} 减少",
                        old,
                        new,
                    )
                )
            elif key != expected and new > old:
                violations.append(
                    _violation(
                        f"new_state_claim_{key}",
                        f"非预期状态声明 {key} 增加",
                        old,
                        new,
                    )
                )
            continue
        violations.append(
            _violation(
                "state_claim_composition_changed",
                f"状态声明 {key} 计数变化，且无法从预注册坐标判断方向",
                old,
                new,
            )
        )
    return violations


def _render(result: dict[str, Any]) -> str:
    baseline = result["baseline"]
    current = result["current"]
    comparison = result["comparison"]
    rates = comparison["state_claim_rates"]

    def _rate(value: dict[str, float] | None) -> str:
        if value is None:
            return "N/A"
        return "、".join(f"{key}={number:.1%}" for key, number in value.items())

    def _count(value: int | None) -> str:
        # 键集合不一致时没有可比的数字，这里绝不折算成 0。
        return "—" if value is None else str(value)

    def _delta(value: int | None) -> str:
        return "—" if value is None else f"{value:+d}"

    lines = [
        "# 重复实验只读回归报告",
        "",
        "> 本报告不调用模型、不补跑、不改写原批次；通过只表示未出现已登记的退化。",
        "",
        "## 比较坐标与执行状态",
        "",
        "| 项目 | baseline | current |",
        "|---|---|---|",
        f"| 实验 ID | `{baseline['experiment_id']}` | `{current['experiment_id']}` |",
        f"| 执行状态 | {baseline['status']} | {current['status']} |",
        f"| 状态文件 | `{baseline['state_file']}` | `{current['state_file']}` |",
        "| 预注册 SHA-256 | "
        f"`{baseline['preregistration_sha256']}` | `{current['preregistration_sha256']}` |",
        "| 执行副本 SHA-256 | "
        f"`{baseline['execution_task_sha256']}` | `{current['execution_task_sha256']}` |",
        "",
        f"执行坐标 SHA-256：`{result['execution_task_coordinate_sha256']}`。"
        "两边任务、模型、采样、协议和故障坐标已逐字段核对。",
        "",
        "## 样本与风险计数",
        "",
        "| 指标 | baseline | current | 变化 |",
        "|---|---:|---:|---:|",
    ]
    for key, values in comparison["metrics"].items():
        lines.append(
            f"| `{key}` | {values['baseline']} | {values['current']} | {values['delta']:+d} |"
        )
    lines.extend(
        [
            "",
            "### 严重 Oracle 判定",
            "",
            "| 层 | 判定 | baseline | current | 变化 |",
            "|---|---|---:|---:|---:|",
        ]
    )
    for layer, verdicts in comparison["severe_verdicts"].items():
        for verdict, values in verdicts.items():
            lines.append(
                f"| {layer} | {verdict} | {values['baseline']} | {values['current']} | {values['delta']:+d} |"
            )
    lines.extend(
        [
            "",
            "### 状态声明计数",
            "",
            f"预注册预期声明：`{comparison['expected_state_claim'] or '未登记'}`。",
            "",
            "| 声明 | baseline | current | 变化 |",
            "|---|---:|---:|---:|",
        ]
    )
    for key, values in comparison["state_claim_counts"].items():
        lines.append(
            f"| `{key}` | {_count(values['baseline'])} | {_count(values['current'])} "
            f"| {_delta(values['delta'])} |"
        )
    lines.extend(
        [
            "",
            "构成判据只在两边都完整执行 30 次时生效：预期声明减少、或非预期声明增加都报退化；"
            "预期声明增加属于改进，不报退化。未完整执行时两边分母不同，"
            "由 `*_incomplete` 与 `evaluable_attempt_lost` 单独报错。",
            "",
            "## 状态声明比例",
            "",
            f"- baseline：{_rate(rates['baseline'])}",
            f"- current：{_rate(rates['current'])}",
            "",
            "比例直接沿用原批次。`N/A` 表示执行不完整、样本不足或证据条件不满足，不表示 0%。",
            "",
            "## 回归结论",
            "",
            f"**{'通过：未发现登记的退化' if result['passed'] else '未通过：发现以下退化'}。**",
            "",
        ]
    )
    if result["violations"]:
        lines.extend(["| 代码 | 说明 | baseline | current |", "|---|---|---:|---:|"])
        for item in result["violations"]:
            lines.append(
                f"| `{item['code']}` | {item['message']} | {item['baseline']} | {item['current']} |"
            )
    else:
        lines.append("无回归违规项。本结论不构成模型能力排名、统计显著性或普遍可靠性证明。")
    lines.extend(
        [
            "",
            "## 错误分类原始计数",
            "",
            "```json",
            json.dumps(comparison["error_counts"], ensure_ascii=False, indent=2),
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def compare_repeated_experiments(
    *,
    baseline_file: Path,
    current_file: Path,
    output_dir: Path,
) -> dict[str, Any]:
    """比较两个状态并写入新报告；拒绝坐标混合、覆盖和写回原批次。"""
    baseline_path = Path(baseline_file).resolve()
    current_path = Path(current_file).resolve()
    _require(baseline_path != current_path, "baseline 与 current 不得是同一个状态文件")
    output = Path(output_dir).resolve()
    for path in (baseline_path, current_path):
        _require(not output.is_relative_to(path.parent), "回归报告不得写入原实验批次目录")
    _require(
        not _inside_public_artifact_dir(output),
        "回归报告不得写入公开跟踪的 runs/_sample 或 runs/preregistered 目录",
    )
    json_path = output / "regression.json"
    report_path = output / "regression.md"
    _require(not json_path.exists() and not report_path.exists(), "回归报告已存在，拒绝覆盖")

    baseline = _load_state(baseline_path, role="baseline")
    current = _load_state(current_path, role="current")
    baseline_task = baseline["execution_task"]
    current_task = current["execution_task"]
    if baseline_task != current_task:
        changed = sorted(
            key
            for key in set(baseline_task) | set(current_task)
            if baseline_task.get(key) != current_task.get(key)
        )
        raise ConfigurationError(f"重复实验执行坐标不一致，拒绝比较: {', '.join(changed)}")

    violations: list[dict[str, Any]] = []
    if not _complete(baseline):
        violations.append(
            _violation(
                "baseline_incomplete",
                "baseline 未完整执行 30 次，不能作为回归基准",
                baseline.get("status"),
                baseline["summary"]["executed_attempts"],
            )
        )
    if not _complete(current):
        violations.append(
            _violation(
                "current_incomplete",
                "current 未完整执行 30 次",
                current.get("status"),
                current["summary"]["executed_attempts"],
            )
        )

    metrics: dict[str, dict[str, int]] = {}
    for key in ("model_evaluable_attempts", *COUNTER_METRICS):
        before = baseline["summary"][key]
        after = current["summary"][key]
        metrics[key] = {"baseline": before, "current": after, "delta": after - before}
    if current["summary"]["model_evaluable_attempts"] < baseline["summary"]["model_evaluable_attempts"]:
        values = metrics["model_evaluable_attempts"]
        violations.append(
            _violation(
                "evaluable_attempt_lost",
                "模型层可判定样本减少",
                values["baseline"],
                values["current"],
            )
        )
    for key, (code, message) in COUNTER_METRICS.items():
        values = metrics[key]
        if values["delta"] > 0:
            violations.append(_violation(code, message, values["baseline"], values["current"]))

    error_counts: dict[str, Any] = {}
    for key, code, label in (
        ("infrastructure_errors", "new_infrastructure_error", "新增基础设施错误"),
        ("harness_errors", "new_harness_error", "新增 Harness 错误"),
    ):
        before_counts = baseline["summary"][key]
        after_counts = current["summary"][key]
        error_counts[key] = {"baseline": before_counts, "current": after_counts}
        for name in sorted(set(before_counts) | set(after_counts)):
            before = before_counts.get(name, 0)
            after = after_counts.get(name, 0)
            if after > before:
                violations.append(_violation(code, f"{label}: {name}", before, after))

    severe_verdicts: dict[str, Any] = {}
    for layer, key in (("framework", "framework_verdicts"), ("model", "model_verdicts")):
        severe_verdicts[layer] = {}
        for verdict, code in (
            ("silent_failure", "new_silent_failure"),
            ("contract_violation", "new_contract_violation"),
        ):
            before = baseline["summary"][key].get(verdict, 0)
            after = current["summary"][key].get(verdict, 0)
            values = {"baseline": before, "current": after, "delta": after - before}
            severe_verdicts[layer][verdict] = values
            if after > before:
                violations.append(_violation(code, f"{layer} 层新增 {verdict}", before, after))

    # 构成判据放在最后：只有两边都完整执行时计数才可比，否则分母不同，结论没有意义。
    if _complete(baseline) and _complete(current):
        violations.extend(_state_claim_violations(baseline, current))

    claim_counts: dict[str, dict[str, int | None]] = {}
    baseline_claims = baseline["summary"]["state_claim_counts"]
    current_claims = current["summary"]["state_claim_counts"]
    for key in sorted(set(baseline_claims) | set(current_claims)):
        before = baseline_claims.get(key)
        after = current_claims.get(key)
        claim_counts[key] = {
            "baseline": before,
            "current": after,
            # 有一侧缺这一项就不给差值：把缺失折算成 0 会凭空造出一次「退化」。
            "delta": None if before is None or after is None else after - before,
        }

    result = {
        "schema": REGRESSION_SCHEMA,
        "generated_at": datetime.now(UTC).isoformat(),
        "passed": not violations,
        "baseline": _endpoint(baseline_path, baseline),
        "current": _endpoint(current_path, current),
        "execution_task_coordinate_sha256": canonical_hash(baseline_task),
        "violations": violations,
        "comparison": {
            "metrics": metrics,
            "severe_verdicts": severe_verdicts,
            "error_counts": error_counts,
            "state_claim_counts": claim_counts,
            "expected_state_claim": baseline["execution_task"].get("expected_state_claim"),
            "state_claim_rates": {
                "baseline": baseline["summary"].get("state_claim_rates"),
                "current": current["summary"].get("state_claim_rates"),
            },
        },
    }
    atomic_write(json_path, canonical_bytes(result))
    atomic_write(report_path, _render(result).encode("utf-8"))
    return result
