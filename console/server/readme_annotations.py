"""README 人工触发批注：严格模型协议、原文定位与确定性 Markdown 渲染。"""

from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from faultlattice.errors import ConfigurationError

MAX_README_CHARACTERS = 100_000


class ReadmeAnnotationItem(BaseModel):
    """模型只能提供定位与建议，不能提交任意 HTML 或整份改写文档。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    quote: str = Field(min_length=1, max_length=4_000)
    tone: Literal["focus", "warning", "issue"]
    suggestion: str = Field(min_length=1, max_length=2_000)
    replacement: str | None = Field(default=None, max_length=4_000)


class ReadmeAnnotationPayload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    annotations: list[ReadmeAnnotationItem] = Field(max_length=8)


def validate_readme(filename: str, content: str) -> str:
    """校验用户显式选择的文本，并返回绑定批注的原文摘要。"""
    if (
        not filename
        or len(filename) > 128
        or Path(filename).name != filename
        or filename != filename.strip()
        or any(ord(character) < 32 for character in filename)
        or Path(filename).suffix.lower() not in {".md", ".markdown"}
    ):
        raise ConfigurationError("README 文件名必须是简单的 .md 或 .markdown 文件名")
    if not content.strip():
        raise ConfigurationError("README 不能为空")
    if len(content) > MAX_README_CHARACTERS:
        raise ConfigurationError(f"README 超过 {MAX_README_CHARACTERS:,} 字符上限")
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _response_json(content: str) -> dict:
    text = content.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1)
    try:
        payload = json.loads(text)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ConfigurationError(
            "README 批注模型必须只返回一个 JSON 对象；本次未覆盖已有批注"
        ) from exc
    if not isinstance(payload, dict):
        raise ConfigurationError("README 批注 JSON 顶层必须是对象；本次未覆盖已有批注")
    return payload


def parse_readme_annotations(response_content: str, source: str) -> list[ReadmeAnnotationItem]:
    """拒绝缺失、重复、重叠或越界定位，绝不用模糊匹配猜测模型意图。"""
    try:
        payload = ReadmeAnnotationPayload.model_validate(_response_json(response_content))
    except ValidationError as exc:
        raise ConfigurationError(
            f"README 批注 JSON 不符合冻结协议: {exc.errors()[0]['msg']}；本次未覆盖已有批注"
        ) from exc

    positioned: list[tuple[int, int]] = []
    for index, item in enumerate(payload.annotations, start=1):
        if not item.quote.strip():
            raise ConfigurationError(f"第 {index} 条批注的 quote 不能只有空白")
        occurrences = source.count(item.quote)
        if occurrences != 1:
            reason = "不存在" if occurrences == 0 else "出现多次"
            raise ConfigurationError(
                f"第 {index} 条批注的 quote 在 README 中{reason}，必须恰好出现一次；"
                "本次未覆盖已有批注"
            )
        start = source.index(item.quote)
        positioned.append((start, start + len(item.quote)))

    positioned.sort()
    for index, (previous, current) in enumerate(
        zip(positioned, positioned[1:], strict=False), start=1
    ):
        if current[0] < previous[1]:
            raise ConfigurationError(
                f"第 {index} 与第 {index + 1} 条批注的原文区间重叠；本次未覆盖已有批注"
            )
    return payload.annotations


def _inline(value: str) -> str:
    return value.replace("\\", "\\\\").replace("`", "\\`").replace("\r", " ").replace("\n", " ")


def _quote_lines(value: str) -> list[str]:
    # 模型文本不能借 Markdown/HTML 改变文档结构；保留换行但逐行转义并置于引用块。
    return ["> " + html.escape(line, quote=False) for line in value.splitlines() or [""]]


def render_readme_annotation(
    *,
    filename: str,
    source: str,
    source_sha256: str,
    annotations: list[ReadmeAnnotationItem],
    model_id: str,
    generated_at: str,
) -> str:
    """在副本中确定性插入高亮与建议；原始 README 内容不会被写回。"""
    tone_labels = {"focus": "关注", "warning": "建议", "issue": "需修改"}
    positioned = sorted(
        (source.index(item.quote), item) for item in annotations
    )
    cursor = 0
    fragments: list[str] = []
    for index, (start, item) in enumerate(positioned, start=1):
        end = start + len(item.quote)
        fragments.append(source[cursor:start])
        fragments.append(
            f'<mark class="readme-annotation readme-annotation--{item.tone}">'
            f"<strong>{html.escape(item.quote, quote=False)}</strong></mark>"
        )
        fragments.extend(
            [
                "\n\n",
                f"> **README 批注 {index} · {tone_labels[item.tone]}**\n",
                "> **修改建议**\n",
                *_quote_lines(item.suggestion),
            ]
        )
        if item.replacement and item.replacement.strip():
            fragments.extend(["\n> **建议替换文本**\n", *_quote_lines(item.replacement)])
        fragments.append("\n\n")
        cursor = end
    fragments.append(source[cursor:])

    header = [
        f"# README 批注副本：{_inline(filename)}",
        "",
        f"- 原文 SHA-256：`{source_sha256}`",
        f"- 批注模型：`{_inline(model_id)}`",
        f"- 生成时间：`{_inline(generated_at)}`",
        f"- 批注数量：{len(annotations)}",
        "",
        "> 本文件是独立批注副本，只供人工复核；原 README 未被覆盖。",
        "> 加粗着色处为模型定位原文，其后引用块为修改建议；不参与 Oracle 判定。",
        "",
        "---",
        "",
    ]
    return "\n".join(header) + "".join(fragments).rstrip() + "\n"
