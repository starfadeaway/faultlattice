"""仓库卫生检查：CI 与本地共用。

检查项：
1. .gitignore 必须包含运行产物、凭据与本地个人资料的关键规则；
2. 真实 .env 不得被 git 跟踪；
3. runs/ 只允许跟踪公开样例与已审计的预注册实验，其他本机运行保持忽略；
4. 未跟踪且未被忽略的文本文件不得出现手机号或邮箱。

第 4 项只扫「未跟踪且未被忽略」的文件。已经公开的产物（报告、运行状态）里可能合法
出现联系方式样例，事后给它们补规则只会让 CI 变红、并不会更安全；本项真正的价值是
在提交之前拦住误操作。干净克隆下未跟踪文件必然为空，所以本项对 CI 是零风险。

退出码：全部通过 0，任一失败 1。
"""

from __future__ import annotations

import re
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
    # 个人资料（简历、面试稿）与外部项目导入副本：误提交后公开仓库无法真正撤回。
    "resume_revision/",
    "imports/",
]

# 只扫这些后缀。二进制产物（pdf / docx / 图片）里的文字抽不出来，硬扫只会给出假的安全感，
# 所以宁可明确不覆盖，也不要让人误以为「检查通过 = 没有泄漏」。
TEXT_SUFFIXES = frozenset(
    {
        ".bat",
        ".cfg",
        ".css",
        ".csv",
        ".html",
        ".ini",
        ".js",
        ".json",
        ".jsx",
        ".log",
        ".md",
        ".ps1",
        ".py",
        ".sh",
        ".toml",
        ".ts",
        ".tsx",
        ".txt",
        ".xml",
        ".yaml",
        ".yml",
    }
)

# 单文件上限：超过就不扫，避免把大日志整份读进内存。
MAX_SCAN_BYTES = 2 * 1024 * 1024

# 中国大陆手机号：必须恰好 11 位且前后不挨着其它数字，否则时间戳、run_id 里的数字串会误报。
PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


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


def scan_personal_contacts(path: Path) -> set[str]:
    """返回该文件命中的联系方式类型；故意不返回命中值，避免把个人信息写进 CI 日志。"""
    try:
        if path.stat().st_size > MAX_SCAN_BYTES:
            return set()
        # 用 errors="ignore"：中文简历常是 GBK 编码，硬解会抛异常并让检查静默跳过。
        # 手机号和邮箱都是 ASCII，即使整份文件是 GBK 也照样能命中。
        text = path.read_bytes().decode("utf-8", errors="ignore")
    except OSError:
        return set()
    kinds = set()
    if PHONE_RE.search(text):
        kinds.add("手机号")
    if EMAIL_RE.search(text):
        kinds.add("邮箱")
    return kinds


def check_untracked_personal_data() -> list[str]:
    """未跟踪且未被忽略的文本文件里出现联系方式即失败。"""
    try:
        # -z 让 git 原样输出路径：默认模式会把中文文件名转义成八进制，扫不到真实文件。
        result = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard", "-z"],
            cwd=REPO_ROOT,
            capture_output=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    problems = []
    for raw in result.stdout.split(b"\0"):
        if not raw:
            continue
        rel = raw.decode("utf-8", errors="replace")
        if Path(rel).suffix.lower() not in TEXT_SUFFIXES:
            continue
        kinds = scan_personal_contacts(REPO_ROOT / rel)
        if kinds:
            problems.append(
                f"未跟踪且未被忽略的文件包含个人联系方式（{'、'.join(sorted(kinds))}）: {rel}"
                "；请加入 .gitignore 或删除后再提交"
            )
    return problems


def main() -> int:
    problems = (
        check_gitignore()
        + check_env_not_tracked()
        + check_runs_dir()
        + check_untracked_personal_data()
    )
    if problems:
        for p in problems:
            print(f"[FAIL] {p}")
        return 1
    print("仓库卫生检查通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
