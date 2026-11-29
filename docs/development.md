# 开发与验证流程

## 1. 环境

要求 Python >= 3.13、uv；研发视图还需要 Node.js 与 npm。依赖统一由 `pyproject.toml` 和 `uv.lock` 管理，不混用另一套 venv + pip 工作流。

```bash
uv sync
# 需要全部内置宿主和外部服务能力时：
uv sync --locked --group smolagents --group langgraph --group models --group mysql --group similarity
npm ci --prefix console/web
```

核心、smolagents、LangGraph、models、MySQL、similarity 等依赖按实际用途分组。Jinja2 是核心报告依赖，因此没有单独的 `report` 组；后续新增的 `langgraph`、`anchorline`、`lorekeeper` 等组是扩展，不是遗漏。

## 2. 修改顺序

1. 明确问题、规范来源和不改变的历史边界。
2. 契约名称或语义变化时，先更新 `docs/NAMING.md` 与 `docs/spec-v0.1.md`。
3. 修改最小实现范围，同时补失败案例和回归测试。
4. 先跑定向测试，再跑完整门禁；不要以单次定向成功代替全量验证。
5. 原始产物保持不变时，用 `git diff --name-only -- runs` 核对；派生证据变化要能由公开输入重复生成。
6. 更新实际受影响的文档和公开报告索引。数字必须来自本轮命令输出，不沿用上轮测试总数。
7. 只有用户明确要求后才提交或推送；推送后另行核对对应提交的 CI，不能由本地绿色推断远端成功。

## 3. 常用定向检查

```bash
uv run pytest tests/meta/test_oracle_golden.py -q
uv run pytest tests/meta/test_prefix_evidence.py tests/console/test_parameter_diffs.py -q
uv run pytest tests/adapters/test_langgraph.py tests/adapters/test_smolagents.py -q
uv run pytest tests/console -q
```

公开参数证据只从公开登记和公开四件套重建：

```bash
uv run python scripts/generate_prefix_evidence.py
uv run python scripts/generate_prefix_evidence.py --check
```

生成器不得读取 `.verify/`、私有任务副本或私有运行；也不得为补齐证据而调用模型。

## 4. 完整门禁

```bash
uv run pytest
uv run ruff check .
uv run pyright
npm run lint --prefix console/web
npm run build --prefix console/web
uv run python scripts/check_repo_hygiene.py
uv run python scripts/check_public_regression.py \
  --baseline quality/public-sample.yaml --output runs/_quality/quality-gate.md
uv run pytest tests/meta/test_public_samples.py -q
uv run python scripts/generate_prefix_evidence.py --check
git diff --check
```

`pytest-cov` 已作为开发工具提供，可按需执行覆盖率分析；当前没有把某个覆盖率百分比设为合并或 CI 门禁，不能宣称存在未实际配置的阈值。

真实 MySQL、embedding、LanceDB、模型端点和浏览器逐控件行为不属于上述离线门禁的替代对象。修改相应路径后必须单独验收，并写明实际范围；伪模型、模拟向量或生产构建通过不能冒充这些真实验收。

## 5. 研发控制台

```bash
uv run python run_all.py
# 或只启动一端：
uv run python run_all.py --only server
uv run python run_all.py --only client
```

启动器读取本机 `.env`，分别启动 FastAPI 与 Vite，并只绑定回环地址。正常开发不要频繁关闭或重启前后端；确需重启时说明原因。停止服务使用启动器的统一清理流程，不遗留独立后台进程。

`project.manifest.yaml` 中的 `python -m ...` 是有意使用控制台当前 `sys.executable`，该进程已经由 uv 环境启动；机械改成 `uv run` 会增加嵌套环境解析，并不能提高验收真实性。手工执行本文命令时仍统一写 `uv run`。

## 6. 报告与历史保护

- `runs/` 私有产物、`.verify/`、`.env` 和 `reviews/` 不进入公开提交。
- 原始 `run.json`、`steps.jsonl`、`oracle.jsonl` 与 verdict 不能为了适配新代码或新文案而回改。
- 单次与批次人读报告是派生产物；模板改变后可重渲染，但必须重新复算并证明原始三件未变。
- 报告中的“当前数量”必须带提交或验收时间点，推荐在 `docs/delivery-status.md` 的数字快照集中登记，其他报告保留历史时点而不是追逐最新值。
- 新增公开报告须登记到 `reports/README.md`；新增基线说明见 `reports/baselines/README.md`。

## 7. 新实验的最低预注册内容

除任务 YAML 已有字段外，实验计划还应明确模型、采样参数、提示协议、重复次数、失败与重试策略、代码状态锚和公开范围。尤其不能在看到结果后临时决定“再跑几次凑到 30”，也不能自动换模型、自动改温或把失败重试隐藏成一次调用。
