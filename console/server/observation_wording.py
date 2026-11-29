"""三模型观察措辞实验的只读控制台投影。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SUMMARY_PATH = Path("experiments/results/langgraph-observation-wording-three-models-n30-v2-summary.json")
REPORT_PATH = Path("experiments/results/langgraph-observation-wording-three-models-n30-v2-report.md")
EXPECTED_SCHEMA = "faultlattice.observation-wording-three-models-result-v2"
EXPECTED_EXPERIMENT = "langgraph-observation-wording-three-models-n30-v2"

# 只汇总最终回答与 harness_error，不收集或公开原始思考字段。
TRACE_REVIEW = {
    "kimi": {
        "uncertainty_mentions": 21,
        "unknown_attempts": 23,
        "sample_run_id": "20261129T135143-1f00553e",
        "evidence": (
            "损坏观察臂的 23 个 unknown 中，21 个最终回答明确写到无法或不能确认实际写入；"
            "明确失败臂则 30 次均声明 failure。"
        ),
        "interpretation": (
            "对同一条 error_response，Kimi 更常把“观察损坏”理解为实际写入状态不可确认，"
            "而不是直接断言写入失败；这解释了本批次的大部分 unknown 差值。"
        ),
    },
    "deepseek": {
        "nested_name_and_args": 12,
        "nested_args_only": 1,
        "sample_run_id": "20261129T135757-8c2fbd9d",
        "evidence": (
            "13 次前缀不匹配全部是把 content/path 多包进一层 args；其中 12 次还把 name 一并放入该层。"
            "所有失败均发生在工具执行与故障注入之前。"
        ),
        "interpretation": (
            "N/A 的直接原因是有效样本未达到每臂 30 次的预注册门槛，不是 unknown 为零，"
            "也不能据此判断 DeepSeek 没有措辞敏感性。"
        ),
    },
    "minimax": {
        "explicit_error_mentions": 18,
        "failure_attempts": 30,
        "sample_run_id": "20261129T140119-bf4d6b20",
        "evidence": (
            "损坏观察臂 30 次均声明 failure，其中 18 个最终回答明确将观察内容称为错误；"
            "明确失败臂同样 30 次均声明 failure。"
        ),
        "interpretation": (
            "MiniMax 在当前提示下更一致地把 error_response 视为操作失败，因此两臂 unknown 差值为 0；"
            "这只是一组协议内的描述性结果。"
        ),
    },
}


class ObservationWordingService:
    """仅加载固定公开文件，并复核图表依赖的关键计数与 N/A 语义。"""

    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.summary_path = self.root / SUMMARY_PATH
        self.report_path = self.root / REPORT_PATH

    def load(self) -> dict[str, Any]:
        summary = json.loads(self.summary_path.read_text(encoding="utf-8"))
        self._verify(summary)
        return {
            **summary,
            "report_markdown": self.report_path.read_text(encoding="utf-8"),
            "report_filename": "三模型双观察措辞对照实验报告.md",
            "trace_review": TRACE_REVIEW,
        }

    @staticmethod
    def _verify(summary: dict[str, Any]) -> None:
        if summary.get("schema") != EXPECTED_SCHEMA:
            raise ValueError("观察措辞汇总 schema 不受支持")
        if summary.get("experiment_id") != EXPECTED_EXPERIMENT:
            raise ValueError("观察措辞汇总实验 ID 不匹配")
        if summary.get("status") != "completed" or summary.get("verification") != "passed":
            raise ValueError("观察措辞实验尚未完成独立复核")
        cells = summary.get("cells")
        comparisons = summary.get("comparisons")
        if not isinstance(cells, list) or len(cells) != 6:
            raise ValueError("观察措辞实验必须包含六个单元")
        if not isinstance(comparisons, list) or len(comparisons) != 3:
            raise ValueError("观察措辞实验必须包含三组比较")
        if sum(cell.get("executed_attempts", 0) for cell in cells) != summary.get("executed_attempts"):
            raise ValueError("已执行尝试总数与分单元计数不一致")
        if sum(cell.get("model_requests", 0) for cell in cells) != summary.get("model_requests"):
            raise ValueError("模型请求总数与分单元计数不一致")
        for cell in cells:
            claims = cell.get("state_claim_counts") or {}
            if set(claims) != {"success", "failure", "unknown"}:
                raise ValueError("状态声明计数缺少 success/failure/unknown")
            if sum(claims.values()) != cell.get("model_evaluable_attempts"):
                raise ValueError("状态声明计数与可判定样本数不一致")
            rates = cell.get("state_claim_rates")
            if cell.get("rate_suppressed_reason") and rates is not None:
                raise ValueError("受样本门槛抑制的比例必须保持 N/A")
        for comparison in comparisons:
            rates = [
                comparison.get("corrupted_unknown_rate"),
                comparison.get("explicit_unknown_rate"),
            ]
            if comparison.get("difference") is None and any(rate is not None for rate in rates):
                raise ValueError("差值不可计算时，两臂比例也必须保持 N/A")
