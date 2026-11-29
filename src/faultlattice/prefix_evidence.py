"""首轮工具参数公开证据的核心 Schema 与确定性分类。

本模块只依赖标准库和 Pydantic，供公开重建脚本与控制台共同使用。
它不从报告文字生成 Oracle，也不执行工具或调用模型。
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

EVIDENCE_SCHEMA = "faultlattice.prefix-diagnostic-evidence-v1"
MAX_EVIDENCE_BYTES = 8 * 1024 * 1024
MAX_RECORDS_PER_DATASET = 5000

Classification = Literal[
    "exact_match",
    "missing_trailing_newline",
    "other_argument_mismatch",
    "native_tool_shape_error",
    "request_error",
]


class ToolCallEvidence(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str = Field(min_length=1, max_length=200)
    args: dict[str, Any]


class ConditionEvidence(BaseModel):
    model_config = ConfigDict(extra="ignore")

    content: str | None = Field(default=None, max_length=100_000)
    purpose: str = Field(default="", max_length=2000)


class RequestEvidence(BaseModel):
    model_config = ConfigDict(extra="ignore")

    coordinate: str = Field(min_length=1, max_length=300)
    condition_id: str = Field(min_length=1, max_length=200)
    repetition: int = Field(ge=1)
    request_status: Literal["completed", "request_error"]
    classification: Classification
    expected_tool_call: ToolCallEvidence
    actual_tool_calls: list[ToolCallEvidence] = Field(default_factory=list, max_length=100)
    finish_reason: str | None = Field(default=None, max_length=100)
    prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_run_id: str | None = Field(default=None, min_length=1, max_length=100)


class StageEvidence(BaseModel):
    model_config = ConfigDict(extra="ignore")

    stage_id: str = Field(min_length=1, max_length=100)
    design: str = Field(default="", max_length=2000)
    conditions: dict[str, ConditionEvidence] = Field(default_factory=dict)
    requests: list[RequestEvidence] = Field(max_length=MAX_RECORDS_PER_DATASET)


class EvidenceDocument(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    schema_name: Literal["faultlattice.prefix-diagnostic-evidence-v1"] = Field(alias="schema")
    source_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    source_commit_note: str = Field(default="", max_length=2000)
    model_id: str = Field(min_length=1, max_length=200)
    sampling_params: dict[str, Any]
    total_requests: int = Field(ge=0, le=MAX_RECORDS_PER_DATASET)
    stages: list[StageEvidence] = Field(min_length=1)


def _classify(
    expected: ToolCallEvidence, actual_calls: list[ToolCallEvidence], request_status: str
) -> Classification:
    if request_status == "request_error":
        return "request_error"
    if len(actual_calls) != 1:
        return "native_tool_shape_error"
    actual = actual_calls[0]
    if actual == expected:
        return "exact_match"
    expected_args = expected.args
    actual_args = actual.args
    expected_content = expected_args.get("content")
    if (
        actual.name == expected.name
        and set(actual_args) == set(expected_args)
        and actual_args.get("path") == expected_args.get("path")
        and isinstance(expected_content, str)
        and expected_content.endswith("\n")
        and actual_args.get("content") == expected_content[:-1]
    ):
        return "missing_trailing_newline"
    return "other_argument_mismatch"


def _difference_type(
    classification: Classification,
    expected: ToolCallEvidence,
    actual_calls: list[ToolCallEvidence],
) -> str:
    if classification != "other_argument_mismatch":
        return classification
    actual = actual_calls[0].args
    wanted = expected.args
    expected_content = wanted.get("content")
    expected_path = wanted.get("path")
    if not isinstance(expected_content, str) or not isinstance(expected_path, str):
        return classification
    without_newline = expected_content.removesuffix("\n")
    if (
        actual.get("path") == expected_path
        and actual.get("content") == without_newline + "\\n"
        and set(actual) == set(wanted)
    ):
        return "literal_backslash_n"
    if (
        actual.get("path") == f'"{expected_path}"'
        and actual.get("content") == f'"{without_newline}\\n"'
        and set(actual) == set(wanted)
    ):
        return "extra_quotes_and_literal_backslash_n"
    return classification


def _changed_fields(expected: dict[str, Any], actual: dict[str, Any] | None) -> list[str]:
    if actual is None:
        return sorted(expected)
    return sorted(
        key
        for key in set(expected) | set(actual)
        if key not in expected or key not in actual or expected[key] != actual[key]
    )
