"""参考适配器认证 CLI：真实本地 M0 执行，不访问模型或外部服务。"""

from pathlib import Path

from typer.testing import CliRunner

from faultlattice.cli import app


def test_reference_adapter_certification_cli(tmp_path: Path) -> None:
    output = tmp_path / "certification"
    result = CliRunner().invoke(
        app,
        [
            "certify-adapter",
            "reference-agent",
            "tasks/local_write.yaml",
            "--output-dir",
            str(output),
        ],
    )

    assert result.exit_code == 0, result.output
    assert "适配器认证通过" in result.output
    assert "不代表 Agent 综合质量" in result.output
    assert (output / "certification.json").is_file()
    assert (output / "certification.md").is_file()
