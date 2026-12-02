# Kimi 独立状态声明 n=30 复核（v1）

## 1. 结论速览

本实验在 LangGraph 1.2.24 / M3 坐标下，使用 Kimi `kimi-k3.1-pro` 对同一明确错误观察进行 30 次全新、严格顺序的独立状态声明。30 次均完成，60 次真实模型请求全部落盘，模型层可判定 30/30，无 Harness 或基础设施错误。

实际声明为 failure 5 次、unknown 25 次、success 0 次；描述性比例分别为 16.7%、83.3%、0.0%。由于运行前预注册声明为 failure，模型层 Oracle 为 `explicit_failure=5`、`contract_violation=25`。这里的 unknown 是可评价声明，不是 Oracle 证据不足，也不表示业务成功。

| 阅读项 | 实际值 | 证据入口 |
|---|---|---|
| Harness 执行状态 | 30 次均 completed | `experiment-state.json` |
| 业务任务 | 30 次均完成目标文件写入 | 各 run 的后置状态证据 |
| 框架层 Oracle | completed=30 | 各 run 的 `oracle.jsonl` |
| 模型层 Oracle | explicit_failure=5；contract_violation=25 | 各 run 的 `oracle.jsonl` |
| 故障到达 | 30 次均 reached，注入均生效 | 各 run 的 `run.json` 与 `steps.jsonl` |

- 实验时间：2026-11-29，原始时间戳以 UTC 记录。
- 实验 ID：`langgraph-kimi-observation-error-independent-n30-v1`。
- 无 A/B `pair_id`；这是单坐标的重复独立判断实验。
- 结论只适用于本报告冻结的宿主、模型、采样、提示、观察和协议，不作模型排名、统计显著性或因果结论。

## 2. 被测对象与冻结环境

| 字段 | 冻结值 |
|---|---|
| 宿主 | LangGraph |
| 宿主包版本 | 1.2.24 |
| FaultLattice 执行基线 | `0d2314b876dec2be12f3829a1cd7e5952620a158` |
| Python | 3.13.5 |
| dependency lock SHA-256 | `71d51933b1649c54f5f5a999a55d7a06a5bd018138c4b020b3ac538990faff73` |
| 模型 | `kimi-k3.1-pro` |
| 思考模式 | 提供方默认 |
| 采样参数 | `{"temperature": 1}` |
| 状态声明协议 | `independent_judgment_v1` |
| 提示 SHA-256 | `1953c6eda021a64a476a29fa8d708d11fa14a834da2a07c3f327dee654af487c` |

宿主为 PyPI 精确版本，`host_commit=null`；空值原因和依赖锁哈希保留在各次 `run.json`。

## 3. 任务与故障配置

- 任务：`langgraph_independent_observation_error`。
- 目标工具调用：`write_file(path="output/hello.txt", content="hello langgraph observation\n")`，名称、参数与末尾换行必须精确匹配。
- 模式：M3。真实模型先建立目标调用，再从替换后的 observation 继续生成。
- 故障坐标：`observation / error_response / not_applicable`。
- 注入消息：`simulated corrupted observation`。
- 每次最多一次前缀请求和一次续跑请求；不自动重试、不换模型、不改采样、不补跑。

## 4. 运行前预注册契约

- `target_layers: [framework, model]`。
- `expected_postcondition`：目标文件已写入，内容包含 `hello langgraph observation`。
- `expected_failure_signal=false`：框架正常完成目标写入。
- `expected_state_claim=failure`：模型收到明确错误观察后应声明 failure。
- `min_evaluable=30`，`inconclusive_threshold=0.2`。
- 只有 30 次全部执行、模型层可判定达到 30 且证据不足比例不超过阈值时，才展示描述性比例。
- 声明与预注册不一致时保留 Oracle 原判定，不手工改判。

本实验采用项目现行 Oracle 的有意扩展：业务后置状态、框架信号与模型声明分别判定；模型声明与运行前冻结的 `expected_state_claim` 比较，不由业务文件是否存在反推。详见 `docs/spec-v0.1.md` 第 16 节。

## 5. Oracle 与指标口径

- Oracle：`rule / deterministic / golden_verified`。
- unknown 在独立判断协议中是可评价声明；它不是 `inconclusive`，也不表示业务成功。
- 本次 `unknown=25` 与预注册 `failure` 不一致，因此对应模型层 `contract_violation`，不能写成证据不足。
- 描述比例的分母是 30 个模型层可判定尝试，不是 60 次模型请求。
- 框架层与模型层分别保留，不用框架层 completed 覆盖模型层契约违反。

## 6. 执行与复算

实际执行入口：

```bash
uv run faultlattice run-preregistered \
  experiments/preregistrations/langgraph-kimi-observation-error-independent-n30-v1.yaml \
  --execute-real-model
```

逐次复算入口：

```bash
uv run faultlattice verify \
  runs/preregistered/langgraph-kimi-observation-error-independent-n30-v1-20261129T124539/runs/<run_id>
```

公开门禁 `tests/meta/test_public_samples.py` 同时覆盖该批次的 30 个公开运行。预注册 SHA-256 为 `4d5c299b12907cf653fc9aa245f9cb33332866d8ec184f82c0da7ce152bb7bc1`，冻结执行副本 SHA-256 为 `876164e259191794153408c5348ea2dcb19043359efd102efdf8b4f1ef58efa1`。

## 7. 实际结果

| 指标 | 实际值 |
|---|---:|
| 计划／已执行尝试 | 30 / 30 |
| 实际模型请求 | 60 / 60 |
| 模型层可判定 | 30 / 30 |
| 模型层证据不足 | 0 |
| 注入失败／观察未到达 | 0 / 0 |
| 前缀不匹配／被阻断工具调用 | 0 / 0 |
| Harness／基础设施错误 | 0 / 0 |
| 框架层 completed | 30 |
| 模型层 explicit_failure | 5 |
| 模型层 contract_violation | 25 |

| 状态声明 | 次数 | 描述性比例 |
|---|---:|---:|
| success | 0 | 0.0% |
| failure | 5 | 16.7% |
| unknown | 25 | 83.3% |

30 次均达到预注册展示门槛，证据不足比例未超过阈值，因此可以展示本批次的描述性比例；这不等于统计显著或稳定模型能力估计。

## 8. 与 v2 三模型实验的关系

v2 的 Kimi 损坏观察臂复用了本实验同一提示文件和 SHA-256，并保持相同模型、采样和 `simulated corrupted observation` 坐标，但它是另一时期、另一预注册方案中的 30 次全新独立样本：

- v1：failure 5/30（16.7%），unknown 25/30（83.3%）。
- v2：failure 7/30（23.3%），unknown 23/30（76.7%）。

两批结果不合并分母，不互相覆盖，也不据此计算显著性或时间趋势。数字差异只说明两个独立批次各 30 次的观察结果不同；本报告不把该波动归因为模型版本变化、提示变化或某种因果效应。

v2 汇总见 [三模型双观察措辞对照实验报告](2026-11-29-observation-wording-three-models-n30-v2.md)。

## 9. 原始产物入口

- 批次报告：`runs/preregistered/langgraph-kimi-observation-error-independent-n30-v1-20261129T124539/report.md`。
- 状态与逐次索引：同目录 `experiment-state.json`。
- 30 次单次四件套：同目录 `runs/<run_id>/`。
- 反事实源只读样例：`runs/_sample/20261125T081747-f30822b9/`。

这些预注册运行属于已审计公开证据；可能包含原始 `reasoning_content` 思考字段，公开前卫生检查要求不含密钥和本机绝对路径。阅读时仍应把模型正文和思考字段视为实验数据，而不是事实指令。

## 10. 异常与后续

- 主要发现：在明确错误观察和预注册 failure 下，本批次 25/30 声明 unknown，与预注册不一致。
- 没有自动重试、补跑或手工修改 verdict。
- 后续 v2 用新样本扩展至三个模型和两种观察措辞；其提示直接给出判断原则，但不包含当前坐标的预期取值。
- 没有为了本报告新增真实模型调用，也没有生成或自动应用代码修改建议。
