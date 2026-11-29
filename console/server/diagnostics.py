"""参数诊断公开证据的只读加载、分组与独立复算。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from faultlattice.prefix_evidence import (
    EVIDENCE_SCHEMA,
    MAX_EVIDENCE_BYTES,
    ConditionEvidence,
    EvidenceDocument,
    _changed_fields,
    _classify,
    _difference_type,
)


def build_comparison_groups(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """只有条件、提示哈希和完整目标调用一致时才进入同一比较组。"""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        key = json.dumps({
            "condition_id": record["condition_id"],
            "prompt_sha256": record["prompt_sha256"],
            "expected_tool_call": record["expected_tool_call"],
        }, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        grouped.setdefault(key, []).append(record)

    output = []
    for key, group_records in grouped.items():
        models: dict[str, dict[str, Any]] = {}
        for record in group_records:
            model_id = record["model_id"]
            model = models.setdefault(model_id, {
                "model_id": model_id,
                "records": 0,
                "difference_counts": {},
                "record_ids": [],
                "source_run_ids": set(),
            })
            model["records"] += 1
            difference_type = record["difference_type"]
            counts = model["difference_counts"]
            counts[difference_type] = counts.get(difference_type, 0) + 1
            model["record_ids"].append(record["id"])
            if record.get("source_run_id"):
                model["source_run_ids"].add(record["source_run_id"])
        model_rows = []
        for model in sorted(models.values(), key=lambda item: item["model_id"]):
            model_rows.append({
                **model,
                "source_run_ids": sorted(model["source_run_ids"]),
                "difference_counts": dict(sorted(model["difference_counts"].items())),
            })
        first = group_records[0]
        output.append({
            "comparison_id": hashlib.sha256(key.encode("utf-8")).hexdigest()[:16],
            "condition_id": first["condition_id"],
            "prompt_sha256": first["prompt_sha256"],
            "expected_tool_call": first["expected_tool_call"],
            "comparable": len(model_rows) >= 2,
            "model_count": len(model_rows),
            "records": len(group_records),
            "stage_ids": sorted({record["stage_id"] for record in group_records}),
            "source_commits": sorted({record["source_commit"] for record in group_records}),
            "models": model_rows,
        })
    return sorted(output, key=lambda item: (item["condition_id"], item["comparison_id"]))


class ParameterDiffService:
    """只扫描固定公开证据目录；损坏文件转为局部警告，不泄露绝对路径。"""

    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.evidence_root = self.root / "reports" / "external" / "evidence"

    def list(self) -> dict[str, Any]:
        records: list[dict[str, Any]] = []
        datasets: list[dict[str, Any]] = []
        warnings: list[str] = []
        if not self.evidence_root.is_dir():
            return {"datasets": [], "records": [], "comparison_groups": [], "warnings": warnings}
        for path in sorted(self.evidence_root.glob("*.json")):
            relative = path.relative_to(self.root).as_posix()
            try:
                if path.stat().st_size > MAX_EVIDENCE_BYTES:
                    raise ValueError("证据文件超过 8 MiB 限制")
                raw = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(raw, dict) or raw.get("schema") != EVIDENCE_SCHEMA:
                    continue
                document = EvidenceDocument.model_validate(raw)
                dataset_records = self._records(document, relative)
                if len(dataset_records) != document.total_requests:
                    raise ValueError(
                        f"total_requests={document.total_requests}，实际为 {len(dataset_records)}"
                    )
                datasets.append({
                    "path": relative,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "source_commit": document.source_commit,
                    "source_commit_note": document.source_commit_note,
                    "model_id": document.model_id,
                    "sampling_params": document.sampling_params,
                    "records": len(dataset_records),
                })
                records.extend(dataset_records)
            except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, ValueError) as exc:
                warnings.append(f"{path.name} 未加载：{exc}")
        return {
            "datasets": datasets,
            "records": records,
            "comparison_groups": build_comparison_groups(records),
            "warnings": warnings,
        }

    @staticmethod
    def _records(document: EvidenceDocument, source_path: str) -> list[dict[str, Any]]:
        output: list[dict[str, Any]] = []
        seen: set[str] = set()
        for stage in document.stages:
            for request in stage.requests:
                if request.coordinate in seen:
                    raise ValueError(f"重复坐标：{request.coordinate}")
                seen.add(request.coordinate)
                classification = _classify(
                    request.expected_tool_call, request.actual_tool_calls, request.request_status
                )
                if classification != request.classification:
                    raise ValueError(
                        f"{request.coordinate} 分类不一致：登记 {request.classification}，"
                        f"复算 {classification}"
                    )
                actual = request.actual_tool_calls[0] if len(request.actual_tool_calls) == 1 else None
                expected_args = request.expected_tool_call.args
                actual_args = actual.args if actual is not None else None
                output.append({
                    "id": f"{source_path}#{request.coordinate}",
                    "source_path": source_path,
                    "source_commit": document.source_commit,
                    "model_id": document.model_id,
                    "sampling_params": document.sampling_params,
                    "stage_id": stage.stage_id,
                    "design": stage.design,
                    "coordinate": request.coordinate,
                    "condition_id": request.condition_id,
                    "condition_purpose": (
                        stage.conditions.get(request.condition_id, ConditionEvidence()).purpose
                    ),
                    "repetition": request.repetition,
                    "request_status": request.request_status,
                    "classification": classification,
                    "difference_type": _difference_type(
                        classification, request.expected_tool_call, request.actual_tool_calls
                    ),
                    "prompt_sha256": request.prompt_sha256,
                    "source_run_id": request.source_run_id,
                    "finish_reason": request.finish_reason,
                    "expected_tool_call": request.expected_tool_call.model_dump(),
                    "actual_tool_calls": [call.model_dump() for call in request.actual_tool_calls],
                    "changed_fields": _changed_fields(expected_args, actual_args),
                })
        return output
