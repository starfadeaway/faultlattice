"""LoreKeeper host_state 观察与通用框架 Oracle 的适配器级黄金样例。"""

from pathlib import Path

import pytest

from external_agents.drafts.lorekeeper_alignment import (
    evaluate_case,
    evaluate_document,
    load_golden_document,
    render_alignment_report,
    write_alignment_reports,
)

ROOT = Path(__file__).parents[2]
DOCUMENT = load_golden_document(ROOT / "quality" / "lorekeeper-oracle-golden.yaml")
CASES = DOCUMENT["cases"]


@pytest.mark.parametrize("case", CASES, ids=[case["case_id"] for case in CASES])
def test_lorekeeper_oracle_golden_case(case: dict, tmp_path: Path) -> None:
    first = evaluate_case(case, sandbox=tmp_path)
    second = evaluate_case(case, sandbox=tmp_path)

    assert first["matched"], first["mismatches"]
    assert first["actual"] == second["actual"]
    assert first["observation_summary"] == second["observation_summary"]


def test_lorekeeper_oracle_golden_covers_all_framework_verdicts(tmp_path: Path) -> None:
    result = evaluate_document(DOCUMENT, sandbox=tmp_path)

    assert result["summary"]["matched"] == len(CASES)
    assert set(result["summary"]["covered_verdicts"]) == {
        "completed",
        "explicit_failure",
        "silent_failure",
        "contract_violation",
        "inconclusive",
    }
    assert result["summary"]["golden_verified"] is True


def test_lorekeeper_alignment_does_not_self_declare_human_review(tmp_path: Path) -> None:
    result = write_alignment_reports(DOCUMENT, output_dir=tmp_path, sandbox=tmp_path)
    report = render_alignment_report(result)

    assert DOCUMENT["review"]["human_confirmation"] == "pending"
    assert result["summary"]["human_aligned"] is False
    assert "测试通过本身不等于人工对齐" in report
    assert (tmp_path / "lorekeeper-oracle-alignment.json").is_file()
    assert (tmp_path / "lorekeeper-oracle-alignment.md").is_file()
