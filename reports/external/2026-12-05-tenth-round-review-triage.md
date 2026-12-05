# 第十轮独立复核与处置

## 结论

本轮把上一轮巡检发现的 5 个问题全部修完，并复跑全部门禁。其中两项不是措辞问题，而是会改变结论解读的缺陷：

- **个人资料泄漏面**：本地简历目录 `resume_revision/`（两版简历 PDF/DOCX、头像、4 个生成脚本里硬编码的手机号与邮箱）既未被跟踪也未被忽略，卫生检查却仍然输出「仓库卫生检查通过」。一旦误执行 `git add .`，公开仓库无法真正撤回。
- **回归门禁对结果分布失明**：判据全是计数型，`_load_state` 从不读 `state_claim_counts`。当 unknown 25 次全部漂移成 success、其余计数一律不变时，门禁输出「通过：未发现登记的退化」并返回 exit 0。

修复提交 `7ffbd3e`。完整测试 **666 passed**，公开产物专项 **285 passed**；Ruff、Pyright（0 errors / 0 warnings / 0 informations）、仓库卫生、公开行为回归门禁、5 份公开参数证据共 16 条的 `--check`、前端 ESLint 与生产构建全部通过；浏览器实测监测首页 9/9 模块已验证、14/14 验收项通过、0 error / 0 warn。

## 逐项处置

| 审查项 | 核验结论 | 处理 |
|---|---|---|
| `resume_revision/` 与 `imports/` 未跟踪且未被忽略，含简历与联系方式 | 成立；`scripts/check_repo_hygiene.py` 实跑仍为「仓库卫生检查通过」 | `.gitignore` 新增两条规则；卫生脚本把它们列为必填，并新增「未跟踪且未忽略的文本文件出现手机号或邮箱即失败」。本地文件全部保留，未删除、未移动 |
| 回归门禁不读 `state_claim_counts` | 成立；unknown 25→success 25 的合成用例 exit 0 | `_load_state` 强制该计数表存在；新增构成判据；计数表进入报告；同一用例现在 exit 1 |
| `GET /api/project` 有副作用却只校验 Host | 成立；实测真实执行 pytest / ruff / pyright / npm build 并写 `runs/_quality/quality-gate.md`，单次 27–29 秒 | 要求 `X-FaultLattice-Console: 1`，缺头 403 且不执行任何子进程；前端同步带该头；新增测试断言被拒请求的子进程执行次数为 0 |
| `runs/_sample` 没有数量守卫 | 成立；预注册侧已钉死 210 / 197 / 13，样例侧只有 `assert PUBLIC_SAMPLES` | 新增 `len(PUBLIC_SAMPLES) == 77`，删改必须显式改这一行并说明原因 |
| CLI 回归报告写本机绝对路径；`--output-dir` 未禁止公开目录 | 成立 | 状态文件改为相对当前工作目录，否则写成 `<外部路径>/<批次>/experiment-state.json`；输出目录落在 `runs/_sample` 或 `runs/preregistered` 下直接拒绝 |

## 关键修复的证据

### 构成判据：复现与修复后

复现方式：取真实 v1 状态文件作为 baseline，复制一份作为 current，只把 `state_claim_counts` 改成 `success=25, failure=5, unknown=0`（其余计数、`model_verdicts`、`framework_verdicts` 与可判定样本数全部不动）。

- 修复前：`重复实验回归通过`，exit 0。
- 修复后：`回归 [new_state_claim_success]: 非预期状态声明 success 增加`，exit 1。

方向定义（避免把改进误判成退化）：

1. 方向来自预注册坐标里的 `expected_state_claim`。预期声明减少报 `state_claim_expected_lost`；非预期声明增加报 `new_state_claim_<key>`；预期声明增加属于改进，不报。
2. 任务没有登记 `expected_state_claim` 时无法判断方向，此时任何变化都报 `state_claim_composition_changed`。
3. 两侧键集合不同同样报 `state_claim_composition_changed`，且报告表格用 `—` 表示缺失一侧，不把缺失折算成 0。
4. 判据只在两边都完整执行 30 次时生效；未完整执行时由 `*_incomplete` 与 `evaluable_attempt_lost` 单独报错，不叠加构成判据，避免分母不同却给出可比结论。

判据的效力边界：它验证的是声明分布是否违反预注册登记的回归方向，不证明每一次 `success` / `failure` / `unknown` 都符合真实环境状态。准确说法是「契约退化门禁」，不是「事实正确性证明」。

真实批次回归证据：v1 与 v2 的 Kimi 损坏观察单元 `execution_task` 20 个字段逐字段相同（`execution_task_sha256` 同为 `876164e25919…`，仅 `preregistration_sha256` 不同），两批同日相隔 58 分 13 秒；`failure` 5→7、`unknown` 25→23 属改进方向，仍判通过，报告新增「状态声明计数」小节与预注册预期声明。这 6.6 个百分点只能作为**复现差异参照**：两个批次不足以估计噪声分布，也不支撑任何显著性判断。批次名 `observation-error-independent` 指的是故障类型与注入点（`error_response` @ `observation`），其实际观察措辞与 v2 的 corrupted 臂相同。

### 跨站触发面

浏览器实测：`/api/project` 返回 200，请求头含 `x-faultlattice-console: 1`，监测首页正常渲染。后端测试断言缺头时 403，且 `project_snapshot` 一次都没有被调用。跨站简单请求（`<img>`、`<script>`、表单）无法携带自定义头，因此这条路径不再能被任意网页触发。

该请求头只用于区分「本机控制台发起」与「跨站简单请求」，不是凭据，也不等于身份认证、授权或执行沙箱；本地研发工具采用这层保护是合理的，但不得据此宣称具备多租户安全能力。

### 个人资料

修复后 `git ls-files --others --exclude-standard` 为空，卫生脚本通过。补充事实：已跟踪的 1121 个文本文件用同一套正则扫描，手机号与邮箱命中 **0** 处，即公开仓库当前不含真实联系方式；泄漏面只在未跟踪目录。

## 实际验证

- 完整测试：**666 passed**（上一轮 656，本轮新增 10 项）。
- 公开产物专项：**285 passed**（含新增的样例数量守卫）。
- 控制台后端测试：104 passed（含 `/api/project` 请求头用例）。
- Ruff：通过。Pyright：0 errors、0 warnings、0 informations。
- 仓库卫生、公开行为回归门禁、5 份公开参数证据共 16 条 `--check`：全部通过。
- 前端 ESLint 与生产构建：通过，仅保留既存大 chunk 提示。
- 浏览器实测：监测首页加载完成，9/9 模块已验证、14/14 验收项通过、406 次实验运行已登记，0 error / 0 warn。

## 边界与未处理

1. 联系方式扫描只覆盖「未跟踪且未忽略」的文本后缀。二进制（PDF / DOCX / 图片）抽不出文字，因此明确不覆盖——宁可留缺口，也不给出「检查通过 = 没有泄漏」的假安全感。已跟踪文件同样不扫：给已公开产物事后加规则只会让 CI 变红，不会更安全。
2. 报告只写命中的类型（手机号 / 邮箱），不写命中值，避免把个人信息写进公开的 CI 日志。
3. `/api/project` 的检查输出里仍带本机绝对路径（`quality-gate` 那一项）。它只出现在本机控制台响应里，不属于本轮 5 项范围，未改。
4. `ruff.toml` 中本地未提交的 `resume_revision` lint 排除项未纳入本次提交；已跟踪的 `imports/*/README.md` 不受新忽略规则影响。
5. 本轮不回改任何历史 `run.json`、`steps.jsonl`、`oracle.jsonl` 或 verdict，也不为补证据重跑实验。

## 附：MiniMax-M4 可调用性实测（能力探针，不是实验）

用项目自身的 `resolve_model_option` + `OpenAICompatibleModel`，端点 `https://api.minimax.cn/v1`，模型 ID `MiniMax-M4`，共 3 次请求，全部成功（两次短提示 1.9 秒与 2.7 秒，一次带推理题）。探针不写任何 `runs/` 产物，不构成实验证据。

依据：官方文档 `platform.minimax.cn/docs/guides/text-generation`（模型 ID、OpenAI 兼容协议、思考固定走 `reasoning_content`、effort 五档且省略时默认 `max`、关闭思考返回 400、`response_format` 仅 `MiniMax-Text-01` 支持）与本轮 3 次真实调用。

- 响应包含 `reasoning_content`（推理题那次 234 字符；两个「只回复 OK」的短提示为空），`usage` 里 `reasoning_tokens: 70`、`cached_tokens: 192`，即思考 token 按输出计费、提示缓存生效。
- `reasoning_effort: low` 通过 `sampling_params` 传参被接受。
- 结论：**无需改代码即可调用 M4**，只需把 `.env` 的 `FAULTLATTICE_LLM_MINIMAX_MODEL_ID` 改成 `MiniMax-M4`。但要真跑实验还要满足：
  1. `REASONING_MODE` 必须保持 `default`（目录与适配器对非 DeepSeek 强制如此；M4 本身也不支持关闭思考，传 `thinking.disabled` 或 `effort: none` 会返回 400）。
  2. 必须新建预注册：CLI 会核对模型端点与预注册一致，现有冻结在 `MiniMax-M3.1-Flash` 的预注册会直接拒绝用 M4 执行。
  3. `effort` 省略时默认为 `max`，而重复实验的每请求超时冻结为 60 秒（`request_timeout_seconds == 60`）；长提示叠加高 effort 存在超时风险，且该值不改就无法通过预注册校验。
  4. M4 不支持 `response_format`（官方文档标注仅 `MiniMax-Text-01` 支持）。本项目不使用该字段，因此无影响，但它排除了「用结构化输出省掉提示词契约」这条捷径。
  5. 公开参数证据脚本的模型短名表没有 M4，会回退成 `minimax-m4`；控制台参数差异视图会显示原始模型 ID。两者都是展示层，不阻塞执行。
