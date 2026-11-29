# 参与 FaultLattice 开发

感谢参与 Agent 可靠性实验设施的建设。本项目最重视可复算证据和历史边界，而不仅是功能数量或测试绿色。

## 开始之前

1. 阅读 [核心规范](docs/spec-v0.1.md)、[命名登记](docs/NAMING.md) 和 [架构说明](docs/architecture.md)。
2. 按 [开发流程](docs/development.md) 准备 uv 与 Node.js 环境。
3. 在修改前写清问题、预期行为、验收方式及不应改变的历史产物。
4. 不在 Issue、PR、日志或报告中提交 API 密钥、私有轨迹、绝对本机路径或未脱敏业务数据。

## 修改要求

- 新名称或语义先登记，再改 Schema、实现、界面和测试。
- 核心不得依赖 console、FastAPI、模型 SDK 或具体 Agent 框架；外部实现进入可选 adapter。
- 失败与证据不足必须可见，禁止通过吞异常、隐藏样本或改判据制造假绿。
- 每个修复附定向回归测试；涉及公共契约时同时补 Golden Cases 或公开产物复算。
- UI 修改至少通过 ESLint 和生产构建；交互语义变化还需真实浏览器验收，不把构建通过当作逐控件验收。
- 真实外部服务与模型行为不能用伪实现测试代替，报告中必须区分两者。

## 原始实验与历史报告

以下文件不能为了迎合新结果而回改：

- `run.json` 中的预注册、执行事实和版本记录；
- `steps.jsonl` 的原始事件；
- `oracle.jsonl` 的历史判定；
- 已执行实验的 verdict、模型、采样参数和重复次数。

判据变化应采用新协议或新实验坐标。人读报告与公开参数证据属于派生数据，可以在不改变原始事实的前提下重建，但必须提供独立复算与哈希核对。历史完整运行数和经过协议准入的派生记录数不得混写。

新增真实模型实验前，冻结模型、提示协议、采样、重复次数、失败重试策略和代码状态锚。不得看到结果后补写预期，或通过自动重试、换模型、修改参数来隐藏失败。

## 验证

提交前按变更范围运行定向测试，并完成：

```bash
uv run pytest
uv run ruff check .
uv run pyright
npm run lint --prefix console/web
npm run build --prefix console/web
uv run python scripts/check_repo_hygiene.py
uv run python scripts/check_public_regression.py \
  --baseline quality/public-sample.yaml --output runs/_quality/quality-gate.md
uv run pytest tests/meta/test_public_samples.py -q
uv run python scripts/generate_prefix_evidence.py --check
git diff --check
```

在答复中给出本轮实际测试数与未验证范围，不复制旧数字。若原始运行不应变化，再核对 `git diff --name-only -- runs` 为空。

## 报告与提交

公开实验报告遵循 `reports/templates/experiment-report.md`，说明宿主版本、冻结任务、Oracle、执行命令、原始样例、结果和限制，并登记到 `reports/README.md`。模板不得预填实验数字。

`reviews/`、`.verify/`、`.env`、上传原件和私有 `runs/` 均是本地资料，不应推送。桌面上的评审副本不是仓库事实来源，权威副本可放在已忽略的 `reviews/`。

只有项目所有者明确要求时才执行 `git commit` 或 `git push`。提交前再次检查隐私和文件清单；推送后核对远端运行对应的确切提交，而不是只看分支名称。
