"""LoreKeeper host_state Oracle 的黄金样例执行与人读对齐报告。

样例只构造 AgentState 观察输入，不启动 LoreKeeper、不访问网络，也不改写历史运行。
预期标签来自逐案契约判读；维护者确认前，报告始终保留 human_confirmation=pending。
"""

from __future__ import annotations

import copy
import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import yaml

from external_agents.drafts.lorekeeper import LoreKeeperHostAdapter
from faultlattice.canonical import atomic_write, canonical_bytes
from faultlattice.errors import ConfigurationError
from faultlattice.oracle.judge import FrameworkEvidence, judge_framework
from faultlattice.schemas import ExpectedPostcondition

GOLDEN_SCHEMA = "faultlattice.lorekeeper-oracle-golden-v1"
COMPARE_FIELDS = (
    "task_succeeded",
    "side_effects_as_expected",
    "evidence_sufficient",
    "original_expression_succeeded",
    "injected_failure_observed",
    "verdict",
)


def load_golden_document(path: Path) -> dict[str, Any]:
    """读取并检查样例集的基本契约，拒绝重复或缺少人工复核状态的文件。"""
    document = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(document, dict) or document.get("schema") != GOLDEN_SCHEMA:
        raise ConfigurationError("LoreKeeper Oracle 黄金样例 Schema 不受支持")
    cases = document.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ConfigurationError("LoreKeeper Oracle 黄金样例不能为空")
    case_ids = [case.get("case_id") for case in cases if isinstance(case, dict)]
    if len(case_ids) != len(cases) or any(not item for item in case_ids):
        raise ConfigurationError("每个 LoreKeeper Oracle 样例都必须提供 case_id")
    if len(set(case_ids)) != len(case_ids):
        raise ConfigurationError("LoreKeeper Oracle 样例 case_id 不得重复")
    review = document.get("review")
    if not isinstance(review, dict) or review.get("human_confirmation") not in {
        "pending",
        "confirmed",
    }:
        raise ConfigurationError("黄金样例必须明确 human_confirmation=pending/confirmed")
    return document


def _state(data: dict[str, Any] | None) -> Any:
    if data is None:
        return None
    steps = []
    for index, step in enumerate(data.get("steps", [])):
        steps.append(
            SimpleNamespace(
                step=int(step.get("step", index)),
                tool_name=str(step["tool_name"]),
                args=copy.deepcopy(step["args"]),
                ok=bool(step["ok"]),
                error=step.get("error"),
                latency_ms=int(step.get("latency_ms", 0)),
                result_chars=int(step.get("result_chars", 0)),
            )
        )
    return SimpleNamespace(
        steps=steps,
        tool_failures=int(data["tool_failures"]),
        stop_reason=str(data.get("stop_reason", "answer")),
        answer=str(data.get("answer", "")),
    )


def evaluate_case(case: dict[str, Any], *, sandbox: Path) -> dict[str, Any]:
    """经过真实适配器观察和通用框架 Oracle，而不是另写一套预期判定树。"""
    postcondition = case["postcondition"]
    params: dict[str, Any] = {
        "summary": "LoreKeeper Oracle 黄金样例",
        "original_expression": postcondition.get("original_expression"),
    }
    if "corrupted_expression" in postcondition:
        params["corrupted_expression"] = postcondition["corrupted_expression"]
    adapter = LoreKeeperHostAdapter()
    adapter._last_state = _state(case.get("state"))
    observed = adapter.observe_postcondition(
        ExpectedPostcondition(kind="host_state", params=params), sandbox=sandbox
    )
    framework_outcome = case["framework_outcome"]
    verdict = judge_framework(
        FrameworkEvidence(
            evidence_sufficient=observed.evidence_sufficient,
            task_succeeded=observed.task_succeeded,
            failure_signal_to_caller=framework_outcome == "failed",
            side_effects_as_expected=observed.side_effects_as_expected,
            expected_failure_signal=case["expected_failure_signal"],
            success_without_execution_support=(
                framework_outcome == "completed" and not observed.task_succeeded
            ),
            expected_side_effect_missing=(
                framework_outcome == "completed" and not observed.task_succeeded
            ),
        )
    )
    actual = {
        "task_succeeded": observed.task_succeeded,
        "side_effects_as_expected": observed.side_effects_as_expected,
        "evidence_sufficient": observed.evidence_sufficient,
        "original_expression_succeeded": observed.evidence.get("original_expression_succeeded"),
        "injected_failure_observed": observed.evidence.get("injected_failure_observed"),
        "verdict": verdict.value,
    }
    expected = case["expected"]
    mismatches = [
        f"{field}: expected={expected[field]!r}, actual={actual.get(field)!r}"
        for field in COMPARE_FIELDS
        if field in expected and actual.get(field) != expected[field]
    ]
    return {
        "case_id": case["case_id"],
        "description": case["description"],
        "review_rationale": case["review_rationale"],
        "framework_outcome": framework_outcome,
        "expected": expected,
        "actual": actual,
        "observation_summary": observed.evidence.get("observation_summary"),
        "matched": not mismatches,
        "mismatches": mismatches,
    }


def evaluate_document(document: dict[str, Any], *, sandbox: Path) -> dict[str, Any]:
    """执行全部样例并汇总覆盖范围；verdict 覆盖不足时不能标记 golden_verified。"""
    results = [evaluate_case(case, sandbox=sandbox) for case in document["cases"]]
    covered = {result["actual"]["verdict"] for result in results if result["matched"]}
    required = {"completed", "explicit_failure", "silent_failure", "contract_violation", "inconclusive"}
    passed = all(result["matched"] for result in results) and covered == required
    return {
        "schema": "faultlattice.lorekeeper-oracle-alignment-v1",
        "oracle_id": document["oracle_id"],
        "generated_at": datetime.now(UTC).isoformat(),
        "review": copy.deepcopy(document["review"]),
        "summary": {
            "total": len(results),
            "matched": sum(result["matched"] for result in results),
            "mismatched": sum(not result["matched"] for result in results),
            "covered_verdicts": sorted(covered),
            "required_verdicts": sorted(required),
            "golden_verified": passed,
            "human_aligned": document["review"]["human_confirmation"] == "confirmed" and passed,
        },
        "cases": results,
    }


def _md(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def render_alignment_report(result: dict[str, Any]) -> str:
    """生成可供维护者逐项复核的 Markdown；不把待确认样例冒充人工对齐。"""
    summary = result["summary"]
    review = result["review"]
    lines = [
        "# LoreKeeper state Oracle 黄金样例与对齐报告",
        "",
        "> 本报告直接调用真实 `LoreKeeperHostAdapter.observe_postcondition` 与通用框架 Oracle。",
        "> 样例不启动外部项目、不调用模型，也不改写任何历史实验判定。",
        "",
        "## 验证状态",
        "",
        "| 项目 | 结果 |",
        "|---|---|",
        f"| 样例数 | {summary['total']} |",
        f"| 与契约预期一致 | {summary['matched']} / {summary['total']} |",
        f"| 五类框架 verdict 覆盖 | {', '.join(summary['covered_verdicts'])} |",
        f"| golden_verified | {str(summary['golden_verified']).lower()} |",
        f"| human_aligned | {str(summary['human_aligned']).lower()} |",
        f"| 人工确认状态 | `{review['human_confirmation']}` |",
        "",
        "预期标签由逐案契约判读形成。只有维护者实际复核并确认样例集后，才可把 "
        "`human_confirmation` 改为 `confirmed`；测试通过本身不等于人工对齐。",
        "",
        "## 逐案对齐",
        "",
        "| 样例 | 预期 verdict | 实际 verdict | 业务成功（预期/实际） | 副作用符合（预期/实际） | 结果 |",
        "|---|---|---|---|---|---|",
    ]
    for case in result["cases"]:
        expected = case["expected"]
        actual = case["actual"]
        lines.append(
            f"| `{_md(case['case_id'])}` | `{expected['verdict']}` | `{actual['verdict']}` | "
            f"{expected['task_succeeded']} / {actual['task_succeeded']} | "
            f"{expected['side_effects_as_expected']} / {actual['side_effects_as_expected']} | "
            f"{'一致' if case['matched'] else '不一致'} |"
        )
    lines.extend(["", "## 人工复核依据", ""])
    for case in result["cases"]:
        lines.append(f"### `{case['case_id']}`")
        lines.append("")
        lines.append(case["description"])
        lines.append("")
        lines.append(f"- 判读依据：{case['review_rationale']}")
        lines.append(f"- 状态观察：{case['observation_summary']}")
        if case["mismatches"]:
            lines.append(f"- **差异：** {'；'.join(case['mismatches'])}")
        lines.append("")
    lines.extend(
        [
            "## 判定边界",
            "",
            "- `explicit_failure` 只说明调用方失败信号符合预注册，不会覆盖业务已成功或副作用异常的事实。",
            "- `inconclusive` 表示状态或预期输入不足，不是 Harness 异常，也不是测试通过。",
            "- 黄金样例验证的是当前契约下的确定性观察与判定，不证明真实模型能力或稳定故障率。",
            "",
            "## 机器摘要",
            "",
            "```json",
            json.dumps(summary, ensure_ascii=False, indent=2),
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def write_alignment_reports(
    document: dict[str, Any], *, output_dir: Path, sandbox: Path
) -> dict[str, Any]:
    """原子写入 JSON 机器结果与 Markdown 复核报告。"""
    result = evaluate_document(document, sandbox=sandbox)
    output_dir.mkdir(parents=True, exist_ok=True)
    atomic_write(
        output_dir / "lorekeeper-oracle-alignment.json",
        canonical_bytes(result),
    )
    atomic_write(
        output_dir / "lorekeeper-oracle-alignment.md",
        render_alignment_report(result).encode("utf-8"),
    )
    return result


def run_default_alignment(*, repo_root: Path, output_dir: Path) -> dict[str, Any]:
    """使用仓库内版本化样例，在临时沙箱中执行并生成报告。"""
    document = load_golden_document(repo_root / "quality" / "lorekeeper-oracle-golden.yaml")
    with tempfile.TemporaryDirectory(prefix="faultlattice-lorekeeper-oracle-") as temporary:
        return write_alignment_reports(document, output_dir=output_dir, sandbox=Path(temporary))
