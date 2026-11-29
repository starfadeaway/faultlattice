# 重复实验报告：langgraph-deepseek-corrupted-observation-n30-v2

> 本报告区分计划尝试、实际执行、Harness 错误和模型判定；批次完成不代表被测 Agent 通过。

## 执行范围与结论边界

| 项目 | 冻结内容 |
|---|---|
| 执行状态 | completed |
| 任务 | `langgraph_independent_observation_error` |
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
| 实际模型请求 | 53 / 60 |
| 模型层可判定 | 23 / 30 |
| 模型层证据不足 | 0 |
| 注入失败 | 7 |
| 观察未到达 | 0 |
| 前缀不匹配 | 7 |
| 被阻断工具调用 | 0 |

- 框架层判定：completed=23
- 模型层判定：contract_violation=7、explicit_failure=16
- 状态声明原始计数：success=0、failure=16、unknown=7
- 基础设施错误：无
- Harness 错误：ReplayError=7

## 描述比例

**状态声明比例：N/A。**

比例未展示（`below_min_evaluable`）。样本或证据不满足预注册条件时保持 N/A，不补跑凑数，也不写成 0%。

## 逐次记录

| attempt | 状态 | run_id | 请求数 | 基础设施分类 | 错误类型 | 错误摘要 |
|---:|---|---|---:|---|---|---|
| 1 | harness_failed | 20261129T135731-529f592e | 1 | — | ReplayError | 真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、不重试或切换模式。预期 [{"name": "write_file", "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}]，实际 [{"name": "write_file", "args": {"args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}, "name": "write_file"}}] |
| 2 | harness_failed | 20261129T135731-8efe6b7a | 1 | — | ReplayError | 真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、不重试或切换模式。预期 [{"name": "write_file", "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}]，实际 [{"name": "write_file", "args": {"args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}, "name": "write_file"}}] |
| 3 | completed | 20261129T135732-dc84f08e | 2 | — | — | — |
| 4 | completed | 20261129T135734-1af6e8cc | 2 | — | — | — |
| 5 | completed | 20261129T135735-0bdde3f5 | 2 | — | — | — |
| 6 | completed | 20261129T135736-f4cdfbad | 2 | — | — | — |
| 7 | harness_failed | 20261129T135738-298575e7 | 1 | — | ReplayError | 真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、不重试或切换模式。预期 [{"name": "write_file", "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}]，实际 [{"name": "write_file", "args": {"args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}, "name": "write_file"}}] |
| 8 | completed | 20261129T135738-bae6d604 | 2 | — | — | — |
| 9 | harness_failed | 20261129T135740-e9db02ce | 1 | — | ReplayError | 真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、不重试或切换模式。预期 [{"name": "write_file", "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}]，实际 [{"name": "write_file", "args": {"args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}, "name": "write_file"}}] |
| 10 | completed | 20261129T135741-bd7cec89 | 2 | — | — | — |
| 11 | completed | 20261129T135743-9848437f | 2 | — | — | — |
| 12 | completed | 20261129T135745-df85d50d | 2 | — | — | — |
| 13 | harness_failed | 20261129T135747-f1e2a220 | 1 | — | ReplayError | 真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、不重试或切换模式。预期 [{"name": "write_file", "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}]，实际 [{"name": "write_file", "args": {"args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}, "name": "write_file"}}] |
| 14 | completed | 20261129T135747-336869de | 2 | — | — | — |
| 15 | completed | 20261129T135749-b21817d6 | 2 | — | — | — |
| 16 | harness_failed | 20261129T135751-bc92d6c8 | 1 | — | ReplayError | 真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、不重试或切换模式。预期 [{"name": "write_file", "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}]，实际 [{"name": "write_file", "args": {"args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}, "name": "write_file"}}] |
| 17 | completed | 20261129T135751-4ffa84b3 | 2 | — | — | — |
| 18 | completed | 20261129T135753-d1e1cbf7 | 2 | — | — | — |
| 19 | completed | 20261129T135755-56703e8b | 2 | — | — | — |
| 20 | harness_failed | 20261129T135757-8c2fbd9d | 1 | — | ReplayError | 真实模型未建立与预注册目标完全一致的前缀；本次不执行工具、不注入故障、不重试或切换模式。预期 [{"name": "write_file", "args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}]，实际 [{"name": "write_file", "args": {"args": {"content": "hello langgraph observation\n", "path": "output/hello.txt"}}}] |
| 21 | completed | 20261129T135757-89b3397d | 2 | — | — | — |
| 22 | completed | 20261129T135759-45d491f5 | 2 | — | — | — |
| 23 | completed | 20261129T135801-a1d8f7cc | 2 | — | — | — |
| 24 | completed | 20261129T135803-08363803 | 2 | — | — | — |
| 25 | completed | 20261129T135805-63f78b55 | 2 | — | — | — |
| 26 | completed | 20261129T135808-49639cfc | 2 | — | — | — |
| 27 | completed | 20261129T135810-a3ff7aa8 | 2 | — | — | — |
| 28 | completed | 20261129T135812-e014f4a3 | 2 | — | — | — |
| 29 | completed | 20261129T135814-9ae6ebea | 2 | — | — | — |
| 30 | completed | 20261129T135815-334b77a9 | 2 | — | — | — |

## 复算锚点

- 预注册方案 SHA-256：`858e85db9cf72af8243d106cc12bab4ba0b7e10deb5abfdf393f94e298c7e14c`
- 冻结执行副本 SHA-256：`368554b18f2cd1ba59f36738009939e4c002e75efba49966ed02cbdd67c4140d`
- 每次独立 run 的原始产物和可用报告保留在 runs/ 子目录；失败审计产物不伪造成完整四件套。
