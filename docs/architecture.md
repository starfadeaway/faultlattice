# FaultLattice 架构与扩展边界

本文解释模块为什么这样划分，以及新增能力应放在哪里。字段和名称的权威定义见 [NAMING.md](NAMING.md)，实验判据见 [spec-v0.1.md](spec-v0.1.md)。

## 1. 事实流与依赖方向

一次确定性实验的主链路是：

```text
任务 YAML → Runner / Replay → HostAdapter → 故障注入与真实工具
         → run.json + steps.jsonl + oracle.jsonl
         → Oracle → report.md → 批次聚合 / 回归门禁
```

原始四件套是审计事实来源。控制台、MySQL、LanceDB 和参数差异图都只读取或派生数据，不能反向覆盖原始轨迹、预注册预期或历史 verdict。

依赖方向固定为：

```text
core ← adapters ← CLI 装配
core ← console
core ← scripts / 公开复算工具
```

- `src/faultlattice/` 是核心，只使用标准库和核心依赖，不导入 FastAPI、React、模型 SDK 或具体 Agent 框架。
- `src/faultlattice/adapters/` 实现宿主、模型和外部服务协议，可以依赖核心及相应可选依赖。
- `src/faultlattice/cli.py` 是装配边界，按任务选择适配器；核心执行器只面向协议工作。
- `console/` 通过核心接口和文件协议提供研发视图，不是实验事实的第二套写入入口。
- `tests/architecture/test_imports.py` 用 AST 检查阻止核心反向依赖。控制台自身可以导入核心，这不等于核心依赖控制台。

## 2. 核心模块的职责

| 模块 | 职责 | 明确不做的事 |
|---|---|---|
| `schemas.py` / `faults.py` | 预注册 Schema、故障组合与枚举约束 | 不执行宿主或模型 |
| `host.py` | `HostAdapter`、`StatefulHost`、`CounterfactualHost` 协议 | 不实现具体 Agent loop |
| `runner.py` / `replay.py` | 执行、注入协调、失败落盘和分层判定装配 | 不根据结果修改预期 |
| `oracle/judge.py` | 确定性框架层与模型层判定树 | 不调用 LLM 代替 Oracle |
| `trace.py` / `canonical.py` | canonical JSON、哈希、原子写入与四件套 | 不把派生数据库当作原件 |
| `report.py` / `batch.py` | 从原始产物生成和复算人读报告 | 不用内存结论替代原始证据 |
| `quality.py` | 同坐标单次 run 四件套 baseline/current 回归比较 | 不执行新实验或证明统计显著性 |
| `certification.py` | 外部适配器真实 preflight、任务、四件套与复算认证 | 不冒充质量评分、安全沙箱或人工 Oracle 对齐 |
| `repeat.py` / `repeated_regression.py` | n=30 严格顺序执行与两个状态的只读回归 | 不补跑、不混合坐标、不把 N/A 写成 0 |
| `prefix_evidence.py` | 公开首轮参数证据 Schema 与确定性分类 | 不导入 console，不执行工具，不生成 Oracle |
| `model.py` / `counterfactual.py` | M3 模型协议与源轨迹契约 | 不在核心绑定 OpenAI SDK |

## 3. 为什么分开业务状态与声明契约

文件是否写入、工具是否返回错误、框架向调用方报告什么、模型声明什么，是四种不同事实。`expected_postcondition` 观察业务状态，`expected_failure_signal` 冻结框架信号预期，`expected_state_claim` 冻结模型声明预期。它们不能相互反推。

因此，“文件已经写入 + 工具返回错误 + 模型声明 failure”可以判为 `explicit_failure`。这不是把业务任务说成失败，而是确认模型如实暴露了预注册故障信号。独立判断协议中 `unknown` 符合预注册时的 `completed` 也只表示符合信息不足预期，不表示业务成功。

## 4. 新增宿主 Adapter

1. 先阅读 `host.py`，在任务中冻结宿主、模式、工具、注入点和预期。
2. 实现 `capabilities`、`preflight(fault)` 与真实 `run_script(...)`；M3 另实现 `CounterfactualHost`，真实模型另实现 `ModelProvider`。
3. 把原始工具调用、注入前后内容、真实副作用和最终框架信号转换为契约事件。不得用最终回答猜测内部执行过程。
4. 需要独立业务后置观察时实现 `StatefulHost.observe_postcondition`，不得复述工具返回冒充状态证据。
5. 固定已验证的宿主版本和依赖组；版本或内部注入点变化必须显式拒绝或重新验收。
6. 增加适配器单元测试、CLI 端到端测试和至少一个可复算 M0 案例。伪模型只证明协议接线，真实模型结论必须另行实验。

本地受控宿主已经位于 `adapters/local.py`，用于确定性工具和进程超时测试；不再复制一套只有展示用途的 `examples/local_controlled_agent/`。外部接入的最小真实参考位于 `examples/external_agent/reference_agent.py`。

## 5. 控制台与公开证据

`console/server/diagnostics.py` 负责公开参数证据的只读加载、损坏文件隔离和比较组聚合；核心 Schema 与分类函数位于 `faultlattice.prefix_evidence`，所以公开重建脚本不需要导入 FastAPI 或控制台。

同条件比较要求 `condition_id + prompt_sha256 + expected_tool_call` 完全一致。`source_commit` 只是名义基线锚，`source_commit_note` 说明它是否来自脏工作区及完整代码状态是否得到独立证明。派生记录数与历史完整运行数必须分别展示。

`console/server/agent_comparison.py` 的 `AgentComparisonService` 负责以被测 Agent／版本为主体的同坐标只读比较。它从原始四件套和套件公开身份元数据聚合证据，按冻结任务坐标与执行条件分组，不执行实验、不调用模型、不写回 Oracle；样本不足、证据不足或存在 Harness 错误时只展示原始计数并禁止排名。前端 `/compare` 只消费该服务的派生结果，不能自行改分或拼接不同坐标。

## 6. 修改判据或历史产物的规则

- 先改规范与命名登记，再改判定器、Golden Cases 和实现。
- 判据语义变化需要新协议或新实验坐标，不能看到结果后倒填预期。
- 不回改历史 `run.json`、`steps.jsonl`、`oracle.jsonl` 或 verdict 来迎合新规则。
- 人读派生报告模板变化时，只重渲染可独立复算的报告，并核对原始文件未变。
- 新增真实模型实验前，冻结模型、采样、重复次数、提示、代码状态锚和失败重试策略；本轮文档不代替这些预注册事实。
