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
