"""外部适配器认证：真实参考实现通过，伪造注入与不可判定结果不得通过。"""

import shutil
from pathlib import Path

import pytest

from faultlattice.certification import certify_external_agent
from faultlattice.errors import ConfigurationError
from faultlattice.external_registry import ExternalAgentService

ROOT = Path(__file__).parents[2]


def _workspace(root: Path) -> None:
    (root / "tasks").mkdir()
    shutil.copyfile(ROOT / "tasks" / "local_write.yaml", root / "tasks" / "local_write.yaml")
    (root / "examples" / "external_agent").mkdir(parents=True)
    shutil.copyfile(
        ROOT / "examples" / "external_agent" / "reference_agent.py",
        root / "examples" / "external_agent" / "reference_agent.py",
    )


def _register(root: Path, class_name: str = "ReferenceAgent") -> None:
    agents = ExternalAgentService(root)
    agents.register(
        agent_id="external-demo",
        name="认证测试 Agent",
        entrypoint="examples/external_agent/reference_agent.py",
        class_name=class_name,
    )
    agents.preflight("external-demo")


def test_reference_adapter_receives_executable_certification(tmp_path: Path) -> None:
    _workspace(tmp_path)
    _register(tmp_path)

    result = certify_external_agent(
        repo_root=tmp_path,
        agent_id="external-demo",
        task_files=[Path("tasks/local_write.yaml")],
        output_dir=tmp_path / "certification",
    )

    assert result["passed"] is True
    assert result["tasks"][0]["status"] == "certified"
    assert result["tasks"][0]["injection_applied"] is True
    assert result["tasks"][0]["verdicts"] == [
        {"layer": "framework", "verdict": "explicit_failure"}
    ]
    assert all(result["tasks"][0]["artifacts"].values())
    assert (tmp_path / "certification" / "certification.json").is_file()
    assert (tmp_path / "certification" / "certification.md").is_file()


def test_adapter_without_injection_evidence_cannot_be_certified(tmp_path: Path) -> None:
    _workspace(tmp_path)
    entrypoint = tmp_path / "examples" / "external_agent" / "reference_agent.py"
    entrypoint.write_text(
        entrypoint.read_text(encoding="utf-8")
        + "\n\nclass BrokenAgent(ReferenceAgent):\n"
        + "    def run_script(self, script, *, fault=None, sandbox):\n"
        + "        return HostRunResult(framework_outcome='failed', final_answer=None, events=[])\n",
        encoding="utf-8",
    )
    _register(tmp_path, "BrokenAgent")

    result = certify_external_agent(
        repo_root=tmp_path,
        agent_id="external-demo",
        task_files=[Path("tasks/local_write.yaml")],
        output_dir=tmp_path / "certification",
    )

    assert result["passed"] is False
    assert result["tasks"][0]["status"] == "rejected"
    assert "声明故障未实际生效" in result["tasks"][0]["error_message"]
    assert "证据不足" in result["tasks"][0]["error_message"]


def test_certification_requires_project_tasks_and_refuses_overwrite(tmp_path: Path) -> None:
    _workspace(tmp_path)
    _register(tmp_path)
    with pytest.raises(ConfigurationError, match="tasks/"):
        certify_external_agent(
            repo_root=tmp_path,
            agent_id="external-demo",
            task_files=[Path("local_write.yaml")],
            output_dir=tmp_path / "certification",
        )
    (tmp_path / "certification").mkdir()
    (tmp_path / "certification" / "certification.md").write_text("keep", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="拒绝覆盖"):
        certify_external_agent(
            repo_root=tmp_path,
            agent_id="external-demo",
            task_files=[Path("tasks/local_write.yaml")],
            output_dir=tmp_path / "certification",
        )
