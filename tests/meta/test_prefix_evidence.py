"""公开参数证据可在没有私有冻结资料的干净副本中独立重建。"""

import shutil
from pathlib import Path

from scripts.generate_prefix_evidence import EXPERIMENTS, build_documents

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DSML_RUN_ID = "20261128T165035-6805dac5"


def test_public_only_checkout_rebuilds_evidence_and_excludes_dsml_pseudo_final(
    tmp_path: Path,
) -> None:
    shutil.copytree(REPO_ROOT / "runs" / "_sample", tmp_path / "runs" / "_sample")
    shutil.copytree(
        REPO_ROOT / "reports" / "external" / "evidence",
        tmp_path / "reports" / "external" / "evidence",
    )
    assert not (tmp_path / ".verify").exists()

    documents = build_documents(tmp_path)

    assert len(documents) == 5
    assert sum(document["total_requests"] for _, document in documents) == 16
    source_run_ids = {
        request["source_run_id"]
        for _, document in documents
        for stage in document["stages"]
        for request in stage["requests"]
    }
    assert DSML_RUN_ID not in source_run_ids
    deepseek = next(
        document
        for _, document in documents
        if document["model_id"] == "deepseek-flash"
        and document["stages"][0]["stage_id"] == "independent_judgment_pilot"
    )
    assert deepseek["total_requests"] == 4
    assert deepseek["derivation"]["protocol_exclusions"] == [{
        "run_id": DSML_RUN_ID,
        "reason": "native_final_answer_tool_call_required",
    }]
    assert all(
        document["derivation"]["prompt_hash_binding"]
        == "run_time_registration_not_independently_verifiable_from_historical_four_artifacts"
        for _, document in documents
    )
    assert all(document["source_commit_note"] for _, document in documents)
    assert all(
        document["derivation"]["source_commit_note"] == document["source_commit_note"]
        for _, document in documents
    )
    assert "不是该提交的干净检出" in deepseek["source_commit_note"]


def test_public_source_registries_do_not_embed_private_prompt_material() -> None:
    for registry_path, *_ in EXPERIMENTS:
        content = (REPO_ROOT / registry_path).read_text(encoding="utf-8")
        assert ".verify" not in content
        assert '"precall_prompt":' not in content
        assert '"frozen_task":' not in content
        assert '"reasoning_content":' not in content
