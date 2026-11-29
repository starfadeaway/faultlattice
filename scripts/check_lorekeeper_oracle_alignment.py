"""离线核对 LoreKeeper state Oracle 黄金样例，并生成待人工确认的对齐报告。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from external_agents.drafts.lorekeeper_alignment import run_default_alignment  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("reports/quality"),
        help="JSON 与 Markdown 报告目录；相对路径按项目根解析。",
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = args.output_dir if args.output_dir.is_absolute() else root / args.output_dir
    result = run_default_alignment(repo_root=root, output_dir=output)
    summary = result["summary"]
    print(
        f"LoreKeeper Oracle 样例：{summary['matched']}/{summary['total']} 一致；"
        f"golden_verified={summary['golden_verified']}；"
        f"human_confirmation={result['review']['human_confirmation']}"
    )
    print(f"报告目录：{output}")
    if not summary["golden_verified"]:
        for case in result["cases"]:
            for mismatch in case["mismatches"]:
                print(f"不一致 [{case['case_id']}]：{mismatch}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
