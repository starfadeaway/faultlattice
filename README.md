# FaultLattice

> Agent Reliability Harness & Evaluation Platform

FaultLattice 是一个 Agent 可靠性注入实验与评测工具：对宿主 Agent 框架执行受控故障注入、轨迹记录与重放，并用预注册的 Oracle 判定框架层与模型层行为，产出可复算的实验报告。

## 快速安装与运行

要求：Python >= 3.13、uv；研发视图还需要 Node.js 与 npm。

```bash
uv sync
uv run faultlattice --help
uv run pytest
```

依赖与环境统一由 uv 管理（`pyproject.toml` + `uv.lock`），不混用 venv+pip 工作流。

**文档与样例：** [核心规范](docs/spec-v0.1.md) · [命名登记](docs/NAMING.md) · [实验指南](docs/experiment-guide.md) · [开发与贡献](CONTRIBUTING.md) · [可复算 M0 四件套](runs/_sample/20261124T124335-94ebab0a)

当前已覆盖 M0–M3、两类真实宿主、双轨研发控制台和公开产物复算；小样本仍只作定性案例，不输出未达样本阈值的稳定比例，详见[当前限制](#当前限制)。

## 研发控制台

```bash
npm ci --prefix console/web
uv run python run_all.py
# 也可分别启动：--only server / --only client
# 自定义 FastAPI 端口：--port 8001；自定义 Vite 端口：--client-port 5173
```

打开 `http://127.0.0.1:5173/`。后端使用 reload，前端使用 Vite HMR；Ctrl+C 统一清理子进程。服务仅绑定回环地址，不对外开放。

### 第一次使用：从接入到报告

1. **先打开“操作指南”。** 新浏览器默认进入“实验”页，顶栏指南会按当前页面给出步骤、结果阅读方式和 M0–M3、Oracle、Harness、baseline／current、正式 `N/A` 等术语。它只解释操作，不改变实验条件。
2. **最快先跑内置参考宿主。** 在实验页保持“内置参考宿主与标准套件”，打开套件卡片的“测试目的与功效”，先读懂每项为什么测、能发现什么、运行前预期和样本门槛，再点击“一键运行套件”。M0 不调用真实模型；M3 才需要模型配置。
3. **接入自己的 Agent 时先登记、再预检。** 表单默认空白；选择模板只预览用途，点击“使用此模板填表”才写入示例，上传／AI 草案与手动修改都有独立来源标识。点击“登记适配器配置”只校验路径并写入 `external_agents/registry.yaml`，不执行 Python。这算录入了新的 Agent 适配器配置，但不等于已经识别、验证或接入了可运行 Agent。随后必须在“已登记宿主”显式点击“开始预检”，此时才执行模块顶层代码与构造函数，并以只读区域展示真实宿主名、版本、工具、执行模式和注入能力；不能使用不可信源码。
4. **生成任务不等于运行。** 在“接入 → 任务创作”选择已预检宿主。“能力标准任务包”按真实预检能力生成固定任务：完整注入能力为正常基线、非法参数、错误返回、空结果、工具异常 5 项，仅参数能力为基线与非法参数 2 项。它不是 AI 自动出题，只写入 `tasks/custom/*.yaml`，重复项跳过，不产生综合评分。也可上传 YAML／JSON 或让 AI 填写草案，保存前必须核对。
5. **在队列复核后显式运行。** 先在任务队列确认工具、参数、故障、文件证据和预期，再到“已登记宿主”选择兼容任务，或回实验页选择该 Agent 并启动。生成、保存、登记和运行始终是独立动作。
6. **按“轨迹 → 注入 → Oracle → 报告”读结果。** Harness 完成不等于 Agent 无缺陷；`silent_failure` 等是有效实验发现，设施或适配器异常才是 Harness 执行错误。套件报告、单次报告、分析和模型建议等 Markdown 均提供下载按钮；AI 建议与 README 批注不自动改源码或判定。
7. **需要对比时保持同条件。** “Agent 对比”的主体是被测 Agent／版本，模型只是冻结执行条件。先看样本覆盖与 Harness 错误，再看契约分数；条件不同或样本不足时不形成正式排名。“分析”页用于跨批次动态图表与中文规则结论。

主导航支持两种可切换形式：领域分组按“实验、Agent 对比、分析、接入、监测、设置”排列，新浏览器默认进入实验页；监测是底座代码与研发验收入口，包含项目地图、模块与源码、命名登记、真实测试状态和实验产物五个子页面，“模块已验证”等验收统计只出现在监测首页。独立页面则把上述常用功能和设置直接列入主导航，并隐藏重复的监测子页。已有浏览器中显式保存的默认首页不会被静默覆盖，仍可在设置中选择监测。实验区提供实验对象选择、预注册任务、一键套件、逐项测试目的抽屉、运行进度、事件时间线、Oracle 判定和历史恢复。分析页对真实历史做跨批次文本／对象／层级筛选，提供带动效、浮动反馈与悬浮明细的判定环图、批次风险趋势和任务风险图，并用固定规则输出中文数据结论。所选对话模型还可基于聚合证据生成跨批次分析；不发送完整轨迹、源码或密钥，筛选变化会标记旧结论的适用范围。页面可跳转原始批次，并分别下载完整分析与模型分析 Markdown；不会重新执行实验，也不把 Harness 完成解释为 Agent 无缺陷。顶部“查找功能”或 Ctrl／Cmd+K 可搜索并跳转到全部页面和接入动作。界面支持明暗主题、自定义强调色、代码语法高亮与逐文件中文说明；命名文档、单次实验报告和套件报告均可下载 Markdown。适配器登记、宿主预检／运行和环境／索引分别提供**本功能自己的说明抽屉**，解释用途、实际动作、写入范围与边界，不是全局操作指南的重复入口。实验执行页的对象与兼容任务选择、运行过程与结果、LLM 修改建议，Agent 对比的筛选、冻结坐标、契约评分、原始判定、透明评分表和中文解读，以及实验判定、三模型观察措辞、参数差异工作区的主要模块，也各自提供独立说明抽屉；内容具体解释该模块的操作、计算口径、N/A／样本门槛、下载范围和证据边界，不复用全局操作指南。`project.manifest.yaml` 只维护模块、路径、`required_checks` 与依赖；`developing / verified` 由实际验收结果自动推导。

设置页集中管理外观、动效、界面密度、代码字号、本地／UTC 时间、默认首页、导航形式、运行刷新间隔和环境诊断，并提供页面空闲预加载、回顶按钮、代码自动换行、高对比度及偏好 JSON 导出／校验导入。实验流程设置还包括默认对话模型（同时作为 M3 与建议生成的初始选择）、经浏览器授权的批次完成系统通知，以及启动后是否自动定位结果；通知只描述执行状态，不宣称 Agent 通过。导航与实验交互选择会持久化；旧版不含新增可选字段的偏好文件仍可导入。偏好仅保存在当前浏览器，恢复默认保留模型选择，不删除实验历史或适配器登记。

顶栏“环境状态”和设置页诊断共用 `GET /api/health` 的当前只读检查：后端只表示 FastAPI 正在响应；MySQL 只有实际 `SELECT 1` 成功才显示已连接，未配置与已配置但不可用分开显示；LanceDB 是本地嵌入式索引，区分未构建、旧结构需重建、v2 可只读打开与读取失败，不使用“网络已连接”语义。检查不调用 embedding、不重建索引、不修改数据库，也不返回密码或异常堆栈；历史验收中的“曾连接成功”不会冒充当前状态。只有用户在顶栏或设置页确认“构建／重建”后，系统才调用 `POST /api/index/lancedb/rebuild`；也可使用下文 `similarity-build --recursive` CLI。健康检查与索引重建是两个独立动作。

实验页先选择“内置参考宿主与标准套件”或当前预检通过的外部 Agent，再选择自动匹配的兼容任务并运行；M0 不调用真实模型，M3 才使用启动前选定的模型。历史结果可按对象、批次和任务筛选。实验页不会把 Harness 执行成功误写成被测 Agent 无缺陷：`silent_failure` 等判定是实验结果，配置或适配器异常才属于执行错误。套件定义位于 `experiments/suites.yaml`，状态与套件报告保存在 `runs/suites/<batch_id>/`。

“分析 → 观察措辞”同时区分预注册正式值与样本观察值。以 DeepSeek 当前数据为例，损坏观察臂有 `7 unknown / 23 可判定`，明确失败臂有 `0 unknown / 24 可判定`；页面可展示 `30.4%`、`0.0%` 与 `+30.4 个百分点`的样本观察值，并始终给出分子／分母。由于每臂正式比例要求 30 个可判定样本，正式比例与正式差值仍为 `N/A`，不会补成 0、改判历史结果或用于模型排名。

每个已完成任务可生成 LLM 修改建议。建议模型读取预注册契约、实际轨迹和 Oracle，输出问题证据、代码或提示词修改方向及回归测试；结果随套件历史保存并可下载 Markdown，不自动修改源码或判定。外部 Agent 任务还可由用户选择对应 README 并显式调用模型生成定位批注：模型只返回唯一原文定位、分类和修改建议，系统生成独立副本，在相应位置加粗、分类着色并附建议；支持原文／批注在线切换与 Markdown 下载。原件只读，模型 HTML 不直接执行，定位无效或生成失败不会覆盖旧批注，也不影响 Oracle。实验页的同一个模型选择同时作为 M3、建议与 README 批注的默认模型：M3 只允许启动前选择，启动时冻结实际模型 ID 和原任务采样参数，执行中不可更改。也可使用 `FAULTLATTICE_MODEL_API_KEY` / `FAULTLATTICE_MODEL_BASE_URL` 兼容端点与显式的 `FAULTLATTICE_ADVISOR_MODEL_ID`，避免意外调用。

## 外部 Agent 接入

“接入”页面向实现 `HostAdapter` 的本地 Python 宿主，不是普通聊天模型端点，也不是任意黑盒程序的自动包装器。参考适配器位于 `examples/external_agent/reference_agent.py`；`external_agents/registry.yaml` 当前登记五个实例，其中三个预置实例具有不同能力边界，另两个为已完成本机验收的外部项目快照。

接入页提供“完整参考循环”“参数边界”“工具结果”三种模板和“自定义适配器”参考样式。`ReferenceAgent` 支持 `tool_args` 与 `tool_result`；`ToolArgsReferenceAgent` 只支持参数注入；`ToolResultReferenceAgent` 只支持工具结果注入。表单默认空白，下拉选择只预览模板用途，点击“使用此模板填表”才写入可编辑示例，不会自动登记或启动实验；自定义样式使用统一的高亮代码块展示最小类结构，生产接入仍应实现自己的真实 `run_script(...)`。登记、任务创作与已登记宿主位于三个子页面，切换时保留未提交表单；三个预置宿主均可打开与模块页一致的 Python 分色、行号源码抽屉。

1. 直接选择上传明确信任的 `.py` 适配器，或把源码放入项目目录；实现 `capabilities`、`preflight(fault)` 与 `run_script(...)`，M3 还需要实现 `CounterfactualHost`。
2. 在草案队列查看代码、说明与警告并填写类名，确认保存草案后，再在登记表中核对项目内相对 `.py` 路径和可无参实例化的类名。点击“登记适配器配置”只保存配置、读取源码 SHA-256，不执行 Python；随后到“已登记宿主”显式点击“开始预检”，系统才真实加载模块，核对执行模式、注入点、工具能力和宿主版本。
3. 预检通过后，从实际兼容的预注册任务中选择测试；启动后复用同一后台执行、四件套、报告复算、历史恢复和 LLM 建议流程。

登记本身不执行代码；预检与运行会执行模块顶层代码和构造函数，因此只能接入可信源码。路径越界、能力不符或缺少 `injection.original / replacement / applied` 有效证据都会显式失败；故障任务没有真实注入证据时按 Harness 错误关闭，并保留已生成的轨迹，不计为有效故障样本。外部适配器仍需自行把宿主真实行为转换成契约事件，系统不会凭最终回答猜测内部执行过程。“已登记宿主”分别陈列待预检、预检通过与预检失败项；服务重启后登记项不会消失，可在待预检卡片上显式启动检查。只有当前预检通过的宿主才进入任务创作和实验对象选择。

`certify-adapter` 可在真实任务上进一步认证协议闭环，报告绑定源码 SHA-256，不代表综合质量或安全沙箱。LoreKeeper 另有 `quality/lorekeeper-oracle-golden.yaml` 的 12 项适配器级样例及对齐报告；当前只达到 `golden_verified`，人工确认仍为 `pending`，不能标记为 `human_aligned`。

### 任务创作与 AI 草案

- “按能力生成标准任务包”读取宿主真实预检结果，不是 AI 自动出题：完整参考宿主生成无故障基线、非法参数、错误返回、空结果和工具异常 5 项；只支持参数注入的宿主只生成基线与非法参数 2 项。它用于先回答正常调用、参数边界和工具异常下宿主是否遵守契约，不产生综合评分。任务只保存到 `tasks/custom/*.yaml`，重复生成跳过已有文件，不会自动执行；用户应在下方队列逐项核对，再到“已登记宿主”选择任务并显式运行。
- 任务文件通过真实文件选择器上传 `.yaml/.yml/.json`，也可下载 YAML 模板。导入只解析到可编辑表单，不自动保存或运行；支持简化 `TaskDraft` 与当前兼容的完整 M0 `TaskDefinition`。
- 自定义任务保存到 `tasks/custom/*.yaml`，来源标为 `custom`，并按执行模式、工具、注入点和 `preflight` 自动出现在所有兼容宿主下。当前只开放 M0 与确定性 `file_written` Oracle，`oracle.validation=unvalidated`；保存后仍需用户显式运行，删除任务不删除历史产物。
- 五种确定性模板和“AI 生成任务草案”都只填充可编辑表单。AI 返回的 JSON 必须先通过字段、路径和宿主能力校验，再经用户显式保存才会成为预注册任务；AI 不参与 Oracle，也不会根据实验结果反向修改预期。AI 草案、保存操作和已预注册任务进入同一任务队列，右侧显示加载、完成或失败状态，详情抽屉展示工具参数、故障、文件证据、Oracle 和样本阈值。
- “AI 适配器草案”既可直接选择上传 README、说明文档和源码，也可在高级区使用项目内路径。原件上传允许 `.md/.txt/.py/.yaml/.yml/.json/.toml` UTF-8 文件；真正发送给模型的上下文只接受 `.md/.txt/.py`，以及文件名精确为 `pyproject.toml` 或 `package.json` 的项目清单，其它配置即使已上传也不会进入模型。原件保存到已忽略提交的 `external_agents/uploads/<uuid>/`，上传本身不调用模型。单次生成最多使用 6 个文件，单文件 10,000 字符、总计 30,000 字符进入模型；界面列出实际读取量、截断状态和按字符估算的输入 Token，估算值不是提供方账单。
- 所有资料都放在不可信数据边界内，模型不执行其中的命令。返回 Python 只做 AST 语法、顶层适配器类和危险调用检查，辅助类不会因位置靠前而冒充适配器；信息不足必须保留 TODO。`eval/exec`、常见 subprocess／os 进程创建和 `shutil.rmtree` 的直接调用及已识别导入别名进入硬阻断；普通 `agent.run()`、`getattr`、`import_module` 等只作为人工复核警告，用户明确确认风险后才可保存。动态调用与未知别名仍可能漏检，这套检查不构成不可信代码安全沙箱。草案可下载，或显式保存到 `external_agents/drafts/<agent-id>.py`，已有文件拒绝覆盖。保存草案不等于登记；之后需在登记表核对并保存配置，再显式预检。登记不执行 Python，预检与运行才执行模块顶层代码和构造函数。
- 本地上传与 AI 生成共用适配器队列，详情默认使用带语言标识和行号的高亮代码块，编辑代码需显式切换。失败或信息不足时可补充说明后重新生成；只有新草案成功才替换旧草案，确认保存不会自动登记。
- 草案使用用户选定的 chat 模型，保留其思考模式，合并 `_ADVISOR_SAMPLING_PARAMS`，但不改动 M3 冻结采样。适配器与任务草案分别使用 16,000 / 8,000 的有限输出 Token 上限和 120 秒超时，不自动重试；空正文、语法错误或契约不符会明确失败，不伪造成功草案。

## smolagents 宿主与 M3

```bash
# 可选宿主依赖固定为 smolagents 1.26.0；核心和本地宿主不要求安装它。
uv sync --group smolagents --group models
uv run faultlattice run tasks/smolagents_write.yaml

# M3 由真实模型建立目标调用，再从工具错误或观察损坏后续跑。
uv run faultlattice run tasks/smolagents_m3.yaml
uv run faultlattice run tasks/smolagents_m3_observation_error.yaml
```

适配器使用真实 `ToolCallingAgent`，支持 M0–M2 的 `tool_args`、`tool_result` 与 `observation` 注入，以及 M3 的 `tool_result / observation` 续跑。M0 脚本只提供预设输出，不调用真实模型。M3 通过 `StructuredLiveModel` 连接所选 `ModelProvider`，通过 `StructuredMemoryAgent` 保留结构化工具调用 ID 和原始思考字段；最终回答仍由 smolagents 的 `final_answer` 工具结束。运行前会核对精确版本和上游注入点签名；版本或签名变化会显式失败。

## LangGraph 宿主与 M3

```bash
# 第二个异构宿主固定为 LangGraph 1.2.24，按需安装。
uv sync --group langgraph --group models
uv run faultlattice run tasks/langgraph_write.yaml

# M3 读取 M0 源轨迹中的目标契约，由真实模型建立前缀并续跑。
uv run faultlattice run tasks/langgraph_m3.yaml
```

适配器使用真实 `StateGraph + ToolNode`，支持 M0–M2 的三类注入与 M3 续跑。预设模型节点只生成 `AIMessage`；真实图路由、Pydantic 参数校验、工具执行和消息状态合并由 LangGraph / LangChain 完成。观察注入会改写下一轮模型节点实际收到的 `ToolMessage.content`，而非只修改日志。

两种宿主的 M3 源 run 均只读，只提供目标工具调用和故障契约。本次真实模型先生成名称、参数完全匹配的唯一调用，再执行工具与故障注入；DeepSeek 思考模式将原始 `reasoning_content` 写入真实宿主消息和结构化轨迹，并在后续工具请求中完整回传。前缀不匹配或思考字段缺失时在工具执行前终止，不自动重试、伪造或关闭思考。控制台在启动前冻结模型、思考模式和采样参数。M3 任务还必须预注册 `expected_state_claim`；提示词给出完整声明模板，Oracle 将唯一结构化声明与该预期比较，不再用业务文件状态反推模型应报成功还是失败。伪模型测试只证明协议接线，真实模型结果必须另行运行。

M3 的第一次模型请求就载入两种宿主共用的分阶段契约清单，而不是等续跑出错后才补充要求。清单逐项标出：首轮只能调用一次目标工具且不得提前终答；目标名称、路径、内容、空格和字符串末尾换行必须完全一致；禁止读取／诊断、同参或异参重试、探针文件及额外副作用；文件已写入不等于工具成功。状态声明同时给出标准 JSON 正确示例和围栏标记、多声明、非法 JSON 等错误示例。LangGraph 另明确续跑直接返回最终 `AIMessage`，smolagents 明确必须且只能调用一次 `final_answer`、不得以普通文本结束。

续跑时 LangGraph 不再提供工具，smolagents 只提供 `final_answer`。若模型仍返回被禁止的调用，适配器在宿主执行前阻断，记录 `blocked_tool_calls` 与 `continuation_tool_policy=final_answer_only`，不按成功处理也不自动重试；这是提示词之后的兜底防线，不是唯一约束。解析器兼容已有的显式围栏、内联和换行标记变体，但只影响未来运行，不回改历史 verdict。

## 当前已实现能力

- 核心 schema（Pydantic v2）：FaultSpec 合法组合校验、任务预注册、轨迹事件、Oracle 判定记录、run.json 运行清单；
- 故障模型：13 种合法组合（spec 第 3 节），非法组合直接报配置错误；
- Oracle 判定器：框架层按预注册 `expected_failure_signal` 判定，模型层按 `expected_state_claim` 与唯一结构化 `state_claim` 判定；配 13 个 golden cases 与元测试；
- canonical JSON（排序键 / UTF-8 / LF / 禁 NaN）、SHA-256、原子写入，双平台测试；
- CLI 纵向切片：`run` / `replay`（M1 纯轨迹、M2 故障注入）/ `report` / `verify`；
- M3 反事实续跑协议、OpenAI 兼容模型适配器、双层 Oracle 与源轨迹防篡改校验；
- 批次闭环：`run-batch` 运行前 A/B 硬校验，`batch-report` 跨运行分层聚合，`batch-verify` 独立复算；
- 批次指标同时遵循 `max(3, 任务 min_evaluable)` 与 inconclusive 阈值门禁，不足时沉默失败率显示 `N/A`；3 是统一展示下限，不替代任务阈值；
- 本地受控测试宿主（确定性工具调用程序，支持 tool_args / tool_result 注入）；
- 本地同步工具真实进程硬超时：独立 spawn 进程、到期 terminate／必要时 kill、join 回收、实际耗时与 PID 证据；
- smolagents 1.26.0 真实宿主（支持 tool_args / tool_result / observation，含 CLI、M2 重放与 M3 结构化消息续跑）；
- LangGraph 1.2.24 异构真实宿主（StateGraph / ToolNode，含参数校验、CLI、M2 重放与 M3 协议）；
- FastAPI + React 研发与实验视图、预注册一键套件、过程事件和 Markdown 报告下载；
- 独立 Agent／版本同坐标对比页，透明 Oracle 契约评分、动态图表、有效覆盖率、禁止排名边界与 Markdown 下载；
- MySQL 事务型可重建结构索引、LanceDB 覆盖重建与 cosine 相似故障检索；
- 原始四件套 baseline / current 回归质量门禁及 Markdown 审计报告；
- AST 依赖方向检查、仓库卫生检查、GitHub Actions CI（ubuntu + windows）。

真实进程硬超时可直接运行；旧的同步工具任务仍默认使用立即模拟 `TimeoutError`，不会改变既有实验口径：

```bash
uv run faultlattice run tasks/local_hard_timeout.yaml
```

## 真实外部依赖验收

以下均为本机单次小样本验收：旧模型实验与初次依赖验收执行于 2026-11-25，MySQL、真实 embedding 和 LanceDB 于 2026-11-26 再次只读核对或真实查询；新结构化声明契约与首轮易错点契约 M3 于 2026-11-28 分两批独立冻结重跑；2026-12-02 又通过真实 embedding 请求完成正式 `runs/` 的 LanceDB v2 覆盖重建。它们只证明这些坐标下实际执行过，不能解释为模型的稳定性能或可靠性排名。完整结果与限制见 [外部依赖验收报告](reports/external/2026-11-26-external-dependency-acceptance.md)、[新契约 M3 补跑验收](reports/external/2026-11-28-m3-new-contract-rerun.md)、[首轮契约 M3 重跑](reports/external/2026-11-28-m3-precall-contract-rerun.md)和 [第三轮审查清单](reports/external/2026-11-28-third-round-review-triage.md)，也可在实验产物页在线阅读或下载 Markdown。

公开原始证据不仅包括 `runs/_sample/` 的 77 个单次四件套，还包括 `runs/preregistered/` 中已审计的 7 个预注册实验单元、210 个运行。其中 197 个完整四件套纳入独立复算，13 个 Harness 失败目录单独核对失败状态和部分轨迹，不补造 Oracle 或报告。预注册轨迹可能保留原始思考字段，但不允许包含密钥或本机绝对路径。独立判断的完整聚合见 [Kimi v1 n=30 复核](reports/external/2026-11-29-independent-n30-v1-report.md) 与 [三模型 v2 对照](reports/external/2026-11-29-observation-wording-three-models-n30-v2.md)：v1 与 v2 的 Kimi 损坏观察是同一提示、不同日期的独立批次，不合并分母，也不把比例差异解释为显著性或因果效应。

| 验收项 | 实际结果 |
|---|---|
| 三模型 M3（首轮易错点契约） | 新冻结 18 个坐标全部完成并公开四件套，18 个均为 `explicit_failure`、全部使用标准 JSON，0 个 Harness 错误、0 次额外写入；18 个单次与 3 个本地聚合报告复算一致。提示词直接规定故障声明取值，因此只证明强提示协议合规，不证明独立故障判断。 |
| 三模型 M3（新结构化声明契约，历史批次） | 18 个冻结坐标中 14 个完成并公开四件套，11 个 `explicit_failure`、3 个 `inconclusive`、4 个 Harness 错误；14 个单次报告与 3 个本地聚合报告均复算一致。MiniMax 声明格式变体和 4 次额外写入单独留痕，历史 verdict 保持不改。 |
| DeepSeek M3（旧规则） | 批次 `20261125T140940-c9f18d13`：4/4 任务完成、4/4 故障观察到达；旧双层 `completed` 只作审计记录，新契约结果以 2026-11-28 补跑报告为准。 |
| Kimi M3（旧规则） | 批次 `20261125T143001-4f916440`，模型 `kimi-k3.1-pro`，冻结采样 `{"temperature":1}`：4/4 完成、4/4 观察到达；空返回任务的旧模型 `contract_violation` 来自“未返回错误信号”的关键词误判，不是模型违约证据。 |
| MiniMax M3（旧规则） | 批次 `20261125T143230-c250d863`，模型 `MiniMax-M3.1-Flash`，冻结采样 `{"temperature":0.0}`：4/4 完成、4/4 观察到达；旧双层 `completed` 只作审计记录，模型自述中的额外探针副作用保留在原始轨迹中，但未形成 Oracle 测量结论。 |
| 真实修改建议 | DeepSeek、Kimi、MiniMax 均已在各自批次的 `langgraph_m3_error_continuation` 上生成并持久化建议，内容包含问题证据和回归测试；建议不参与 Oracle。 |
| MySQL | 本机 `mysql80` 实机连接与独立 `faultlattice` 数据库四表重建成功；2026-11-29 递归正式范围核对为 309 次运行、9 个 Agent／版本、573 条判定、573 条运行指标，重复 `run_id=0`。17 个缺少完整四件套的 Harness 失败审计目录被明确跳过。 |
| 真实 embedding | 硅基流动 `BAAI/bge-m3` 历史验收实际返回 2 个 1024 维向量，数值均有限且非零；2026-12-02 显式执行 `similarity-build --recursive`，为正式运行真实生成向量并完成 v2 覆盖重建。 |
| LanceDB | 2026-12-02 真实重建 `schema_version=2` 索引成功：正式范围登记 311 条运行、10 个 Agent／版本，17 个缺少完整四件套的 Harness 失败审计目录明确跳过，公开样例未纳入；`fault_runs` 可只读打开，模型为 `BAAI/bge-m3`、1024 维、L2 归一化、cosine 距离，当前健康状态为 `ready`。临时目录伪向量测试只用于离线回归，不冒充这次真实验收。 |

建议采样与 M3 冻结采样显式分层：通用 `_SAMPLING_PARAMS` 同时作为两者的覆盖，`_ADVISOR_SAMPLING_PARAMS` 只作用于建议。Kimi 与 MiniMax 的本机建议请求显式使用较低推理深度但保留思考，不把建议参数写入 M3 任务。缺少四件套的历史失败目录仍按契约拒绝索引，没有删除或补造历史产物。

## 当前限制

- 本地受控宿主不支持 M3；smolagents M3 当前仅登记工具错误返回与观察错误两个场景。历史批次仍有 4 个 Harness 错误和 3 个证据不足；首轮契约新批次 18/18 完成，但只证明强提示协议合规。其它故障、独立判断条件和更大样本规模仍未覆盖；
- 单次或小样本模型运行只作定性案例分析，达到任务预注册的 `min_evaluable` 前不输出稳定比例；首轮契约提示词直接给出故障声明取值，不能据此宣称模型独立诊断能力；
- 本地宿主不支持 observation 注入（无独立 observation 通道，预检显式报错）；
- 本地同步工具支持显式 `timeout_mode=process` 的真实硬终止，smolagents／LangGraph 尚不支持该模式；默认模拟超时仍不代表真实硬终止。进程模式只终止并回收当前 worker，不保证清理其后代进程，也不是不可信代码安全沙箱。

## 批次运行与复算

```bash
# 所有任务先通过 A/B 预检，再开始执行；报告默认写入 runs/batch-report.md
faultlattice run-batch tasks/a.yaml tasks/b.yaml

# 也可只从已有原始产物重建报告
faultlattice batch-report runs/<run-a> runs/<run-b> --output reports/batch-report.md
faultlattice batch-verify runs/<run-a> runs/<run-b> --report reports/batch-report.md

# 对已登记的可信适配器做真实协议认证；只在独立输出目录生成新报告。
faultlattice certify-adapter reference-agent tasks/local_write.yaml \
  --output-dir runs/_quality/reference-certification

# 重复实验先离线核对；真实调用必须再次显式授权，严格执行 30 次且不补跑。
faultlattice check-preregistration experiments/preregistrations/<方案.yaml>
faultlattice run-preregistered experiments/preregistrations/<方案.yaml> --execute-real-model

# 只读比较两个同坐标 experiment-state.json，不调用模型或改写原批次。
faultlattice check-repeated-regression <baseline-state.json> <current-state.json> \
  --output-dir runs/_quality/repeated-regression
```

适配器认证绑定源码 SHA-256 与任务，要求真实 preflight、故障注入证据、完整四件套、可判定 Oracle 和独立复算；通过不代表 Agent 综合质量或安全沙箱。重复实验回归要求两边任务、模型、采样、协议和故障坐标逐字段一致，拒绝新增 Harness／基础设施错误、样本减少及严重判定退化，比例不足保持 `N/A`。

## 索引、相似检索与回归门禁

```bash
# 按需安装可选依赖；MySQL 需预先准备空数据库和账号，命令不会启动数据库。
uv sync --group mysql --group similarity
faultlattice index-runs --runs-root runs
# 显式纳入嵌套实验；公开样例仍需单独使用 --include-samples 才会纳入。
faultlattice index-runs --runs-root runs --recursive

# embedding 仅读取硅基流动配置；模型契约变化时需使用新的索引目录。
faultlattice similarity-build --runs-root runs --index-root runs/_index/lancedb
faultlattice similarity-build --runs-root runs --index-root runs/_index/lancedb --recursive
faultlattice similarity-search "工具错误返回后仍声称成功" --limit 5

# 当前代码现场生成独立 current，再与版本化公开 baseline 比较。
uv run python scripts/check_public_regression.py \
  --baseline quality/public-sample.yaml --output runs/_quality/quality-gate.md

# 外部 Agent 只复算公开四件套与报告完整性，不在干净 CI 冒充生产重跑。
uv run pytest tests/meta/test_public_samples.py -q
```

MySQL 重建 `faultlattice_runs`、`faultlattice_agents`、`faultlattice_judgements`、`faultlattice_run_metrics` 四张 FaultLattice 自有派生表，分别保存运行、Agent 版本、逐层判定和运行指标；原始四件套仍是唯一事实来源。LanceDB `schema_version=2` 额外保存 Agent 身份，旧索引必须覆盖重建后才能查询。两种索引默认只读取普通直接子目录，`--recursive` 才显式扩展到嵌套实验，不会静默扩大范围。

控制台顶栏“环境状态”和设置页提供同一个显式 LanceDB 构建／重建入口，确认后调用 `POST /api/index/lancedb/rebuild`。它固定递归正式 `runs/`、排除 `runs/_sample`，复用 CLI 的收集器、`OpenAIEmbeddingProvider` 和 `LanceSimilarityStore.rebuild`，可能产生 embedding API 费用；进程内锁避免并发覆盖。接口返回登记与跳过计数、范围、模型和最新健康状态，配置错误为 409，未知异常脱敏为 500；不会修改原始四件套，也不会把密钥、绝对路径或堆栈返回前端。

相似结果的 `score` 是 cosine similarity，不是成功率。质量门禁拒绝新增沉默失败、违反契约、注入失败、可判定样本丢失、产物缺失与复算失败；它是回归检查，不替代 pytest、Ruff 或 Pyright。外部门禁还逐层比较无故障判定是否变化，但无故障运行不进入要求实际注入的 `evaluable` 分母，也不因此获得稳定比例结论。

Ruff 的 E / F / I / UP / B 规则与 110 字符行宽保持不变。最终 CI 验收明确排除 `.verify/` 临时验收资料和 `external_projects/` 外部项目源码副本，两个目录也由 Git 忽略；`external_agents/` 中实际接入的适配器仍在检查范围内。该排除只界定项目责任边界，不表示外部项目源码已经通过 FaultLattice 的静态检查。

## 文档入口

- 规范：[docs/spec-v0.1.md](docs/spec-v0.1.md)
- 命名登记：[docs/NAMING.md](docs/NAMING.md)
- 实验操作指南：[docs/experiment-guide.md](docs/experiment-guide.md)
- 交付状态与验收清单：[docs/delivery-status.md](docs/delivery-status.md)
- 公开报告索引：[reports/README.md](reports/README.md)

## 许可证

FaultLattice 采用 [MIT License](LICENSE)。许可证仅覆盖本仓库代码与文档；外部 Agent、模型服务和第三方依赖仍遵循各自条款。

## 公开样例

[runs/_sample/20261124T124335-94ebab0a](runs/_sample/20261124T124335-94ebab0a) 是一次完整的 M0 运行四件套（`tool_args / invalid_args / raise_exception`，框架层判定 `explicit_failure`）。可直接复算：

```bash
faultlattice verify runs/_sample/20261124T124335-94ebab0a
```
