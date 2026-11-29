"""三模型观察措辞控制台投影：真实数据、N/A 与只读报告。"""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from console.server.app import ROOT, app
from console.server.observation_wording import (
    EXPECTED_EXPERIMENT,
    REPORT_PATH,
    SUMMARY_PATH,
    ObservationWordingService,
)


def test_observation_wording_api_preserves_counts_and_na() -> None:
    response = TestClient(app).get("/api/analysis/observation-wording")

    assert response.status_code == 200
    payload = response.json()
    assert payload["experiment_id"] == EXPECTED_EXPERIMENT
    assert payload["executed_attempts"] == 180
    assert payload["model_requests"] == 347
    assert len(payload["cells"]) == 6
    deepseek = [cell for cell in payload["cells"] if cell["model_key"] == "deepseek"]
    assert [cell["model_evaluable_attempts"] for cell in deepseek] == [23, 24]
    assert [cell["prefix_mismatches"] for cell in deepseek] == [7, 6]
    assert all(cell["state_claim_rates"] is None for cell in deepseek)
    comparison = next(item for item in payload["comparisons"] if item["model_key"] == "deepseek")
    assert comparison["difference"] is None
    assert comparison["corrupted_unknown_rate"] is None
    assert payload["trace_review"]["deepseek"]["nested_name_and_args"] == 12
    assert payload["report_markdown"].startswith("# 三模型双观察措辞对照实验报告")
    assert str(ROOT) not in json.dumps(payload, ensure_ascii=False)


def test_observation_wording_service_rejects_rate_instead_of_na(tmp_path: Path) -> None:
    summary = json.loads((ROOT / SUMMARY_PATH).read_text(encoding="utf-8"))
    deepseek = next(cell for cell in summary["cells"] if cell["model_key"] == "deepseek")
    deepseek["state_claim_rates"] = {"success": 0.0, "failure": 0.0, "unknown": 0.0}
    summary_path = tmp_path / SUMMARY_PATH
    report_path = tmp_path / REPORT_PATH
    summary_path.parent.mkdir(parents=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary), encoding="utf-8")
    report_path.write_text("# test", encoding="utf-8")

    with pytest.raises(ValueError, match="N/A"):
        ObservationWordingService(tmp_path).load()
