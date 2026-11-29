"""外部 HostAdapter 的可执行认证：预检、真实任务、四件套与独立复算。

认证不是 Agent 质量评分，也不是安全沙箱证明。它只证明指定源码在指定任务坐标下
完成了协议闭环；调用方必须显式选择已登记适配器和兼容的预注册任务。
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from faultlattice.canonical import atomic_write, canonical_bytes
from faultlattice.errors import ConfigurationError
from faultlattice.external_registry import ExternalAgentService
from faultlattice.report import generate_report, verify_report
from faultlattice.runner import execute_run, load_judgements, load_manifest

CERTIFICATION_SCHEMA = "faultlattice.external-adapter-certification-v1"
ARTIFACTS = ("run.json", "steps.jsonl", "oracle.jsonl", "report.md")
UNEVALUABLE = {"inconclusive", "not_applicable"}


def _safe_message(exc: BaseException, *, root: Path) -> str:
    text = str(exc).replace(str(root), "<workspace>")
    text = re.sub(r"sk-[A-Za-z0-9_-]+", "sk-***", text)
    return " ".join(text.splitlines())[:500]


def _task_relative(path: Path, *, repo_root: Path) -> str:
    candidate = path if path.is_absolute() else repo_root / path
    try:
        relative = candidate.resolve().relative_to(repo_root.resolve())
    except ValueError as exc:
        raise ConfigurationError("认证任务必须位于项目根目录内") from exc
    if relative.parts[:1] != ("tasks",) or relative.suffix not in {".yaml", ".yml"}:
        raise ConfigurationError("认证任务必须是项目 tasks/ 内的 YAML 文件")
    return relative.as_posix()


def _new_record(task_path: str) -> dict[str, Any]:
    return {
        "task_path": task_path,
        "task_id": None,
        "status": "pending",
        "run_id": None,
        "source_sha256": None,
        "injection_applied": None,
        "verdicts": [],
        "artifacts": {},
        "verify_problems": [],
        "error_type": None,
        "error_message": None,
    }


def _render(result: dict[str, Any]) -> str:
    lines = [
        f"# 外部适配器认证报告：{result['agent_id']}",
        "",
        "> 认证只证明指定源码与任务完成协议闭环，不是 Agent 质量评分、模型排名或安全沙箱证明。",
        "",
        "## 认证结论",
        "",
        "| 项目 | 结果 |",
        "|---|---|",
        f"| 状态 | **{'通过' if result['passed'] else '未通过'}** |",
        f"| 适配器 | `{result['agent_id']}` |",
        f"| 类 | `{result['class_name']}` |",
        f"| 源码 SHA-256 | `{result['source_sha256']}` |",
        f"| 任务数 | {len(result['tasks'])} |",
        "| 完成协议闭环 | "
        f"{sum(task['status'] == 'certified' for task in result['tasks'])} / "
        f"{len(result['tasks'])} |",
        "",
        "## 检查口径",
        "",
        "每个任务都必须完成真实加载与 preflight、独立沙箱执行、注入生效（如声明故障）、"
        "四件套完整、可判定 Oracle 和 `verify_report` 复算一致。`silent_failure` 等缺陷判定"
        "可以是实验结论，但证据不足、注入未生效或 Harness 错误不能获得认证。",
        "",
        "## 逐任务结果",
        "",
        "| 任务 | 状态 | run_id | 注入生效 | Oracle | 四件套 | 复算 |",
        "|---|---|---|---|---|---|---|",
    ]
    for task in result["tasks"]:
        verdicts = "、".join(item["verdict"] for item in task["verdicts"]) or "—"
        artifacts = "完整" if all(task["artifacts"].values()) and len(task["artifacts"]) == 4 else "不完整"
        verify = "一致" if not task["verify_problems"] else "；".join(task["verify_problems"])
        lines.append(
            f"| `{task['task_id'] or task['task_path']}` | {task['status']} | "
            f"`{task['run_id'] or '—'}` | {task['injection_applied']} | {verdicts} | "
            f"{artifacts} | {verify} |"
        )
        if task["error_message"]:
            lines.extend(["", f"**{task['task_path']} 错误：** {task['error_message']}", ""])
    lines.extend(
        [
            "",
            "## 能力声明",
            "",
            "```json",
            json.dumps(result["capabilities"], ensure_ascii=False, indent=2),
            "```",
            "",
            "## 边界",
            "",
            "- 认证仅覆盖报告列出的源码哈希与预注册任务；源码变化后必须重新认证。",
            "- 适配器顶层代码、构造函数与任务会真实执行，只能认证明确信任的代码。",
            "- 本报告不证明其他故障组合、模型、任务或宿主版本具有相同表现。",
            "",
        ]
    )
    return "\n".join(lines)


def certify_external_agent(
    *,
    repo_root: Path,
    agent_id: str,
    task_files: list[Path],
    output_dir: Path,
) -> dict[str, Any]:
    """执行指定适配器认证并原子写入 JSON / Markdown，不覆盖已有认证报告。"""
    root = Path(repo_root).resolve()
    output = Path(output_dir).resolve()
    if not task_files:
        raise ConfigurationError("适配器认证至少需要一个预注册任务")
    task_paths = [_task_relative(path, repo_root=root) for path in task_files]
    if len(set(task_paths)) != len(task_paths):
        raise ConfigurationError("适配器认证任务不得重复")
    json_path = output / "certification.json"
    report_path = output / "certification.md"
    if json_path.exists() or report_path.exists():
        raise ConfigurationError(f"认证报告已存在，拒绝覆盖: {output}")

    service = ExternalAgentService(root)
    registration = service._registration(agent_id)
    records = [_new_record(path) for path in task_paths]
    capabilities: dict[str, Any] = {}
    source_sha256 = ""
    for record, task_path in zip(records, task_paths, strict=True):
        try:
            host, task, public = service.binding(agent_id, task_path)
            capabilities = public["capabilities"]
            source_sha256 = public["source_sha256"]
            record.update(task_id=task.task_id, source_sha256=source_sha256)
            run_dir = execute_run(
                task,
                host,
                runs_root=output / "runs",
                repo_root=root,
            )
            generate_report(run_dir)
            record["run_id"] = run_dir.name
            manifest = load_manifest(run_dir)
            record["injection_applied"] = manifest.injection_applied
            record["artifacts"] = {
                name: (run_dir / name).is_file() for name in ARTIFACTS
            }
            record["verify_problems"] = verify_report(run_dir)
            record["verdicts"] = [
                {"layer": judgement.layer.value, "verdict": judgement.verdict.value}
                for judgement in load_judgements(run_dir)
            ]
            problems: list[str] = []
            if task.fault is not None and not manifest.injection_applied:
                problems.append("声明故障未实际生效")
            if not all(record["artifacts"].values()):
                problems.append("四件套不完整")
            if not record["verdicts"]:
                problems.append("缺少 Oracle 判定")
            if any(item["verdict"] in UNEVALUABLE for item in record["verdicts"]):
                problems.append("存在证据不足或不适用判定")
            problems.extend(record["verify_problems"])
            record["status"] = "certified" if not problems else "rejected"
            if problems:
                record["error_type"] = "CertificationRejected"
                record["error_message"] = "；".join(problems)
        except Exception as exc:
            record["status"] = "harness_error"
            record["error_type"] = type(exc).__name__
            record["error_message"] = _safe_message(exc, root=root)

    passed = bool(records) and all(record["status"] == "certified" for record in records)
    result = {
        "schema": CERTIFICATION_SCHEMA,
        "generated_at": datetime.now(UTC).isoformat(),
        "agent_id": agent_id,
        "class_name": registration.class_name,
        "entrypoint": registration.entrypoint,
        "source_sha256": source_sha256,
        "capabilities": capabilities,
        "passed": passed,
        "tasks": records,
    }
    output.mkdir(parents=True, exist_ok=True)
    atomic_write(json_path, canonical_bytes(result))
    atomic_write(report_path, _render(result).encode("utf-8"))
    return result
