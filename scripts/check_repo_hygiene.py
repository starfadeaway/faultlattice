"""仓库卫生检查：CI 与本地共用。

检查项：
1. .gitignore 必须包含运行产物与凭据的关键规则；
2. 真实 .env 不得被 git 跟踪；
3. runs/ 只允许跟踪公开样例与已审计的预注册实验，其他本机运行保持忽略。

退出码：全部通过 0，任一失败 1。
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

REQUIRED_GITIGNORE_RULES = [
    "runs/*",
    "!runs/_sample/",
    "!runs/_sample/**",
    "!runs/preregistered/",
    "!runs/preregistered/**",
    ".env",
    ".verify/",
    "reviews/",
    "external_projects/",
    "external_agents/uploads/",
    "external_agents/drafts/",
]


def check_gitignore() -> list[str]:
    text = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    lines = {line.strip() for line in text.splitlines()}
    return [f".gitignore 缺少规则: {rule}" for rule in REQUIRED_GITIGNORE_RULES if rule not in lines]


def check_env_not_tracked() -> list[str]:
    try:
        result = subprocess.run(
            ["git", "ls-files", "--", ".env", "reviews"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return []  # git 不可用时跳过（本地首次初始化前）
    if result.returncode != 0:
        return []
    tracked = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    problems = []
    if ".env" in tracked:
        problems.append(".env 被 git 跟踪，必须移除并轮换其中凭据")
    if any(path == "reviews" or path.startswith("reviews/") for path in tracked):
        problems.append("reviews/ 被 git 跟踪，必须移除；本地评审附件不得公开")
    return problems


def check_runs_dir() -> list[str]:
    """被跟踪运行只能位于两个显式公开白名单，其他本地产物不算违规。"""
    runs = REPO_ROOT / "runs"
    if not runs.exists():
        return []
    try:
        result = subprocess.run(
            ["git", "ls-files", "--", "runs"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    problems = []
    public_prefixes = ("runs/_sample/", "runs/preregistered/")
    for line in result.stdout.splitlines():
        rel = line.strip()
        if rel and not rel.startswith(public_prefixes):
            problems.append(f"runs/ 下被跟踪的非公开白名单内容: {rel}（仅允许 _sample 与 preregistered）")
    return problems


def main() -> int:
    problems = check_gitignore() + check_env_not_tracked() + check_runs_dir()
    if problems:
        for p in problems:
            print(f"[FAIL] {p}")
        return 1
    print("仓库卫生检查通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
