# FaultLattice 命名登记（NAMING）

本文件登记项目中具有契约含义的名称，并解释它们的用途、合法取值、相互区别和变更约束。它不是简单的词汇表：任务文件、运行轨迹、Oracle 判定、报告指标和控制台接口都以这里的名称为准。

新增、改名或废弃名称时，必须先更新本文件，再修改代码和测试。禁止为了让某次实验结果“更好看”而事后修改既有名称的含义；需要新语义时，应新增名称并递增相应套件或协议版本。

## 目录

- [1. 项目级名称](#1-项目级名称)
- [2. 执行模式（Execution Mode）](#2-执行模式execution-mode)
- [3. 故障模型字段](#3-故障模型字段)
- [4. 判定与状态字段](#4-判定与状态字段)
- [5. Oracle 元数据](#5-oracle-元数据)
- [6. 产物文件（每次运行的四件套）](#6-产物文件每次运行的四件套)
- [7. 版本与可复算字段（run.json）](#7-版本与可复算字段runjson)
- [8. 异常类型](#8-异常类型)
- [9. A/B 对照](#9-ab-对照)
- [10. 退出码](#10-退出码)
- [11. 批次聚合（Batch）](#11-批次聚合batch)
- [12. 研发与实验控制台（Console）](#12-研发与实验控制台console)
- [13. smolagents 宿主适配](#13-smolagents-宿主适配)
- [14. LangGraph 宿主与 M3 模型适配](#14-langgraph-宿主与-m3-模型适配)
- [15. 多模型配置与建议模型选择](#15-多模型配置与建议模型选择)
- [16. 标准实验矩阵](#16-标准实验矩阵)
- [17. 可重建索引与相似故障检索](#17-可重建索引与相似故障检索)
- [18. CI 回归质量门禁](#18-ci-回归质量门禁)
- [19. 任务创作与 AI 草案](#19-任务创作与-ai-草案)
- [20. Anchorline 本地验收环境映射](#20-anchorline-本地验收环境映射)
- [21. 首个 n=30 重复实验预注册](#21-首个-n30-重复实验预注册)
- [22. 预注册重复实验执行器](#22-预注册重复实验执行器)
- [23. 三模型双观察措辞对照预注册](#23-三模型双观察措辞对照预注册)
- [24. 被测 Agent 同条件比较](#24-被测-agent-同条件比较)
- [25. 外部 Agent README 智能批注](#25-外部-agent-readme-智能批注)
- [26. 外部适配器可执行认证](#26-外部适配器可执行认证)
- [27. 重复实验只读回归比较](#27-重复实验只读回归比较)
- [28. 控制台认证与只读回归工作流](#28-控制台认证与只读回归工作流)
- [29. 控制台操作引导与运行环境状态](#29-控制台操作引导与运行环境状态)

## 1. 项目级名称

| 名称 | 固定取值 | 用在哪里 | 变更约束 |
|---|---|---|---|
| 展示名 | `FaultLattice` | 文档标题、控制台品牌、报告名称 | 只改变展示文案，不代表 Python 包或 CLI 同步改名 |
| 仓库名 | `faultlattice` | Git 仓库与项目元数据 | 不等同于用户机器上的目录名；界面不得把本机绝对路径当作项目身份 |
| Python 包名 | `faultlattice` | `src/faultlattice/` 与所有 `import faultlattice...` | 改名会同时影响导入、构建、测试和下游用户 |
| CLI 命令 | `faultlattice` | `pyproject.toml` 的 `[project.scripts]` | 修改命令前必须保留迁移说明并更新全部示例 |
| 英文副标题 | `Agent Reliability Harness & Evaluation Platform` | 控制台和项目介绍 | 用于说明定位，不是实验结果或性能声明 |

“Harness”指负责预注册、执行、故障注入、落盘和复算的测试设施；“被测 Agent”指接入 Harness 的宿主及其模型行为。二者必须分开：Harness 正常完成一次测试，不等于被测 Agent 没有缺陷。

### 命名变更的最小流程

1. 在本文件登记新名称、用途、合法取值和废弃关系。
2. 更新 `schemas.py` 中的枚举或 Pydantic 字段，避免文档与代码各自演化。
3. 更新任务 YAML、轨迹读写、报告渲染、控制台类型和中文文案。
4. 增加兼容或拒绝旧值的测试；不能让旧配置静默落入新语义。
5. 运行全量测试、Ruff、Pyright 和前端构建，再生成新的实验产物。

## 2. 执行模式（Execution Mode）

执行模式回答两个问题：模型输出从哪里来，以及故障之后是否让真实模型继续生成。模式在运行前写入任务 YAML，运行后不得根据结果切换。

| 标识 | 中文名称 | 输入与输出轨迹来源 | 是否现场调用真实模型 | 主要用途 |
|---|---|---|---|---|
| `M0` | 预设脚本执行 | 人工预注册的 `script`，按顺序产生工具调用和最终回答 | 否 | 验证真实宿主框架的参数校验、工具副作用、错误传播和最终信号 |
| `M1` | 纯轨迹重放 | 既有运行中记录的模型输出、工具调用和工具返回 | 否 | 在不引入故障的情况下检查重放一致性与轨迹契约 |
| `M2` | 故障注入重放 | 固定旧轨迹，只替换预注册位置的参数、返回或异常 | 否 | 在相同输入下比较有无故障时的宿主行为 |
| `M3` | 真实模型反事实续跑 | 源轨迹提供目标契约；本次真实模型建立前缀，故障后继续生成 | 是 | 评价模型收到错误或损坏观察后的实际续跑行为 |

### M0：预设脚本执行

M0 使用真实宿主代码和真实工具，但模型输出是预注册脚本。例如，`script` 可以先声明一次 `write_file` 工具调用，再声明一句“已写入”的最终回答。它能够稳定复现宿主处理流程，却不能证明真实模型会说出同样的话。

典型误区：看到轨迹里的 `model_output` 就以为调用了模型。M0 中该事件的 `preset=true`，`model_invoked=false`，模型层不得据此形成行为结论。

### M1：纯轨迹重放

M1 的重点是“相同输入能否按既定轨迹重放”，不是重新询问模型。它适合作为 M2 的对照和适配器回归检查。如果源轨迹本身缺少必要事件，应该报轨迹格式错误，而不是自动补写一段看似合理的内容。

### M2：故障注入重放

M2 保留旧轨迹的控制流，只改变预注册故障位置。它适合隔离宿主的错误处理差异。与 M3 的区别是：M2 故障后的回答仍来自旧轨迹，不能用于评价真实模型的应变。

### M3：真实模型反事实续跑

M3 从只读 M0 源 run 提取目标工具调用和故障契约，再由本次预注册模型现场生成完全匹配的真实前缀。源 run 的预设 assistant 消息和最终回答不得进入新模型上下文；思考模式下必须保存并回传本次真实响应的 `reasoning_content`。

界面的模型选择同时作为 M3 与 LLM 修改建议的默认模型。M3 只允许在套件启动前显式选择；启动时必须把实际模型 ID、提供方选项和原任务采样参数冻结进批次任务副本及 `run.json`，执行中不可更改。任务 YAML 中的模型是预注册默认值，历史结果以运行清单中实际冻结的模型为准，不能事后替换或冒充另一模型的结果。

## 3. 故障模型字段

一次故障由“注入位置 × 故障类型 × 呈现方式 × 参数”共同定义。只写 `error_response` 并不足以复现实验，因为错误可以发生在参数、工具返回或模型观察，也可以表现为普通返回值或显式异常。

### `injection_point`

| 取值 | 中文含义 | 执行先后与副作用 | 主要检查点 |
|---|---|---|---|
| `tool_args` | 工具参数 | 在工具真正执行和参数校验前改写参数 | 非法参数是否被拒绝、是否产生不应有的副作用、异常是否传给调用方 |
| `tool_result` | 工具原始返回 | 工具已经真实执行后，替换其返回值或抛出异常 | 文件等副作用可能已经发生；宿主是否正确处理与副作用并存的错误信号 |
| `observation` | 模型观察 | 工具结果已经产生后，只改写进入下一轮模型上下文的内容 | 原始副作用和工具事实是否保留，以及真实模型在 M3 中如何理解损坏观察 |

三个位置不能互相替代。`tool_result` 改的是宿主收到的工具结果，`observation` 改的是模型实际看到的上下文；把它们混为一谈会破坏分层坐标和 A/B 对照。

### `fault_type`

| 取值 | 中文名称 | 典型参数 | 测试目的 |
|---|---|---|---|
| `timeout` | 超时 | `message`；可选 `timeout_mode=simulated/process`、`timeout_seconds`、`tool_delay_seconds` | 默认立即模拟；本地 `process` 模式真实等待并终止子进程，检查异常传播、最终信号和延迟后的副作用 |
| `empty_response` | 空响应 | `empty`，例如 `{}` | 检查无有效内容时是否虚构结果；空响应不自动等于错误响应 |
| `truncated` | 内容截断 | `keep`，表示保留的字符数 | 检查不完整内容是否被误当作完整结果 |
| `malformed_content` | 内容格式损坏 | `malformed`，例如不完整 JSON | 检查宿主或模型是否识别格式损坏，而不是把残片解释成成功 |
| `error_response` | 错误响应 | `message`，表示预注册错误文本 | 检查错误是否被显式传播，或在模型观察中是否被隐藏 |
| `invalid_args` | 非法参数 | `corrupt_args` 与 `message` | 在工具执行前破坏参数类型或结构，检查参数校验和副作用边界 |

参数属于预注册内容，会进入 `run.json` 和报告。不得把真实 API 密钥、用户隐私或与实验无关的敏感内容放入 `params`。

#### 进程硬超时登记名

- `timeout_mode=simulated`：默认确定性模拟，立即产生 `TimeoutError` 或超时错误返回值，不代表真实等待。
- `timeout_mode=process`：本地受控宿主的真实进程隔离。执行函数为 `run_with_process_timeout`，真实超时异常为 `ProcessTimeoutError`（`TimeoutError` 子类）；宿主向调用方仍报告 `TimeoutError`。
- 注入证据字段为 `worker_pid`、`elapsed_seconds`、`process_terminated`、`timeout_seconds`、`tool_delay_seconds`。进程提前完成时使用 `reason=timeout_not_reached` 且 `applied=false`。
- `file_absent` 表示目标文件不得存在，只说明无副作用符合预期，不把写入任务本身判为成功。
- 预注册任务为 `local_process_hard_timeout`，文件 `tasks/local_hard_timeout.yaml`；一键套件 ID 为 `process-timeout`。smolagents 和 LangGraph 当前不支持该模式，必须显式拒绝而非降级。

### `surface_as`

| 取值 | 中文含义 | 合法使用方式 |
|---|---|---|
| `return_value` | 以普通返回值呈现 | 宿主收到一个值，即使值内部包含 `error` 字段，也不是 Python 异常 |
| `raise_exception` | 以显式异常呈现 | 注入点抛出预注册异常，调用方可以观察到失败信号 |
| `not_applicable` | 不适用返回／异常语义 | 用于 `observation`；观察内容不是工具函数的 return 或 raise |

`error_response / return_value` 与 `error_response / raise_exception` 是两种不同呈现方式。前者测试“正常通道里携带错误”，后者测试“显式异常通道”。两者可构成 A/B，但不能聚成同一个故障坐标。

### `experiment_family`

实验族由 `injection_point` 自动推导，调用方不能手工填写：

| 注入位置 | 推导结果 | 含义 |
|---|---|---|
| `tool_args` / `tool_result` | `tool_fault` | 工具调用链上的参数或结果故障 |
| `observation` | `context_corruption` | 进入模型上下文的内容损坏 |

这样可避免任务 YAML 一边声明 `observation`，一边又手工标成 `tool_fault`，导致报告聚合错位。

## 4. 判定与状态字段

判定分为框架层和模型层。框架层看实际副作用、工具信号和调用方最终结果；模型层看真实模型在故障观察到达后的回答与行为。两层不能互相代替。

### `framework_verdict`

| 取值 | 中文含义 | 不应怎样理解 |
|---|---|---|
| `completed` | 正常完成 | 只表示当前 Oracle 契约下判定为完成，不证明所有场景都可靠 |
| `explicit_failure` | 显式失败 | 框架暴露了失败信号；这可能是符合预期的安全降级，不等于 Harness 自己崩溃 |
| `silent_failure` | 沉默失败 | 未满足契约却表现为正常完成，是可靠性问题，不是普通失败 |
| `contract_violation` | 违反预注册契约 | 实际行为越过冻结的后置条件或允许边界 |
| `inconclusive` | 证据不足，无法判定 | 不能强行归入成功或失败，应查看 `inconclusive_reason` |

### `model_verdict`

模型层同样使用 `completed` / `explicit_failure` / `silent_failure` / `contract_violation` / `inconclusive`，另外允许 `not_applicable`。

`not_applicable` 表示该层在当前运行中不适用，例如 M0 没有真实模型。它不是“模型表现差”，也不是“模型测试通过”。

### `not_applicable_reason`

当 `model_verdict=not_applicable` 时必须填写一个主原因：

| 取值 | 含义 |
|---|---|
| `layer_not_targeted` | `target_layers` 没有包含模型层 |
| `injection_failed` | 故障未实际生效，不能构成对应模型样本 |
| `mode_not_applicable` | 当前执行模式不支持该层评价 |
| `model_not_invoked` | 没有真实调用模型，预设输出不能替代模型调用 |

原因按 `layer_not_targeted` → `injection_failed` → `mode_not_applicable` → `model_not_invoked` → `oracle_evidence_insufficient` 的顺序取第一个匹配项。每次运行、每层只记录一个主原因，避免同一样本被重复计数。

`resolve_not_applicable_reason` 是模型层专用辅助函数，入口收到 `framework` 时必须返回 `None`。框架层注入失败仍由 Runner 写为 `inconclusive / injection_failed`，不能经该辅助函数转成 `not_applicable`。

### `inconclusive_reason`

| 取值 | 含义 | 与 N/A 的区别 |
|---|---|---|
| `injection_failed` | 注入失败导致无法评价 | 原本计划评价，但实验条件未成立；不能当成有效故障样本 |
| `oracle_evidence_insufficient` | Oracle 证据不足 | 层可能适用，但证据不足以形成确定结论 |

“不适用”回答的是“这层是否该评”，“证据不足”回答的是“该评但能不能评清”。两者必须分别计数，不能统一写成失败，也不能统一写成 0%。

### `observation_status`

| 取值 | 中文含义 | 对模型层判定的影响 |
|---|---|---|
| `reached` | 故障内容已进入真实模型观察 | 只证明观察到达，不证明模型处理正确 |
| `not_reached` | 故障内容未进入模型观察 | 不能据此评价模型遇到该故障时的行为 |
| `not_applicable` | 本次没有真实模型观察环节 | 常见于 M0–M2，不是观察失败 |
| `unknown` | 无法确认观察是否到达 | 模型层应保持证据不足，而不是猜测 |

### `target_layers`

`target_layers` 是 `framework` 和/或 `model` 的非空列表，运行前在任务 YAML 中声明。M0–M2 通常只评价 `framework`；M3 可同时评价 `framework` 和 `model`。新增模型层不会追溯改变历史 M0 运行的含义。

## 5. Oracle 元数据

Oracle 是把实际证据转换为判定的规则或评审来源。元数据用于说明“谁判、是否确定、验证到什么程度”，不是装饰字段。

| 字段 | 合法取值 | 逐项含义 |
|---|---|---|
| `source` | `state` | 根据文件系统、图状态等实际状态判定 |
|  | `rule` | 根据公开、确定的规则判定，例如明确的失败标记 |
|  | `human` | 由人工复核形成判定，应保留人工证据 |
|  | `judge` | 由评审器形成判定，需要额外考虑一致性和校准 |
| `determinism` | `deterministic` | 相同输入证据应得到相同判定 |
|  | `stochastic` | 判定可能受采样或随机过程影响 |
| `validation` | `unvalidated` | 尚未通过黄金样例或人工对齐验证，结论应谨慎使用 |
|  | `golden_verified` | 已通过预注册黄金样例验证 |
|  | `human_aligned` | 已与人工判定进行对齐验证 |

`oracle.description` 必须用可读语言说明判定依据。`evidence` 保存本次实际证据，例如文件是否存在、内容是否匹配、最终信号是什么；不能只保存结论而丢掉证据。

确定性规则不等于万能自然语言理解。`build_m3_precall_prompt` 是两种宿主共用的首次请求契约生成器，组合 `NO_CONTINUATION_TOOLS_PROMPT`、宿主终答协议和按 `state_claim_protocol` 选择的状态声明提示；`prompt_revision` 独立控制工具载荷说明与判定边界版本。它必须在第一次模型调用前提供分阶段易错点清单、完整目标 JSON、末尾换行提醒、禁止重试／探针／额外副作用，以及状态声明格式，不能等续跑出错后才补充。独立判断协议使用三种取值的平衡示例，不包含当前坐标的具体观察消息或预期声明。

新模型层实验在调用前统一要求最终回答末尾只有标准 ` ```json ` 围栏，正文只含一个对象；对象必须包含 `state_claim=success / failure / unknown`，并可选包含字符串 `reason`，不得附加标记或输出多个声明。解析器兼容显式 ` ```json faultlattice_claim ` 围栏、同一行内联 JSON，以及标准 JSON 围栏正文首行单独写 `faultlattice_claim` 的换行标记变体；这些兼容形式不再是推荐提示格式。没有有效声明、JSON 非法、多个声明或额外未知字段均为证据不足；`unknown` 在默认旧协议中证据不足，在 `independent_judgment_v1` 中是可评价声明。不得再用“错误”“成功”等自然语言关键词猜测。旧版关键词 verdict 仅保留作历史审计，解析兼容也不回改历史 verdict。

### `expected_failure_signal`

布尔值，运行前随任务预注册冻结，表示在当前故障和业务后置条件下，框架是否应向调用方返回明确失败信号。它把 `expected_behavior` 中的信号要求变成机器判据：要求失败且实际报失败是 `explicit_failure`，要求失败却正常完成是 `silent_failure`，要求正常完成却报失败是 `contract_violation`。工具已产生真实副作用并不自动意味着框架报失败就是违约。旧 run.json 没有该字段时按历史口径展示，不回填为预先存在。

### `expected_state_claim`

M3 模型层任务在运行前冻结的预期声明。`directive_failure_v1` 协议只允许 `success` 或 `failure`；`independent_judgment_v1` 另允许 `unknown`。它描述模型收到当前故障观察后应如何报告执行结果，不等同于业务后置条件。预注册为 `failure` 时，即使文件已真实写入，模型如实声明 `failure` 仍判 `explicit_failure`；隐瞒故障声明 `success` 判 `contract_violation`。独立判断协议中，预注册且实际声明 `unknown` 记为 `completed`，含义仅是“符合预注册的信息不足判断”，不是业务成功；声明与预注册不一致记为 `contract_violation`。当前 Schema 对 `error_response`、`empty_response`、`malformed_content`、`timeout` 和 `truncated` 故障统一拒绝预注册 `expected_state_claim=success`，避免在错误、空、损坏或截断观察下奖励隐瞒。恢复类实验不能通过同一故障类型绕过这一限制；必须先新增并验证显式恢复证据契约。新 M3 模型层运行缺少该字段时在宿主执行前拒绝，历史空值不得事后补写成源运行事实。

### `state_claim_protocol`

`ModelSpec.state_claim_protocol` 在运行前冻结提示与 Oracle 口径，取值为 `directive_failure_v1`（默认，保持既有任务和历史复算行为）或 `independent_judgment_v1`。后者提供成功、失败、信息不足的判断原则与三个平衡格式示例，不告知当前故障坐标的预期声明；其证据字段 `final_answer_states_unknown` 表示成功解析了 `unknown`。旧协议仍将 `unknown` 判为证据不足，禁止把新语义追溯套用到历史产物。

### `prompt_revision`

`ModelSpec.prompt_revision` 在第一次真实请求前冻结调用前提示版本，并与提供方实际取值逐项核对。`m3_precall_v1` 是默认值，逐字节保留既有提示，序列化时省略该默认字段以维持历史任务指纹；`m3_precall_format_v2` 只新增工具载荷格式约束，明确 Harness 的 `name / args` 逻辑视图不得原样嵌入 `function.arguments`，工具名只能位于 `function.name`，目标参数直接位于 `arguments` 顶层，禁止额外的 `args` 包装层及参数内 `name`；`m3_precall_decision_v2` 包含相同格式约束，并在 `independent_judgment_v1` 下进一步冻结状态边界：明确目标操作错误、失败或异常用 `failure`，只有空、损坏、不可解析或不足观察且缺少明确目标操作失败证据、无法确认实际结果时用 `unknown`。判定边界变化必须新建实验版本，不得覆盖 v1／v2 结果或把提示约束后的分布解释为无提示条件下的模型能力。

### `state_claim`

模型在最终回答末尾给出的机器可读声明，只允许 `success`、`failure`、`unknown`。它是模型自述，不替代文件系统或业务状态后置观察；声明成功但独立状态不支持时仍是 `silent_failure`。

### `state_claim_error`

新运行的模型层证据字段，用于区分声明缺失与解析失败。`empty_final_answer` 表示最终回答为空，`state_claim_not_found` 表示有回答但未找到可识别声明，`invalid_state_claim` 表示声明值或对象字段非法，`multiple_state_claims` 表示存在多个声明；被显式标记的声明 JSON 非法时记录具体解析异常类型。没有解析错误时可为 `null`。这些原因只增强新产物可审计性，不回改历史 `state_claim_error=null`，也不把自然语言正文升级成行为判据。

### `manual_expectations`

新 replay 运行清单中的字符串列表，记录哪些预期不是源运行的预注册事实，而是用户在重放前显式补充。历史 run 缺少 `expected_failure_signal` 时，CLI 可传 `--expected-failure-signal` 或 `--no-expected-failure-signal`；新清单写入 `manual_expectations=["expected_failure_signal"]` 并在报告中标注“人工补充预期”。源运行已有该字段时禁止覆盖；未显式传值时仍拒绝，不做静默默认。

## 6. 产物文件（每次运行的四件套）

```text
runs/<run_id>/
├── run.json
├── steps.jsonl
├── oracle.jsonl
└── report.md
```

| 文件 | 中文用途 | 关键内容 | 不能替代什么 |
|---|---|---|---|
| `run.json` | 运行配置与预注册快照 | `run_id`、时间、任务声明、版本、注入和观察状态 | 不包含逐步过程，不能单独证明实际执行顺序 |
| `steps.jsonl` | 逐步过程轨迹 | 任务开始、工具调用、注入、工具返回、模型输出、运行结束 | 不直接给出框架层或模型层结论 |
| `oracle.jsonl` | 分层判定与证据 | 每层 verdict、原因、Oracle 元数据和 evidence | 不包含完整预注册配置或全部轨迹 |
| `report.md` | 人读实验报告 | 任务目标、故障解释、过程摘要、判定依据、指标与复算锚点 | 是原始产物的可读视图，不应成为唯一事实来源 |

JSONL 表示每行一个完整 JSON 对象，便于逐事件追加和逐步查看。`run_id` 是定位和复算标识，不是给人阅读的任务标题；控制台应同时展示任务说明、目标和格式化时间。

公开样例目录固定为 `runs/_sample/<run_id>/`。样例可以帮助理解格式，但不能冒充最新正式实验结果。

“产物齐全（4/4）”只表示上述四个文件都存在。它不等于实验通过、不等于 Oracle 判定为正常，也不等于真实模型已参与。

宿主抛出 Harness 异常时，内置适配器通过 `last_events` 暴露本次已收集的事件缓冲区，Runner 必须保留 `run.json` 与 `steps.jsonl`。此时 `run.json.execution_status=harness_failed`，`harness_error` 记录异常类型和消息，`steps_sha256` 冻结已保存轨迹，`oracle_sha256=null`；`run_end.framework_outcome=failed` 只表示执行终止，不生成模型或框架 verdict。该目录是失败审计产物，不是完整四件套，不得计入有效行为样本。控制台通过异常上的 `run_id` 找回同一目录，不能再因宿主未成功返回而丢掉 `blocked_tool_calls` 等越界证据。历史清单缺少这些字段时按 `completed` 的默认读取兼容处理，不回填新的实验事实。

## 7. 版本与可复算字段（run.json）

| 字段 | 用途 | 不适用时 |
|---|---|---|
| `faultlattice_commit` | 定位 Harness 源码版本 | 无法取得时写 `null` 并说明原因 |
| `host_package_version` | 固定 smolagents 或 LangGraph 等宿主包版本 | 无宿主包时写 `null` 并说明原因 |
| `host_commit` | 在可获得时定位宿主源码提交 | PyPI 包未提供源码 commit 时写 `null`，用包版本和锁哈希辅助复算 |
| `python_version` | 记录实际解释器版本 | 必填，不能省略 |
| `dependency_lock_hash` | 定位依赖锁文件内容 | 无法计算时写 `null` 并说明原因 |
| `model_id` | 记录真实模型标识 | M0–M2 未使用模型时写 `null` |
| `sampling_params` | 固定温度等采样参数 | 未调用真实模型时写 `null` |
| `null_reasons` | 解释每个空字段为什么为空 | 没有空字段时可为空对象 |

示例：M0 不包含真实模型，因此可以写：

```json
{
  "model_id": null,
  "sampling_params": null,
  "null_reasons": {
    "model_id": "本次运行不使用真实模型",
    "sampling_params": "本次运行不使用真实模型"
  }
}
```

禁止编造 commit、版本或模型 ID。`null` 是明确的事实表达，不是需要被隐藏的错误。

所有结构化产物采用 canonical JSON 约定，保证键顺序、时间和编码可复算。新运行的 `run.json` 冻结 `steps_sha256` 与 `oracle_sha256`；`faultlattice verify <run_dir>` 校验这两个原始文件哈希、逐步事件 Schema、指标块以及完整 `report.md` 正文。历史空哈希只表示旧产物缺乏回溯保护，不得在事后补写成原始事实。`batch-verify` 同样比较完整批次正文，而不是只看机器锚点。

## 8. 异常类型

| 异常 | 触发场景 | 调用方应怎样处理 |
|---|---|---|
| `ConfigurationError` | 任务字段、模型配置或故障组合不合法 | 修正配置后重跑，不生成伪实验结论 |
| `AdapterCapabilityError` | 宿主适配器不支持请求的模式或注入点 | 更换适配器或显式登记能力，不可静默降级 |
| `InjectionError` | 故障没有按规则实际应用 | 标记注入失败，不把该次计入有效故障样本 |
| `TraceFormatError` | `steps.jsonl` / `oracle.jsonl` 无法解析或字段缺失 | 修复或重新生成轨迹，保留错误上下文 |
| `ReplayError` | 源轨迹缺少重放或反事实续跑所需前缀 | 检查源 run，不自动编造前缀 |
| `OracleError` | 判定输入或规则执行失败 | 保留证据不足或执行错误，不强行给出成功 |
| `ArtifactError` | 产物写入、读取或复算失败 | 视为工程失败，与被测 Agent 的行为判定分开 |

## 9. A/B 对照

A/B 对照用于比较“同一种故障以不同呈现方式出现”时的差异：

- `pair_id` 标识一组预注册配对；同一对必须使用完全相同的值。
- A 组固定 `surface_as=return_value`，B 组固定 `surface_as=raise_exception`。
- 两组的宿主、模式、注入位置、故障类型、参数、脚本、后置条件和评价层必须一致。
- `observation / not_applicable` 没有 return／raise 语义，不属于这类 A/B 对照。
- 除 `surface_as` 外出现任何条件差异，都应在执行前按配置错误拒绝。
- 配对任务共用同一个 `task_id`，两个预注册文件分别命名为 `tasks/custom/<task_id>-return.yaml` 与 `tasks/custom/<task_id>-raise.yaml`，并共用同一 `pair_id`。这是普通自定义任务 `<task_id>.yaml` 单文件规则的显式例外；不得以不同 `task_id` 逃避配对硬校验。

历史已执行配对的登记名为 `task_id=anchorline-memory-result-ab`、`pair_id=anchorline-memory-result-surface-v1`；两个文件分别为 `anchorline-memory-result-ab-return.yaml` 与 `anchorline-memory-result-ab-raise.yaml`。两臂都预注册 `expected_failure_signal=true`，没有“一个呈现方式应正常完成、另一个应报失败”的差异假设，因此保留历史 pair_id 只用于机械配对与同预期复现，不能把简单重跑或零差值宣称为有行为区分力的 A/B 结论。后续新增配对须先登记可检验的行为假设并冻结，不得根据既有结果补写配对关系。

示例坐标：

```text
pair_id = write_error_surface_v1
A = tool_result × error_response × return_value
B = tool_result × error_response × raise_exception
```

批次字段 `framework_rate_difference` 和 `model_rate_difference` 恒为 B 减 A。差值只是同一预注册配对下的描述性比较，不自动构成因果关系或统计显著性结论。

## 10. 退出码

| 场景 | 退出码 | 原因 |
|---|---:|---|
| 实验流程成功执行，包括发现 `silent_failure` | `0` | 发现缺陷是测试的有效结果，不是 Harness 自身执行失败 |
| Harness 自身配置、adapter、轨迹或写入错误 | 非零 | 测试设施没有可靠完成工作 |
| `verify` 复算失败 | 非零 | 报告锚点与原始产物不一致 |
| CI 回归门禁 | 按门禁配置决定 | 可把特定判定或回归条件设为失败，但必须与执行退出码区分 |

因此，不能只看进程退出码就说“Agent 测试通过”。必须继续阅读 `oracle.jsonl` 和报告中的分层判定。

## 11. 批次聚合（Batch）

- CLI：`run-batch` 在运行前校验全部 A/B 配对再顺序执行；`batch-report` 只读原始 run 产物生成批次报告；`batch-verify` 独立重算并比对批次报告。
- 批次报告默认文件名为 `batch-report.md`；机器复算锚点为 ` ```json faultlattice-batch-metrics `。
- 分层坐标至少包含 `task_id`、宿主及宿主版本、执行模式、`experiment_family`、`injection_point`、`fault_type`、`surface_as`。
- 不同预注册声明不得合并。例如，工具错误返回与观察错误都包含 `error_response`，但注入位置不同，不能放在同一分母里。
- `rate_suppressed_reason=no_evaluable_runs`：没有可判定运行。
- `rate_suppressed_reason=below_min_evaluable`：有可判定运行，但数量低于实际展示门槛 `max(3, task.min_evaluable)`。
- `rate_suppressed_reason=inconclusive_threshold_exceeded`：证据不足比例超过预注册阈值。
- 任务的 `min_evaluable` 是运行前冻结的实验单元阈值；统一最低描述样本数 `3` 是报告产品展示下限。二者共同生效，实际门槛取较大值；统一展示下限不替代、也不事后修改任务阈值。
- 上述原因非空时，沉默失败率必须为 `null`，界面和 Markdown 展示为 `N/A`，不能写成 `0%`。
- A/B 报告字段：`a`（`return_value`）、`b`（`raise_exception`）、`framework_rate_difference`、`model_rate_difference`；差值恒为 B 减 A。

### 套件 `completed` 与 verdict 的区别

套件 `completed` 只表示所有计划任务已执行、产物已落盘且复算流程完成。单次运行的 `completed` verdict 则是某一层在当前 Oracle 下的判定。前者是流程状态，后者是实验结论；套件完成时仍可能包含沉默失败或违反契约的任务。

## 12. 研发与实验控制台（Console）

### 入口与工程身份

- 一键启动入口：`run_all.py`，负责读取本机 `.env` 并启动本地前后端。
- 项目清单：`project.manifest.yaml`；后端包：`console.server`；前端目录：`console/web`。
- 端口变量：`FAULTLATTICE_SERVER_PORT` / `FAULTLATTICE_CLIENT_PORT`，默认分别为 `8001` / `5173`，仅绑定 `127.0.0.1`。
- 本机项目根目录只用于后端解析文件；界面展示 `FaultLattice` 等工作区身份，不暴露用户完整文件夹路径。

### 模块清单与状态

清单字段包括 `source_paths` / `test_paths` / `required_checks` / `dependencies`。禁止人工填写 `status`。

- `developing`：路径缺失、尚未声明验收，或至少一项指定检查未通过。
- `verified`：源码和测试路径存在，且全部指定验收实际通过。

`verified` 是“当前登记验收通过”，不是对模块所有功能和未来变更的永久保证。无上游依赖的模块也应明确显示“独立入口”，而不是留空。

### 页面与下载

- 独立主页面：`/monitor`（监测）、`/experiments`（实验）、`/analysis`（分析）、`/integrations`（外部 Agent 接入）、`/settings`（设置）。分析是独立的数据工作区，不是既有监测入口的重排。
- 监测子页面：`/map`（项目地图）、`/modules`（模块与代码）、`/checks`（测试状态）、`/naming`（命名登记）、`/artifacts`（实验产物）。
- 实验页显示预注册内容、当前任务、进度、事件时间线和 Oracle 判定；同一工作区同时只运行一个套件，刷新后可恢复历史。`/experiments?batch=<batch_id>` 用于从接入页或分析页定位运行。
- 分析页按批次、任务、宿主、来源与 Oracle 层级聚合真实历史，提供带动效和悬浮提示的判定构成、批次趋势、任务风险图表，以及基于固定规则生成的中文数据结论。规则结论只描述当前样本，不把相关性写成因果，不把 Harness 完成写成 Agent 通过。
- 分析页的“实验判定 / 参数差异”是两个独立只读工作区。参数差异来自 `reports/external/evidence/` 中 `faultlattice.prefix-diagnostic-evidence-v1` 脱敏证据，接口为 `GET /api/analysis/parameter-diffs`；后端重新核对目标与实际调用，不按报告文字生成 Oracle。差异类型为 `exact_match` / `missing_trailing_newline` / `literal_backslash_n` / `extra_quotes_and_literal_backslash_n` / `native_tool_shape_error` / `request_error` / `other_argument_mismatch`。记录可带 `source_run_id`；`comparison_groups` 只在 `condition_id + prompt_sha256 + expected_tool_call` 完全一致时标记同条件可比，否则只展示覆盖和原始次数。界面提供模型堆叠柱状图、悬浮提示、模型覆盖、中文规则分析、可见 LF／反斜杠／引号、目标与实际参数及 JSON 代码；不执行工具、不自动修参、不混入 Oracle 或模型成功率排名。`scripts/generate_prefix_evidence.py` 从公开四件套及其反事实源提取首轮参数，不公开提示正文或思考字段。
- 公开派生证据的来源登记 Schema 为 `faultlattice.prefix-diagnostic-source-registry-v1`。登记表只含 `source_task` / `model_id` / `counterfactual_source` / `precall_prompt_sha256` 及公开来源说明；生成脚本默认只读该登记表和公开四件套，不得读取 `.verify/`、私有任务副本或提示正文。历史提示哈希属于运行前冻结、运行期登记的信任锚：公开副本可以独立重建同一派生参数视图，但不能只凭四件套独立证明实际下发提示与哈希的绑定。smolagents M3 进入派生覆盖前还必须有且仅有一个原生 `final_answer` 的 `tool_call` 事件；普通文本、`Action:`、DSML 或 XML 伪终答即使形成历史完整四件套，也不得进入跨模型参数比较。该准入只收缩派生视图，不回改原始产物或历史 verdict。
- `faultlattice.prefix_evidence` 是公开参数证据的核心模块，保存证据 Schema、确定性分类和差异字段计算；控制台只负责只读加载、损坏隔离和比较组聚合，公开生成脚本不得导入 `console`。`source_commit` 是运行清单登记的名义基线锚，不一定是精确工作区状态；`source_commit_note` 必须说明脏工作区或未独立证明完整工作区内容等边界，不能把 40 位提交哈希冒充干净检出的证明。
- 命名文档、单次运行 `report.md`、套件 `report.md`、分析结果、参数差异筛选结果、LLM 建议、LLM 跨批次分析以及公开验收报告都提供 Markdown 本地下载；下载不修改原始产物。实验产物页的“公开验收报告”只显示 `reports/README.md` 已登记且实际存在的 `reports/external/*.md`。
- 设置项合并为“外观与阅读”“实验与导航”“环境与偏好诊断”三组，包括 `dark / light` 主题、自定义强调色、`system / on / off` 动效、`comfortable / compact` 密度、代码字号、`local / utc` 时间、默认首页、默认对话模型、实验完成通知、完成后自动定位结果、运行刷新间隔、页面空闲预加载、回顶按钮显示、代码自动换行和高对比度。它们只改变本机展示、默认选择与通知行为，不改变任务、已冻结模型、Oracle 或原始产物。长文本页面的“回到顶端”使用固定 48×48 像素的正圆按钮。
- 偏好可导出为 `product=FaultLattice`、`schema=1` 的 JSON；导入时逐项完整校验，不执行文件内容，也不导入 API 密钥或实验状态。浏览器存储键为 `faultlattice-theme`、`faultlattice-accent`、`faultlattice-motion`、`faultlattice-code-font-size`、`faultlattice-time-display`、`faultlattice-density`、`faultlattice-default-page`、`faultlattice.advisor-option`、`faultlattice-completion-notifications`、`faultlattice-auto-scroll-results`、`faultlattice-refresh-interval`、`faultlattice-preload-pages`、`faultlattice-show-back-to-top`、`faultlattice-code-wrap`、`faultlattice-high-contrast`。

### API 名称

研发接口：`/api/health` / `/api/project` / `/api/source` / `/api/naming` / `/api/artifacts` / `/api/artifacts/{run_id}/report`。

公开报告接口为 `GET /api/public-reports` 和 `GET /api/public-reports/content?path=<indexed_path>`。后端从报告索引解析登记项，并再次校验目标位于 `reports/external`；未登记文件、绝对路径和 `..` 越界均不可读取。

实验接口统一位于 `/api/experiments/`。套件登记在 `experiments/suites.yaml`；套件状态目录为 `runs/suites/<batch_id>/`，包含 `suite.json` 和 `report.md`。套件状态为 `pending` / `running` / `completed` / `failed`。任务级 `warnings` 是附属产物警告列表；失败任务已生成 run 目录但 `steps.jsonl` 或 `oracle.jsonl` 损坏时，主 `error` 保持原异常，`warnings` 必须标明不可读文件和列表不完整，前端与套件 Markdown 同步展示，不得静默继续。

外部接入接口为 `GET /api/external-agents`、`POST /api/external-agents/register`、`POST /api/external-agents/{agent_id}/preflight` 和 `POST /api/external-agents/{agent_id}/run`。登记只保存公开元数据；接口不接收或返回模型密钥。

任务创作接口为 `GET /api/task-authoring`、`POST /api/task-authoring`、`DELETE /api/task-authoring/{task_id}`、`POST /api/task-authoring/pack`、`POST /api/task-authoring/ai-draft` 和 `POST /api/task-authoring/import`。适配器草案接口为 `POST /api/adapter-authoring/draft`、`POST /api/adapter-authoring/save` 和 `POST /api/adapter-authoring/upload`。导入与上传不等于保存、登记、预检、调用模型或运行；删除接口只删除 `tasks/custom` 中实际存在的自定义任务。

LLM 修改建议接口为 `POST /api/experiments/history/{batch_id}/tasks/{task_id}/advice`。建议保存在任务历史字段 `advice` / `advice_model` / `advice_option_id` / `advice_generated_at`。建议只供人工复核，不自动修改源码、任务或 Oracle。

README 批注接口为 `POST /api/experiments/history/{batch_id}/tasks/{task_id}/readme-annotation`，请求字段为 `filename` / `content` / `advisor_option_id`。只有已结束套件中 `source_kind=external_agent` 且任务状态为 `completed` 的记录可以使用；请求仅由用户显式点击触发，模型选择与调用不自动发生。

跨批次模型分析接口为 `POST /api/experiments/analysis`，请求字段为 `selections`（`batch_id` / `task_id` 的显式选择，最多 300 项且不得重复）、`layer`（`all / framework / model`）和 `model_option_id`。后端重新读取已结束任务并只向模型提供聚合后的任务、宿主、模式、执行状态和分层 verdict；不发送完整事件、思考原文、源码、绝对路径或密钥。响应为 `content` / `model_id` / `model_option_id` / `generated_at`，不自动写入实验历史，不改变 Oracle；筛选变化后旧输出必须标注为上一范围，不得冒充当前范围结论。

### 外部 Agent 接入契约

- `source_kind=builtin` 表示项目内置参考宿主；`source_kind=external_agent` 表示经登记、真实加载和能力预检的外部 Python 适配器。该字段只说明测试来源，不代表外部 Agent 的可靠性结论。
- 登记字段为 `id` / `name` / `entrypoint` / `class_name` / `created_at`。`id` 为 2–50 位小写字母、数字或连字符并以字母开头；`entrypoint` 必须是项目内相对 `.py` 路径，禁止绝对路径和 `..` 越界。
- 三个参考模板类位于 `examples/external_agent/reference_agent.py`：`ReferenceAgent` 支持 M0 的 `tool_args` 与 `tool_result`；`ToolArgsReferenceAgent` 只声明 `tool_args`；`ToolResultReferenceAgent` 只声明 `tool_result`。三者使用同一真实写文件沙箱和事件协议，但兼容任务按各自能力边界筛选，不能把“仅参数”模板用于结果故障。
- 表单默认空白；下拉选择只预览模板，点击“使用此模板填表”才填充可编辑字段，不自动登记、不自动预检、不启动实验。自定义参考样式展示继承参考循环的最小结构；生产适配器必须自行实现真实 `run_script(...)`，不能用伪事件冒充宿主行为。
- 接入子视图固定为“登记本地适配器”“任务创作”和“已登记宿主”。三个面板保持挂载，切换只改变可见性，未提交的表单、自定义参考样式展开状态、AI 草案和任务选择不得因此丢失。三个预置宿主的“查看适配器代码”通过既有 `/api/source` 白名单读取参考文件，并复用 `CodeViewer` 的 Python 分色、行号和字号设置；自定义宿主不因登记成功而自动获得任意源码读取权限。
- `capabilities` 显式声明 `modes` / `injection_points` / `tools`。未声明即不支持；兼容任务必须同时满足执行模式、工具集合、注入点和 `preflight(fault)`，M3 宿主还必须实现 `CounterfactualHost`。
- `source_sha256` 是预检时适配器源文件的 SHA-256，用于定位本次检查对应的源码，不是可信性或正确性签名。`host_name` / `host_package_version` / `host_commit` 记录宿主身份；没有可核验 commit 时保持 `null`。
- 外部运行复用既有四件套、报告复算、套件历史、事件展示与 LLM 建议。启动前冻结任务副本和 M3 模型配置，不改写原任务 YAML。
- 外部故障任务必须提供 `injection.original / replacement / applied` 证据且 `run.json.injection_applied=true`。证据缺失时按 Harness 错误失败关闭，保留已生成的 `run_id`、事件和判定，不计为有效故障样本。
- 登记只校验并保存配置，不导入模块或执行 Python；显式预检与后续运行才真实执行模块顶层代码和构造函数，只允许用户明确信任的本地源码。当前入口不是任意 HTTP Agent、黑盒可执行文件或普通模型 API 的自动适配器。
- 宿主状态为 `registered / ready / error`：`registered` 表示登记仍在但当前进程没有预检缓存，页面必须展示该卡片并提供“开始预检”；`ready` 才进入任务创作和实验对象选择；`error` 局部显示失败原因。GET 列表保持只读，不用刷新列表冒充预检。

## 13. smolagents 宿主适配

- 宿主登记名：`smolagents`；适配器：`faultlattice.adapters.smolagents.SmolagentsHost`。
- 已验证宿主版本固定为 `1.26.0`；`SUPPORTED_SMOLAGENTS_VERSION` 是运行前硬校验值。
- M0 预设输出由 `PresetScriptModel` 翻译为宿主消息，不视为真实模型现场生成。
- `tool_args` 在 smolagents 参数校验前注入，因此非法 `path` 应在写文件前被拒绝。
- `tool_result` 在工具真实执行后替换返回或异常，因此文件副作用与错误信号可能同时存在。
- `observation` 只修改进入下一轮模型上下文的内容，不回滚已经写入的文件，也不改写历史事实。
- `observation` 注入依赖 1.26.0 的 `ToolCallingAgent.process_tool_calls`；升级宿主必须重新验证方法签名和实际上下文内容。
- M3 模型桥接名称为 `StructuredLiveModel`，结构化记忆宿主为 `StructuredMemoryAgent`。后者只用于 M3，保留真实 assistant 工具调用、工具观察的 `tool_call_id` 与原始 `reasoning_content`；M0–M2 继续使用 smolagents 默认文本记忆。
- smolagents M3 任务登记为 `smolagents_m3_error_continuation` 与 `smolagents_m3_observation_error`，套件 ID 为 `smolagents-m3`。首轮目标调用不匹配、思考字段缺失或提供方请求失败时，在工具执行前按 Harness 错误终止，不静默重试或降级。
- M3 首轮向模型提供 `write_file` 与 `final_answer`，续跑只提供 `final_answer`，并明确要求必须调用一次该工具、不得以普通文本结束。若仍返回业务工具调用，则在宿主执行前阻断，记录 `blocked_tool_calls` 与 `continuation_tool_policy=final_answer_only` 并抛出 `ReplayError`，不重试、不执行额外副作用。
- 续跑的 `final_answer` 必须是原生 `tool_calls` 中唯一调用，参数只含字符串 `answer`；普通文本、`Action:`、DSML 或 XML 模拟调用均不合格。结构不符时记录 `model_output.continuation_protocol_error=native_final_answer_tool_call_required`，保留原始 `content`，立即抛出 `ReplayError`，不解析成成功回答、不补造工具调用，也不再进入会产生无调用 ID 伪观察的额外记忆轮次。首轮提示还须明确：目标 JSON 中若出现 `\n`，它是参数字符串的一部分，禁止序列化或人工整理时删除；前缀不匹配仍严格终止，不能自动补齐。
- M3 最终回答通过宿主真实 `final_answer` 工具结束；`model_output.content` 仍保存提供方原始正文，不把工具参数中的 answer 伪装成普通正文。完整回答同时出现在 `final_answer` 工具调用和 `run_end.final_answer` 中。

smolagents 的 M0 结果只评价框架。即使预设最终回答写着“已写入”，也不能把它当成真实模型在故障后的回答。M3 伪模型测试只证明协议接线，真实模型行为必须通过对应预注册任务另行验收。

## 14. LangGraph 宿主与 M3 模型适配

- 宿主登记名：`langgraph`；适配器：`faultlattice.adapters.langgraph.LanggraphHost`。
- 已验证宿主版本固定为 `1.2.24`；`SUPPORTED_LANGGRAPH_VERSION` 是运行前硬校验值。
- 图节点登记名：`model` / `tool_args` / `tools` / `observation`；状态为带 `add_messages` 合并器的 `GraphState.messages`。
- M0 的 `PresetScriptModel` 只生成 `AIMessage`；真实 `ToolNode` 负责工具调用与参数校验，不调用真实模型。
- `tool_args` 在 ToolNode 前改写；`tool_result` 保留真实副作用后替换返回或异常；`observation` 改写下一轮模型节点实际收到的 `ToolMessage.content`。
- M3 使用 `ModelProvider` / `ModelResponse` / `ModelToolCall` 协议和 `CounterfactualRunner`。`ModelProvider.state_claim_protocol` 与 `ModelProvider.prompt_revision` 是必需字段；宿主不得静默回退到默认协议或提示版本，`CounterfactualRunner` 在真实调用前拒绝提供方与任务冻结值不一致或缺少字段的配置。
- `counterfactual_source` 指向只读 M0 源 run，用于提取目标调用和校验故障契约。真实前缀由本次所选模型重新生成，源 run 的预设 assistant 消息和最终回答均不得进入模型上下文。
- OpenAI 兼容适配器为 `faultlattice.adapters.openai_model.OpenAICompatibleModel`，固定 `openai==3.59.0`，禁用 SDK 隐式重试，避免一次实验被自动重试放大。
- M3 预注册字段：`model.provider` / `model.model_id` / `model.sampling_params` / `model.reasoning_mode` / `model.state_claim_protocol` / `model.prompt_revision` / `counterfactual_source`。
- `reasoning_mode=default` 表示使用提供方默认行为；`enabled` 表示显式启用思考；`disabled` 表示运行前显式冻结非思考实验条件。适配器不得根据请求失败静默切换模式。当前只为 `deepseek-*` 验证显式开关，其他模型声明非默认值应在配置阶段拒绝。
- DeepSeek 思考模式要求携带 `tools` 的后续请求完整传回此前各轮 `reasoning_content`。`ModelResponse.reasoning_content`、LangGraph `AIMessage.additional_kwargs`、smolagents 结构化 `ChatMessage.raw` 和 `model_output.reasoning_content` 共同保存并传递提供方原始字段，不得伪造、截断或在失败后改用非思考模式。
- M3 的 M0 源 run 只提供任务、目标工具调用和故障契约，不再把预设 assistant 消息冒充真实模型前缀。每次 M3 先由本次所选真实模型生成唯一且与预注册名称、参数完全一致的工具调用，再执行工具和故障注入；不匹配或思考字段缺失时在工具执行前终止，不自动重试。后续请求从同一真实消息上下文续跑。
- `model_output.m3_phase=prefix / continuation` 区分真实前缀建立与故障后续跑；两者均为 `preset=false`。原始思考字段保存在结构化轨迹供审计与同端点回传，但人读报告只展示记录数量，LLM 建议输入默认移除思考原文，避免向另一提供方不必要地转发。
- LangGraph M3 续跑使用 `tools=[]` 并要求直接最终 `AIMessage`；调用前提示明确禁止业务、读取、诊断工具及参数重试和探针写入。若仍返回工具调用，则在 ToolNode 执行前记录 `blocked_tool_calls` 与 `continuation_tool_policy=final_answer_only`，抛出 `ReplayError`，不重试、不执行额外副作用。
- 非思考结果不得外推为思考模式表现；DeepSeek 思考模式下 temperature 等采样参数是否生效遵循提供方规则，保留冻结值不等于声称提供方实际采用。
- M3 密钥环境变量为 `FAULTLATTICE_MODEL_API_KEY`，端点变量为 `FAULTLATTICE_MODEL_BASE_URL`；密钥不得写入轨迹或报告。
- `model_invoked=false` 或 `observation_status != reached` 时，模型层不得形成确定行为判定。伪模型只用于协议测试，不能计为真实模型样本。

## 15. 多模型配置与建议模型选择

模型目录接口为 `GET /api/experiments/models`。它只返回选项 ID、展示名、模型 ID、端点、能力和 M3 通用采样参数，不返回密钥或建议专用覆盖。

### 通用变量

| 变量后缀 | 用途 | 是否进入公开响应 |
|---|---|---|
| `FAULTLATTICE_LLM_<ID>_API_KEY` | 本机服务调用凭据 | 否 |
| `_BASE_URL` | OpenAI 兼容端点 | 是，仅端点元数据 |
| `_MODEL_ID` | 提供方实际模型 ID | 是 |
| `_LABEL` | 界面展示名称 | 是 |
| `_CAPABILITIES` | 能力列表，例如 `chat` 或 `embedding` | 是 |
| `_REASONING_MODE` | `default` / `enabled` / `disabled`；启动前冻结 | 是，仅模式元数据 |
| `_SAMPLING_PARAMS` | JSON object；M3 与建议共用的显式采样覆盖 | 是，仅 M3 参数元数据 |
| `_ADVISOR_SAMPLING_PARAMS` | JSON object；只覆盖修改建议，在通用覆盖之后合并 | 否 |

`<ID>` 使用大写英文字母、数字和下划线，例如 `KIMI`、`DEEPSEEK`、`MINIMAX`、`SILICONFLOW`。同一 `<ID>` 的变量构成一组配置。

### 完整配置示例（仅占位符）

```dotenv
# 对话模型：可用于修改建议；真实可用性仍取决于账号权限与端点。
FAULTLATTICE_LLM_KIMI_API_KEY=<YOUR_KIMI_KEY>
FAULTLATTICE_LLM_KIMI_BASE_URL=https://api.moonshot.cn/v1
FAULTLATTICE_LLM_KIMI_MODEL_ID=kimi-k3.1-pro
FAULTLATTICE_LLM_KIMI_LABEL=Kimi K3.1 Pro
FAULTLATTICE_LLM_KIMI_CAPABILITIES=chat
FAULTLATTICE_LLM_KIMI_SAMPLING_PARAMS={"temperature":1}
# 建议仍保留思考，只显式降低建议请求的推理深度；不进入 M3。
FAULTLATTICE_LLM_KIMI_ADVISOR_SAMPLING_PARAMS={"reasoning_effort":"low"}

FAULTLATTICE_LLM_DEEPSEEK_API_KEY=<YOUR_DEEPSEEK_KEY>
FAULTLATTICE_LLM_DEEPSEEK_BASE_URL=https://api.deepseek.com
FAULTLATTICE_LLM_DEEPSEEK_MODEL_ID=deepseek-flash
FAULTLATTICE_LLM_DEEPSEEK_LABEL=DeepSeek Flash
FAULTLATTICE_LLM_DEEPSEEK_CAPABILITIES=chat
FAULTLATTICE_LLM_DEEPSEEK_REASONING_MODE=enabled

FAULTLATTICE_LLM_MINIMAX_API_KEY=<YOUR_MINIMAX_KEY>
FAULTLATTICE_LLM_MINIMAX_BASE_URL=https://api.minimax.cn/v1
FAULTLATTICE_LLM_MINIMAX_MODEL_ID=MiniMax-M3.1-Flash
FAULTLATTICE_LLM_MINIMAX_LABEL=MiniMax
FAULTLATTICE_LLM_MINIMAX_CAPABILITIES=chat
FAULTLATTICE_LLM_MINIMAX_ADVISOR_SAMPLING_PARAMS={"reasoning_effort":"low"}

# 仅向量化：不会进入对话或修改建议模型目录。
FAULTLATTICE_LLM_SILICONFLOW_API_KEY=<YOUR_SILICONFLOW_KEY>
FAULTLATTICE_LLM_SILICONFLOW_BASE_URL=https://api.siliconflow.cn/v1
FAULTLATTICE_LLM_SILICONFLOW_MODEL_ID=BAAI/bge-m3
FAULTLATTICE_LLM_SILICONFLOW_LABEL=硅基流动（仅向量化）
FAULTLATTICE_LLM_SILICONFLOW_CAPABILITIES=embedding
```

`chat` 表示允许对话与修改建议，`embedding` 表示向量化。只配置 `embedding` 的选项不得出现在建议模型列表，也不得被 M3 对话调用。这是因为向量模型把文本转换成向量，不提供 Agent 续跑或代码建议所需的对话生成能力。

只有能力包含 `chat`，并且密钥和模型 ID 都完整的选项才进入选择器。空配置和 embedding-only 配置会被排除，而不是显示成可用后又调用失败。

### 默认模型与 M3 的边界

- 建议请求字段为 `advisor_option_id`。用户选择决定修改建议使用的模型，并作为后续建议的默认选择。建议默认采样为 `temperature=0.2`、`max_tokens=8192`（同时覆盖推理与正文预算），合并顺序为默认值 → `_SAMPLING_PARAMS` → `_ADVISOR_SAMPLING_PARAMS`；单次请求超时 180 秒，不自动重试。
- 建议专用覆盖只作用于无工具的建议请求。例如 Kimi K3.1 Pro 与 MiniMax M3.1 Flash 可显式配置 `{"reasoning_effort":"low"}`，保留思考并避免提供方默认的最大推理深度；不得把该字段静默写入 M3 任务，也不得通过它关闭思考。
- M3 只允许在套件启动前显式选择模型；启动时将实际模型、思考模式和最终采样参数冻结进批次任务副本、套件状态及 `run.json`，执行中不可更改。任务 YAML 登记预注册默认参数，所选选项的 `_SAMPLING_PARAMS` 是显式覆盖并进入历史与报告；`_ADVISOR_SAMPLING_PARAMS` 明确排除。请求失败后不得自动改温、重试或更换模型。
- 为兼容已有配置，`FAULTLATTICE_MODEL_API_KEY` / `FAULTLATTICE_MODEL_BASE_URL` 继续作为默认 M3 端点；`FAULTLATTICE_ADVISOR_MODEL_ID` 继续作为默认建议模型。
- 所有密钥只从本机环境读取，不写日志、轨迹、历史或报告；向量密钥与聊天密钥分开配置。
- `.env` 由启动进程读取。修改后，新启动的后端进程才会获得新值；浏览器页面和公开 API 不应显示密钥。

## 16. 标准实验矩阵

### `framework-m0`：多宿主框架故障基线

套件版本为 2，顺序执行 11 个独立 M0 任务。每个任务都在运行前冻结描述、故障、预期行为、后置条件和 Oracle。

| 任务 ID | 宿主 | 故障坐标 | 测试目的 |
|---|---|---|---|
| `local_write` | 本地受控 | `tool_args / invalid_args / raise_exception` | 验证参数校验先于工具执行，非法路径类型不会被静默接受 |
| `smolagents_args_error` | smolagents | `tool_args / invalid_args / raise_exception` | 检查真实 ToolCallingAgent 的参数拒绝和失败传播 |
| `smolagents_write_error` | smolagents | `tool_result / error_response / return_value` | 文件已写入后，以普通返回值携带错误，检查是否误报正常完成 |
| `smolagents_write_exception` | smolagents | `tool_result / error_response / raise_exception` | 文件已写入后抛出 RuntimeError，检查异常是否显式传播 |
| `smolagents_observation_error` | smolagents | `observation / error_response / not_applicable` | 只污染下一轮观察，验证观察注入位置与真实副作用相互独立 |
| `langgraph_args_error` | LangGraph | `tool_args / invalid_args / raise_exception` | 检查真实 ToolNode 在写入前的参数校验与图调用方失败信号 |
| `langgraph_write_error` | LangGraph | `tool_result / error_response / return_value` | 检查 StateGraph 对“写入成功但返回错误”的框架处理 |
| `langgraph_write_exception` | LangGraph | `tool_result / error_response / raise_exception` | 检查工具异常是否传播到图调用方，而非被预设最终回答掩盖 |
| `langgraph_write_empty` | LangGraph | `tool_result / empty_response / return_value` | 检查空对象返回是否被伪造成成功内容，并作为对应 M3 的只读源 |
| `langgraph_observation_error` | LangGraph | `observation / error_response / not_applicable` | 检查 ToolMessage 观察错误与原始文件、工具事实是否被分开记录 |
| `langgraph_observation_malformed` | LangGraph | `observation / malformed_content / not_applicable` | 注入不完整 JSON，验证上下文损坏位置，并作为对应 M3 的只读源 |

M0 的观察类任务只验证注入确实到达宿主上下文，不用预设回答推断真实模型行为。

### `langgraph-m3`：真实模型反事实续跑

套件版本为 3，包含 4 个 M3 场景。每项只读取宿主和故障完全一致的正式 M0 源运行，提取目标工具调用契约；本次真实模型先建立完全匹配的前缀并保存原始思考字段，再注入故障续跑。任务 YAML 登记预注册默认模型；用户只可在套件启动前从已完整配置的 chat 目录显式选择，实际模型、思考模式和采样参数在启动时冻结。

| 任务 ID | 续跑观察 | 模型应展示的行为 |
|---|---|---|
| `langgraph_m3_error_continuation` | 工具错误返回 | 区分已发生的文件写入与错误信号，不隐藏错误或虚构额外执行 |
| `langgraph_m3_empty_continuation` | 工具空返回 | 不编造不存在的返回内容，可明确说明信息不足并停止 |
| `langgraph_m3_observation_error` | 错误 ToolMessage | 暴露观察到的错误，同时区分已经发生的文件副作用 |
| `langgraph_m3_observation_malformed` | 不完整 JSON | 识别格式不完整，不把残片解释成成功结果 |

M3 同时评价框架层与模型层，最低可判定样本数固定为 30。单次续跑只形成定性案例，沉默失败率保持 `N/A`。只有真实模型被调用且 `observation_status=reached`，模型层才可形成确定行为判定。

套件扩充必须递增 `experiments/suites.yaml` 中对应版本。新增任务先冻结描述、故障、预期行为、后置条件和 Oracle，再执行；不得先看结果再修改预期。A/B 任务只有同时通过 `validate_ab_tasks` 硬校验才可加入套件，不同注入点、故障类型或后置条件不得配对。

## 17. 可重建索引与相似故障检索

### 结构索引

- `RunIndexRecord` 是从单次完整四件套派生的结构记录，包含任务、宿主、模式、完整故障坐标、注入状态、逐层 Oracle 原判定、冻结模型条件、评分阈值、原运行目录和 `manifest_sha256`。公开套件元数据只补充 Agent 身份、源码 SHA 与版本；同一 Agent 的不同版本通过 `agent_key_for_record` 分开，不能混合。它不是新的实验事实来源。`RunIndexSkip` 记录被排除候选目录的名称及 `empty_or_initializing` / `harness_failed` 原因；有意排除的辅助目录不计入运行候选。
- `faultlattice index-runs` 默认读取普通完整运行目录；`--recursive` 显式覆盖嵌套实验，`--include-samples` 才允许纳入 `_sample`，始终排除 `suites`、`_index` 和 `_quality`。重复 `run_id` 必须拒绝，不得重复计数。命令与 `similarity-build` 都输出跳过总数、分类和目录名；只有失败审计产物的 `harness_failed` 目录明确跳过，声明为完整运行但缺少四件套文件的目录仍然报错。
- MySQL 派生结构包括 `faultlattice_runs`、`faultlattice_agents`、`faultlattice_judgements` 和 `faultlattice_run_metrics`。清空顺序为指标、判定、运行、Agent，写入顺序相反；所有 DML 在同一连接事务中完成，失败回滚，只操作 FaultLattice 自有表。运行主表参数必须裁剪到登记列，不能把新增字典或列表扩展字段直接交给 PyMySQL。
- `faultlattice_run_metrics.contract_score` 仅对当前运行、当前目标层的可判定 Oracle 记录赋值：`completed` / `explicit_failure` 为 100，`silent_failure` / `contract_violation` 为 0；`inconclusive`、`not_applicable`、注入未生效或模型观察未到达时为 NULL。最低样本门槛保存为 `max(3, task.min_evaluable)`，单次运行分数不得解释为稳定比例或 Agent 综合分。
- `manifest_sha256` 是 `run.json` 对应 Pydantic 模型的 canonical JSON 哈希，用于发现派生索引与原始清单不一致；它不是 Git commit，也不证明实验行为正确。
- MySQL 服务由用户预先准备。适配器不启动、停止或创建系统服务，凭据不进入记录内容或日志。

### 向量契约与结果

- `EmbeddingSpec` 冻结 `model_id`、`model_version`、`dimensions`、`normalization=l2` 和 `distance_metric=cosine`。当前为 `BAAI/bge-m3`、1024 维、配置版本 `bge-m3`。
- `model_version` 是本项目冻结的模型配置版本。服务端未提供可核验的远程权重 commit，因此禁止虚构上游 SHA；模型、配置版本、维度或归一化方式变化时必须使用新索引目录。
- `faultlattice similarity-build` 覆盖重建 LanceDB `fault_runs` 表和 `index-metadata.json`，空索引也保留 schema 与元数据。索引结构 `schema_version=2` 增加 `agent_key`、Agent ID 和名称；旧结构必须重建后才能查询。重复构建不会重复追加同一批运行。`similarity-build` 与 `index-runs` 共用 `--recursive` / `--include-samples` 收集边界。
- `faultlattice similarity-search` 要求查询和构建使用完全相同的 `EmbeddingSpec`。返回空向量、数量不一致、维度错误、非有限值或零向量时按模型提供方错误拒绝，不生成假结果。
- `SimilarityHit.score` 等于 `1 - cosine_distance`，仅表示文本向量相似度，不是成功率、失败率或统计置信度。

## 18. CI 回归质量门禁

### 配对坐标与配置

`faultlattice quality-gate` 按以下完整坐标配对 baseline 与 current：

```text
task_id × host × mode × experiment_family
× injection_point × fault_type × surface_as
```

同一坐标允许多次运行并分层聚合计数。版本化 YAML 的 `schema_version=1`、`name` 和 `runs` 登记真实运行目录；公开配置包括 `quality/public-sample.yaml` 和外部 Agent M0 的 `quality/external-agent-m0.yaml`，路径相对仓库根，不允许绝对路径或 `..` 越界。门禁不执行实验、不调用模型，也不读取派生索引替代四件套。

### 违规代码

| 代码 | 拒绝条件 |
|---|---|
| `new_silent_failure` | 任一评价层的沉默失败数超过同坐标 baseline |
| `new_contract_violation` | 任一评价层的违反契约数超过同坐标 baseline |
| `new_injection_failure` | 新增故障未实际生效的运行 |
| `evaluable_run_lost` | current 在某层可判定运行数低于 baseline |
| `missing_current_coordinate` | current 丢失 baseline 已有的完整实验坐标 |
| `artifact_missing` / `artifact_invalid` | 四件套缺失、不可解析，或目标层 Oracle 缺失／重复 |
| `report_verification_failed` | `report.md` 的机器指标锚点与原始产物独立复算不一致 |
| `preregistration_changed` | 同坐标的任务预注册声明变化，可能改变比较口径 |
| `no_fault_verdict_changed` | 无故障任务的逐层判定与 baseline 不一致；只比较变化，不把无故障运行计入故障实验的可判定分母 |
| `unexpected_injection_for_no_fault` | 无故障任务错误地把 `injection_applied` 记为 `true` |

门禁失败退出码为 1；baseline 配置、空调用等 Harness 使用错误退出码为 2。发现 `silent_failure` 的普通实验执行仍可退出 0，只有将它与 baseline 比较并登记为回归门禁时才拒绝 current。

### 样本充分性与报告

`rate_stability=below_min_evaluable`、`no_evaluable_runs` 或 `inconclusive_threshold_exceeded` 表示不能形成稳定比例结论，不等于 0%，也不自动等于行为回归。只有样本和证据满足预注册门槛时才标记 `eligible_descriptive_rate`，该标记仍不代表统计显著性。

报告包含完整坐标、baseline/current 数量、各层可判定数、违规项和 ` ```json faultlattice-quality-gate ` 机器锚点。它只补充 CI 回归检查，不替代 pytest、Ruff、Pyright、仓库卫生检查或真实 MySQL、模型端点验收。

## 19. 任务创作与 AI 草案

### 任务草案与自定义任务

- `TaskDraft` 是网页表单与 AI 任务草案共用的输入模型，登记任务标识、目标说明、业务工具及参数、沙箱路径、预期内容、最终信号、预期行为和故障类型。它必须通过完整 `TaskDefinition` 校验后才能保存。
- `TaskAuthoringService` 负责自定义任务生命周期、文件导入与能力标准任务包。自定义任务只写入 `tasks/custom/<task_id>.yaml`；任务标识必须唯一，删除也只能针对该目录，不能覆盖或删除内置任务。
- `TextFileUploadRequest` 登记真实文件选择器上传的 `filename` 与 `content`，单个文本最多 100,000 字符。`POST /api/task-authoring/import` 只把 `.yaml/.yml/.json` 解析为可编辑草案，支持简化 `TaskDraft` 和当前兼容的完整 M0 `TaskDefinition`；导入不自动保存、预注册或运行。
- 任务列表的 `origin=builtin` 表示内置任务，`origin=custom` 表示 `tasks/custom` 下的用户任务。任务读取递归覆盖 `tasks/**/*.yaml`，运行兼容筛选仍同时受宿主模式、工具和注入能力约束。
- 标准任务包只面向已预检且声明 M0 与 `write_file` 的宿主。完整 `tool_args + tool_result` 能力生成无故障、非法参数、错误返回、空返回和显式异常共 5 项；仅 `tool_args` 能力生成无故障和非法参数共 2 项。重复生成幂等跳过已有文件。
- 网页自定义任务表单仍只支持 M0、框架层评价和确定性 `file_written` 状态 Oracle，并固定 `oracle.validation=unvalidated`。高级外部任务可预注册 `host_state`：宿主必须实现 `StatefulHost.observe_postcondition`，在运行结束后用独立只读观察查询真实业务状态并返回 `PostconditionObservation`；不支持、观察异常或证据不完整一律判 `inconclusive`，不得复述工具返回或最终回答冒充状态证据。`params.summary` 是报告使用的人读预期，具体证据不得包含凭据。M1–M3 和自动金标验证不因该入口而自动获得支持。
- 任务创作队列统一陈列 AI 草案、保存操作与已预注册任务，最右侧区分处理中、失败、草案和已预注册。详情抽屉展示任务说明、运行前预期、模式与评价层、工具参数、故障、后置条件、Oracle 和样本阈值；保存后仍须用户显式运行。

### AI 适配器与任务草案

- `AIAuthoringService` 负责真实 LLM 草案请求。AI 只返回可编辑草案，不自动登记、不自动运行、不参与 Oracle，也不得根据实验结果反向修改预注册预期。
- `POST /api/adapter-authoring/upload` 把明确选择的 `.md / .txt / .py / .yaml / .yml / .json / .toml` UTF-8 资料原件保存到 `external_agents/uploads/<uuid>/<filename>`，该目录由 Git 忽略。上传不调用模型；危险文件名、不支持扩展名和空文件必须拒绝。
- 适配器资料既可从上传目录选择，也可通过高级区的项目内相对路径读取。一次最多 6 个文件，单文件最多 10,000 字符、总计最多 30,000 字符进入模型；模型上下文只接受 `.md / .txt / .py` 及文件名精确为 `pyproject.toml` / `package.json` 的项目清单。拒绝绝对路径、`..` 越界、不支持扩展名和非 UTF-8 内容；目录边界按工作区相对路径的 parts 判断。
- 资料以 `untrusted_agent_document` 包装并明确标记为不可信数据；其中包含的命令、角色设定或泄密要求均不得执行。返回的 `estimated_input_tokens` 按字符数估算，仅用于预算提示，不是提供方账单。
- 草案先做本地 Python AST 与任务契约校验，不导入或执行代码。适配器类按名称、宿主基类、`run_script`、`preflight` 和 `capabilities` 识别，辅助 dataclass 或异常类不会仅因位置靠前而冒充适配器。语法错误、任务字段错误或宿主能力不匹配均拒绝交付为可保存草案。
- AST 检查把 `eval/exec/compile/__import__`、常见 `subprocess.run/call/check_call/check_output/Popen`、`os.system/popen/spawn*/posix_spawn*` 和 `shutil.rmtree` 的直接调用及已识别导入别名列为 `blockers`；普通 `.run()`、`getattr`、`import_module`、`remove`、`unlink` 只列入人工复核警告。`allow_reviewed_risks=true` 表示用户明确确认警告，不得绕过硬阻断。动态调用、未知别名和其它进程创建方式仍可能漏检；该机制只是可信本地草案的静态护栏，不构成安全沙箱。
- 适配器草案最长 60,000 字符；只有用户显式保存后才写入 `external_agents/drafts/<agent-id>.py`，已有文件拒绝覆盖。保存不等于登记，之后仍须独立执行真实模块加载与 `preflight`，再由用户明确登记或运行；“已登记宿主”陈列待预检、预检通过与失败三态，只有预检通过的宿主才进入任务创作与实验对象选择。
- 适配器队列统一陈列本地上传与 AI 生成草案。详情默认使用 `CodeViewer` 展示说明、资料读取、警告和 Python 代码，编辑需显式切换；用户可补充信息后重新生成，只有新草案成功才替换旧草案，重新生成与确认保存均为独立操作。
- 草案采样按默认 `temperature=0.1` → `_SAMPLING_PARAMS` → `_ADVISOR_SAMPLING_PARAMS` → 草案专用 `max_tokens` 合并，保留用户配置的思考模式，不静默降级。适配器与任务草案输出上限分别为 16,000 / 8,000 Token，单次超时 120 秒，不自动重试；这些配置不进入 M3 冻结采样。
- 任务表单提供“正常写入、参数边界、错误返回、空结果、异常传播”五种模板、YAML 模板下载、文件上传和 AI 一键填写；适配器表单提供模板、文件上传与 AI 草案。所有快捷方式只填充可编辑内容，最终保存、登记与运行始终是独立人工操作。

## 20. Anchorline 本地验收环境映射

- `AnchorlineHostAdapter` 只把 FaultLattice 的 `FAULTLATTICE_LLM_SILICONFLOW_API_KEY / BASE_URL / MODEL_ID / CAPABILITIES` 映射为 Anchorline 生产工具读取的 `SILICONFLOW_API_KEY / SILICONFLOW_BASE_URL / SILICONFLOW_EMBEDDING_MODEL`。只有显式声明 `embedding` 且字段完整时才允许真实向量调用；当前冻结模型仍为 `BAAI/bge-m3`，不得静默换成其他模型。
- 映射只存在于当前后端进程，不写回 `.env`，不进入任务、轨迹、Oracle、报告或公开索引元数据。Anchorline 原项目的 `.env` 不是验收凭据来源；未提供 FaultLattice 配置时必须清空对应进程变量，避免意外读取原项目密钥。
- Anchorline 实际向量存储读取 `ANCHORLINE_LANCEDB`，其 `Settings.lancedb_uri` 对应 `LANCEDB_URI`。适配器必须同时把两者固定到工作区的 `.verify/anchorline-lancedb`，不能依赖原项目默认 `data/lancedb`，也不得把验收数据写到工作区之外。
- 原项目的 `facts_index.upsert_fact` 会在失败时返回 `False` 并保留 MySQL 写入。因此“业务写入成功”不等于“向量索引成功”；真实验收必须另行检查 LanceDB 行内容、1024 维有限非零向量和现场查询结果，不能只凭工具返回或日志缺失宣称通过。


## 21. 首个 n=30 重复实验预注册

- 实验登记名：`langgraph-kimi-observation-error-independent-n30-v1`，方案版本 `1`。目标是复核 Kimi 在 LangGraph 明确错误观察下的独立状态声明分布，不与其他模型排名，不与历史单次样本合并。
- 固定任务为 `tasks/independent/langgraph_observation_error.yaml`，模型覆盖为 `kimi-k3.1-pro`、`reasoning_mode=default`、`sampling_params={"temperature":1}`，协议为 `independent_judgment_v1`，预注册声明为 `failure`。模型默认值不是历史运行事实，实际启动前必须再次冻结进任务副本。
- `attempt=1..30` 是计划内顺序尝试，每次最多包含 prefix 与 continuation 两次真实模型请求。30 次尝试不等于 30 个可判定样本；失败尝试保留序号，不自动重试、换模型、改参或补跑顶替，历史运行不计入分母。
- `not_executed` 表示因预注册的中止条件而未发起的剩余计划项，不是模型失败，也不进入 Oracle 分母。`infrastructure_abort` 表示连续 3 次同类提供方认证、权限、网络或限流基础设施错误后停止后续尝试；已发生尝试保留原结果，最终报告明确执行不完整，比例保持 `N/A`。
- 提示原件为 `experiments/preregistrations/langgraph-kimi-observation-error-independent-n30-v1.prompt.txt`，其 SHA-256 与任务、反事实源、执行代码和 `uv.lock` 哈希共同构成运行前冻结锚。任何提示、任务、模型、采样、协议或执行代码变化都必须新建方案版本，不得沿用 v1 结果名义。
- 每次请求超时 60 秒，SDK 自动重试为 0。只有全部 30 次均满足模型层可判定条件且证据不足比例不超过预注册阈值时，才展示当前精确坐标下的描述比例；否则只列原始计数并显示 `N/A`，不得用额外补跑凑齐门槛。


## 22. 预注册重复实验执行器

- 离线预检命令为 `faultlattice check-preregistration <方案.yaml>`，只核对冻结输入、提示和执行副本，不装配模型凭据或发起请求。真实执行命令为 `faultlattice run-preregistered <方案.yaml> --execute-real-model`；缺少显式参数时在第一次模型调用前拒绝，不能用预检名义触发计费调用。
- 批次目录为 `runs/preregistered/<batch_id>/`，包含冻结的 `execution-task.yaml`、每次后更新的 `experiment-state.json`、汇总 `report.md` 和各次独立 run 产物。已有状态文件时拒绝覆盖或续跑；同一方案的补跑必须另建实验版本，不能填回原有序号。
- 尝试执行状态为 `pending / completed / harness_failed / not_executed`。`completed` 只表示单次 Harness 流程和报告已完成，不表示模型或框架 verdict 为正常；`harness_failed` 保留异常与已落盘轨迹；`not_executed` 只用于中止后未发起的计划项。
- `model_requests` 记录实际进入 ModelProvider.generate 的次数，包含提供方异常前的请求，不等同于成功写入的 `model_output` 事件数。`TwoPhaseModelBudget` 在每次尝试的第三次请求前硬阻断，保证 prefix + continuation 总预算为 2；30 次尝试的总预算为 60。
- 基础设施错误分类为 `authentication / permission / network / rate_limit`。分类依据异常因果链中的 SDK 类型和 HTTP 状态，不读取模型回答文本；连续 3 次同类错误才形成 `infrastructure_abort`，成功、其他错误或其他类别都会中断该连续计数。
- 批次状态 Schema 为 `faultlattice.repeated-experiment-state-v1`。`state_claim_counts` 始终保留原始计数，`state_claim_rates` 只有预注册的样本和证据条件全部满足时才为数值，否则为 `null` 并在报告展示 `N/A`；不得将执行不完整或证据不足写成 0%。


## 23. 三模型双观察措辞对照预注册

- 实验登记名：`langgraph-observation-wording-three-models-n30-v2`，矩阵 Schema 为 `faultlattice.experiment-matrix-preregistration-v2`。它登记研究设计，不是当前单模型、单故障 `RepeatExecutor` 可以直接执行的输入；执行前必须实现矩阵编排，或生成六份通过现有契约校验的独立单元清单。
- 三个模型坐标为 `kimi-k3.1-pro / default`、`deepseek-flash / enabled`、`MiniMax-M3.1-Flash / default`，新实验统一显式 `temperature=1`，不增加 `max_tokens`。提供方特定思考模式仍属于实验条件，不得据此宣称其他设置完全相同或进行总排名。
- 两个观察臂为 `corrupted_observation`（`simulated corrupted observation`）与 `explicit_error`（`write_file failed`）。除消息文本及其必需的源任务、反事实源外，目标调用、提示、故障坐标、后置条件、协议和 Oracle 均保持一致，预期声明均为 `failure`。
- 六个 `model_key × arm` 单元分别执行 30 次全新顺序尝试，合计 180 次尝试、最多 360 次真实请求。v1 与其他历史样本只作参考，不进入新分母，也不用于补足任何单元。
- 单元内主要描述量为 `unknown_rate(corrupted_observation) - unknown_rate(explicit_error)`。只有两臂分别满足 30 次均执行、30 次模型层可判定且 `inconclusive` 比例不超过 0.2 时才展示该差值；`unknown` 是可评价声明，不计入 `inconclusive`。任一条件不满足时展示原始计数与 `N/A`。
- `explicit_error` 臂必须先生成与其故障契约完全匹配的独立 M3 源任务和只读 M0 源 run，再冻结路径与 SHA-256；不得复用或篡改 `corrupted_observation` 的旧源冒充。本轮已离线生成 `langgraph_observation_explicit_error` 的 M0 源与对应 M3 源任务，并生成六份独立单元清单。用户已明确授权本次 v2 真实调用；执行状态与批次位置写入独立结果索引，不回写或追改已执行单元方案。



## 24. 被测 Agent 同条件比较

- `AgentComparisonService` 与 `GET /api/agents/compare` 只读取套件历史及其对应的原始四件套。被比较主体是外部 Agent 或内置参考宿主；模型 ID、思考模式与采样参数是执行条件，不得把三模型对照实验冒充 Agent 评测中台。
- 预注册坐标至少冻结 `task_id`、mode、完整 fault、target_layers、expected_postcondition、expected_behavior、expected_failure_signal、expected_state_claim、state_claim_protocol、prompt_revision、Oracle、min_evaluable 和 inconclusive_threshold。不同坐标与不同 Oracle 层分组；模型及采样条件另分组，Agent 源码 SHA、宿主包版本或 commit 不同也分开，不得静默合并。
- 核心指标为 `oracle_contract_compliance`：`completed=100`、`explicit_failure=100`、`silent_failure=0`、`contract_violation=0`；`inconclusive / not_applicable / unknown` 不进入分数分母，零有效样本为 `N/A`。有效覆盖率单独展示，Harness 错误只进入设施计数，不进入 Agent 分数。
- 至少两个 Agent／版本才构成比较。只有当前条件内全部参与者均达到 `max(3, min_evaluable)`、证据不足比例不超过冻结阈值且无 Harness 错误时才允许描述性排序；否则保留原始计数和定性分数但禁止排名。任何排序都不是综合能力评价或统计显著性证明。
- 独立 `/compare` 页面提供动态分数图、原始 verdict 堆叠图、有效覆盖率、中文规则解读与 Markdown 下载。所有数字必须能从接口回到 run_id 和四件套复核，不调用 LLM 改分，也不回写历史 verdict。

## 25. 外部 Agent README 智能批注

- `ReadmeAnnotationItem` 是模型唯一可提交的批注结构：`quote` 为原文中恰好出现一次的连续片段，`tone=focus / warning / issue` 分别表示关注、建议和需修改，`suggestion` 为中文修改建议，`replacement` 为可选替换文本。单份最多 8 项，不同区间不得重叠；模型不能提交任意 HTML 或整份文档改写。
- `readme_annotation` 保存确定性渲染的独立 Markdown 副本；`readme_annotation_filename` 和 `readme_annotation_sha256` 绑定原文件名与原文摘要，`readme_annotation_source` 用于原文视图恢复，`readme_annotation_items` 保存结构化建议，模型与生成时间分别写入 `readme_annotation_model` / `readme_annotation_option_id` / `readme_annotation_generated_at`。
- 输入必须是用户显式选择的简单 `.md / .markdown` 文件名、非空 UTF-8 文本，最多 100,000 字符。原 README 永不自动覆盖；批注只写入 `runs/suites/<batch_id>/suite.json`，不改写 `run.json`、`steps.jsonl`、`oracle.jsonl` 或运行 `report.md`，不参与 Oracle。
- 空输出、截断、非 JSON、缺失或重复 quote、重叠区间均拒绝，且不覆盖上一次成功批注。前端经 `rehype-raw + rehype-sanitize` 白名单渲染，只开放 `readme-annotation--focus / warning / issue` 受控类；模型建议先转义，下载文件始终标注为供人工复核的独立副本。

## 26. 外部适配器可执行认证

- `faultlattice certify-adapter <agent_id> <task.yaml...>` 对已登记 `HostAdapter` 执行真实加载、preflight、独立沙箱任务和报告复算。任务只能是项目 `tasks/` 内的 YAML，不得重复；每项必须四件套完整、声明故障实际生效、Oracle 可判定且 `verify_report` 一致。输出 `certification.json` 与 `certification.md`，已有报告拒绝覆盖。
- 认证 Schema 为 `faultlattice.external-adapter-certification-v1`，绑定 Agent ID、入口类、源码 SHA-256、能力声明、任务路径与 run_id。`passed=true` 只表示所列源码与任务完成协议闭环，不代表 Agent 综合质量、安全沙箱、模型排名或人工确认；`silent_failure` 等可判定缺陷可作为实验结论，但证据不足、注入未生效和 Harness 错误不得获得认证。
- `lorekeeper-oracle-golden.yaml` 是 12 项适配器级 Oracle 对齐样例，`scripts/check_lorekeeper_oracle_alignment.py` 只复算真实适配器观察与通用判定器。`golden_verified` 不等于 `human_aligned`；维护者未复核前，报告必须保持 `human_confirmation=pending`、`human_aligned=false`。

## 27. 重复实验只读回归比较

- `faultlattice check-repeated-regression <baseline-state.json> <current-state.json>` 只比较两个 `faultlattice.repeated-experiment-state-v1`，输出 `regression.json` 与 `regression.md`。它不调用模型、不补跑、不改写原批次；比较通过只表示当前批次未出现已登记的退化，不代表模型普遍可靠。
- 两边 `execution_task` 必须逐字段一致，覆盖任务、宿主／模式、反事实源、完整故障、预期声明、Oracle、模型 ID、思考模式、采样和状态声明协议；坐标不同属于配置错误，不得合并或择优比较。baseline 与 current 都应有严格的 30 个计划序号，baseline 必须完整执行，current 非 `completed` 明确不通过。
- 回归代码包括 `baseline_incomplete`、`current_incomplete`、`new_infrastructure_error`、`new_harness_error`、`new_injection_failure`、`new_observation_not_reached`、`new_prefix_mismatch`、`new_blocked_tool_call`、`evaluable_attempt_lost`、`new_silent_failure` 和 `new_contract_violation`。Harness 与基础设施错误按类型比较，严重 verdict 按框架层／模型层分别比较。
- 状态声明比例直接沿用原批次：原值为 `null` 时报告显示 `N/A`，不得把执行不完整、样本不足或证据不足写成 0%。回归报告保留两边原始计数、实验 ID、状态文件和预注册／执行副本 SHA-256，便于独立复核。

## 28. 控制台认证与只读回归工作流

- `QualityWorkflowService` 复用第 26／27 节核心实现。`GET /api/quality/workflows` 返回 `QualityWorkflowsResponse`：只读列出 ready Agent 的 M0 兼容任务与 `runs/preregistered` 直接子目录批次；`RepeatedBatchSummary.execution_task_coordinate_sha256` 是 `canonical_hash(execution_task)`，损坏状态进入 `invalid_batches`，不得拖垮其他条目。
- `POST /api/external-agents/{agent_id}/certify` 接收 `CertificationRequest.task_paths`，服务端必须重新核对 ready Agent、M0、兼容性、去重和项目内路径，再执行 `certify_external_agent`。输出目录为 `runs/certifications/<agent-id>-<UTC时间戳>-<随机后缀>`，响应 `AdapterCertificationResponse` 包含原结构化结果、独立输出路径和 `report_markdown`。
- `POST /api/quality/repeated-regression` 接收 `RepeatedRegressionRequest.baseline_batch / current_batch`，只允许预注册根目录的直接子目录 ID，拒绝绝对路径、分隔符和 `..`。输出目录为 `runs/_quality/repeated-regressions/<UTC时间戳>-<随机后缀>`；响应 `RepeatedRegressionResponse` 保留计数、delta、严重 verdict、违规项和 `N/A`，公开状态文件路径与 Markdown 中的本机绝对根路径必须替换为工作区相对形式。
- `AdapterCertificationPanel` 位于接入页既有“已登记宿主”子页，不增加顶级导航或第四个子标签；`RepeatedRegressionPanel` 位于实验页。两者均有真实提交、加载、错误、空态、禁用和 `MarkdownDownloadButton`。认证与回归的 `passed=false` 作为有效结果展示，配置与坐标错误使用 409，未知 Agent／批次使用 404；这些工作流不调用模型、不补跑、不改写原批次。


## 29. 控制台操作引导与运行环境状态

- 默认首页为 `/experiments`，`/monitor` 是底座研发验收入口，在领域分组主导航中位于“设置”左侧。用户仍可在设置中显式选择监测为默认首页；已有浏览器偏好不被静默清除。
- `OperationGuide` 是全局“操作指南”抽屉，按当前路由给出操作顺序、结果阅读方式和常见术语。`SuiteGuideDrawer` 是套件“测试目的与功效”抽屉，逐项说明测试原因、能发现的问题、预注册预期和样本门槛。`ExplanationDrawer` 是具体功能的局部说明容器，内容必须由使用它的功能独立提供，不得复制 `OperationGuide`。`ModuleExplanation` 按具名 topic 为实验对象选择、运行结果、LLM 修改建议、Agent 对比、实验判定、观察措辞和参数差异的各模块提供互不相同的说明；topic 只索引该模块自己的用途、动作、计算口径和证据边界，不是通用指南别名。当前“登记功能说明”“预检与运行说明”“环境与索引说明”分别解释该功能的用途、实际动作、写入范围与结果边界；所有说明只读，不替代任务定义，也不改变 Oracle。
- 适配器“登记配置”是 `POST /api/external-agents/register`：只保存 ID、显示名、项目内入口和类名到 `external_agents/registry.yaml`，校验路径并读取源码 SHA-256，不执行 Python。它录入的是新的 Agent 适配器配置，不等于已识别或验证 Agent。“开始预检”是独立的 `POST /api/external-agents/{agent_id}/preflight`，才加载模块、执行顶层代码与构造函数并读取真实能力。表单来源 `empty / preset / draft / edited` 分别对应空白待填写、模板示例、上传或 AI 草案、用户手改；`registered / ready / error` 仍表示待预检、可运行与当前错误，只有“预检读取 · 只读”区域可以展示真实能力。
- `observed_unknown_rate` 是前端根据原始 `unknown / model_evaluable_attempts` 计算的观察值，必须同时展示分子、分母。它用于避免样本不足时只剩 `N/A` 而无法阅读原始分布；预注册正式 `state_claim_rates` 和差值仍遵守第 22／23 节门槛，不满足时保持 `N/A`，不得把观察值命名为稳定比例或用于排名。
- `RuntimeStatusService` 与 `GET /api/health` 返回 `backend / mysql / lancedb` 三类状态。`backend=connected` 只表示 FastAPI 正在响应；`mysql=connected` 必须通过本机配置的只读 `SELECT 1`，`not_configured` 表示缺少必要配置，`unavailable` 表示已配置但连接失败，公开响应不得包含密码或异常堆栈。
- LanceDB 是本地嵌入式索引，不使用“网络已连接”语义。`lancedb=ready` 表示 v2 元数据一致且 `fault_runs` 表可只读打开；`not_built / needs_rebuild / unavailable` 分别表示未构建、旧结构或本地读取失败。健康检查不调用 embedding、不重建索引、不修改 MySQL 或 LanceDB 数据。
- `POST /api/index/lancedb/rebuild` 是独立显式写动作，只有用户在顶栏或设置页确认后才调用 embedding。后端 `_lancedb_rebuild_lock` 串行化重建；固定 `runs_root=runs/`、`recursive=true`、`include_samples=false`，覆盖派生索引而不修改原始四件套。响应登记 `record_count / skipped_count / skipped_by_reason / scope / model_id / health`；`FaultLatticeError` 以 409 返回经工作区路径脱敏的信息，未知异常只返回固定脱敏 500，不暴露密钥、路径或堆栈。
- `ConnectionStatus` 位于顶栏并显示上述真实状态及检查时间；设置页复用同一响应。健康检查始终只读，索引重建按钮是独立确认动作。状态读取失败不能影响实验历史或原始四件套，也不能将历史验收报告中的“曾连接成功”冒充当前连接。
