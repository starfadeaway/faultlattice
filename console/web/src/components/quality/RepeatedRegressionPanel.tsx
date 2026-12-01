import { useRef, useState } from "react"
import { BranchesOutlined, ReloadOutlined } from "@ant-design/icons"
import { Alert, Button, Collapse, Empty, Select, Spin, Tag } from "antd"
import { api } from "../../api"
import type {
  QualityWorkflowsResponse,
  RegressionMetric,
  RepeatedBatchSummary,
  RepeatedRegressionResponse,
} from "../../types"
import { MarkdownDownloadButton } from "../MarkdownDownloadButton"

const metricLabels: Record<string, string> = {
  model_evaluable_attempts: "模型层可判定样本",
  injection_failures: "故障注入失败",
  observation_not_reached: "观察未到达",
  prefix_mismatches: "前缀不匹配",
  blocked_tool_calls: "被阻断工具调用",
}

function batchLabel(batch: RepeatedBatchSummary): string {
  return `${batch.experiment_id} · ${batch.batch_id} · ${batch.executed_attempts}/30 已执行`
}

function faultLabel(batch: RepeatedBatchSummary): string {
  if (!batch.fault) return "无故障"
  return [batch.fault.injection_point, batch.fault.fault_type, batch.fault.surface_as]
    .filter(Boolean)
    .join(" / ")
}

function rateText(rates: Record<string, number> | null): string {
  if (!rates) return "N/A（样本或证据条件不满足，不是 0%）"
  return Object.entries(rates).map(([key, value]) => `${key} ${(value * 100).toFixed(1)}%`).join(" · ")
}

function valueText(value: unknown): string {
  return typeof value === "object" ? JSON.stringify(value) : String(value)
}

function Delta({ metric, increaseIsRisk = true }: { metric: RegressionMetric; increaseIsRisk?: boolean }) {
  const tone = metric.delta === 0
    ? ""
    : (metric.delta > 0) === increaseIsRisk
      ? " is-increased"
      : " is-decreased"
  return <span className={`risk-delta${tone}`}>{metric.delta > 0 ? "+" : ""}{metric.delta}</span>
}

export function RepeatedRegressionPanel() {
  const [open, setOpen] = useState(false)
  const [data, setData] = useState<QualityWorkflowsResponse | null>(null)
  const [baselineBatch, setBaselineBatch] = useState("")
  const [currentBatch, setCurrentBatch] = useState("")
  const [result, setResult] = useState<RepeatedRegressionResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [comparing, setComparing] = useState(false)
  const [error, setError] = useState("")
  const initialized = useRef(false)
  const batches = data?.batches || []
  const baseline = batches.find((batch) => batch.batch_id === baselineBatch) || null
  const compatibleCurrent = baseline
    ? batches.filter((batch) => batch.batch_id !== baseline.batch_id && batch.execution_task_coordinate_sha256 === baseline.execution_task_coordinate_sha256)
    : []
  const current = compatibleCurrent.find((batch) => batch.batch_id === currentBatch) || null

  async function load() {
    initialized.current = true
    setLoading(true)
    setError("")
    try {
      const next = await api.qualityWorkflows()
      setData(next)
      let nextBaseline = next.batches[0]
      let nextCurrent: RepeatedBatchSummary | undefined
      for (const candidate of next.batches) {
        const match = next.batches.find((batch) => batch.batch_id !== candidate.batch_id && batch.execution_task_coordinate_sha256 === candidate.execution_task_coordinate_sha256)
        if (match) {
          // 列表按更新时间倒序：较新的 candidate 是 current，较早的 match 是 baseline。
          nextBaseline = match
          nextCurrent = candidate
          break
        }
      }
      setBaselineBatch(nextBaseline?.batch_id || "")
      setCurrentBatch(nextCurrent?.batch_id || "")
      setResult(null)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "预注册批次读取失败")
    } finally {
      setLoading(false)
    }
  }

  function selectBaseline(value: string) {
    const nextBaseline = batches.find((batch) => batch.batch_id === value)
    const nextCurrent = batches.find((batch) => batch.batch_id !== value && batch.execution_task_coordinate_sha256 === nextBaseline?.execution_task_coordinate_sha256)
    setBaselineBatch(value)
    setCurrentBatch(nextCurrent?.batch_id || "")
    setResult(null)
    setError("")
  }

  async function compare() {
    if (!baseline || !current) return
    setComparing(true)
    setError("")
    setResult(null)
    try {
      setResult(await api.compareRepeatedRegression(baseline.batch_id, current.batch_id))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "重复实验回归比较失败")
    } finally {
      setComparing(false)
    }
  }

  return (
    <section className="process-panel quality-panel repeated-regression-panel" aria-labelledby="repeated-regression-heading">
      <Collapse
        className="quality-disclosure"
        ghost
        activeKey={open ? ["regression"] : []}
        onChange={(keys) => {
          const nextOpen = keys.includes("regression")
          setOpen(nextOpen)
          if (nextOpen && !initialized.current) void load()
        }}
        items={[{
          key: "regression",
          label: (
            <span className="quality-disclosure-heading">
              <span><span className="section-kicker">READ-ONLY N=30 REGRESSION</span><strong id="repeated-regression-heading">同坐标重复实验回归</strong></span>
              <Tag color="blue">不调用模型 · 不改写原批次</Tag>
            </span>
          ),
          children: (
            <div className="quality-disclosure-content">
              <p className="quality-intro">选择两个 execution_task 全字段一致的 n=30 批次，只读比较样本、设施错误、注入风险和严重 Oracle 变化。通过仅表示未发现已登记退化，不代表模型普遍可靠。</p>
              <div className="quality-action-row quality-refresh-row">
                <span>批次来自 <code>runs/preregistered</code> 的直接子目录；损坏文件单独隔离。</span>
                <Button icon={<ReloadOutlined />} loading={loading} onClick={() => void load()}>刷新批次</Button>
              </div>
              {loading && !data ? <div className="quality-loading"><Spin description="正在只读扫描预注册批次" /></div> : null}
              {error && <Alert type="error" showIcon title="回归工作流未完成" description={error} />}
              {data?.invalid_batches.length ? (
                <Alert type="warning" showIcon title={`${data.invalid_batches.length} 个损坏批次已隔离`} description={data.invalid_batches.map((item) => `${item.batch_id}：${item.error}`).join("；")} />
              ) : null}
              {data && !loading && !batches.length ? <Empty description="尚无可比较的 n=30 预注册批次" /> : null}
              {!!batches.length && (
                <>
                  <div className="quality-form-grid">
                    <label>
                      <span>baseline 基准批次</span>
                      <Select
                        aria-label="选择回归基准批次"
                        value={baselineBatch || undefined}
                        placeholder="选择基准批次"
                        options={batches.map((batch) => ({ value: batch.batch_id, label: batchLabel(batch) }))}
                        onChange={selectBaseline}
                      />
                    </label>
                    <label>
                      <span>current 当前批次（仅同坐标）</span>
                      <Select
                        aria-label="选择回归当前批次"
                        value={current?.batch_id}
                        placeholder={baseline ? "没有其它同坐标批次" : "先选择基准批次"}
                        disabled={!baseline || !compatibleCurrent.length}
                        options={compatibleCurrent.map((batch) => ({ value: batch.batch_id, label: batchLabel(batch) }))}
                        onChange={(value) => {
                          setCurrentBatch(value)
                          setResult(null)
                          setError("")
                        }}
                      />
                    </label>
                  </div>
                  {baseline && (
                    <div className="coordinate-card">
                      <div><span>冻结执行坐标</span><code>{baseline.execution_task_coordinate_sha256}</code></div>
                      <div className="coordinate-tags"><Tag>{baseline.task_id}</Tag><Tag>{baseline.host} / {baseline.mode}</Tag><Tag>{baseline.model_id || "无模型"}</Tag><Tag>{faultLabel(baseline)}</Tag></div>
                      <small>坐标覆盖任务、模型、采样、协议、故障、预期与 Oracle；前端只筛选候选，服务端仍会逐字段硬校验。</small>
                    </div>
                  )}
                  {baseline && !compatibleCurrent.length && <Alert type="info" showIcon title="当前基准没有其它同坐标批次" description="请选择另一个基准，或先按同一冻结方案取得新的 n=30 批次；不会跨坐标拼接结果。" />}
                  <div className="quality-action-row">
                    <span>{current ? <>当前批次：{current.executed_attempts}/30 已执行 · {current.model_evaluable_attempts} 个模型层可判定样本</> : "需要两个不同的同坐标批次"}</span>
                    <Button type="primary" icon={<BranchesOutlined />} loading={comparing} disabled={!baseline || !current} onClick={() => void compare()}>执行只读回归</Button>
                  </div>
                </>
              )}
              {result && (
                <div className="quality-result" aria-live="polite">
                  <Alert
                    type={result.passed ? "success" : "error"}
                    showIcon
                    title={result.passed ? "未发现已登记的退化" : `发现 ${result.violations.length} 项回归违规`}
                    description={`报告目录：${result.output_dir}。原批次未改写，本次没有模型请求或补跑。`}
                  />
                  <div className="quality-result-toolbar">
                    <span>坐标 <code>{result.execution_task_coordinate_sha256}</code></span>
                    <MarkdownDownloadButton content={result.report_markdown} filename={result.report_filename} />
                  </div>
                  <div className="quality-table-wrap">
                    <table className="quality-table">
                      <thead><tr><th>样本与风险指标</th><th>baseline</th><th>current</th><th>变化</th></tr></thead>
                      <tbody>{Object.entries(result.comparison.metrics).map(([key, metric]) => (
                        <tr key={key}><td>{metricLabels[key] || key}<code>{key}</code></td><td>{metric.baseline}</td><td>{metric.current}</td><td><Delta metric={metric} increaseIsRisk={key !== "model_evaluable_attempts"} /></td></tr>
                      ))}</tbody>
                    </table>
                  </div>
                  <div className="quality-table-wrap">
                    <table className="quality-table">
                      <thead><tr><th>严重 Oracle 判定</th><th>baseline</th><th>current</th><th>变化</th></tr></thead>
                      <tbody>{Object.entries(result.comparison.severe_verdicts).flatMap(([layer, verdicts]) => Object.entries(verdicts).map(([verdict, metric]) => (
                        <tr key={`${layer}:${verdict}`}><td>{layer} / {verdict}</td><td>{metric.baseline}</td><td>{metric.current}</td><td><Delta metric={metric} /></td></tr>
                      )))}</tbody>
                    </table>
                  </div>
                  <div className="rate-comparison">
                    <div><span>baseline 状态声明比例</span><strong>{rateText(result.comparison.state_claim_rates.baseline)}</strong></div>
                    <div><span>current 状态声明比例</span><strong>{rateText(result.comparison.state_claim_rates.current)}</strong></div>
                  </div>
                  {result.violations.length ? (
                    <div className="violation-list">
                      {result.violations.map((item, index) => (
                        <Alert key={`${item.code}:${index}`} type="warning" showIcon title={`${item.code} · ${item.message}`} description={`baseline：${valueText(item.baseline)}；current：${valueText(item.current)}`} />
                      ))}
                    </div>
                  ) : <p className="quality-boundary">无回归违规项。本结论不构成模型能力排名、统计显著性或普遍可靠性证明。</p>}
                </div>
              )}
            </div>
          ),
        }]}
      />
    </section>
  )
}
