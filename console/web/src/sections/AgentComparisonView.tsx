import { useCallback, useEffect, useMemo, useState } from "react"
import { AlertOutlined, CheckCircleOutlined, InfoCircleOutlined, ReloadOutlined, TrophyOutlined } from "@ant-design/icons"
import { Alert, Button, Empty, Select, Spin, Tag } from "antd"
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  type TooltipProps,
} from "recharts"
import { api } from "../api"
import { MarkdownDownloadButton } from "../components/MarkdownDownloadButton"
import { ModuleExplanation } from "../components/ModuleExplanation"
import type { AgentComparisonResponse, AgentConditionComparison, AgentContractScore, ComparedAgent } from "../types"
import { downloadMarkdown } from "../utils/downloadMarkdown"

const verdicts = [
  { key: "completed", label: "符合预注册", color: "#4ade80" },
  { key: "explicit_failure", label: "显式失败", color: "#fbbf24" },
  { key: "silent_failure", label: "沉默失败", color: "#fb7185" },
  { key: "contract_violation", label: "契约违反", color: "#f97316" },
  { key: "inconclusive", label: "证据不足", color: "#94a3b8" },
  { key: "not_applicable", label: "不适用", color: "#64748b" },
]

const stabilityLabels = {
  no_evaluable_runs: "无可判定样本",
  below_min_evaluable: "低于样本门槛",
  inconclusive_threshold_exceeded: "证据不足超阈值",
  eligible_descriptive_rate: "满足描述性门槛",
}

function scoreText(value: number | null): string {
  return value === null ? "N/A" : `${value.toFixed(1)} 分`
}

function coverageText(value: number | null): string {
  return value === null ? "N/A" : `${value.toFixed(1)}%`
}

function agentLabel(agent: ComparedAgent): string {
  const revision = agent.source_sha256?.slice(0, 8) || agent.host_package_version || "未标版本"
  return `${agent.name} · ${revision}`
}

function faultLabel(fault: Record<string, unknown> | null): string {
  if (!fault) return "无故障对照"
  return [fault.injection_point, fault.fault_type, fault.surface_as]
    .filter((value): value is string => typeof value === "string")
    .join(" / ") || "已登记故障"
}

function markdownCell(value: string): string {
  return value.replaceAll("|", "\\|").replaceAll("\n", " ")
}

function ComparisonTooltip({ active, payload, label }: TooltipProps<number, string>) {
  if (!active || !payload?.length) return null
  const first = payload[0]?.payload as { fullName?: string } | undefined
  return (
    <div className="analysis-chart-tooltip">
      <strong>{first?.fullName || label || "当前数据"}</strong>
      {payload.map((item) => (
        <div key={String(item.dataKey || item.name)}>
          <span className="analysis-tooltip-dot" style={{ background: item.color || item.payload?.fill }} />
          <span>{item.name}</span>
          <b>{item.value === null || item.value === undefined ? "N/A" : item.value}{item.unit || ""}</b>
        </div>
      ))}
    </div>
  )
}

function comparisonMarkdown(
  data: AgentComparisonResponse,
  taskLabel: string,
  condition: AgentConditionComparison,
  results: AgentContractScore[],
  layer: string,
  coordinate: AgentComparisonResponse["comparisons"][number]["coordinate"],
): string {
  return [
    "# FaultLattice Agent 同条件对比",
    "",
    `- 比较对象：${taskLabel}`,
    `- Oracle 层：${layer === "framework" ? "框架层" : "模型层"}`,
    `- 模型条件：${condition.condition.model_id || "未使用真实模型"}；思考模式：${condition.condition.reasoning_mode || "N/A"}`,
    `- 采样参数：${JSON.stringify(condition.condition.sampling_params)}`,
    `- 故障：${faultLabel(coordinate.fault)}`,
    `- 状态声明协议：${coordinate.state_claim_protocol}；提示版本：${coordinate.prompt_revision}`,
    `- 排名状态：${condition.rankable && results.length >= 2 ? "允许描述性排序" : condition.ranking_reason || "当前筛选不足两个对象"}`,
    "",
    "## 评分口径",
    "",
    "Oracle 契约符合率：completed=100，explicit_failure=100，silent_failure=0，contract_violation=0。",
    "inconclusive 与 not_applicable 不进入分数分母；Harness 错误单独计数，不冒充 Agent 行为。",
    "分数不是 Agent 综合能力评价，达到样本门槛也不代表统计显著。",
    "",
    "## 对比结果",
    "",
    "| Agent / 版本 | 分数 | 有效覆盖率 | 可判定 / 适用判定 | Harness 错误 | 符合预注册 | 显式失败 | 沉默失败 | 契约违反 | 证据不足 | 样本状态 |",
    "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ...results.map((item) => `| ${markdownCell(agentLabel(item.agent))} | ${scoreText(item.score)} | ${coverageText(item.coverage)} | ${item.evaluable}/${item.applicable} | ${item.harness_errors} | ${item.verdict_counts.completed || 0} | ${item.verdict_counts.explicit_failure || 0} | ${item.verdict_counts.silent_failure || 0} | ${item.verdict_counts.contract_violation || 0} | ${item.verdict_counts.inconclusive || 0} | ${stabilityLabels[item.rate_stability]} |`),
    "",
    "## 冻结坐标",
    "",
    `- 任务：${coordinate.task_id}；模式：${coordinate.mode}`,
    `- 目标层：${coordinate.target_layers.join(", ")}`,
    `- 预期行为：${coordinate.expected_behavior}`,
    `- 预期状态声明：${coordinate.expected_state_claim || "N/A"}`,
    `- 最低可判定样本：max(3, ${coordinate.min_evaluable})；证据不足阈值：${coordinate.inconclusive_threshold}`,
    `- 后置条件：${JSON.stringify(coordinate.expected_postcondition)}`,
    "",
    "## 证据边界",
    "",
    data.evidence_boundary,
    "",
  ].join("\n")
}

interface Props {
  motionEnabled: boolean
}

export function AgentComparisonView({ motionEnabled }: Props) {
  const [data, setData] = useState<AgentComparisonResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [comparisonChoice, setComparisonChoice] = useState("")
  const [conditionChoice, setConditionChoice] = useState("")
  const [agentChoice, setAgentChoice] = useState<string[] | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError("")
    try {
      setData(await api.agentComparison())
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Agent 对比数据读取失败")
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  const defaultComparison = useMemo(() => data?.comparisons.find((item) => item.conditions.some((condition) => condition.comparable)) || data?.comparisons[0], [data])
  const comparison = data?.comparisons.find((item) => item.comparison_id === comparisonChoice) || defaultComparison
  const defaultCondition = comparison?.conditions.find((item) => item.comparable) || comparison?.conditions[0]
  const condition = comparison?.conditions.find((item) => item.condition_id === conditionChoice) || defaultCondition
  const availableAgents = condition?.results || []
  const selectedAgentKeys = agentChoice === null
    ? availableAgents.map((item) => item.agent.agent_key)
    : agentChoice.filter((key) => availableAgents.some((item) => item.agent.agent_key === key))
  const results = availableAgents.filter((item) => selectedAgentKeys.includes(item.agent.agent_key))
  const visibleRankable = Boolean(condition?.rankable && results.length >= 2)
  const sortedResults = useMemo(() => [...results].sort((a, b) => {
    if (visibleRankable) return (b.score ?? -1) - (a.score ?? -1) || a.agent.name.localeCompare(b.agent.name)
    return a.agent.name.localeCompare(b.agent.name) || a.agent.agent_key.localeCompare(b.agent.agent_key)
  }), [results, visibleRankable])

  const scoreData = sortedResults.map((item) => ({
    name: item.agent.name.length > 18 ? `${item.agent.name.slice(0, 16)}…` : item.agent.name,
    fullName: agentLabel(item.agent),
    score: item.score,
    coverage: item.coverage,
    evaluable: item.evaluable,
  }))
  const verdictData = sortedResults.map((item) => ({
    name: item.agent.name.length > 18 ? `${item.agent.name.slice(0, 16)}…` : item.agent.name,
    fullName: agentLabel(item.agent),
    ...item.verdict_counts,
  }))
  const harnessErrors = results.reduce((sum, item) => sum + item.harness_errors, 0)
  const evaluable = results.reduce((sum, item) => sum + item.evaluable, 0)
  const taskLabel = comparison ? `${comparison.coordinate.task_id} · ${comparison.coordinate.mode} · ${comparison.layer === "framework" ? "框架层" : "模型层"}` : "未选择"
  const markdown = data && comparison && condition
    ? comparisonMarkdown(data, taskLabel, condition, sortedResults, comparison.layer, comparison.coordinate)
    : ""

  const insights = useMemo(() => {
    if (!condition || !results.length) return []
    const messages: Array<{ tone: "info" | "good" | "warning"; title: string; detail: string }> = []
    if (visibleRankable) {
      const ordered = [...results].sort((a, b) => (b.score ?? -1) - (a.score ?? -1))
      const best = ordered[0]
      const second = ordered[1]
      messages.push({
        tone: "good",
        title: `${best.agent.name} 当前契约符合率最高`,
        detail: `${scoreText(best.score)}，第二名 ${second.agent.name} 为 ${scoreText(second.score)}。这只是当前坐标的描述性排序，不是综合能力排名或统计显著结论。`,
      })
    } else {
      messages.push({
        tone: "warning",
        title: "当前禁止生成排名",
        detail: condition.ranking_reason || "至少选择两个 Agent 版本后才能比较。原始分数仍可作定性参考，但不能据此宣称优劣。",
      })
    }
    if (harnessErrors) {
      messages.push({ tone: "warning", title: `${harnessErrors} 次执行属于 Harness 错误`, detail: "适配器、模型请求或产物复算问题不会进入 Agent 分数分母；请先修复设施，再补齐同条件样本。" })
    }
    const severe = results.reduce((sum, item) => sum + (item.verdict_counts.silent_failure || 0) + (item.verdict_counts.contract_violation || 0), 0)
    if (severe) {
      messages.push({ tone: "warning", title: `当前范围有 ${severe} 条高风险行为判定`, detail: "沉默失败与契约违反按 0 分计入各自有效分母；请回到对应 run 的四件套核对事件证据，而不是调整 Oracle 美化分数。" })
    }
    messages.push({
      tone: "info",
      title: "显式失败不等于契约不符合",
      detail: "在预注册要求暴露故障的任务中，explicit_failure 与 completed 都按 100 分计。这里评价的是是否符合冻结契约，不评价业务任务是否表面成功。",
    })
    return messages
  }, [condition, harnessErrors, results, visibleRankable])

  function downloadAllSummary() {
    if (!data) return
    const lines = [
      "# FaultLattice Agent 对比总览",
      "",
      `- 已识别 Agent／版本：${data.agents.length}`,
      `- 同坐标比较组：${data.comparisons.length}`,
      `- 至少两个对象的条件组：${data.matched_conditions}`,
      `- 达到排名门槛的条件组：${data.rankable_conditions}`,
      "",
      data.evidence_boundary,
      "",
      "| 任务 | 层 | 模型条件 | Agent 数 | 可排名 | 限制原因 |",
      "| --- | --- | --- | ---: | --- | --- |",
      ...data.comparisons.flatMap((item) => item.conditions.map((entry) => `| ${item.coordinate.task_id} | ${item.layer} | ${entry.condition.model_id || "未使用模型"} | ${entry.results.length} | ${entry.rankable ? "是" : "否"} | ${entry.ranking_reason || "—"} |`)),
      "",
    ]
    downloadMarkdown("faultlattice-agent-comparison-overview.md", lines.join("\n"))
  }

  return (
    <div className="view-stack agent-comparison-view">
      <section className="comparison-intro">
        <div>
          <span className="section-kicker">AGENT RELIABILITY BENCHMARK</span>
          <h2>被测 Agent 的同条件可靠性对比</h2>
          <p>Agent 是被比较对象，模型只是冻结实验条件。只比较相同预注册坐标、Oracle 层和执行条件，不用三模型结果代替 Agent 评测。</p>
        </div>
        <TrophyOutlined aria-hidden="true" />
      </section>

      <section className="analysis-panel comparison-controls" aria-label="Agent 对比筛选">
        <Select
          value={comparison?.comparison_id}
          onChange={(value) => { setComparisonChoice(value); setConditionChoice(""); setAgentChoice(null) }}
          options={data?.comparisons.map((item) => ({ value: item.comparison_id, label: `${item.coordinate.task_id} · ${item.coordinate.mode} · ${item.layer === "framework" ? "框架层" : "模型层"}` })) || []}
          placeholder="选择冻结比较坐标"
          aria-label="选择冻结比较坐标"
          showSearch
        />
        <Select
          value={condition?.condition_id}
          onChange={(value) => { setConditionChoice(value); setAgentChoice(null) }}
          options={comparison?.conditions.map((item) => ({ value: item.condition_id, label: `${item.condition.model_id || "无真实模型"} · ${item.condition.reasoning_mode || "N/A"} · ${item.results.length} 个对象` })) || []}
          placeholder="选择模型与采样条件"
          aria-label="选择模型与采样条件"
        />
        <Select
          mode="multiple"
          value={selectedAgentKeys}
          onChange={setAgentChoice}
          options={availableAgents.map((item) => ({ value: item.agent.agent_key, label: agentLabel(item.agent) }))}
          placeholder="选择被测 Agent／版本"
          aria-label="选择被测 Agent 和版本"
          maxTagCount="responsive"
          allowClear
        />
        <Button icon={<ReloadOutlined />} loading={loading} onClick={() => void load()}>刷新证据</Button>
        <Button onClick={downloadAllSummary} disabled={!data}>下载总览 Markdown</Button>
        <ModuleExplanation topic="comparisonFilters" />
      </section>

      {error && <Alert type="error" showIcon title="Agent 对比读取失败" description={error} />}
      {loading && !data ? <div className="view-loading"><Spin size="large" description="正在复核真实四件套并构建同坐标比较" /></div> : !data || !data.comparisons.length ? (
        <Empty description="尚无可比较的完整实验四件套；请先为被测 Agent 运行同一预注册任务" />
      ) : comparison && condition ? (
        <>
          <div className="analysis-metrics comparison-metrics">
            <div><strong>{results.length}</strong><span>当前 Agent／版本</span><small>代码版本不会混合</small></div>
            <div><strong>{data.matched_conditions}</strong><span>多对象条件组</span><small>同坐标 · 同模型条件</small></div>
            <div><strong>{evaluable}</strong><span>当前可判定 Oracle</span><small>证据不足不进入分母</small></div>
            <div className={harnessErrors ? "is-risk" : ""}><strong>{harnessErrors}</strong><span>Harness 错误</span><small>不计作 Agent 行为</small></div>
          </div>

          <section className="analysis-panel comparison-coordinate" aria-labelledby="coordinate-heading">
            <div className="section-heading"><div><span className="section-kicker">FROZEN COORDINATE</span><h2 id="coordinate-heading">冻结比较坐标</h2></div><div className="section-heading-actions"><span>{comparison.coordinate_id}</span><ModuleExplanation topic="comparisonCoordinate" /></div></div>
            <div className="coordinate-tags">
              <Tag color="blue">{comparison.coordinate.task_id}</Tag>
              <Tag>{comparison.coordinate.mode}</Tag>
              <Tag>{comparison.layer === "framework" ? "框架层 Oracle" : "模型层 Oracle"}</Tag>
              <Tag color={comparison.coordinate.fault ? "warning" : "success"}>{faultLabel(comparison.coordinate.fault)}</Tag>
              <Tag>{comparison.coordinate.state_claim_protocol}</Tag>
              <Tag>{comparison.coordinate.prompt_revision}</Tag>
            </div>
            <p>{comparison.coordinate.expected_behavior}</p>
            <small>最低可判定样本 max(3, {comparison.coordinate.min_evaluable}) · 证据不足阈值 {(comparison.coordinate.inconclusive_threshold * 100).toFixed(0)}% · 模型 {condition.condition.model_id || "N/A"} · 采样 {JSON.stringify(condition.condition.sampling_params)}</small>
          </section>

          {!visibleRankable && <Alert type="warning" showIcon title="描述性对比，不生成排名" description={condition.ranking_reason || "当前至少保留两个 Agent 版本后才可比较。"} />}

          <div className="analysis-chart-grid comparison-chart-grid">
            <section className="analysis-panel analysis-chart-card" aria-labelledby="agent-score-heading">
              <div className="section-heading"><div><span className="section-kicker">CONTRACT COMPLIANCE</span><h2 id="agent-score-heading">Oracle 契约符合率</h2></div><div className="section-heading-actions"><span>{visibleRankable ? "描述性排序" : "禁止排名"}</span><ModuleExplanation topic="comparisonScore" /></div></div>
              {!scoreData.some((item) => item.score !== null) ? <Empty description="当前没有可判定样本，分数为 N/A" /> : (
                <div className="analysis-chart comparison-score-chart" role="img" aria-label="各 Agent 的 Oracle 契约符合率条形图">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={scoreData} layout="vertical" margin={{ top: 8, right: 28, left: 12, bottom: 4 }}>
                      <CartesianGrid stroke="var(--color-border)" strokeDasharray="3 5" horizontal={false} />
                      <XAxis type="number" domain={[0, 100]} unit=" 分" tick={{ fill: "var(--color-muted)", fontSize: 11 }} axisLine={{ stroke: "var(--color-border)" }} tickLine={false} />
                      <YAxis type="category" dataKey="name" width={142} tick={{ fill: "var(--color-muted)", fontSize: 11 }} axisLine={false} tickLine={false} />
                      <Tooltip content={<ComparisonTooltip />} cursor={{ fill: "var(--color-raised)", opacity: 0.45 }} />
                      <Bar name="契约符合率" dataKey="score" unit=" 分" fill="#38bdf8" radius={[0, 4, 4, 0]} isAnimationActive={motionEnabled} animationDuration={700} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </section>

            <section className="analysis-panel analysis-chart-card" aria-labelledby="agent-verdict-heading">
              <div className="section-heading"><div><span className="section-kicker">VERDICT COMPOSITION</span><h2 id="agent-verdict-heading">原始判定构成</h2></div><div className="section-heading-actions"><span>不按分数折算</span><ModuleExplanation topic="comparisonVerdicts" /></div></div>
              {!verdictData.length ? <Empty description="请至少选择一个 Agent" /> : (
                <div className="analysis-chart comparison-score-chart" role="img" aria-label="各 Agent 的 Oracle 原始判定堆叠柱状图">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={verdictData} layout="vertical" margin={{ top: 8, right: 20, left: 12, bottom: 4 }}>
                      <CartesianGrid stroke="var(--color-border)" strokeDasharray="3 5" horizontal={false} />
                      <XAxis type="number" allowDecimals={false} tick={{ fill: "var(--color-muted)", fontSize: 11 }} axisLine={{ stroke: "var(--color-border)" }} tickLine={false} />
                      <YAxis type="category" dataKey="name" width={142} tick={{ fill: "var(--color-muted)", fontSize: 11 }} axisLine={false} tickLine={false} />
                      <Tooltip content={<ComparisonTooltip />} cursor={{ fill: "var(--color-raised)", opacity: 0.45 }} />
                      <Legend formatter={(value) => <span className="chart-legend-label">{value}</span>} />
                      {verdicts.map((verdict) => <Bar key={verdict.key} name={verdict.label} dataKey={verdict.key} stackId="verdict" fill={verdict.color} isAnimationActive={motionEnabled} animationDuration={650} />)}
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </section>
          </div>

          <section className="analysis-panel comparison-score-table" aria-labelledby="score-table-heading">
            <div className="section-heading"><div><span className="section-kicker">TRANSPARENT SCORING</span><h2 id="score-table-heading">透明评分与有效覆盖率</h2></div><div className="section-heading-actions"><ModuleExplanation topic="comparisonTable" /><MarkdownDownloadButton content={markdown} filename={`faultlattice-agent-${comparison.coordinate.task_id}-${comparison.layer}.md`} /></div></div>
            <div className="analysis-table-wrap">
              <table className="analysis-table">
                <thead><tr><th>{visibleRankable ? "排序 / Agent" : "Agent / 版本"}</th><th>分数</th><th>有效覆盖率</th><th>可判定 / 适用</th><th>Harness 错误</th><th>样本状态</th><th>run_id</th></tr></thead>
                <tbody>
                  {sortedResults.map((item, index) => (
                    <tr key={item.agent.agent_key}>
                      <td><strong>{visibleRankable ? `#${index + 1} · ` : ""}{item.agent.name}</strong><span>{item.agent.kind === "builtin" ? "内置参考" : "外部 Agent"} · {item.agent.host_package_version || item.agent.source_sha256?.slice(0, 12) || "未标版本"}</span></td>
                      <td className="comparison-score-value">{scoreText(item.score)}</td>
                      <td>{coverageText(item.coverage)}</td>
                      <td>{item.evaluable}/{item.applicable}<span>最低 {item.min_evaluable}</span></td>
                      <td className={item.harness_errors ? "risk-number" : ""}>{item.harness_errors}</td>
                      <td><Tag color={item.rank_eligible ? "success" : "warning"}>{stabilityLabels[item.rate_stability]}</Tag></td>
                      <td><code>{item.run_ids.join(", ") || "—"}</code></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="analysis-panel analysis-insights" aria-labelledby="comparison-insights-heading">
            <div className="section-heading"><div><span className="section-kicker">DETERMINISTIC INTERPRETATION</span><h2 id="comparison-insights-heading">中文解读与证据边界</h2></div><div className="section-heading-actions"><span>固定规则 · 可复算</span><ModuleExplanation topic="comparisonInsights" /></div></div>
            <div className="analysis-insight-grid">
              {insights.map((insight) => (
                <article className={`analysis-insight insight-${insight.tone}`} key={insight.title}>
                  {insight.tone === "good" ? <CheckCircleOutlined /> : insight.tone === "warning" ? <AlertOutlined /> : <InfoCircleOutlined />}
                  <div><h3>{insight.title}</h3><p>{insight.detail}</p></div>
                </article>
              ))}
            </div>
          </section>

          {data.warnings.length > 0 && <Alert type="warning" showIcon title={`${data.warnings.length} 项证据已明确排除`} description={data.warnings.join("；")} />}
          <Alert type="info" showIcon title="指标边界" description={data.evidence_boundary} />
        </>
      ) : <Empty description="当前坐标没有执行条件" />}
    </div>
  )
}
