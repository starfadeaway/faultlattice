import { BookOutlined, RightOutlined } from "@ant-design/icons"
import { Alert, Button, Drawer, Select, Tag } from "antd"

interface GuideStep {
  title: string
  body: string
}

interface GuideContent {
  path: string
  title: string
  purpose: string
  steps: GuideStep[]
  reading: string
  caution?: string
}

const guides: GuideContent[] = [
  {
    path: "/experiments",
    title: "实验：从选择对象到阅读结果",
    purpose: "用运行前冻结的任务检查内置参考宿主或你接入的 Agent。这里执行的是可靠性实验，不是聊天模型排行榜。",
    steps: [
      { title: "确认模型条件", body: "只做 M0 基线与故障注入时不需要模型。M3、修改建议和 README 批注才需要已配置的对话模型；M3 启动时会冻结模型、思考模式和采样参数。" },
      { title: "选择实验对象", body: "内置参考宿主适合先理解流程；自己的 Agent 必须先在“接入”中完成真实加载与预检，并选择系统列出的兼容任务。" },
      { title: "先读测试目的", body: "打开套件卡片的“测试目的与功效”，逐项确认故障、预期、评价层和样本门槛。知道在测什么之后再运行。" },
      { title: "显式启动并等待", body: "点击“一键运行套件”或外部任务的运行按钮。页面只读取进度，不会因刷新而重复启动；不要通过重复点击制造额外样本。" },
      { title: "复核轨迹和报告", body: "在结果区按批次与任务查看事件、注入证据和 Oracle。可下载套件 Markdown；修改建议与 README 批注始终是独立人工复核材料。" },
    ],
    reading: "silent_failure、explicit_failure 等是有效实验发现；Harness 执行错误表示实验设施或适配器没有完成，不应混入 Agent 分数。",
  },
  {
    path: "/integrations",
    title: "接入：登记、预检、建任务、再运行",
    purpose: "把实现 HostAdapter 的可信本地 Python 宿主接入同一条实验链。它不是任意黑盒程序的自动包装器。",
    steps: [
      { title: "明确填写内容来自哪里", body: "表单默认空白。选择模板只预览用途，点击“使用此模板填表”才写入示例；上传或 AI 草案标为待核对，任何手动修改都标为用户手改。这些都不是系统识别结果。" },
      { title: "先登记适配器配置", body: "点击“登记适配器配置”只向 external_agents/registry.yaml 写入 ID、显示名、相对路径和类名，不执行 Python。可以理解为录入了新的 Agent 适配器配置，但此时尚未识别或验证 Agent，也不能运行。" },
      { title: "再显式开始预检", body: "到“已登记宿主”点击“开始预检”，系统才会加载模块并执行顶层代码与构造函数。宿主名、版本、工具、执行模式和注入能力来自真实预检，以只读区域单独展示。" },
      { title: "生成或上传任务", body: "“能力标准任务包”按预检能力生成 5 项或 2 项 M0 任务，不是 AI 自动出题。也可上传 YAML／JSON 或让 AI 填草案；保存前必须核对工具、参数、故障和预期。" },
      { title: "回到实验或宿主列表运行", body: "预检通过后才成为可运行的被测宿主。任务生成只写入 tasks/custom，不会自动运行；选择兼容任务后仍需显式启动。" },
    ],
    reading: "登记成功 ≠ 已识别 Agent；预检通过只表示协议与能力可接入；适配器认证通过也只表示所列任务完成协议闭环，都不代表 Agent 综合质量或安全沙箱。",
  },
  {
    path: "/compare",
    title: "Agent 对比：同任务、同条件才比较",
    purpose: "比较被测 Agent 或版本的 Oracle 契约符合率与有效覆盖率；模型只是冻结执行条件，不是这里的被测主体。",
    steps: [
      { title: "选择实验坐标", body: "先确定相同任务、故障、Oracle 和评价层，再选择相同模型与采样条件。不同坐标不会被静默合并。" },
      { title: "检查覆盖与错误", body: "先看有效样本数、证据不足和 Harness 错误，再看分数。样本不足或任一参与者存在设施错误时，不形成正式排名。" },
      { title: "回到原始证据", body: "分数必须能回到 run_id 与四件套复核。图表是证据入口，不是脱离原始轨迹的综合能力标签。" },
    ],
    reading: "completed 与 explicit_failure 的契约分数为 100，silent_failure 与 contract_violation 为 0；inconclusive、unknown 等不进入该分数分母。",
  },
  {
    path: "/analysis",
    title: "分析：动态图表、参数证据与观察措辞",
    purpose: "跨批次阅读真实历史，分析判定分布、参数派生差异和三模型双观察措辞实验；不会重新执行实验。",
    steps: [
      { title: "先筛选事实范围", body: "按文本、对象、批次或评价层缩小范围。筛选变化后，旧的模型分析会标记适用范围，不能冒充新筛选结果。" },
      { title: "区分正式值和观察值", body: "DeepSeek 等样本不足的单元会显示原始 unknown 计数与样本观察比例，同时保留正式 N/A。观察值带分子／分母，不用于稳定比例或排名。" },
      { title: "阅读中文结论与下载", body: "固定规则结论解释图表，不替代原始判定；可选的 LLM 分析只读取聚合证据。页面与模型分析均可分别下载 Markdown。" },
    ],
    reading: "baseline 是回归比较基准，current 是本次只读比较对象；二者必须坐标一致。正式 N/A 表示门槛未满足，不等于 0%。",
  },
  {
    path: "/monitor",
    title: "监测：底座代码与研发验收",
    purpose: "这里面向项目维护者，展示模块、源码、命名、真实测试命令和原始实验产物，因此不再是默认首页。",
    steps: [
      { title: "先看监测首页", body: "“模块已验证”和验收统计只属于本页，不代表被测 Agent 通过。点击“重新验收”会实际运行项目登记的检查命令。" },
      { title: "按子页深入", body: "项目地图看依赖，模块与代码看分色源码和中文文件说明，测试状态看退出码与完整输出，命名登记看契约术语，实验产物看四件套与报告。" },
      { title: "区分事实来源", body: "研发验收来自当前命令结果；实验结论来自原始四件套。MySQL 和 LanceDB 只是可重建派生索引，不反向覆盖这些事实。" },
    ],
    reading: "developing / verified 由项目实际验收自动推导，不能在清单里手工写成已验证。",
  },
  {
    path: "/settings",
    title: "设置：外观、实验偏好与环境诊断",
    purpose: "集中管理明暗主题、强调色、动效、代码阅读、默认首页和实验交互；不改变历史任务或 Oracle。",
    steps: [
      { title: "调整阅读体验", body: "外观与代码设置立即生效并保存在当前浏览器。偏好 JSON 可导出和校验导入，不包含模型密钥、实验历史或适配器源码。" },
      { title: "选择工作流偏好", body: "默认首页、导航形式、进度刷新与预加载只影响控制台。默认模型可在单次 M3 启动前调整，启动后不能替换。" },
      { title: "检查当前环境", body: "后端、MySQL 和 LanceDB 使用真实只读状态；打开“环境与索引说明”可了解各自用途和边界。MySQL 未配置不妨碍文件实验；LanceDB 未构建不等于网络离线，只有确认“构建／重建”才调用 embedding 并覆盖派生索引。" },
    ],
    reading: "恢复默认不会删除实验历史、模型密钥或适配器登记；清理浏览器站点数据则可能清除本地偏好。",
  },
]

const terms = [
  { name: "M0", body: "预设脚本的确定性宿主流程，不调用真实模型；适合基线、参数与工具结果故障。" },
  { name: "M1", body: "按已有轨迹重放，用来复核事件与报告。" },
  { name: "M2", body: "在重放坐标中执行受控故障注入。" },
  { name: "M3", body: "真实模型先建立目标工具调用，再从工具错误或观察损坏后续跑；模型条件启动时冻结。" },
  { name: "Oracle", body: "运行前登记的判定规则。它比较实际证据与冻结预期，不由 AI 根据结果临时改判。" },
  { name: "Harness 完成", body: "只表示实验流程执行完毕，不等于 Agent 无缺陷；缺陷判定可以是有效实验结果。" },
  { name: "正式 N/A / 观察值", body: "N/A 表示正式样本门槛未满足；观察值只描述当前原始计数，必须同时阅读分子与分母。" },
]

function guideForPath(pathname: string): GuideContent {
  if (pathname.startsWith("/integrations")) return guides[1]
  if (pathname.startsWith("/compare")) return guides[2]
  if (pathname.startsWith("/analysis")) return guides[3]
  if (pathname.startsWith("/settings")) return guides[5]
  if (pathname.startsWith("/experiments") || pathname === "/") return guides[0]
  return guides[4]
}

interface Props {
  pathname: string
  open: boolean
  onClose: () => void
  onNavigate: (path: string) => void
}

export function OperationGuide({ pathname, open, onClose, onNavigate }: Props) {
  const guide = guideForPath(pathname)
  return (
    <Drawer title="FaultLattice 操作指南" size={780} open={open} onClose={onClose} destroyOnHidden>
      <div className="operation-guide">
        <Alert type="info" showIcon icon={<BookOutlined />} title="先明确实验对象与证据，再运行和解释结果" description="本指南只介绍操作，不改变任务、模型条件、Oracle 或历史报告。所有生成、登记与运行都需要你显式确认。" />
        <label className="operation-guide-picker">
          <span>查看哪个页面的指南</span>
          <Select
            aria-label="操作指南页面"
            value={guide.path}
            options={guides.map((item) => ({ value: item.path, label: item.title }))}
            onChange={onNavigate}
          />
        </label>
        <section className="operation-guide-current">
          <span className="section-kicker">CURRENT WORKFLOW</span>
          <h2>{guide.title}</h2>
          <p>{guide.purpose}</p>
          <ol className="operation-guide-steps">
            {guide.steps.map((step, index) => (
              <li key={step.title}>
                <span>{String(index + 1).padStart(2, "0")}</span>
                <div><strong>{step.title}</strong><p>{step.body}</p></div>
              </li>
            ))}
          </ol>
          <div className="operation-guide-reading"><Tag color="blue">结果怎么读</Tag><p>{guide.reading}</p></div>
          {guide.caution && <Alert type="warning" showIcon title="登记界面改造边界" description={guide.caution} />}
          <Button type="primary" icon={<RightOutlined />} onClick={() => { onNavigate(guide.path); onClose() }}>前往{guide.title.split("：")[0]}</Button>
        </section>
        <section className="operation-guide-terms">
          <span className="section-kicker">TERMS</span>
          <h2>常见术语速查</h2>
          <dl>
            {terms.map((term) => <div key={term.name}><dt>{term.name}</dt><dd>{term.body}</dd></div>)}
          </dl>
        </section>
      </div>
    </Drawer>
  )
}
