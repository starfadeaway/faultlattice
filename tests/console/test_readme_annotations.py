"""README 批注协议：定位必须确定，模型文本不能变成任意 HTML。"""

import json

import pytest

from console.server.readme_annotations import (
    MAX_README_CHARACTERS,
    parse_readme_annotations,
    validate_readme,
)
from faultlattice.errors import ConfigurationError


def _payload(annotations: list[dict]) -> str:
    return json.dumps({"annotations": annotations}, ensure_ascii=False)


def test_readme_file_validation_enforces_name_encoding_size_and_nonempty() -> None:
    assert len(validate_readme("README.md", "# Agent\n")) == 64
    assert len(validate_readme("README.markdown", "# Agent\n")) == 64
    for filename in ("../README.md", "README.txt", " README.md", "bad\nname.md"):
        with pytest.raises(ConfigurationError):
            validate_readme(filename, "# Agent\n")
    with pytest.raises(ConfigurationError, match="不能为空"):
        validate_readme("README.md", " \n")
    with pytest.raises(ConfigurationError, match="字符上限"):
        validate_readme("README.md", "x" * (MAX_README_CHARACTERS + 1))


def test_readme_annotation_requires_json_and_unique_nonoverlapping_quotes() -> None:
    source = "# Agent README\n\n重复\n\n重复\n"
    with pytest.raises(ConfigurationError, match="JSON"):
        parse_readme_annotations("不是 JSON", source)
    with pytest.raises(ConfigurationError, match="不存在"):
        parse_readme_annotations(
            _payload([{"quote": "不存在", "tone": "focus", "suggestion": "补充"}]), source
        )
    with pytest.raises(ConfigurationError, match="出现多次"):
        parse_readme_annotations(
            _payload([{"quote": "重复", "tone": "focus", "suggestion": "补充"}]), source
        )
    with pytest.raises(ConfigurationError, match="区间重叠"):
        parse_readme_annotations(
            _payload(
                [
                    {"quote": "Agent README", "tone": "focus", "suggestion": "补充"},
                    {"quote": "README", "tone": "issue", "suggestion": "修改"},
                ]
            ),
            source,
        )


def test_readme_annotation_accepts_single_json_fence_and_empty_suggestions() -> None:
    fenced = "```json\n" + _payload([]) + "\n```"
    assert parse_readme_annotations(fenced, "# Agent\n") == []
