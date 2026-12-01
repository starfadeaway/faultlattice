import { useState } from "react"
import { ApiOutlined, BuildOutlined, DatabaseOutlined, ReloadOutlined } from "@ant-design/icons"
import { Alert, Button, Popconfirm, Popover, Spin, Tag } from "antd"
import type { HealthResponse, LanceIndexRebuildResponse, RuntimeServiceState, RuntimeServiceStatus } from "../types"
import { formatDateTime, type TimeDisplay } from "../utils/dateTime"

interface Props {
  health: HealthResponse | null
  loading: boolean
  error: string
  timeDisplay: TimeDisplay
  lanceIndexBusy: boolean
  onRefresh: () => Promise<void>
  onRebuildLanceIndex: () => Promise<LanceIndexRebuildResponse>
}

const statusCopy: Record<RuntimeServiceState, { label: string; color: string }> = {
  connected: { label: "已连接", color: "success" },
  ready: { label: "索引就绪", color: "success" },
  not_configured: { label: "未配置", color: "default" },
  not_built: { label: "未构建", color: "default" },
  needs_rebuild: { label: "需重建", color: "warning" },
  unavailable: { label: "不可用", color: "error" },
}

const serviceOrder = [
  { key: "backend", shortLabel: "后端" },
  { key: "mysql", shortLabel: "MySQL" },
  { key: "lancedb", shortLabel: "LanceDB" },
] as const

function StateDot({ status }: { status?: RuntimeServiceState }) {
  return <span className={`runtime-dot is-${status || "checking"}`} aria-hidden="true" />
}

function ServiceRow({ service }: { service: RuntimeServiceStatus }) {
  const copy = statusCopy[service.status]
  return (
    <div className="runtime-service-row">
      <div className="runtime-service-heading">
        <span><StateDot status={service.status} /><strong>{service.label}</strong></span>
        <Tag color={copy.color}>{copy.label}</Tag>
      </div>
      <p>{service.detail}</p>
    </div>
  )
}

export function ConnectionStatus({ health, loading, error, timeDisplay, lanceIndexBusy, onRefresh, onRebuildLanceIndex }: Props) {
  const [indexNotice, setIndexNotice] = useState("")
  const [indexError, setIndexError] = useState("")

  async function rebuildIndex() {
    setIndexNotice("")
    setIndexError("")
    try {
      const result = await onRebuildLanceIndex()
      setIndexNotice(`LanceDB v2 索引已重建：${result.record_count} 条正式运行，跳过 ${result.skipped_count} 个不完整或 Harness 失败目录；未修改原始四件套。`)
    } catch (reason) {
      setIndexError(reason instanceof Error ? reason.message : "LanceDB 索引重建失败")
    }
  }

  const rebuildButton = (
    <Popconfirm
      title="构建或覆盖重建 LanceDB v2 索引？"
      description="将递归读取正式 runs/，排除 runs/_sample，调用已配置的 BAAI/bge-m3，并覆盖本地派生索引。可能产生 API 费用；不会修改原始四件套。"
      okText="确认重建"
      cancelText="取消"
      okButtonProps={{ danger: true, loading: lanceIndexBusy }}
      onConfirm={() => void rebuildIndex()}
    >
      <Button size="small" icon={<BuildOutlined />} loading={lanceIndexBusy} disabled={lanceIndexBusy}>{health?.services.lancedb.status === "ready" ? "重建 LanceDB 索引" : "构建 LanceDB 索引"}</Button>
    </Popconfirm>
  )

  const content = (
    <div className="runtime-status-panel">
      <div className="runtime-status-title">
        <div><strong>当前运行环境</strong><span>健康检查只读；索引重建需单独确认</span></div>
        <ApiOutlined />
      </div>
      {error && <Alert type="warning" showIcon title="本次环境检查未完成" description={error} />}
      {indexNotice && <Alert type="success" showIcon title={indexNotice} />}
      {indexError && <Alert type="error" showIcon title="LanceDB 索引重建失败" description={indexError} />}
      {loading && !health ? <div className="runtime-status-loading"><Spin size="small" /> 正在读取真实服务状态</div> : health && (
        <>
          <div className="runtime-service-list">
            {serviceOrder.map(({ key }) => <ServiceRow service={health.services[key]} key={key} />)}
          </div>
          <div className="runtime-index-action">
            <p>显式索引范围：正式 runs/ · 递归 · 不含公开样例 · 覆盖派生表</p>
            {rebuildButton}
          </div>
          <div className="runtime-status-footer">
            <span>检查于 {formatDateTime(health.checked_at, timeDisplay)}</span>
            <Button size="small" icon={<ReloadOutlined />} loading={loading} onClick={() => void onRefresh()}>重新检查</Button>
          </div>
        </>
      )}
      {!health && !loading && (
        <Button icon={<ReloadOutlined />} onClick={() => void onRefresh()}>重试环境检查</Button>
      )}
    </div>
  )

  return (
    <Popover content={content} trigger="click" placement="bottomRight" overlayClassName="runtime-status-popover">
      <Button className="connection-trigger" aria-label="查看后端、MySQL 与 LanceDB 当前状态">
        <DatabaseOutlined />
        <span className="connection-trigger-title">环境状态</span>
        <span className="connection-trigger-services">
          {serviceOrder.map(({ key, shortLabel }) => {
            const status = health?.services[key].status
            return <span key={key} title={`${shortLabel}：${status ? statusCopy[status].label : "检查中"}`}><StateDot status={status} />{shortLabel}</span>
          })}
        </span>
      </Button>
    </Popover>
  )
}
