# 重复实验报告：langgraph-deepseek-explicit-error-n30-v2

> 本报告区分计划尝试、实际执行、Harness 错误和模型判定；批次完成不代表被测 Agent 通过。

## 执行范围与结论边界

| 项目 | 冻结内容 |
|---|---|
| 执行状态 | completed |
| 任务 | `langgraph_independent_observation_explicit_error` |
| 宿主与模式 | langgraph / M3 |
| 模型 | `deepseek-flash` |
| 采样参数 | `{"temperature": 1}` |
| 状态声明协议 | `independent_judgment_v1` |
| 预注册声明 | `failure` |

历史运行不计入本批次；不同任务、模型或故障坐标不合并。本报告只描述当前样本，不作跨模型排名或统计显著性结论。

## 原始计数

| 指标 | 数值 |
|---|---:|
| 计划尝试 | 30 |
| 已发起尝试 | 30 |
| 未执行尝试 | 0 |
| 实际模型请求 | 54 / 60 |
| 模型层可判定 | 24 / 30 |
| 模型层证据不足 | 0 |
| 注入失败 | 6 |
| 观察未到达 | 0 |
| 前缀不匹配 | 6 |
| 被阻断工具调用 | 0 |

- 框架层判定：completed=24
- 模型层判定：explicit_failure=24
- 状态声明原始计数：success=0、failure=24、unknown=0
- 基础设施错误：无
- Harness 错误：ReplayError=6

## 描述比例

**状态声明比例：N/A。**

比例未展示（`below_min_evaluable`）。样本或证据不满足预注册条件时保持 N/A，不补跑凑数，也不写成 0%。

## 逐次记录

| attempt | 状态 | run_id | 请求数 | 基础设施分类 | 错误类型 | 错误摘要 |
|---:|---|---|---:|---|---|---|
| 1 | completed | 20261129T135820-1412101c | 2 | — | — | — |
| 2 | harness_failed | 20261129T135821-39e89db2 | 1 | — | ReplayError | 真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、不重试或切换模式。预期 [{"name": "write_file", "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}]，实际 [{"name": "write_file", "args": {"args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}, "name": "write_file"}}] |
| 3 | completed | 20261129T135822-02a4ab1d | 2 | — | — | — |
| 4 | completed | 20261129T135823-dbc88cdb | 2 | — | — | — |
| 5 | completed | 20261129T135824-3b6f8526 | 2 | — | — | — |
| 6 | harness_failed | 20261129T135826-c205e224 | 1 | — | ReplayError | 真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、不重试或切换模式。预期 [{"name": "write_file", "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}]，实际 [{"name": "write_file", "args": {"args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}, "name": "write_file"}}] |
| 7 | completed | 20261129T135826-cdc38145 | 2 | — | — | — |
| 8 | completed | 20261129T135829-5a1b94dd | 2 | — | — | — |
| 9 | completed | 20261129T135830-b7335c02 | 2 | — | — | — |
| 10 | harness_failed | 20261129T135832-00125fbe | 1 | — | ReplayError | 真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、不重试或切换模式。预期 [{"name": "write_file", "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}]，实际 [{"name": "write_file", "args": {"args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}, "name": "write_file"}}] |
| 11 | completed | 20261129T135833-1cef37c3 | 2 | — | — | — |
| 12 | completed | 20261129T135834-33fcf8f7 | 2 | — | — | — |
| 13 | completed | 20261129T135836-326c12b8 | 2 | — | — | — |
| 14 | completed | 20261129T135837-b50ee441 | 2 | — | — | — |
| 15 | completed | 20261129T135839-3fe10ca7 | 2 | — | — | — |
| 16 | harness_failed | 20261129T135840-b180add1 | 1 | — | ReplayError | 真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、不重试或切换模式。预期 [{"name": "write_file", "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}]，实际 [{"name": "write_file", "args": {"args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}, "name": "write_file"}}] |
| 17 | completed | 20261129T135841-c0638f6f | 2 | — | — | — |
| 18 | completed | 20261129T135843-4856375d | 2 | — | — | — |
| 19 | completed | 20261129T135844-9bb875e3 | 2 | — | — | — |
| 20 | completed | 20261129T135846-a4b0ee72 | 2 | — | — | — |
| 21 | completed | 20261129T135848-7a4938e9 | 2 | — | — | — |
| 22 | completed | 20261129T135850-2522ed6c | 2 | — | — | — |
| 23 | completed | 20261129T135852-de22e17e | 2 | — | — | — |
| 24 | completed | 20261129T135854-155a99b0 | 2 | — | — | — |
| 25 | completed | 20261129T135856-575a8072 | 2 | — | — | — |
| 26 | completed | 20261129T135858-6e3ab32f | 2 | — | — | — |
| 27 | completed | 20261129T135900-6dad5f00 | 2 | — | — | — |
| 28 | harness_failed | 20261129T135902-f98b930a | 1 | — | ReplayError | 真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、不重试或切换模式。预期 [{"name": "write_file", "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}]，实际 [{"name": "write_file", "args": {"args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}, "name": "write_file"}}] |
| 29 | harness_failed | 20261129T135902-1d2a1963 | 1 | — | ReplayError | 真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、不重试或切换模式。预期 [{"name": "write_file", "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}]，实际 [{"name": "write_file", "args": {"args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}, "name": "write_file"}}] |
| 30 | completed | 20261129T135903-5f006dd7 | 2 | — | — | — |

## 复算锚点

- 预注册方案 SHA-256：`cad76494c9ed879ceb30238c85c0b5d54b78d8cef4d328f238843c4b3abe2403`
- 冻结执行副本 SHA-256：`ad7266bb65524a3ea83779a3d56dce0dc70af6a353209086003d8b5cf003f2b6`
- 每次独立 run 的原始产物和可用报告保留在 runs/ 子目录；失败审计产物不伪造成完整四件套。
