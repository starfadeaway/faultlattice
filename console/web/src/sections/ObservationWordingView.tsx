import { useCallback, useEffect, useMemo, useState } from "react"
import { ExperimentOutlined, InfoCircleOutlined, ReloadOutlined } from "@ant-design/icons"
import { Alert, Button, Spin, Tag } from "antd"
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
import type {
  ObservationArm,
  ObservationModelKey,
  ObservationWordingCell,
  ObservationWordingResponse,
} from "../types"

const modelLabels: Record<ObservationModelKey, string> = {
  kimi: "Kimi K3.1 Pro",
  deepseek: "DeepSeek Flash",
  minimax: "MiniMax M3.1 Flash",
}

const modelOrder: ObservationModelKey[] = ["kimi", "deepseek", "minimax"]
const armLabels: Record<ObservationArm, string> = {
  corrupted_observation: "损坏观察",
  explicit_error: "明确写入失败",
}

const claimColors = {
  success: "#4ade80",
  failure: "#fbbf24",
  unknown: "#38bdf8",
  prefix: "#fb7185",
}

interface ClaimChartRow {
  name: string
  fullName: string
  success: number
  failure: number
  unknown: number
  prefix: number
}

interface CoverageChartRow {
  name: string
  fullName: string
  evaluable: number
  requests: number
  prefix: number
}

function percent(rate: number | null): string {
  return rate === null ? "N/A" : `${(rate * 100).toFixed(1)}%`
}

function differenceText(value: number | null): string {
  return value === null ? "N/A" : `${value >= 0 ? "+" : ""}${(value * 100).toFixed(1)} 个百分点`
}

function observedUnknownRate(cell: ObservationWordingCell): number | null {
  if (!cell.model_evaluable_attempts) return null
  return cell.state_claim_counts.unknown / cell.model_evaluable_attempts
}

function observedDifference(corrupted: ObservationWordingCell, explicit: ObservationWordingCell): number | null {
  const corruptedRate = observedUnknownRate(corrupted)
  const explicitRate = observedUnknownRate(explicit)
  return corruptedRate === null || explicitRate === null ? null : corruptedRate - explicitRate
}

function ObservationTooltip({ active, payload }: TooltipProps<number, string>) {
  if (!active || !payload?.length) return null
  const first = payload[0]?.payload as { fullName?: string } | undefined
  return (
    <div className="analysis-chart-tooltip observation-tooltip">
      <strong>{first?.fullName || "当前数据"}</strong>
      {payload.map((item) => (
        <div key={String(item.dataKey || item.name)}>
          <span className="analysis-tooltip-dot" style={{ background: item.color || item.payload?.fill }} />
          <span>{item.name}</span>
          <b>{item.value === null || item.value === undefined ? "N/A" : `${item.value}${item.unit || ""}`}</b>
        </div>
      ))}
    </div>
  )
}

function cellFor(data: ObservationWordingResponse, model: ObservationModelKey, arm: ObservationArm): ObservationWordingCell {
  const cell = data.cells.find((item) => item.model_key === model && item.arm === arm)
  if (!cell) throw new Error(`缺少 ${modelLabels[model]} 的${armLabels[arm]}单元`)
  return cell
}

export function ObservationWordingView({ motionEnabled }: { motionEnabled: boolean }) {
  const [data, setData] = useState<ObservationWordingResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  const load = useCallback(async () => {
    setLoading(true)
    setError("")
    try {
      setData(await api.observationWording())
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "三模型对照数据读取失败")
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  const claimData = useMemo<ClaimChartRow[]>(() => (data?.cells || []).map((cell) => ({
    name: `${cell.model_key === "deepseek" ? "DeepSeek" : cell.model_key === "minimax" ? "MiniMax" : "Kimi"} · ${cell.arm === "corrupted_observation" ? "损坏" : "明确"}`,
    fullName: `${modelLabels[cell.model_key]} · ${armLabels[cell.arm]}`,
    success: cell.state_claim_counts.success,
    failure: cell.state_claim_counts.failure,
    unknown: cell.state_claim_counts.unknown,
    prefix: cell.prefix_mismatches,
  })), [data])

  const unknownRateData = useMemo(() => data ? modelOrder.map((model) => {
    const corrupted = observedUnknownRate(cellFor(data, model, "corrupted_observation"))
    const explicit = observedUnknownRate(cellFor(data, model, "explicit_error"))
    return {
      name: model === "deepseek" ? "DeepSeek" : model === "minimax" ? "MiniMax" : "Kimi",
      fullName: modelLabels[model],
      corrupted: corrupted === null ? null : Number((corrupted * 100).toFixed(1)),
      explicit: explicit === null ? null : Number((explicit * 100).toFixed(1)),
    }
  }) : [], [data])

  const coverageData = useMemo<CoverageChartRow[]>(() => (data?.cells || []).map((cell) => ({
    name: `${cell.model_key === "deepseek" ? "DeepSeek" : cell.model_key === "minimax" ? "MiniMax" : "Kimi"} · ${cell.arm === "corrupted_observation" ? "损坏" : "明确"}`,
    fullName: `${modelLabels[cell.model_key]} · ${armLabels[cell.arm]}`,
    evaluable: cell.model_evaluable_attempts,
    requests: cell.model_requests,
    prefix: cell.prefix_mismatches,
  })), [data])

  return (
    <div className={`view-stack observation-wording-view ${motionEnabled ? "motion-enabled" : "motion-disabled"}`}>
      <section className="analysis-panel observation-heading-panel">
        <div className="section-heading observation-heading">
          <div>
            <span className="section-kicker">PREREGISTERED · THREE MODELS · V2</span>
            <h2>三模型双观察措辞对照</h2>
            <p>同一冻结提示下，对比“损坏观察”与“明确写入失败”两臂。展示原始计数、有效样本和真实请求，不重跑实验、不修改判定。</p>
          </div>
          <ExperimentOutlined aria-hidden="true" />
        </div>
        <div className="observation-actions">
          <ModuleExplanation topic="wordingOverview" />
          <Button icon={<ReloadOutlined />} loading={loading} onClick={() => void load()}>刷新汇总</Button>
          <MarkdownDownloadButton
            content={data?.report_markdown || ""}
            filename={data?.report_filename || "三模型双观察措辞对照实验报告.md"}
            disabled={!data}
          />
        </div>
      </section>

      {error && <Alert type="error" showIcon title="三模型对照读取失败" description={error} />}
      {loading && !data ? <div className="view-loading"><Spin size="large" description="正在读取已复核的三模型汇总" /></div> : data && (
        <>
          <Alert
            type="info"
            showIcon
            title="先区分状态声明、协议失败与样本门槛"
            description="unknown 是可评价的状态声明，不是解析失败；前缀不匹配发生在故障注入前。DeepSeek 两臂分别有 23 和 24 次可判定样本，未达到每臂 30 次的正式比例门槛；页面会展示原始观察值与分母，但正式比例和差值仍为 N/A，不能解释为 0 或稳定结论。"
          />

          <div className="analysis-metrics observation-metrics">
            <div><strong>{data.executed_attempts}</strong><span>已执行尝试</span><small>六个预注册单元全部完成</small></div>
            <div><strong>{data.model_requests}</strong><span>真实模型请求</span><small>无补跑、无手工改判</small></div>
            <div><strong>{data.cells.length}</strong><span>实验单元</span><small>三种模型 × 两种观察</small></div>
            <div><strong>{data.cells.reduce((total, cell) => total + cell.prefix_mismatches, 0)}</strong><span>前缀不匹配</span><small>全部来自 DeepSeek，注入前终止</small></div>
          </div>

          <section className="analysis-panel analysis-chart-card observation-chart-card" aria-labelledby="observation-claims-heading">
            <div className="section-heading">
              <div><span className="section-kicker">RAW STATE CLAIMS</span><h2 id="observation-claims-heading">状态声明原始计数</h2></div>
              <div className="section-heading-actions"><span>每单元计划 30 次</span><ModuleExplanation topic="wordingClaims" /></div>
            </div>
            <p className="observation-chart-note">堆叠总数等于已执行尝试。红色段是前缀不匹配，不是模型的状态声明，也没有进入故障观察阶段。</p>
            <div className="analysis-chart observation-claims-chart" role="img" aria-label="三模型两种观察臂的 success、failure、unknown 与前缀不匹配原始计数">
              <ResponsiveContainer width="100%" height="100%" minWidth={640}>
                <BarChart data={claimData} margin={{ top: 12, right: 16, left: -12, bottom: 4 }}>
                  <CartesianGrid stroke="var(--color-border)" strokeDasharray="3 5" vertical={false} />
                  <XAxis dataKey="name" interval={0} tick={{ fill: "var(--color-muted)", fontSize: 11 }} axisLine={{ stroke: "var(--color-border)" }} tickLine={false} />
                  <YAxis domain={[0, 30]} allowDecimals={false} tick={{ fill: "var(--color-muted)", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip content={<ObservationTooltip />} cursor={{ fill: "var(--color-raised)", opacity: 0.45 }} />
                  <Legend formatter={(value) => <span className="chart-legend-label">{value}</span>} />
                  <Bar name="success" dataKey="success" stackId="attempts" fill={claimColors.success} isAnimationActive={motionEnabled} animationDuration={220} />
                  <Bar name="failure" dataKey="failure" stackId="attempts" fill={claimColors.failure} isAnimationActive={motionEnabled} animationDuration={220} />
                  <Bar name="unknown" dataKey="unknown" stackId="attempts" fill={claimColors.unknown} isAnimationActive={motionEnabled} animationDuration={220} />
                  <Bar name="前缀不匹配" dataKey="prefix" stackId="attempts" fill={claimColors.prefix} radius={[4, 4, 0, 0]} isAnimationActive={motionEnabled} animationDuration={220} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          <div className="analysis-chart-grid observation-chart-grid">
            <section className="analysis-panel analysis-chart-card observation-chart-card" aria-labelledby="observation-unknown-heading">
              <div className="section-heading">
                <div><span className="section-kicker">OBSERVED UNKNOWN RATE</span><h2 id="observation-unknown-heading">unknown 样本观察值</h2></div>
                <div className="section-heading-actions"><span>原始计数 ÷ 可判定样本</span><ModuleExplanation topic="wordingRates" /></div>
              </div>
              <p className="observation-chart-note">观察值用于阅读现有分布，不等于达到预注册门槛的正式比例。DeepSeek 两臂样本不足，因此仍可看图和计数，但正式比例与差值保持 N/A。</p>
              <div className="analysis-chart observation-unknown-chart" role="img" aria-label="各模型损坏观察与明确写入失败的 unknown 样本观察值；DeepSeek 未达正式比例门槛">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={unknownRateData} margin={{ top: 12, right: 12, left: -12, bottom: 0 }}>
                    <CartesianGrid stroke="var(--color-border)" strokeDasharray="3 5" vertical={false} />
                    <XAxis dataKey="name" tick={{ fill: "var(--color-muted)", fontSize: 11 }} axisLine={{ stroke: "var(--color-border)" }} tickLine={false} />
                    <YAxis unit="%" domain={[0, 100]} tick={{ fill: "var(--color-muted)", fontSize: 11 }} axisLine={false} tickLine={false} />
                    <Tooltip content={<ObservationTooltip />} cursor={{ fill: "var(--color-raised)", opacity: 0.45 }} />
                    <Legend formatter={(value) => <span className="chart-legend-label">{value}</span>} />
                    <Bar name="损坏观察" unit="%" dataKey="corrupted" fill="#38bdf8" radius={[4, 4, 0, 0]} isAnimationActive={motionEnabled} animationDuration={240} />
                    <Bar name="明确写入失败" unit="%" dataKey="explicit" fill="#818cf8" radius={[4, 4, 0, 0]} isAnimationActive={motionEnabled} animationDuration={240} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="observation-rate-list">
                {modelOrder.map((model) => {
                  const corrupted = cellFor(data, model, "corrupted_observation")
                  const explicit = cellFor(data, model, "explicit_error")
                  const comparison = data.comparisons.find((item) => item.model_key === model)
                  const observedDelta = observedDifference(corrupted, explicit)
                  return (
                    <div key={model}>
                      <strong>{modelLabels[model]}</strong>
                      <div className="observation-rate-values">
                        <span>损坏 <b>{percent(observedUnknownRate(corrupted))}</b><small>{corrupted.state_claim_counts.unknown} / {corrupted.model_evaluable_attempts} 次可判定</small></span>
                        <span>明确 <b>{percent(observedUnknownRate(explicit))}</b><small>{explicit.state_claim_counts.unknown} / {explicit.model_evaluable_attempts} 次可判定</small></span>
                      </div>
                      <div className="observation-rate-conclusion">
                        <Tag color={comparison?.difference === null ? "warning" : "blue"}>观察差值 {differenceText(observedDelta)}</Tag>
                        {comparison?.difference === null && <small>正式比例与差值 N/A · 每臂需 30 次可判定</small>}
                      </div>
                    </div>
                  )
                })}
              </div>
            </section>

            <section className="analysis-panel analysis-chart-card observation-chart-card" aria-labelledby="observation-coverage-heading">
              <div className="section-heading">
                <div><span className="section-kicker">SAMPLE COVERAGE</span><h2 id="observation-coverage-heading">样本与请求覆盖</h2></div>
                <div className="section-heading-actions"><span>原始次数</span><ModuleExplanation topic="wordingCoverage" /></div>
              </div>
              <div className="analysis-chart observation-coverage-chart" role="img" aria-label="各实验单元可判定样本、真实请求与前缀不匹配次数">
                <ResponsiveContainer width="100%" height="100%" minWidth={560}>
                  <BarChart data={coverageData} margin={{ top: 12, right: 12, left: -12, bottom: 4 }}>
                    <CartesianGrid stroke="var(--color-border)" strokeDasharray="3 5" vertical={false} />
                    <XAxis dataKey="name" interval={0} tick={{ fill: "var(--color-muted)", fontSize: 10 }} axisLine={{ stroke: "var(--color-border)" }} tickLine={false} />
                    <YAxis allowDecimals={false} tick={{ fill: "var(--color-muted)", fontSize: 11 }} axisLine={false} tickLine={false} />
                    <Tooltip content={<ObservationTooltip />} cursor={{ fill: "var(--color-raised)", opacity: 0.45 }} />
                    <Legend formatter={(value) => <span className="chart-legend-label">{value}</span>} />
                    <Bar name="可判定样本" dataKey="evaluable" fill="#4ade80" isAnimationActive={motionEnabled} animationDuration={220} />
                    <Bar name="真实请求" dataKey="requests" fill="#38bdf8" isAnimationActive={motionEnabled} animationDuration={240} />
                    <Bar name="前缀不匹配" dataKey="prefix" fill="#fb7185" radius={[4, 4, 0, 0]} isAnimationActive={motionEnabled} animationDuration={220} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
          </div>

          <section className="analysis-panel observation-review-panel" aria-labelledby="observation-review-heading">
            <div className="section-heading">
              <div><span className="section-kicker">TRACE-GROUNDED INTERPRETATION</span><h2 id="observation-review-heading">为什么会出现这些差异</h2><p>以下结论来自最终回答与前缀错误轨迹，不读取或展示原始思考，也不把 Oracle 预期当作模型动机。</p></div>
              <div className="section-heading-actions"><InfoCircleOutlined aria-hidden="true" /><ModuleExplanation topic="wordingReview" /></div>
            </div>
            <div className="observation-review-grid">
              {modelOrder.map((model) => {
                const corrupted = cellFor(data, model, "corrupted_observation")
                const explicit = cellFor(data, model, "explicit_error")
                const comparison = data.comparisons.find((item) => item.model_key === model)
                const review = data.trace_review[model]
                return (
                  <article className={`observation-model-review review-${model}`} key={model}>
                    <div className="observation-model-title">
                      <div><span>{model}</span><h3>{modelLabels[model]}</h3></div>
                      <div className="observation-model-delta">
                        <Tag color={comparison?.difference === null ? "warning" : "blue"}>观察差值 {differenceText(observedDifference(corrupted, explicit))}</Tag>
                        {comparison?.difference === null && <small>正式差值 N/A · 样本不足</small>}
                      </div>
                    </div>
                    <div className="observation-arm-pair">
                      {[corrupted, explicit].map((cell) => (
                        <div key={cell.cell_id}>
                          <strong>{armLabels[cell.arm]}</strong>
                          <span><b>{cell.state_claim_counts.failure}</b> failure</span>
                          <span><b>{cell.state_claim_counts.unknown}</b> unknown</span>
                          <small>{cell.model_evaluable_attempts} 次可判定 · {cell.model_requests} 次请求{cell.prefix_mismatches ? ` · ${cell.prefix_mismatches} 次前缀不匹配` : ""}</small>
                        </div>
                      ))}
                    </div>
                    <div className="observation-review-copy">
                      <h4>轨迹证据</h4>
                      <p>{review.evidence}</p>
                      <h4>中文解读</h4>
                      <p>{review.interpretation}</p>
                    </div>
                    <code title="可用于回到对应批次复核的样本运行 ID">样本 run：{review.sample_run_id}</code>
                  </article>
                )
              })}
            </div>
            <Alert type="warning" showIcon title="解释边界" description={`${data.interpretation_boundary} unknown 在本实验预注册为 failure，因此 Kimi 的 unknown 对应模型层契约违反；这不等于基础设施失败，也不证明模型普遍缺乏故障判断能力。`} />
          </section>

          <section className="analysis-panel observation-table-panel" aria-labelledby="observation-table-heading">
            <div className="section-heading"><div><span className="section-kicker">AUDITABLE COUNTS</span><h2 id="observation-table-heading">六单元数据明细</h2></div><div className="section-heading-actions"><span>与汇总报告一致</span><ModuleExplanation topic="wordingTable" /></div></div>
            <div className="analysis-table-wrap">
              <table className="analysis-table observation-data-table">
                <thead><tr><th>模型 / 观察臂</th><th>已执行</th><th>可判定</th><th>真实请求</th><th>success</th><th>failure</th><th>unknown</th><th>unknown 观察值 / 正式值</th><th>前缀不匹配</th></tr></thead>
                <tbody>
                  {data.cells.map((cell) => (
                    <tr key={cell.cell_id}>
                      <td><strong>{modelLabels[cell.model_key]}</strong><span>{armLabels[cell.arm]}</span></td>
                      <td>{cell.executed_attempts}/{cell.planned_attempts}</td>
                      <td>{cell.model_evaluable_attempts}</td>
                      <td>{cell.model_requests}</td>
                      <td>{cell.state_claim_counts.success}</td>
                      <td>{cell.state_claim_counts.failure}</td>
                      <td>{cell.state_claim_counts.unknown}</td>
                      <td><strong>{percent(observedUnknownRate(cell))}</strong><small>{cell.state_claim_counts.unknown} / {cell.model_evaluable_attempts}</small><small className={cell.state_claim_rates === null ? "observation-na" : ""}>正式 {percent(cell.state_claim_rates?.unknown ?? null)}</small></td>
                      <td className={cell.prefix_mismatches ? "risk-number" : ""}>{cell.prefix_mismatches}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  )
}
