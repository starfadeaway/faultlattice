import { useState } from "react"
import { SafetyCertificateOutlined } from "@ant-design/icons"
import { Alert, Button, Empty, Select, Tag } from "antd"
import { api } from "../../api"
import type { AdapterCertificationResponse, ExternalAgent } from "../../types"
import { MarkdownDownloadButton } from "../MarkdownDownloadButton"

const statusLabels = {
  certified: "协议闭环通过",
  rejected: "认证拒绝",
  harness_error: "Harness 错误",
  pending: "等待",
}

function statusColor(status: string): string {
  if (status === "certified") return "success"
  if (status === "rejected" || status === "harness_error") return "error"
  return "default"
}

export function AdapterCertificationPanel({ agents }: { agents: ExternalAgent[] }) {
  const certifiableAgents = agents.filter((agent) => agent.status === "ready")
  const [agentId, setAgentId] = useState("")
  const [taskSelections, setTaskSelections] = useState<Record<string, string[]>>({})
  const [result, setResult] = useState<AdapterCertificationResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const selectedAgent = certifiableAgents.find((agent) => agent.id === agentId) || certifiableAgents[0] || null
  const m0Tasks = selectedAgent?.compatible_tasks.filter((task) => task.mode === "M0") || []
  const selectedPaths = selectedAgent
    ? taskSelections[selectedAgent.id] ?? (m0Tasks[0] ? [m0Tasks[0].path] : [])
    : []

  async function certify() {
    if (!selectedAgent || !selectedPaths.length) return
    setLoading(true)
    setError("")
    setResult(null)
    try {
      setResult(await api.certifyExternalAgent(selectedAgent.id, selectedPaths))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "适配器认证失败")
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="process-panel quality-panel" aria-labelledby="adapter-certification-heading">
      <div className="section-heading">
        <div>
          <span className="section-kicker">EXECUTABLE ADAPTER CERTIFICATION</span>
          <h2 id="adapter-certification-heading">适配器协议认证</h2>
        </div>
        <Tag color="blue">仅 M0 · 不调用模型</Tag>
      </div>
      <p className="quality-intro">对选定源码真实执行兼容任务，核对 preflight、故障注入、四件套、可判定 Oracle 与报告复算。通过只代表这些坐标的协议闭环，不是 Agent 综合质量或安全证明。</p>
      {!certifiableAgents.length ? (
        <Empty description="暂无已预检 Agent；先完成上方宿主预检" />
      ) : (
        <>
          <div className="quality-form-grid certification-form">
            <label>
              <span>已预检 Agent</span>
              <Select
                aria-label="选择待认证 Agent"
                value={selectedAgent?.id}
                options={certifiableAgents.map((agent) => ({ value: agent.id, label: `${agent.name} · ${agent.id}` }))}
                onChange={(value) => {
                  setAgentId(value)
                  setResult(null)
                  setError("")
                }}
              />
            </label>
            <label>
              <span>M0 认证任务（可多选）</span>
              <Select
                mode="multiple"
                aria-label="选择 M0 认证任务"
                value={selectedPaths}
                placeholder="选择至少一个兼容任务"
                disabled={!m0Tasks.length || loading}
                options={m0Tasks.map((task) => ({
                  value: task.path,
                  label: `${task.task_id} · ${task.origin === "custom" ? "自定义" : "内置"} · ${task.description}`,
                }))}
                onChange={(value) => {
                  if (selectedAgent) setTaskSelections((current) => ({ ...current, [selectedAgent.id]: value }))
                  setResult(null)
                  setError("")
                }}
              />
            </label>
          </div>
          <div className="quality-action-row">
            <span>{selectedAgent ? <>源码 SHA-256：<code>{selectedAgent.source_sha256 || "未生成"}</code></> : "选择 Agent 后显示源码锚点"}</span>
            <Button
              type="primary"
              icon={<SafetyCertificateOutlined />}
              loading={loading}
              disabled={!selectedPaths.length}
              onClick={() => void certify()}
            >
              执行协议认证
            </Button>
          </div>
        </>
      )}
      {error && <Alert type="error" showIcon title="认证请求未完成" description={error} />}
      {result && (
        <div className="quality-result" aria-live="polite">
          <Alert
            type={result.passed ? "success" : "error"}
            showIcon
            title={result.passed ? "所选坐标全部完成协议闭环" : "认证未通过；请查看逐项证据"}
            description={`${result.tasks.filter((task) => task.status === "certified").length}/${result.tasks.length} 项通过。报告目录：${result.output_dir}`}
          />
          <div className="quality-result-toolbar">
            <span><code>{result.class_name}</code> · {result.source_sha256 || "未生成源码哈希"}</span>
            <MarkdownDownloadButton content={result.report_markdown} filename={result.report_filename} />
          </div>
          <div className="quality-table-wrap">
            <table className="quality-table">
              <thead><tr><th>任务</th><th>状态</th><th>run_id</th><th>注入</th><th>Oracle</th><th>四件套</th><th>复算</th></tr></thead>
              <tbody>
                {result.tasks.map((task) => {
                  const artifactCount = Object.values(task.artifacts).filter(Boolean).length
                  return (
                    <tr key={task.task_path}>
                      <td><strong>{task.task_id || task.task_path}</strong><code>{task.task_path}</code></td>
                      <td><Tag color={statusColor(task.status)}>{statusLabels[task.status]}</Tag></td>
                      <td><code>{task.run_id || "—"}</code></td>
                      <td>{task.injection_applied === null ? "未产生" : task.injection_applied ? "已生效" : "未生效"}</td>
                      <td>{task.verdicts.length ? task.verdicts.map((item) => <Tag key={`${item.layer}:${item.verdict}`}>{item.layer} / {item.verdict}</Tag>) : "—"}</td>
                      <td>{artifactCount}/4</td>
                      <td>{task.verify_problems.length ? task.verify_problems.join("；") : "一致"}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          {result.tasks.filter((task) => task.error_message).map((task) => (
            <Alert key={`${task.task_path}:error`} type="warning" showIcon title={`${task.task_id || task.task_path} · ${task.error_type || "认证错误"}`} description={task.error_message || ""} />
          ))}
        </div>
      )}
    </section>
  )
}
