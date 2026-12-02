# 第九轮收尾互评核验与处置

## 结论

两份审查的测试、CI、三模型计数和公开文件数量核对基本成立。本轮接受并处理公开证据范围、v1／v2 报告承载、旧数字和附属轨迹警告；不重复接受已经存在或已经登记的事项，也不为通过门禁修改历史运行。

第九轮代码、测试与报告修复已由 `b6a5d96777d98c58aa679eddc6f63320da4b1ded` 提交并推送；CI run `46862768989` 已完成，Ubuntu 与 Windows 均为 `success`。后续仅同步该验收状态，不改动实验语义或原始产物。

## 逐项处置

| 审查项 | 核验结论 | 处理 |
|---|---|---|
| “公开 77”只覆盖 `_sample` | 成立；`runs/preregistered/` 另有 7 个单元、210 个运行、1032 个跟踪文件 | README、报告索引、交付状态和 spec 均拆分两类公开证据 |
| 预注册运行没有公开复算门禁 | 成立 | 公开测试新增 197 个完整预注册运行的逐次 `verify_report`；13 个 Harness 失败目录另作显式边界测试 |
| 210 个运行是否都应具有四件套 | 否 | 13 个 DeepSeek 前缀失败目录只有失败清单和部分轨迹；保持不补造 Oracle／报告 |
| v1 n=30 缺少报告承载 | 成立 | 新增独立 v1 报告，登记实际坐标、30 次尝试、60 次请求、5 failure／25 unknown 和证据边界 |
| v1 与 v2 的 Kimi 数字并存 | 成立，需要解释而非合并 | 两份报告互链；同提示、不同批次，v1 为 5/25，v2 为 7/23，不合并分母、不作趋势或因果推断 |
| v2 报告未进入索引 | 成立 | 完整报告纳入 `reports/external/` 并登记索引；旧路径保留跳转说明，控制台读取新路径 |
| DeepSeek“至少一臂未执行”文案 | 不准确 | 改为两臂均 30/30 已执行，但可判定 23／24 低于正式门槛 |
| `delivery-status` 仍有“现有 76” | 成立 | 改为第八轮历史数量，当前数量统一由文首快照承载 |
| 附属轨迹损坏只 `continue` | 成立 | 任务新增 `warnings`，前端、持久化状态和套件 Markdown 同步显示不可读文件；新增损坏轨迹回归测试 |
| Oracle 与初始提示词第 7 节不同 | 属于已登记的有意扩展 | spec 第 16 节已有冲突说明；交付状态增加显式摘要，不在看到结果后改判定器 |
| `max(3, min_evaluable)` | 属于已登记的产品展示下限 | spec 第 16 节已明确 3 不替代任务阈值；本轮不改变实验语义 |
| README 首屏缺文档与样例入口 | 不成立 | README 第 19 行已有“文档与样例”入口 |
| `architecture.md`／`development.md`／`CONTRIBUTING.md` 未建 | 不成立 | 三个文件均存在且有实际内容；不重复创建 |

## 新增公开报告

- `reports/external/2026-11-29-independent-n30-v1-report.md`
- `reports/external/2026-11-29-observation-wording-three-models-n30-v2.md`

两份均已进入 `reports/README.md`。v2 在 `experiments/results/` 的旧入口只保留迁移说明，避免双重维护正文。

## 附属轨迹警告契约

当任务主流程已经失败、run 目录存在，但附属 `steps.jsonl` 或 `oracle.jsonl` 无法读取时：

1. 主 `error` 仍保留原 Harness 异常；
2. 任务级 `warnings` 标明具体不可读文件及“当前列表不完整”；
3. 前端显示“附属轨迹不可读”，不把空事件列表冒充完整轨迹；
4. 警告随 `suite.json` 恢复，并写入套件 Markdown；
5. 不修改损坏的原始产物。

## 实际验证

- 完整测试：**656 passed**。
- 公开产物专项：**284 passed**，包括 77 个 `_sample`、197 个完整预注册运行、13 个失败目录边界测试及既有批次／索引检查。
- 控制台实验测试：8 passed，包含新损坏轨迹用例。
- 三模型报告服务：2 passed，覆盖迁移后的报告入口。
- Ruff：通过。
- Pyright：0 errors、0 warnings、0 informations。
- 前端 ESLint 与生产构建：通过，仅保留既存大 chunk 提示。
- 报告索引更新后的最终联合复跑：294 passed（公开产物、控制台实验与三模型报告服务）。
- 仓库卫生、5 份公开参数证据共 16 条、公开行为回归门禁及 `git diff --check`：全部通过。
- 浏览器视觉验收受当时后端 `Failed to fetch` 限制；本轮警告链路以后端回归、前端类型检查、ESLint 和生产构建为已验证边界，不宣称完成该状态的浏览器实测。

本轮没有调用真实模型、embedding、MySQL 或 LanceDB，没有产生相关调用费用，也没有改写任何历史 `run.json`、`steps.jsonl`、`oracle.jsonl` 或 verdict。
