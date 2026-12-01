"""本地控制台的适配器认证与重复实验只读回归工作流。

这里只负责输入边界、批次投影和报告交付；协议认证与退化判定始终复用核心实现，
不在控制台另建一套 Oracle，也不读取模型配置或补跑历史实验。
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from faultlattice.canonical import canonical_hash
from faultlattice.certification import certify_external_agent
from faultlattice.errors import ConfigurationError
from faultlattice.external_registry import ExternalAgentService
from faultlattice.repeat import REPEATED_STATE_SCHEMA
from faultlattice.repeated_regression import compare_repeated_experiments

_BATCH_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,159}")


class CertificationRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    task_paths: list[str] = Field(min_length=1, max_length=50)


class RepeatedRegressionRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    baseline_batch: str = Field(min_length=1, max_length=160)
    current_batch: str = Field(min_length=1, max_length=160)


class QualityWorkflowService:
    def __init__(self, root: Path, external_agents: ExternalAgentService | None = None) -> None:
        self.root = Path(root).resolve()
        self.preregistered_root = self.root / "runs" / "preregistered"
        self.certification_root = self.root / "runs" / "certifications"
        self.regression_root = self.root / "runs" / "_quality" / "repeated-regressions"
        self.external_agents = external_agents or ExternalAgentService(self.root)

    def _safe_text(self, value: object) -> str:
        text = str(value).replace(str(self.root), "<workspace>")
        text = text.replace(self.root.as_posix(), "<workspace>")
        return text

    @staticmethod
    def _output_path(root: Path, prefix: str) -> Path:
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S-%f")
        return root / f"{prefix}-{timestamp}-{uuid4().hex[:8]}"

    def _batch_state(self, batch_id: str) -> Path:
        if not _BATCH_ID.fullmatch(batch_id) or batch_id in {".", ".."}:
            raise ConfigurationError("批次标识只能包含字母、数字、点、下划线或连字符，且不得为路径")
        candidate = (self.preregistered_root / batch_id).resolve()
        if candidate.parent != self.preregistered_root.resolve():
            raise ConfigurationError("批次必须位于 runs/preregistered 的直接子目录")
        state = candidate / "experiment-state.json"
        if not state.is_file():
            raise FileNotFoundError(f"找不到预注册重复实验批次: {batch_id}")
        return state

    @staticmethod
    def _batch_projection(batch_id: str, state: dict[str, Any]) -> dict[str, Any]:
        if state.get("schema") != REPEATED_STATE_SCHEMA:
            raise ValueError("状态 Schema 不受支持")
        task = state.get("execution_task")
        summary = state.get("summary")
        attempts = state.get("attempts")
        if not isinstance(task, dict) or not isinstance(summary, dict):
            raise ValueError("缺少 execution_task 或 summary")
        if not isinstance(attempts, list) or len(attempts) != 30:
            raise ValueError("必须包含 30 次计划尝试")
        if summary.get("planned_attempts") != 30:
            raise ValueError("planned_attempts 必须为 30")
        raw_model = task.get("model")
        raw_fault = task.get("fault")
        model: dict[str, Any] = raw_model if isinstance(raw_model, dict) else {}
        fault: dict[str, Any] | None = raw_fault if isinstance(raw_fault, dict) else None
        for key in ("executed_attempts", "not_executed_attempts", "model_evaluable_attempts"):
            if type(summary.get(key)) is not int:
                raise ValueError(f"summary.{key} 必须是整数")
        return {
            "batch_id": batch_id,
            "experiment_id": str(state.get("experiment_id") or batch_id),
            "status": str(state.get("status") or "unknown"),
            "created_at": state.get("created_at"),
            "updated_at": state.get("updated_at"),
            "task_id": str(task.get("task_id") or "未登记任务"),
            "host": str(task.get("host") or "未知宿主"),
            "mode": str(task.get("mode") or "未知模式"),
            "model_id": model.get("model_id"),
            "reasoning_mode": model.get("reasoning_mode"),
            "fault": fault,
            "execution_task_coordinate_sha256": canonical_hash(task),
            "planned_attempts": 30,
            "executed_attempts": summary["executed_attempts"],
            "not_executed_attempts": summary["not_executed_attempts"],
            "model_evaluable_attempts": summary["model_evaluable_attempts"],
            "model_requests": summary.get("model_requests"),
            "state_claim_rates": summary.get("state_claim_rates"),
        }

    def workflows(self) -> dict[str, Any]:
        """只读投影；单个损坏批次进入隔离列表，不影响其他工作流。"""
        agents = []
        for agent in self.external_agents.list():
            if agent.get("status") != "ready":
                continue
            m0_tasks = [
                task for task in agent.get("compatible_tasks", []) if task.get("mode") == "M0"
            ]
            agents.append(
                {
                    "id": agent["id"],
                    "name": agent["name"],
                    "source_sha256": agent.get("source_sha256"),
                    "m0_tasks": m0_tasks,
                }
            )

        batches: list[dict[str, Any]] = []
        invalid_batches: list[dict[str, str]] = []
        if self.preregistered_root.is_dir():
            for path in sorted(self.preregistered_root.glob("*/experiment-state.json")):
                batch_id = path.parent.name
                try:
                    raw = json.loads(path.read_text(encoding="utf-8"))
                    if not isinstance(raw, dict):
                        raise ValueError("状态必须是 JSON object")
                    batches.append(self._batch_projection(batch_id, raw))
                except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError) as exc:
                    invalid_batches.append({"batch_id": batch_id, "error": self._safe_text(exc)})
        batches.sort(key=lambda item: (str(item.get("updated_at") or ""), item["batch_id"]), reverse=True)
        return {
            "agents": agents,
            "batches": batches,
            "invalid_batches": invalid_batches,
            "certification_output_root": "runs/certifications",
            "regression_output_root": "runs/_quality/repeated-regressions",
            "model_calls": False,
            "writes_original_batches": False,
        }

    def certify(self, agent_id: str, task_paths: list[str]) -> dict[str, Any]:
        known = {item["id"]: item for item in self.external_agents.list()}
        agent = known.get(agent_id)
        if agent is None:
            raise FileNotFoundError(f"未知外部 Agent: {agent_id}")
        if agent.get("status") != "ready":
            raise ConfigurationError("请先完成当前适配器源码预检，再发起协议认证")
        if len(set(task_paths)) != len(task_paths):
            raise ConfigurationError("适配器认证任务不得重复")
        compatible = {
            item["path"]: item for item in agent.get("compatible_tasks", [])
        }
        m0_paths = {
            path for path, item in compatible.items() if item.get("mode") == "M0"
        }
        for task_path in task_paths:
            if task_path not in m0_paths:
                raise ConfigurationError(
                    f"认证任务必须是当前 Agent 已预检兼容的 M0 任务: {task_path}"
                )
        output = self._output_path(self.certification_root, agent_id)
        result = certify_external_agent(
            repo_root=self.root,
            agent_id=agent_id,
            task_files=[Path(path) for path in task_paths],
            output_dir=output,
        )
        report = (output / "certification.md").read_text(encoding="utf-8")
        return {
            **result,
            "output_dir": output.relative_to(self.root).as_posix(),
            "report_filename": f"{output.name}-certification.md",
            "report_markdown": self._safe_text(report),
            "model_calls": False,
        }

    def compare(self, baseline_batch: str, current_batch: str) -> dict[str, Any]:
        baseline_file = self._batch_state(baseline_batch)
        current_file = self._batch_state(current_batch)
        output = self._output_path(self.regression_root, "regression")
        result = compare_repeated_experiments(
            baseline_file=baseline_file,
            current_file=current_file,
            output_dir=output,
        )
        public_result = deepcopy(result)
        for endpoint, batch_id in (
            (public_result["baseline"], baseline_batch),
            (public_result["current"], current_batch),
        ):
            endpoint["state_file"] = (
                f"runs/preregistered/{batch_id}/experiment-state.json"
            )
        report = (output / "regression.md").read_text(encoding="utf-8")
        return {
            **public_result,
            "baseline_batch": baseline_batch,
            "current_batch": current_batch,
            "output_dir": output.relative_to(self.root).as_posix(),
            "report_filename": f"{output.name}-regression.md",
            "report_markdown": self._safe_text(report),
            "model_calls": False,
            "original_batches_modified": False,
        }
