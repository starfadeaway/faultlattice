import { useCallback, useEffect, useRef, useState } from "react"
import {
  ApiOutlined,
  CheckCircleOutlined,
  CodeOutlined,
  DeploymentUnitOutlined,
  FileAddOutlined,
  PlayCircleOutlined,
  ReloadOutlined,
  SafetyCertificateOutlined,
} from "@ant-design/icons"
import { Alert, Button, Drawer, Empty, Input, Select, Spin, Tag, Tooltip } from "antd"
import { useNavigate } from "react-router"
import { api } from "../api"
import type { ExternalAgent, ModelOption } from "../types"
import { CodeViewer } from "../components/CodeViewer"
import { ExplanationDrawer } from "../components/ExplanationDrawer"
import { AdapterCertificationPanel } from "../components/quality/AdapterCertificationPanel"
import { sourceDescription } from "../sourceDescriptions"
import { AdapterDraftAssistant } from "./external/AdapterDraftAssistant"
import { TaskAuthoring } from "./external/TaskAuthoring"

interface RegistrationForm {
  agent_id: string
  name: string
  entrypoint: string
  class_name: string
}

const emptyForm: RegistrationForm = {
  agent_id: "",
  name: "",
  entrypoint: "",
  class_name: "",
}

const referenceForm: RegistrationForm = {
  agent_id: "my-agent",
  name: "我的外部 Agent",
  entrypoint: "examples/external_agent/reference_agent.py",
  class_name: "ReferenceAgent",
}

const customForm: RegistrationForm = {
  agent_id: "my-custom-agent",
  name: "我的自定义 Agent",
  entrypoint: "external_agents/my_agent.py",
  class_name: "MyAgentAdapter",
}

const adapterPresets: Array<{
  id: string
  label: string
  purpose: string
  form: RegistrationForm
}> = [
  {
    id: "full",
    label: "完整参考循环 · 参数与结果故障",
    purpose: "用于验证一个独立 Python Agent 的完整 M0 接入：真实写入沙箱文件，支持 tool_args 与 tool_result 注入，并输出可被 Harness 复核的事件。",
    form: referenceForm,
  },
  {
    id: "args",
    label: "参数边界 · 仅 tool_args",
    purpose: "用于集中检查非法参数是否在工具执行前被拒绝。它不会登记 tool_result 能力，因此结果故障任务会在预检阶段被排除。",
    form: { ...referenceForm, agent_id: "my-args-agent", name: "我的参数边界 Agent", class_name: "ToolArgsReferenceAgent" },
  },
  {
    id: "result",
    label: "工具结果 · 仅 tool_result",
    purpose: "用于检查工具已经执行后，错误返回、异常或空结果如何传播。它不会登记 tool_args 能力，适合单独验收结果处理链。",
    form: { ...referenceForm, agent_id: "my-result-agent", name: "我的工具结果 Agent", class_name: "ToolResultReferenceAgent" },
  },
  {
    id: "custom",
    label: "自定义适配器 · 参考样式",
    purpose: "填写你自己的项目内 Python 文件与类名。下方代码样式给出最小可运行结构；生产接入应在自己的 run_script 中连接真实 Agent 循环。",
    form: customForm,
  },
]

const adapterReferenceSource = `from examples.external_agent.reference_agent import ReferenceAgent

class MyAgentAdapter(ReferenceAgent):
    name = "my_agent"
    package_version = "1.0.0"
    host_commit = None
    capabilities = {
        "modes": ["M0"],
        "injection_points": ["tool_args", "tool_result"],
        "tools": ["write_file"],
    }

    # 最小示例继承参考循环；生产适配器应重写 run_script，
    # 接入真实宿主，并如实返回 injection 与工具事件。`

const presetAgentIds = new Set(["reference-agent", "tool-args-agent", "tool-result-agent"])

type IntegrationSection = "register" | "tasks" | "hosts"
type FormSource = "empty" | "preset" | "draft" | "edited"

const formSourceLabels: Record<FormSource, string> = {
  empty: "空白待填写 · 未识别",
  preset: "模板示例 · 未识别",
  draft: "上传或 AI 草案 · 待核对",
  edited: "用户手改 · 待核对",
}

function requestedIntegrationSection(): IntegrationSection {
  const requested = new URLSearchParams(window.location.search).get("section")
  return requested === "tasks" || requested === "hosts" ? requested : "register"
}

export function ExternalAgentsView() {
  const [agents, setAgents] = useState<ExternalAgent[]>([])
  const [models, setModels] = useState<ModelOption[]>([])
  const [selectedTasks, setSelectedTasks] = useState<Record<string, string>>({})
  const [form, setForm] = useState<RegistrationForm>(emptyForm)
  const [formSource, setFormSource] = useState<FormSource>("empty")
  const [presetId, setPresetId] = useState("full")
  const [activeSection, setActiveSection] = useState<IntegrationSection>(requestedIntegrationSection)
  const [source, setSource] = useState<{ path: string; content: string; className: string } | null>(null)
  const [sourceLoading, setSourceLoading] = useState(false)
  const [sourceError, setSourceError] = useState("")
  const [modelOptionId, setModelOptionId] = useState("")
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState("")
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const initialLoad = useRef(false)
  const navigate = useNavigate()
  const selectedPreset = adapterPresets.find((preset) => preset.id === presetId) || adapterPresets[0]
  const registeredAgents = agents.filter((agent) => agent.status === "registered")
  const readyAgents = agents.filter((agent) => agent.status === "ready")
  const failedAgents = agents.filter((agent) => agent.status === "error")

  function applyPreset(id: string) {
    setPresetId(id)
    setError("")
  }

  function fillPreset() {
    setForm({ ...selectedPreset.form })
    setFormSource("preset")
    setNotice("已填入模板示例。这些值不是系统识别结果，请核对后再登记。")
  }

  function updateForm(field: keyof RegistrationForm, value: string) {
    setForm((current) => ({ ...current, [field]: value }))
    setFormSource("edited")
  }

  function useAdapterDraft(agentId: string, entrypoint: string, className: string) {
    setForm((current) => ({ ...current, agent_id: agentId, entrypoint, class_name: className }))
    setFormSource("draft")
    setPresetId("custom")
    setActiveSection("register")
  }

  async function openSource(agent: ExternalAgent) {
    setSource({ path: agent.entrypoint, content: "", className: agent.class_name })
    setSourceLoading(true)
    setSourceError("")
    try {
      const content = await api.source(agent.entrypoint)
      setSource((current) => current?.className === agent.class_name ? { ...current, ...content } : current)
    } catch (reason) {
      setSourceError(reason instanceof Error ? reason.message : "适配器源码读取失败")
    } finally {
      setSourceLoading(false)
    }
  }

  const load = useCallback(async () => {
    setError("")
    try {
      const [agentData, modelData] = await Promise.all([
        api.externalAgents(),
        api.experimentModels().catch(() => []),
      ])
      setAgents(agentData)
      setModels(modelData)
      setSelectedTasks((current) => Object.fromEntries(agentData.map((agent) => [
        agent.id,
        agent.compatible_tasks.some((task) => task.path === current[agent.id])
          ? current[agent.id]
          : agent.compatible_tasks[0]?.path || "",
      ])))
      setModelOptionId((current) => {
        const preferred = current || window.localStorage.getItem("faultlattice.advisor-option") || ""
        return modelData.some((option) => option.id === preferred) ? preferred : modelData[0]?.id || ""
      })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "外部 Agent 登记读取失败")
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (initialLoad.current) return
    initialLoad.current = true
    void load()
  }, [load])

  async function register() {
    setBusy("register")
    setError("")
    try {
      const registered = await api.registerExternalAgent({
        agent_id: form.agent_id.trim(),
        name: form.name.trim(),
        entrypoint: form.entrypoint.trim(),
        class_name: form.class_name.trim(),
      })
      setAgents((current) => [...current, registered])
      setSelectedTasks((current) => ({
        ...current,
        [registered.id]: registered.compatible_tasks[0]?.path || "",
      }))
      setForm(emptyForm)
      setFormSource("empty")
      setPresetId("custom")
      setNotice(`已登记 ${registered.id} 的适配器配置，尚未执行代码。请显式点击“开始预检”读取真实能力。`)
      setActiveSection("hosts")
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "外部 Agent 登记失败")
    } finally {
      setBusy("")
    }
  }

  async function preflight(agentId: string) {
    setBusy(`preflight:${agentId}`)
    setError("")
    try {
      const inspected = await api.preflightExternalAgent(agentId)
      setAgents((current) => current.map((agent) => agent.id === agentId ? inspected : agent))
      setSelectedTasks((current) => {
        const selected = current[agentId]
        const stillCompatible = inspected.compatible_tasks.some((task) => task.path === selected)
        return {
          ...current,
          [agentId]: stillCompatible ? selected : inspected.compatible_tasks[0]?.path || "",
        }
      })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "外部 Agent 预检失败")
    } finally {
      setBusy("")
    }
  }

  async function run(agent: ExternalAgent) {
    const taskPath = selectedTasks[agent.id]
    if (!taskPath) return
    setBusy(`run:${agent.id}`)
    setError("")
    try {
      const task = agent.compatible_tasks.find((item) => item.path === taskPath)
      const run = await api.runExternalAgent(
        agent.id,
        taskPath,
        task?.mode === "M3" ? modelOptionId || undefined : undefined,
      )
      navigate(`/experiments?batch=${encodeURIComponent(run.batch_id)}`)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "外部 Agent 测试启动失败")
    } finally {
      setBusy("")
    }
  }

  if (loading) return <div className="initial-loading"><Spin size="large" description="正在只读加载外部 Agent 登记信息" /></div>

  return (
    <div className="view-stack external-agents-view">
      {error && <Alert type="error" showIcon title={error} />}
      {notice && <Alert type="success" showIcon closable title={notice} onClose={() => setNotice("")} />}
      <section className="experiment-intro external-intro">
        <div>
          <span className="section-kicker">EXTERNAL HOST ADAPTERS</span>
          <h2>接入你的 Agent，复用同一条可复算测试链</h2>
          <p>这里接入的是实现 HostAdapter 的 Agent 宿主，不是模型 API。先登记配置，再由你显式预检真实能力，最后选择兼容任务运行。</p>
        </div>
        <Button icon={<ReloadOutlined />} onClick={() => void load()}>重新读取登记</Button>
      </section>

      <div className="monitor-tabs integration-tabs" role="tablist" aria-label="接入页面子视图">
        <div className="monitor-tabs-scroll">
          <button id="integration-register-tab" type="button" role="tab" aria-selected={activeSection === "register"} aria-controls="integration-register-panel" className={activeSection === "register" ? "monitor-tab active" : "monitor-tab"} onClick={() => setActiveSection("register")}><ApiOutlined />登记本地适配器</button>
          <button id="integration-tasks-tab" type="button" role="tab" aria-selected={activeSection === "tasks"} aria-controls="integration-tasks-panel" className={activeSection === "tasks" ? "monitor-tab active" : "monitor-tab"} onClick={() => setActiveSection("tasks")}><FileAddOutlined />任务创作</button>
          <button id="integration-hosts-tab" type="button" role="tab" aria-selected={activeSection === "hosts"} aria-controls="integration-hosts-panel" className={activeSection === "hosts" ? "monitor-tab active" : "monitor-tab"} onClick={() => setActiveSection("hosts")}><DeploymentUnitOutlined />已登记宿主（{agents.length}）</button>
        </div>
      </div>

      <div id="integration-register-panel" className="integration-tab-panel" role="tabpanel" aria-labelledby="integration-register-tab" hidden={activeSection !== "register"}>
        <Alert
          type="warning"
          showIcon
          icon={<SafetyCertificateOutlined />}
          title="登记不执行代码；预检和运行才执行"
          description="登记只校验并保存项目内文件路径。后续预检和运行会执行模块顶层代码与构造函数，因此只能接入你明确信任的 Python；适配器必须如实记录 injection.original / replacement / applied，缺少有效注入证据会按 Harness 错误处理。"
        />
        <section className="settings-card external-register-card">
          <div className="settings-heading">
            <div><span className="section-kicker">REGISTER ADAPTER</span><h2>第一步：登记适配器配置</h2></div>
            <div className="settings-heading-actions">
              <Tag color={formSource === "empty" ? "default" : formSource === "preset" ? "blue" : "gold"}>{formSourceLabels[formSource]}</Tag>
              <ExplanationDrawer
                title="适配器配置登记"
                buttonLabel="登记功能说明"
                intro="这个板块只回答“要让 FaultLattice 以后到哪里、加载哪个类”。它不会扫描你的电脑，也不会在登记时识别或运行 Agent。"
                sections={[
                  { title: "表单值从哪里来", body: "默认是空白。模板、上传草案和 AI 草案都只是待核对的填写来源；任何手动修改都会标成“用户手改”。显示名称是展示字段，不是系统识别到的宿主名。" },
                  { title: "点击登记后发生什么", body: "后端检查 ID、重复项、项目内相对路径和文件是否存在，然后把 ID、显示名、入口与类名写入 external_agents/registry.yaml。只读取源码计算 SHA-256，不导入模块，不执行顶层代码或构造函数。" },
                  { title: "这算不算录入新 Agent", body: "算录入了一条新的 Agent 适配器配置，但还不等于识别、验证或接入了可运行 Agent。登记成功的卡片状态是“已登记 · 待预检”，不会出现虚构的兼容任务。" },
                  { title: "下一步要做什么", body: "登记成功后页面会切到“已登记宿主”。找到对应卡片并显式点击“开始预检”；预检通过后才可选择兼容任务并运行。" },
                ]}
                footer="登记失败不会写入半条配置。预检与运行会执行可信 Python，因此请在预检前审查源码；本功能不是不可信代码的安全沙箱。"
              />
            </div>
          </div>
          <ol className="adapter-registration-steps" aria-label="适配器接入顺序">
            <li className="active"><span>1</span><div><strong>登记配置</strong><small>只写入 registry.yaml，不执行 Python</small></div></li>
            <li><span>2</span><div><strong>显式预检</strong><small>加载代码，读取真实能力与兼容任务</small></div></li>
            <li><span>3</span><div><strong>运行评测</strong><small>预检通过后才成为可运行的被测宿主</small></div></li>
          </ol>
          <Alert type="info" showIcon title="登记成功算不算录入了新 Agent？" description="算录入了新的 Agent 适配器配置，但不代表系统已经识别、验证或接入了可运行的 Agent。登记后请到“已登记宿主”显式开始预检。" />
          <div className="adapter-preset-picker">
            <label>
              <span>适配器模板（选择不会填表）</span>
              <Select
                aria-label="适配器模板"
                value={presetId}
                options={adapterPresets.map((preset) => ({ value: preset.id, label: preset.label }))}
                onChange={applyPreset}
              />
            </label>
            <div className="adapter-preset-description">
              <strong>{selectedPreset.label}</strong>
              <p>{selectedPreset.purpose}</p>
              <code>{selectedPreset.form.entrypoint} · {selectedPreset.form.class_name}</code>
              <Button size="small" onClick={fillPreset}>使用此模板填表</Button>
            </div>
          </div>
          <div className="adapter-form">
            <label><span>接入标识 · 内部唯一 ID</span><Input aria-label="接入标识" value={form.agent_id} onChange={(event) => updateForm("agent_id", event.target.value)} placeholder="例如 my-agent" /><small>用于登记、预检和 API 定位；2–50 位小写字母、数字或连字符，以字母开头。</small></label>
            <label><span>显示名称 · 仅用于界面展示</span><Input aria-label="显示名称" value={form.name} onChange={(event) => updateForm("name", event.target.value)} placeholder="例如 我的客服 Agent" /><small>方便你辨认，不会作为预检测到的真实宿主名。</small></label>
            <label><span>适配器入口 · 项目内相对路径</span><Input aria-label="项目内 Python 文件" value={form.entrypoint} onChange={(event) => updateForm("entrypoint", event.target.value)} placeholder="external_agents/my_agent.py" /><small>登记时只校验文件存在与路径安全；预检时才加载此文件。</small></label>
            <label><span>适配器类名 · 预检时实例化</span><Input aria-label="适配器类名" value={form.class_name} onChange={(event) => updateForm("class_name", event.target.value)} placeholder="MyAgentAdapter" /><small>类需可无参实例化，并声明 capabilities、preflight(fault) 与 run_script(...)。</small></label>
          </div>
          <details className="adapter-reference">
            <summary>查看自定义适配器参考样式</summary>
            <p>这是继承参考循环的最小可运行示例。接入生产 Agent 时，请在自己的文件中实现真实 run_script，不要只返回伪造事件。</p>
            <CodeViewer path="external_agents/my_agent.py" content={adapterReferenceSource} />
          </details>
          <div className="adapter-register-footer">
            <div className="adapter-registration-preview">
              <strong>点击按钮后将保存以下配置，不会执行它</strong>
              <code>external_agents/registry.yaml</code>
              <span>文件：<code>{form.entrypoint || "尚未填写"}</code></span>
              <span>类：<code>{form.class_name || "尚未填写"}</code></span>
              <small>下一步需在“已登记宿主”中点击“开始预检”；预检才会执行上述 Python 文件和类。</small>
            </div>
            <Button type="primary" icon={<ApiOutlined />} loading={busy === "register"} disabled={!Object.values(form).every((value) => value.trim())} onClick={() => void register()}>登记适配器配置</Button>
          </div>
        </section>
        <AdapterDraftAssistant currentAgentId={form.agent_id} models={models} modelOptionId={modelOptionId} onModelChange={setModelOptionId} onUseDraft={useAdapterDraft} />
      </div>

      <div id="integration-tasks-panel" className="integration-tab-panel" role="tabpanel" aria-labelledby="integration-tasks-tab" hidden={activeSection !== "tasks"}>
        <TaskAuthoring agents={agents} models={models} modelOptionId={modelOptionId} onModelChange={setModelOptionId} onChanged={load} />
      </div>

      <div id="integration-hosts-panel" className="integration-tab-panel" role="tabpanel" aria-labelledby="integration-hosts-tab" hidden={activeSection !== "hosts"}>
        <section className="external-registry">
          <div className="section-heading">
            <div><span className="section-kicker">REGISTERED HOSTS</span><h2>已登记宿主</h2></div>
            <div className="settings-heading-actions">
              <span>{agents.length} 个登记项 · {readyAgents.length} 个可运行 · {registeredAgents.length} 个待预检</span>
              <ExplanationDrawer
                title="宿主预检与任务运行"
                buttonLabel="预检与运行说明"
                intro="这里展示适配器配置和真实预检结果。只有“预检读取 · 只读”区域来自实际加载，登记名称、文件路径与类名仍是用户保存的配置。"
                sections={[
                  { title: "待预检状态", body: "表示 registry.yaml 中已有配置，但当前后端进程尚未成功加载它。服务重启后登记仍保留，能力缓存不会冒充新的预检结果；源码变化时也需要重新预检。" },
                  { title: "开始预检会做什么", body: "后端只加载你点击的适配器，执行模块顶层代码、无参构造函数与 preflight，读取真实宿主名、版本、模式、工具、注入能力和兼容任务，并绑定当前源码 SHA-256。不会自动运行实验。" },
                  { title: "预检通过后能做什么", body: "该配置才成为可运行的被测宿主。选择一个系统列出的兼容任务，核对目标、评价层和故障，再显式点击“运行并查看全过程”；M3 还需选择并冻结真实模型条件。" },
                  { title: "如何理解失败与认证", body: "预检失败表示协议或能力未满足接入要求，不是 Agent 业务质量分。运行中的 explicit_failure 等可以是有效实验发现；Harness 错误则应与 Agent 判定分开。适配器认证只覆盖所选任务的协议闭环。" },
                ]}
                footer="预检不是静态扫描，会执行可信代码。重新预检不会修改登记字段；运行才会创建新的实验四件套，不会改写历史运行。"
              />
            </div>
          </div>
          {failedAgents.length > 0 && <Alert type="warning" showIcon title={`${failedAgents.length} 个已登记项当前未通过预检，未纳入可运行列表`} description={failedAgents.map((agent) => `${agent.id}：${agent.error || "预检失败"}`).join("；")} />}
          {registeredAgents.length > 0 && <Alert type="info" showIcon title="服务重启后，登记仍保留，但需要显式预检" description="待预检卡片不会执行任何代码；只有点击对应卡片的“开始预检”才会加载该适配器。" />}
          {registeredAgents.length + readyAgents.length === 0 ? <Empty description="尚无登记项；请先填写适配器配置，再显式预检" /> : (
            <div className="external-agent-grid">
              {[...registeredAgents, ...readyAgents].map((agent) => {
                const selectedPath = selectedTasks[agent.id] || ""
                const selectedTask = agent.compatible_tasks.find((task) => task.path === selectedPath) || null
                return (
                  <article className="suite-card external-agent-card" key={agent.id}>
                    <div className="external-agent-heading">
                      <span className="suite-icon"><DeploymentUnitOutlined /></span>
                      <div><strong>{agent.name}</strong><code>{agent.id} · {agent.class_name}</code></div>
                      <Tag color={agent.status === "ready" ? "success" : "processing"}>{agent.status === "ready" ? "预检通过" : "已登记 · 待预检"}</Tag>
                    </div>
                    <code className="adapter-entrypoint">{agent.entrypoint}</code>
                    {agent.error && <Alert type="warning" showIcon title={agent.error} />}
                    {agent.capabilities && (
                      <section className="preflight-capabilities" aria-label={`${agent.id} 预检读取能力`}>
                        <div className="preflight-capabilities-heading"><strong>预检读取 · 只读</strong><span>以下来自真实加载结果，不是模板或手填字段</span></div>
                        <div className="capability-tags">
                          <Tag color="blue">{agent.host_name} · v{agent.host_package_version || "未声明"}</Tag>
                          {agent.capabilities.modes.map((mode) => <Tag key={mode}>{mode}</Tag>)}
                          {agent.capabilities.injection_points.map((point) => <Tag color="purple" key={point}>{point}</Tag>)}
                          {agent.capabilities.tools.map((tool) => <Tag color="cyan" key={tool}>工具：{tool}</Tag>)}
                        </div>
                      </section>
                    )}
                    {agent.source_sha256 && <small className="source-hash">源码 SHA-256：<code>{agent.source_sha256}</code></small>}
                    {agent.status === "registered" ? <Alert type="info" showIcon title="尚未加载适配器" description="预检通过后会在这里显示能力、兼容任务和运行入口。" /> : <div className="external-task-picker">
                      <label>
                        <span>兼容的预注册任务（{agent.compatible_tasks.length}）</span>
                        <Select
                          value={selectedPath || undefined}
                          placeholder="没有兼容任务"
                          disabled={!agent.compatible_tasks.length}
                          options={agent.compatible_tasks.map((task) => ({
                            value: task.path,
                            label: `${task.origin === "custom" ? "自定义" : "内置"} · ${task.task_id} · ${task.mode}`,
                          }))}
                          onChange={(value) => setSelectedTasks((current) => ({ ...current, [agent.id]: value }))}
                        />
                      </label>
                      {selectedTask && (
                        <div className="external-task-detail">
                          <div className="task-kind-label"><Tag color={selectedTask.origin === "custom" ? "purple" : "blue"}>{selectedTask.origin === "builtin" ? "内置基础自检" : selectedTask.task_id.startsWith("pack-") ? "能力标准自检" : "自定义业务任务"}</Tag></div>
                          <strong>{selectedTask.description}</strong>
                          <p>目标：{selectedTask.expected_behavior}</p>
                          <small>评价层：{selectedTask.target_layers.join(" / ")}；故障：{selectedTask.fault ? `${String(selectedTask.fault.injection_point)} / ${String(selectedTask.fault.fault_type)} / ${String(selectedTask.fault.surface_as)}` : "无故障基线"}</small>
                          {selectedTask.mode === "M3" && (
                            <label>
                              <span>本次真实模型（启动时冻结）</span>
                              <Select
                                value={modelOptionId || undefined}
                                placeholder="缺少对话模型配置"
                                options={models.map((model) => ({ value: model.id, label: `${model.label} · ${model.model_id}` }))}
                                onChange={setModelOptionId}
                              />
                            </label>
                          )}
                        </div>
                      )}
                    </div>}
                    <div className="external-agent-actions">
                      {presetAgentIds.has(agent.id) && <Button icon={<CodeOutlined />} onClick={() => void openSource(agent)}>查看适配器代码</Button>}
                      <Tooltip title="会执行当前适配器的模块顶层代码与构造函数，再读取真实版本、能力和兼容任务；不会修改登记字段">
                        <Button type={agent.status === "registered" ? "primary" : "default"} icon={<ReloadOutlined />} loading={busy === `preflight:${agent.id}`} onClick={() => void preflight(agent.id)}>{agent.status === "registered" ? "开始预检" : "重新预检"}</Button>
                      </Tooltip>
                      <Button
                        type="primary"
                        icon={<PlayCircleOutlined />}
                        loading={busy === `run:${agent.id}`}
                        disabled={agent.status !== "ready" || !selectedTask || (selectedTask.mode === "M3" && !modelOptionId)}
                        onClick={() => void run(agent)}
                      >
                        运行并查看全过程
                      </Button>
                    </div>
                    <small className="external-run-note"><CheckCircleOutlined /> {agent.status === "ready" ? "启动后进入实验页查看事件与判定；结束后可生成建议并下载 Markdown。" : "先完成此卡片预检，再选择兼容任务运行。"}</small>
                  </article>
                )
              })}
            </div>
          )}
        </section>
        <AdapterCertificationPanel agents={readyAgents} />
      </div>

      <Drawer
        title={source ? `${source.className} · ${sourceDescription(source.path)}` : "适配器源码"}
        size={900}
        open={source !== null}
        onClose={() => setSource(null)}
        destroyOnHidden
      >
        {source && <p className="report-drawer-meta">源码文件：<code>{source.path}</code>。三个预置适配器共用此文件，但声明不同的注入能力；当前抽屉对应 <strong>{source.className}</strong>。</p>}
        {sourceLoading && <Spin />}
        {sourceError && <Alert type="error" showIcon title={sourceError} />}
        {!sourceLoading && !sourceError && source && <CodeViewer path={source.path} content={source.content} />}
      </Drawer>
    </div>
  )
}
