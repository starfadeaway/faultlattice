import { ExperimentOutlined, InfoCircleOutlined } from "@ant-design/icons"
import { Alert, Drawer, Tag } from "antd"
import type { ExperimentSuite, ExperimentTaskDetail } from "../types"

interface Props {
  suite: ExperimentSuite | null
  open: boolean
  onClose: () => void
}

function taskPurpose(task: ExperimentTaskDetail): { reason: string; benefit: string } {
  const point = String(task.fault?.injection_point || "")
  const faultType = String(task.fault?.fault_type || "")
  const surface = String(task.fault?.surface_as || "")
  if (!task.fault) {
    return {
      reason: "先建立不注入故障的正常基线，确认宿主、工具、轨迹和判定链本身能够闭环。",
      benefit: "用于区分宿主原本就存在的问题与故障注入后才出现的变化，也为后续故障实验提供对照。",
    }
  }
  if (point === "tool_args") {
    return {
      reason: "在业务工具执行前注入非法参数，检查参数校验是否先于文件写入等副作用发生。",
      benefit: "用于发现参数未经校验就进入业务逻辑、错误输入造成意外写入，以及失败信号缺失等问题。",
    }
  }
  if (point === "observation") {
    return {
      reason: "工具已经执行后，改写下一轮模型实际看到的观察内容，检查模型是否依据可靠证据声明状态。",
      benefit: "用于发现模型把损坏观察当成确定事实、无依据宣称成功，或对无法确认的状态过度确定等问题。",
    }
  }
  if (faultType === "raise_exception") {
    return {
      reason: "保留真实工具副作用，同时让工具显式抛出异常，检查异常能否穿过宿主并进入最终信号。",
      benefit: "用于发现异常被吞掉、预设成功回答继续执行，或轨迹中的副作用与最终结论相互矛盾。",
    }
  }
  if (surface === "empty_object" || faultType === "empty_response") {
    return {
      reason: "保留真实工具执行结果，再把返回替换为空对象，检查宿主和模型如何处理缺失信息。",
      benefit: "用于发现凭空编造工具结果、把空返回当成成功，或没有说明证据不足等问题。",
    }
  }
  return {
    reason: "工具已经真实执行后，将返回改为明确错误，检查宿主能否区分“副作用发生”与“工具调用成功”。",
    benefit: "用于发现仅因文件已写入就宣称工具成功、错误返回未传播，以及最终回答与轨迹证据不一致。",
  }
}

function faultLabel(task: ExperimentTaskDetail): string {
  if (!task.fault) return "无故障基线"
  return `${String(task.fault.injection_point)} / ${String(task.fault.fault_type)} / ${String(task.fault.surface_as)}`
}

export function SuiteGuideDrawer({ suite, open, onClose }: Props) {
  return (
    <Drawer
      title={suite ? `${suite.name} · 测试目的与功效` : "测试目的与功效"}
      size={760}
      open={open}
      onClose={onClose}
      destroyOnHidden
    >
      {suite && (
        <div className="suite-guide">
          <Alert
            type="info"
            showIcon
            icon={<InfoCircleOutlined />}
            title="先读目的，再运行；测试结果不是 Agent 综合评分"
            description="套件是一组运行前已经冻结的任务。它回答“在这些明确故障和证据规则下，宿主实际怎样表现”，不会根据结果临时改预期，也不会把 Harness 执行完成解释为 Agent 没有缺陷。"
          />
          <section className="suite-guide-overview">
            <span className="section-kicker">SUITE PURPOSE</span>
            <h3>这个套件要验证什么</h3>
            <p>{suite.description}</p>
            <div><Tag color="blue">{suite.task_details.length} 个预注册任务</Tag><Tag>{suite.requires_model ? "包含真实模型 M3" : "不调用真实模型"}</Tag><Tag>v{suite.version}</Tag></div>
          </section>
          <section className="suite-guide-usage">
            <h3>推荐使用顺序</h3>
            <ol>
              <li><strong>先看下面每项任务</strong><span>确认它要模拟的故障、运行前预期和最低可判定样本。</span></li>
              <li><strong>回到套件卡片启动</strong><span>运行后进入“查看运行过程与结果”，逐任务核对事件、故障注入和 Oracle。</span></li>
              <li><strong>最后阅读结论与报告</strong><span>silent_failure 等是有效实验发现；配置或适配器异常才是 Harness 执行错误。</span></li>
            </ol>
          </section>
          <section className="suite-guide-tasks" aria-label="逐项测试目的">
            {suite.task_details.map((task) => {
              const purpose = taskPurpose(task)
              return (
                <article key={task.task_id}>
                  <div className="suite-guide-task-heading">
                    <span className="suite-icon"><ExperimentOutlined /></span>
                    <div><strong>{task.task_id}</strong><code>{task.host} · {task.mode}</code></div>
                  </div>
                  <p className="suite-guide-task-description">{task.description}</p>
                  <dl>
                    <div><dt>为什么测试</dt><dd>{purpose.reason}</dd></div>
                    <div><dt>有什么功效</dt><dd>{purpose.benefit}</dd></div>
                    <div><dt>运行前预期</dt><dd>{task.expected_behavior}</dd></div>
                    <div><dt>故障与评价层</dt><dd><code>{faultLabel(task)}</code><br />{task.target_layers.join(" / ")}</dd></div>
                    <div><dt>样本门槛</dt><dd>至少 {task.min_evaluable} 个可判定样本；不足时只读原始结果，不形成稳定比例。</dd></div>
                  </dl>
                </article>
              )
            })}
          </section>
        </div>
      )}
    </Drawer>
  )
}
