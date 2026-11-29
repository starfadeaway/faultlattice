"""以被测 Agent 为主体的同坐标、同执行条件只读比较。

原始四件套是唯一事实来源。本模块不执行实验、不调用模型，也不把多个 Oracle
层、模型配置、Agent 版本或不同预注册契约混入同一分母。
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from faultlattice.canonical import canonical_dumps, canonical_hash
from faultlattice.errors import FaultLatticeError
from faultlattice.indexing import load_run_index_record
from faultlattice.report import verify_report
from faultlattice.runner import load_judgements, load_manifest
from faultlattice.schemas import ObservationStatus, RunManifest, TargetLayer

_VERDICTS = (
    "completed",
    "explicit_failure",
    "silent_failure",
    "contract_violation",
    "inconclusive",
    "not_applicable",
)
_NON_EVALUABLE = {"inconclusive", "not_applicable", "unknown"}


class AgentIdentity(BaseModel):
    model_config = ConfigDict(frozen=True)

    agent_key: str
    agent_id: str
    name: str
    kind: Literal["builtin", "external_agent"]
    host: str
    source_sha256: str | None = None
    host_package_version: str | None = None
    host_commit: str | None = None


class ComparisonCoordinate(BaseModel):
    """Agent 之外的预注册比较坐标；模型采样条件另行分组。"""

    model_config = ConfigDict(frozen=True)

    task_id: str
    mode: str
    fault: dict[str, Any] | None
    target_layers: list[str]
    expected_postcondition: dict[str, Any]
    expected_behavior: str
    expected_failure_signal: bool | None
    expected_state_claim: str | None
    state_claim_protocol: str
    prompt_revision: str
    oracle: dict[str, Any]
    min_evaluable: int
    inconclusive_threshold: float


class ExecutionCondition(BaseModel):
    model_config = ConfigDict(frozen=True)

    model_id: str | None
    reasoning_mode: str | None
    sampling_params: dict[str, Any] | None


class AgentScore(BaseModel):
    model_config = ConfigDict(frozen=True)

    agent: AgentIdentity
    score: float | None
    coverage: float | None
    executions: int
    applicable: int
    evaluable: int
    harness_errors: int
    verdict_counts: dict[str, int]
    min_evaluable: int
    rate_stability: str
    rank_eligible: bool
    run_ids: list[str]


class ConditionComparison(BaseModel):
    model_config = ConfigDict(frozen=True)

    condition_id: str
    condition: ExecutionCondition
    results: list[AgentScore]
    comparable: bool
    rankable: bool
    ranking_reason: str | None


class CoordinateComparison(BaseModel):
    model_config = ConfigDict(frozen=True)

    comparison_id: str
    coordinate_id: str
    coordinate: ComparisonCoordinate
    layer: str
    conditions: list[ConditionComparison]


class AgentComparisonResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    schema_version: Literal[1] = 1
    metric: Literal["oracle_contract_compliance"] = "oracle_contract_compliance"
    score_rule: dict[str, int]
    agents: list[AgentIdentity]
    comparisons: list[CoordinateComparison]
    matched_conditions: int
    rankable_conditions: int
    warnings: list[str]
    excluded_tasks: dict[str, int]
    evidence_boundary: str


@dataclass
class _MutableScore:
    agent: AgentIdentity
    executions: int = 0
    applicable: int = 0
    evaluable: int = 0
    harness_errors: int = 0
    compliant: int = 0
    verdict_counts: Counter[str] = field(default_factory=Counter)
    run_ids: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _Evidence:
    state: dict[str, Any]
    task: dict[str, Any]
    manifest: RunManifest
    verdicts: dict[str, str]


def _identity(state: dict[str, Any], manifest: RunManifest) -> AgentIdentity:
    external = state.get("external_agent")
    versions = manifest.versions
    if state.get("source_kind") == "external_agent" and isinstance(external, dict):
        agent_id = str(external.get("id") or manifest.task.host)
        source_sha256 = external.get("source_sha256")
        source = str(source_sha256) if isinstance(source_sha256, str) else None
        version = external.get("host_package_version") or versions.host_package_version
        commit = external.get("host_commit")
        key = canonical_hash(
            {
                "kind": "external_agent",
                "id": agent_id,
                "source": source,
                "version": version,
                "commit": commit,
            }
        )[:20]
        return AgentIdentity(
            agent_key=f"external:{agent_id}:{key}",
            agent_id=agent_id,
            name=str(external.get("name") or agent_id),
            kind="external_agent",
            host=manifest.task.host,
            source_sha256=source,
            host_package_version=str(version) if version else None,
            host_commit=str(commit) if isinstance(commit, str) else None,
        )
    host = manifest.task.host
    version = versions.host_package_version
    key = canonical_hash({"kind": "builtin", "host": host, "version": version})[:20]
    return AgentIdentity(
        agent_key=f"builtin:{host}:{key}",
        agent_id=host,
        name=f"内置参考宿主 · {host}",
        kind="builtin",
        host=host,
        host_package_version=version,
    )


def _coordinate(manifest: RunManifest) -> ComparisonCoordinate:
    task = manifest.task
    model = task.model
    return ComparisonCoordinate(
        task_id=task.task_id,
        mode=task.mode.value,
        fault=task.fault.model_dump(mode="json") if task.fault else None,
        target_layers=[layer.value for layer in task.target_layers],
        expected_postcondition=task.expected_postcondition.model_dump(mode="json"),
        expected_behavior=task.expected_behavior,
        expected_failure_signal=task.expected_failure_signal,
        expected_state_claim=task.expected_state_claim,
        state_claim_protocol=model.state_claim_protocol if model else "not_applicable",
        prompt_revision=model.prompt_revision if model else "not_applicable",
        oracle=task.oracle.model_dump(mode="json"),
        min_evaluable=task.min_evaluable,
        inconclusive_threshold=task.inconclusive_threshold,
    )


def _condition(manifest: RunManifest) -> ExecutionCondition:
    model = manifest.task.model
    return ExecutionCondition(
        model_id=model.model_id if model else None,
        reasoning_mode=model.reasoning_mode if model else None,
        sampling_params=dict(model.sampling_params) if model else None,
    )


def _freeze_score(
    mutable: _MutableScore, coordinate: ComparisonCoordinate, layer: str
) -> AgentScore:
    non_applicable = mutable.verdict_counts.get("not_applicable", 0)
    coverage_denominator = mutable.applicable - non_applicable
    minimum = max(3, coordinate.min_evaluable)
    inconclusive = mutable.verdict_counts.get("inconclusive", 0)
    if mutable.evaluable == 0:
        stability = "no_evaluable_runs"
    elif mutable.evaluable < minimum:
        stability = "below_min_evaluable"
    elif mutable.applicable and inconclusive / mutable.applicable > coordinate.inconclusive_threshold:
        stability = "inconclusive_threshold_exceeded"
    else:
        stability = "eligible_descriptive_rate"
    return AgentScore(
        agent=mutable.agent,
        score=round(mutable.compliant / mutable.evaluable * 100, 1)
        if mutable.evaluable
        else None,
        coverage=round(mutable.evaluable / coverage_denominator * 100, 1)
        if coverage_denominator > 0
        else None,
        executions=mutable.executions,
        applicable=mutable.applicable,
        evaluable=mutable.evaluable,
        harness_errors=mutable.harness_errors,
        verdict_counts={key: mutable.verdict_counts.get(key, 0) for key in _VERDICTS},
        min_evaluable=minimum,
        rate_stability=stability,
        rank_eligible=stability == "eligible_descriptive_rate" and mutable.harness_errors == 0,
        run_ids=sorted(mutable.run_ids),
    )


class AgentComparisonService:
    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()

    def _load_evidence(
        self, history: list[dict[str, Any]]
    ) -> tuple[list[_Evidence], list[str], dict[str, int]]:
        evidence: list[_Evidence] = []
        warnings: list[str] = []
        excluded = {
            "unfinished": 0,
            "missing_run_artifacts": 0,
            "invalid_run_artifacts": 0,
            "duplicate_run_ids": 0,
        }
        seen_runs: set[str] = set()
        for state in history:
            if state.get("finished_at") is None:
                excluded["unfinished"] += len(state.get("tasks", []))
                continue
            for task in state.get("tasks", []):
                run_id = task.get("run_id")
                if not isinstance(run_id, str) or not run_id:
                    excluded["missing_run_artifacts"] += 1
                    continue
                if run_id in seen_runs:
                    excluded["duplicate_run_ids"] += 1
                    warnings.append(f"运行 {run_id} 在多个批次中重复出现，只保留首次证据")
                    continue
                seen_runs.add(run_id)
                run_dir = self.root / "runs" / run_id
                try:
                    if run_dir.parent.resolve() != (self.root / "runs").resolve():
                        raise ValueError("run_id 越出运行目录")
                    load_run_index_record(run_dir)
                    manifest = load_manifest(run_dir)
                    if manifest.task.task_id != task.get("task_id"):
                        raise ValueError("历史任务 ID 与冻结清单不一致")
                    judgements = load_judgements(run_dir)
                    problems = verify_report(run_dir)
                    if problems:
                        raise ValueError("报告复算失败：" + "；".join(problems))
                    verdicts: dict[str, str] = {}
                    for layer in TargetLayer:
                        matches = [item for item in judgements if item.layer is layer]
                        if layer in manifest.task.target_layers and len(matches) != 1:
                            raise ValueError(f"{layer.value} 层应有且仅有一条 Oracle 判定")
                        if len(matches) > 1:
                            raise ValueError(f"{layer.value} 层存在重复 Oracle 判定")
                        if matches:
                            verdicts[layer.value] = matches[0].verdict.value
                    evidence.append(_Evidence(state, task, manifest, verdicts))
                except (FaultLatticeError, OSError, ValueError, TypeError) as exc:
                    excluded["invalid_run_artifacts"] += 1
                    warnings.append(f"已排除 {state.get('batch_id')} / {task.get('task_id')}: {exc}")
        return evidence, warnings, excluded

    def compare(self, history: list[dict[str, Any]]) -> AgentComparisonResponse:
        evidence, warnings, excluded = self._load_evidence(history)
        agents: dict[str, AgentIdentity] = {}
        # coordinate -> layer -> condition -> agent -> mutable score
        groups: dict[str, dict[str, dict[str, dict[str, _MutableScore]]]] = {}
        coordinates: dict[str, ComparisonCoordinate] = {}
        conditions: dict[str, ExecutionCondition] = {}

        for item in evidence:
            manifest = item.manifest
            coordinate = _coordinate(manifest)
            coordinate_json = canonical_dumps(coordinate.model_dump(mode="json"))
            coordinate_id = canonical_hash(coordinate_json)[:20]
            coordinates[coordinate_id] = coordinate
            condition = _condition(manifest)
            condition_id = canonical_hash(condition.model_dump(mode="json"))[:20]
            conditions[condition_id] = condition
            agent = _identity(item.state, manifest)
            agents[agent.agent_key] = agent
            completed = item.task.get("status") == "completed"

            for layer in manifest.task.target_layers:
                layer_name = layer.value
                score = groups.setdefault(coordinate_id, {}).setdefault(layer_name, {}).setdefault(
                    condition_id, {}
                ).setdefault(agent.agent_key, _MutableScore(agent))
                score.executions += 1
                score.run_ids.append(manifest.run_id)
                if not completed:
                    score.harness_errors += 1
                    continue
                verdict = item.verdicts.get(layer_name)
                if verdict is None:
                    continue
                score.applicable += 1
                score.verdict_counts[verdict] += 1
                injection_valid = manifest.task.fault is None or manifest.injection_applied
                observation_valid = (
                    layer is not TargetLayer.MODEL
                    or manifest.observation_status is ObservationStatus.REACHED
                )
                if verdict in _NON_EVALUABLE or not injection_valid or not observation_valid:
                    continue
                score.evaluable += 1
                if verdict in {"completed", "explicit_failure"}:
                    score.compliant += 1

        comparisons: list[CoordinateComparison] = []
        matched_conditions = 0
        rankable_conditions = 0
        for coordinate_id in sorted(groups):
            coordinate = coordinates[coordinate_id]
            for layer in sorted(groups[coordinate_id]):
                condition_results: list[ConditionComparison] = []
                for condition_id in sorted(groups[coordinate_id][layer]):
                    mutables = groups[coordinate_id][layer][condition_id]
                    results = [
                        _freeze_score(mutables[key], coordinate, layer) for key in sorted(mutables)
                    ]
                    comparable = len(results) >= 2
                    rankable = comparable and all(item.rank_eligible for item in results)
                    if rankable:
                        ranking_reason = None
                    elif not comparable:
                        ranking_reason = "同一坐标与执行条件下至少需要两个 Agent 版本"
                    elif any(item.harness_errors for item in results):
                        ranking_reason = "存在 Harness 错误；修复设施并补齐有效样本前禁止排名"
                    else:
                        ranking_reason = "至少一个 Agent 的可判定样本或证据覆盖率未达到冻结门槛"
                    matched_conditions += int(comparable)
                    rankable_conditions += int(rankable)
                    condition_results.append(
                        ConditionComparison(
                            condition_id=condition_id,
                            condition=conditions[condition_id],
                            results=results,
                            comparable=comparable,
                            rankable=rankable,
                            ranking_reason=ranking_reason,
                        )
                    )
                comparisons.append(
                    CoordinateComparison(
                        comparison_id=canonical_hash(f"{coordinate_id}|{layer}")[:20],
                        coordinate_id=coordinate_id,
                        coordinate=coordinate,
                        layer=layer,
                        conditions=condition_results,
                    )
                )

        return AgentComparisonResponse(
            score_rule={
                "completed": 100,
                "explicit_failure": 100,
                "silent_failure": 0,
                "contract_violation": 0,
            },
            agents=[agents[key] for key in sorted(agents)],
            comparisons=comparisons,
            matched_conditions=matched_conditions,
            rankable_conditions=rankable_conditions,
            warnings=warnings,
            excluded_tasks=excluded,
            evidence_boundary=(
                "分数仅表示当前冻结坐标下的 Oracle 契约符合率，不是 Agent 综合能力分。"
                "不同坐标、Oracle 层、模型条件或 Agent 版本不混合；排名还要求所有参与者"
                "达到 max(3, min_evaluable)、证据不足阈值且无 Harness 错误。"
            ),
        )
