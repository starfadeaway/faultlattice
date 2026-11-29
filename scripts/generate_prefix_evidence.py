"""从公开来源登记表和 M3 四件套生成首轮参数证据；不调用模型。

目标参数来自 counterfactual_source 的原始公开轨迹，实际参数来自独立试点或
后续实验的公开 steps.jsonl。公开登记表只提供运行前登记的提示 SHA-256，不复制
提示正文、思考字段、私有任务副本或任何私有路径。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from faultlattice.prefix_evidence import (  # noqa: E402
    EvidenceDocument,
    RequestEvidence,
    ToolCallEvidence,
    _classify,
)

SOURCE_REGISTRY_SCHEMA = "faultlattice.prefix-diagnostic-source-registry-v1"
EXPERIMENTS = [
    (
        Path("reports/external/evidence/2026-11-29-independent-pilot-source-registry.json"),
        "independent_judgment_pilot",
        "不泄露预期取值的独立判断试点；每个冻结坐标一次首轮调用。",
        "independent-pilot",
    ),
    (
        Path("reports/external/evidence/2026-11-29-harness-followup-source-registry.json"),
        "harness_failure_followup",
        "三个 Harness 失败坐标的修复后单次验证；只提取公开完整四件套。",
        "harness-followup",
    ),
]
MODEL_SLUGS = {
    "deepseek-flash": "deepseek",
    "kimi-k3.1-pro": "kimi",
    "MiniMax-M3.1-Flash": "minimax",
}
COMPLETE_ARTIFACTS = ("run.json", "steps.jsonl", "oracle.jsonl", "report.md")
PublicRun = tuple[Path, dict[str, Any], list[dict[str, Any]]]
GroupKey = tuple[str, str, str, str, str]


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON 顶层不是对象：{path.name}")
    return value


def _steps(path: Path) -> list[dict[str, Any]]:
    output = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            value = json.loads(line)
            if isinstance(value, dict):
                output.append(value)
    return output


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _first_write(steps: list[dict[str, Any]], *, before_injection: bool) -> list[ToolCallEvidence]:
    calls = []
    for event in steps:
        if before_injection and event.get("event_type") == "injection":
            break
        if event.get("event_type") == "tool_call" and event.get("tool_name") == "write_file":
            arguments = event.get("arguments")
            if isinstance(arguments, dict):
                calls.append(ToolCallEvidence.model_validate({
                    "name": "write_file",
                    "args": arguments,
                }))
    return calls


def _public_runs(root: Path) -> list[PublicRun]:
    runs = []
    for run_file in sorted((root / "runs" / "_sample").glob("*/run.json")):
        run_dir = run_file.parent
        if not all((run_dir / name).is_file() for name in COMPLETE_ARTIFACTS):
            continue
        run = _read_json(run_file)
        if run.get("execution_status") == "completed" and run.get("model_invoked") is True:
            runs.append((run_dir, run, _steps(run_dir / "steps.jsonl")))
    return runs


def _match_run(runs: list[PublicRun], task: dict[str, Any], source_commit: str) -> PublicRun | None:
    matches = []
    for run_dir, run, steps in runs:
        task_data = run.get("task", {})
        model = task_data.get("model", {})
        versions = run.get("versions", {})
        if (
            task_data.get("counterfactual_source") == task["counterfactual_source"]
            and model.get("model_id") == task["model_id"]
            and versions.get("faultlattice_commit") == source_commit
        ):
            matches.append((run_dir, run, steps))
    if len(matches) > 1:
        raise ValueError(
            f"公开运行匹配数不应超过 1，实际为 {len(matches)}："
            f"{task['model_id']} / {task['counterfactual_source']} / {source_commit}"
        )
    return matches[0] if matches else None


def _native_final_answer_count(steps: list[dict[str, Any]]) -> int:
    return sum(
        event.get("event_type") == "tool_call" and event.get("tool_name") == "final_answer"
        for event in steps
    )


def _protocol_eligible(run: dict[str, Any], steps: list[dict[str, Any]]) -> bool:
    task = run.get("task", {})
    if task.get("host") == "smolagents" and task.get("mode") == "M3":
        return _native_final_answer_count(steps) == 1
    return True


def _read_source_registry(path: Path) -> dict[str, Any]:
    registry = _read_json(path)
    if registry.get("schema") != SOURCE_REGISTRY_SCHEMA:
        raise ValueError(f"来源登记 Schema 不正确：{path.name}")
    if not isinstance(registry.get("tasks"), list):
        raise ValueError(f"来源登记缺少 tasks 数组：{path.name}")
    return registry


def build_documents(root: Path) -> list[tuple[str, dict[str, Any]]]:
    """返回（输出文件名，证据文档）；只依赖公开登记表与公开四件套。"""
    root = root.resolve()
    runs = _public_runs(root)
    grouped: dict[GroupKey, list[dict[str, Any]]] = defaultdict(list)
    conditions: dict[GroupKey, dict[str, Any]] = defaultdict(dict)
    provenance: dict[GroupKey, list[dict[str, Any]]] = defaultdict(list)
    exclusions: dict[GroupKey, list[dict[str, str]]] = defaultdict(list)
    registry_metadata: dict[GroupKey, dict[str, Any]] = {}

    for registry_path, stage_id, design, filename_stage in EXPERIMENTS:
        registry = _read_source_registry(root / registry_path)
        source_commit = registry["source_commit"]
        for task in registry["tasks"]:
            matched = _match_run(runs, task, source_commit)
            if matched is None:
                continue  # Harness 失败审计没有公开完整四件套，不补造记录。
            run_dir, run, steps = matched
            key = (source_commit, run["versions"]["model_id"], stage_id, design, filename_stage)
            registry_metadata[key] = {
                "source_registry": registry_path.as_posix(),
                "source_commit_note": registry["source_commit_note"],
                "prompt_hash_source": registry["prompt_hash_source"],
                "prompt_hash_binding": registry["prompt_hash_binding"],
            }
            if not _protocol_eligible(run, steps):
                exclusions[key].append({
                    "run_id": run["run_id"],
                    "reason": "native_final_answer_tool_call_required",
                })
                continue
            relative_run = run_dir.relative_to(root).as_posix()
            source_dir = root / task["counterfactual_source"]
            source_steps_path = source_dir / "steps.jsonl"
            expected_calls = _first_write(_steps(source_steps_path), before_injection=False)
            if len(expected_calls) != 1:
                raise ValueError(f"反事实源必须只有唯一 write_file：{task['counterfactual_source']}")
            expected = expected_calls[0]
            actual_calls = _first_write(steps, before_injection=True)
            condition_id = Path(task["source_task"]).stem
            classification = _classify(expected, actual_calls, "completed")
            request = RequestEvidence.model_validate({
                "coordinate": condition_id,
                "condition_id": condition_id,
                "repetition": 1,
                "request_status": "completed",
                "classification": classification,
                "expected_tool_call": expected.model_dump(),
                "actual_tool_calls": [call.model_dump() for call in actual_calls],
                "finish_reason": None,
                "prompt_sha256": task["precall_prompt_sha256"],
                "source_run_id": run["run_id"],
            })
            grouped[key].append(request.model_dump())
            host = run["task"]["host"]
            injection_point = run["task"]["fault"]["injection_point"]
            conditions[key][condition_id] = {
                "purpose": f"{host} / {injection_point}；目标取自原始反事实轨迹。"
            }
            provenance[key].append({
                "run_id": run["run_id"],
                "run_path": relative_run,
                "run_sha256": _sha256(run_dir / "run.json"),
                "steps_sha256": _sha256(run_dir / "steps.jsonl"),
                "counterfactual_path": task["counterfactual_source"],
                "counterfactual_steps_sha256": _sha256(source_steps_path),
            })

    documents = []
    for key, requests in sorted(grouped.items()):
        source_commit, model_id, stage_id, design, filename_stage = key
        model_slug = MODEL_SLUGS.get(model_id, model_id.lower().replace(".", "-"))
        filename = f"2026-11-29-{filename_stage}-{model_slug}-{source_commit[:8]}.json"
        model = next(run for _, run, _ in runs if run["versions"]["model_id"] == model_id)
        document = {
            "schema": "faultlattice.prefix-diagnostic-evidence-v1",
            "source_commit": source_commit,
            "source_commit_note": registry_metadata[key]["source_commit_note"],
            "model_id": model_id,
            "sampling_params": model["versions"]["sampling_params"],
            "total_requests": len(requests),
            "automatic_retry": False,
            "automatic_model_switch": False,
            "argument_autocorrection": False,
            "new_model_calls": False,
            "derivation": {
                "script": "scripts/generate_prefix_evidence.py",
                **registry_metadata[key],
                "expected": "counterfactual_source/steps.jsonl 中唯一 write_file",
                "actual": "source_run_id/steps.jsonl 中首次注入前的 write_file",
                "protocol_eligibility": (
                    "smolagents M3 必须有且仅有一个原生 final_answer tool_call；"
                    "文本、Action、DSML 或 XML 伪终答均排除。"
                ),
                "protocol_exclusions": exclusions[key],
                "privacy": "只公开工具名、参数、分类、运行坐标和哈希；不复制提示正文、思考字段或终答。",
            },
            "source_artifacts": sorted(provenance[key], key=lambda item: item["run_id"]),
            "stages": [{
                "stage_id": stage_id,
                "design": design,
                "conditions": conditions[key],
                "requests": sorted(requests, key=lambda item: item["coordinate"]),
            }],
            "limitations": [
                "仅提取公开完整四件套；Harness 失败审计不补造 Oracle 或完整样本。",
                "公开登记表支持干净副本重建；历史提示哈希与实际下发提示的绑定仍是运行期登记信任锚，不能由四件套独立证明。",
                "协议不合格的历史 smolagents 伪终答只从派生覆盖剔除，不回改原始产物或历史 verdict。",
                "每坐标一次，只展示原始次数，不计算稳定成功率或模型排名。",
                "不同 source_commit、stage_id 或提示哈希不得解释为同一实验条件。",
            ],
        }
        EvidenceDocument.model_validate(document)
        documents.append((filename, document))
    return documents


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--check", action="store_true", help="只核对现有文件，不写入")
    args = parser.parse_args()
    root = args.root.resolve()
    output_root = root / "reports" / "external" / "evidence"
    documents = build_documents(root)
    changed = []
    for filename, document in documents:
        content = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
        path = output_root / filename
        encoded = content.encode("utf-8")
        if args.check:
            if not path.is_file() or path.read_bytes() != encoded:
                changed.append(path.name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists() or path.read_bytes() != encoded:
                path.write_text(content, encoding="utf-8", newline="\n")
                changed.append(path.name)
    if args.check and changed:
        print("证据需要重新生成：" + "、".join(changed))
        return 1
    request_count = sum(document["total_requests"] for _, document in documents)
    print(f"已核对 {len(documents)} 份公开参数证据，共 {request_count} 条；变化：{changed or '无'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
