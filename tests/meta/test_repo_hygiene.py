"""运行产物公开白名单的仓库卫生回归测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SPEC = importlib.util.spec_from_file_location(
    "repo_hygiene", REPO_ROOT / "scripts/check_repo_hygiene.py"
)
assert SPEC is not None and SPEC.loader is not None
hygiene = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(hygiene)


def test_preregistered_runs_are_explicitly_allowed(monkeypatch) -> None:
    monkeypatch.setattr(
        hygiene.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0,
            stdout=(
                "runs/_sample/public/run.json\n"
                "runs/preregistered/experiment/experiment-state.json\n"
            ),
        ),
    )

    assert hygiene.check_runs_dir() == []


def test_other_local_runs_remain_rejected_when_tracked(monkeypatch) -> None:
    monkeypatch.setattr(
        hygiene.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0,
            stdout="runs/suites/local/run.json\nruns/_index/local.json\n",
        ),
    )

    problems = hygiene.check_runs_dir()

    assert len(problems) == 2
    assert all("非公开白名单" in problem for problem in problems)


def test_gitignore_contains_both_public_run_prefixes() -> None:
    assert hygiene.check_gitignore() == []


def test_missing_local_personal_rules_are_reported(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / ".gitignore").write_text("runs/*\n", encoding="utf-8")
    monkeypatch.setattr(hygiene, "REPO_ROOT", tmp_path)

    problems = hygiene.check_gitignore()

    assert any("resume_revision/" in problem for problem in problems)
    assert any("imports/" in problem for problem in problems)


def test_scan_personal_contacts_reports_kinds_without_leaking_values(tmp_path: Path) -> None:
    leak = tmp_path / "resume.py"
    leak.write_text('PHONE = "13800000000"\nMAIL = "someone@example.com"\n', encoding="utf-8")

    assert hygiene.scan_personal_contacts(leak) == {"手机号", "邮箱"}


def test_scan_personal_contacts_ignores_run_ids_and_oversized_files(tmp_path: Path) -> None:
    clean = tmp_path / "run.json"
    clean.write_text(
        '{"run_id": "20261124T124335-94ebab0a", "epoch_ms": 1796482910499}', encoding="utf-8"
    )
    assert hygiene.scan_personal_contacts(clean) == set()

    oversized = tmp_path / "big.md"
    oversized.write_text("13800000000\n" + "x" * (hygiene.MAX_SCAN_BYTES + 1), encoding="utf-8")
    assert hygiene.scan_personal_contacts(oversized) == set()


def test_untracked_personal_data_is_reported_with_relative_path(
    tmp_path: Path, monkeypatch
) -> None:
    target = tmp_path / "resume_revision"
    target.mkdir()
    (target / "build_resume.py").write_text('phone = "13900000000"\n', encoding="utf-8")
    (target / "clean.py").write_text("print('ok')\n", encoding="utf-8")
    monkeypatch.setattr(hygiene, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(
        hygiene.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0,
            stdout=b"resume_revision/build_resume.py\x00resume_revision/clean.py\x00",
        ),
    )

    problems = hygiene.check_untracked_personal_data()

    assert len(problems) == 1
    assert "resume_revision/build_resume.py" in problems[0]
    assert "手机号" in problems[0]
    # 报告里只写类型，不写命中值：CI 日志本身也是公开的。
    assert "13900000000" not in problems[0]
