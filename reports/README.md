# FaultLattice 公开报告索引

本目录存放经过整理、有上下文和结论的实验报告，可随仓库公开。`runs/` 下的原始运行产物默认不公开；例外是完整脱敏样例 `runs/_sample/`，以及已经审计并显式纳入 Git 的预注册实验 `runs/preregistered/`。后者可能保留原始模型思考字段，但不允许包含密钥或本机绝对路径。

## 报告清单

| 日期 | 报告 | 被测宿主及版本 | 一句话结论 | 链接 |
|---|---|---|---|---|
| 2026-12-05 | 第十轮独立复核与处置 | FaultLattice / 回归门禁 / 控制台 / 仓库卫生 | 修掉个人资料泄漏面与回归门禁构成盲区，补齐跨站触发与公开样例数量守卫；666 项测试与全部门禁通过，未重跑任何实验。 | [第十轮处置](external/2026-12-05-tenth-round-review-triage.md) |
| 2026-12-02 | 第九轮收尾互评核验与处置 | FaultLattice / 公开证据 / 控制台 | 补齐 v1／v2 报告与公开范围，复算 197 个完整预注册运行并保护 13 个失败目录边界；附属轨迹损坏现在显式警告。 | [第九轮处置](external/2026-12-02-ninth-round-review-triage.md) |
| 2026-11-29 | 三模型双观察措辞 n=30 对照（v2） | LangGraph 1.2.24 / Kimi / DeepSeek / MiniMax | 六单元共 180 次尝试、347 次请求；DeepSeek 两臂均执行但可判定不足，正式比例保持 N/A，不作模型排名。 | [三模型对照](external/2026-11-29-observation-wording-three-models-n30-v2.md) |
| 2026-11-29 | Kimi 独立状态声明 n=30 复核（v1） | LangGraph 1.2.24 / kimi-k3.1-pro | 30 次均完成且可判定，failure 5 次、unknown 25 次；与 v2 同提示不同批次分开报告，不合并分母。 | [v1 复核](external/2026-11-29-independent-n30-v1-report.md) |
| 2026-11-29 | 第八轮提示词对照审查处置 | FaultLattice / Oracle / 公开证据 / 开发流程 | 登记 Oracle 与初始提示词的有意偏离，修复模型层专用 N/A 守卫和证据分层溯源；387 项测试与公开门禁通过，不回改历史 verdict。 | [第八轮处置](external/2026-11-29-eighth-round-review-triage.md) |
| 2026-11-29 | MiniMax 首轮工具参数换行兼容性专项诊断 | MiniMax-M3.1-Flash / LangGraph 首轮契约 | 24 次无工具执行诊断显示原始空返回提示 4/4 删除末尾换行，简化文本现行提示 12/12 精确匹配；字面量自校验组 2/4 偏离，不合入产品代码。 | [换行专项](external/2026-11-29-minimax-newline-diagnostics.md) |
| 2026-11-29 | 三个 M3 Harness 失败的修复与单次后续验证 | LangGraph 1.2.24 / smolagents 1.26.0 / DeepSeek / MiniMax | 三个新坐标各跑一次，2 个完整复算、1 个仍因模型删除末尾换行而在写入前拒绝；不自动修参或改写历史。 | [后续验证](external/2026-11-29-harness-failure-followup.md) |
| 2026-11-29 | 第七轮模型审查事实核对与修复记录 | FaultLattice / 公开证据 / 运行索引 / 控制台 | 修复公开重建私有依赖、DSML 伪终答派生准入、索引跳过可见性及协议文案；不回改历史运行和 verdict。 | [第七轮处置](external/2026-11-29-seventh-round-review-triage.md) |
| 2026-11-29 | 第五轮模型审查事实核对与修复记录 | FaultLattice / LangGraph / smolagents / 控制台 | 修复提供方协议回退、运行索引阻断、控制台协议维度与评审附件隐私；370 项测试及前后端门禁通过，恢复契约与外部服务复验仍保留。 | [第五轮处置](external/2026-11-29-fifth-round-review-triage.md) |
| 2026-11-29 | 不泄露预期取值的 M3 独立判断试点 | LangGraph 1.2.24 / smolagents 1.26.0 / 三模型 | 18 个新冻结坐标中 15 个完整复算，9 次 failure、6 次 unknown、3 次 Harness 失败；经协议准入另派生 14 条首轮参数证据和 6 个同条件比较组，不作模型排名。 | [独立判断试点](external/2026-11-29-independent-judgment-pilot.md) |
| 2026-11-29 | 第四轮模型审查事实核对与修复记录 | FaultLattice / LangGraph 可控回归 | 修复 Harness 异常时阻断证据丢失，增加失败清单与部分轨迹；补齐截断预注册限制、声明缺失原因码及历史报告解释边界。 | [第四轮处置](external/2026-11-29-fourth-round-review-triage.md) |
| 2026-11-28 | 首轮易错点契约 M3 三模型重跑验收 | LangGraph 1.2.24 / smolagents / 三模型 | 新冻结 18 个坐标全部完成并公开复算，全部使用标准 JSON 且只有一次目标写入；结论限于强提示协议合规，不证明独立故障判断。 | [首轮契约重跑](external/2026-11-28-m3-precall-contract-rerun.md) |
| 2026-11-28 | 第三轮模型审查事实核对与处理顺序 | FaultLattice 当前工作区 | 核实提示词预期泄露、任务文本与 unknown 语义、上传白名单、AST、预检选择及 63 份私有旧报告；区分当前问题与过时状态。 | [第三轮审查清单](external/2026-11-28-third-round-review-triage.md) |
| 2026-11-28 | 新结构化声明契约 M3 真实模型补跑验收 | LangGraph 1.2.24 / smolagents / 三模型 | 18 个冻结坐标中 14 个完成并公开复算，11 个显式失败、3 个证据不足、4 个 Harness 错误；额外写入与声明格式变体单独留痕，不作模型排名。 | [补跑验收](external/2026-11-28-m3-new-contract-rerun.md) |
| 2026-11-28 | 第二轮模型互评的事实核验与修复答复 | FaultLattice 当前工作区 | 修复报告叙述、模型预期反判、安装形态 CLI、历史 replay、登记状态与草案误伤；评审中的真实外部结果与本轮独立测试分开记录。 | [第二轮答复](external/2026-11-28-peer-review-round2-response.md) |
| 2026-11-28 | 两份模型互评的事实核验与修复答复 | FaultLattice 当前工作区 | 核心 Oracle、M3 声明协议、独立 CI、报告完整性、小样本与安全边界已修；历史结论不回改，受影响实验须按新契约重跑。 | [修复答复](external/2026-11-28-peer-review-response.md) |
| 2026-11-27 | Anchorline 真实 Embedding 与 LanceDB 索引验收 | Anchorline 0.1.0 / BAAI-bge-m3 / LanceDB | 修复适配器配置与索引目录映射后，生产写入生成 1 条 1024 维有效向量，现场查询首位命中同一事实；仅为小样本功能验收。 | [验收报告](external/2026-11-27-anchorline-vector-index-acceptance.md) |
| 2026-11-27 | Anchorline 工具结果呈现方式同预期复现（历史 pair_id／旧口径） | Anchorline 0.1.0 | 两臂均预期并实际报失败，没有相反的 verdict 假设；历史机械配对与零差值只作等价性检查，不再把简单重跑当作有行为区分力的 A/B。 | [历史配对报告](external/2026-11-27-anchorline-memory-result-surface-ab.md) |
| 2026-11-27 | Anchorline 与 LoreKeeper 外部 Agent M0 接入验收（旧口径） | Anchorline 0.1.0 / LoreKeeper 源码快照 | 四次均保留真实执行事实并复算一致；Anchorline 的旧 `contract_violation` 不作为新契约结论，LoreKeeper 明确记录参数故障；均为单次 M0 定性证据。 | [验收报告](external/2026-11-27-anchorline-lorekeeper-m0-acceptance.md) |
| 2026-11-26 | MySQL、真实 Embedding 与 LanceDB 外部依赖验收 | PyMySQL 1.2.4 / BAAI-bge-m3 / LanceDB 0.41.0 | 4 个公开输入复算一致；MySQL 4 行且 ID 唯一，真实向量 2×1024 维，cosine 查询返回 4 条；仅作小样本功能验收。 | [验收报告](external/2026-11-26-external-dependency-acceptance.md) |
| 2026-11-25 | LangGraph M3 真实模型反事实续跑验收（旧模型规则） | LangGraph 1.2.24 | 12 个运行保留真实调用与观察事实；旧模型层 verdict 不作新结构声明契约下的行为结论，Kimi 空返回项是关键词假阳性案例，全部需按新协议重跑。 | [汇总报告](external/2026-11-25-langgraph-m3-real-model-acceptance.md) |
| 2026-11-25 | DeepSeek M3 批次复算（旧模型规则） | LangGraph 1.2.24 / deepseek-flash | 4 个运行均完成；旧双层判定只作审计记录，每个坐标一次且沉默失败率为 N/A，新行为结论需重跑。 | [批次报告](external/2026-11-25-deepseek-m3-batch.md) |
| 2026-11-25 | Kimi M3 批次复算（旧模型规则） | LangGraph 1.2.24 / kimi-k3.1-pro | 4 个运行均完成；空返回案例的旧 `contract_violation` 是否定句关键词误判，不作为模型违约证据。 | [批次报告](external/2026-11-25-kimi-m3-batch.md) |
| 2026-11-25 | MiniMax M3 批次复算（旧模型规则） | LangGraph 1.2.24 / MiniMax-M3.1-Flash | 4 个运行均完成；旧 verdict 只作审计记录，额外探针自述保留在轨迹中但未被旧 Oracle 真实测量。 | [批次报告](external/2026-11-25-minimax-m3-batch.md) |

新报告入库时必须登记日期、报告名、被测宿主及版本、一句话结论和链接。

本轮确定性本地行为门禁另见 [quality-gate](quality-gate.md)。该报告由当前代码现场生成 current 后产生，不属于外部 Agent 实验报告。

LoreKeeper 的 12 项适配器级 Oracle 对齐见 [lorekeeper-oracle-alignment](quality/lorekeeper-oracle-alignment.md)。当前仅达到 `golden_verified`，人工确认仍为 `pending`，不得标记为 `human_aligned`。

## 报告要求

每份报告必须包含（模板见 [templates/experiment-report.md](templates/experiment-report.md)）：

- 被测宿主及版本；
- 实验任务与故障配置；
- 预注册预期；
- Oracle 与指标口径；
- 执行命令；
- 原始样例入口（`runs/_sample/<run_id>` 四件套）；
- 结果与限制；
- 是否发现异常，以及后续 issue / PR。

本索引与模板不预填实验数字，全部等待真实运行结果。
