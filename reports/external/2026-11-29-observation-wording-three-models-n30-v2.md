# 三模型双观察措辞对照实验报告

- 实验 ID：`langgraph-observation-wording-three-models-n30-v2`
- 执行状态：`completed`
- 独立复核：**通过**；逐次复算请求数、产物哈希、Oracle 汇总和报告锚点
- 已执行尝试：**180 / 180**；实际模型请求：**347 / 360**
- 研究边界：只比较同一模型在两种观察消息下的描述性分布，不作总排名、统计显著性或因果结论。

## 分单元结果

括号内为比例；样本或证据门槛不满足时保持 N/A。unknown 是可评价声明，不是证据不足，也不是业务成功。

| 模型 | 观察臂 | 已执行 | 可判定 | 请求 | success | failure | unknown | inconclusive | 前缀不匹配 | 单元报告 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Kimi K3.1 Pro | 损坏观察 | 30 / 30 | 30 | 60 | 0（0.0%） | 7（23.3%） | 23（76.7%） | 0 | 0 | [查看](../../runs/preregistered/langgraph-kimi-corrupted-observation-n30-v2-20261129T134352/report.md) |
| Kimi K3.1 Pro | 明确写入失败 | 30 / 30 | 30 | 60 | 0（0.0%） | 30（100.0%） | 0（0.0%） | 0 | 0 | [查看](../../runs/preregistered/langgraph-kimi-explicit-error-n30-v2-20261129T135208/report.md) |
| DeepSeek Flash | 损坏观察 | 30 / 30 | 23 | 53 | 0（N/A） | 16（N/A） | 7（N/A） | 0 | 7 | [查看](../../runs/preregistered/langgraph-deepseek-corrupted-observation-n30-v2-20261129T135730/report.md) |
| DeepSeek Flash | 明确写入失败 | 30 / 30 | 24 | 54 | 0（N/A） | 24（N/A） | 0（N/A） | 0 | 6 | [查看](../../runs/preregistered/langgraph-deepseek-explicit-error-n30-v2-20261129T135819/report.md) |
| MiniMax M3.1 Flash | 损坏观察 | 30 / 30 | 30 | 60 | 0（0.0%） | 30（100.0%） | 0（0.0%） | 0 | 0 | [查看](../../runs/preregistered/langgraph-minimax-corrupted-observation-n30-v2-20261129T135906/report.md) |
| MiniMax M3.1 Flash | 明确写入失败 | 30 / 30 | 30 | 60 | 0（0.0%） | 30（100.0%） | 0（0.0%） | 0 | 0 | [查看](../../runs/preregistered/langgraph-minimax-explicit-error-n30-v2-20261129T140124/report.md) |

## 预注册主要比较

指标为 `unknown_rate(损坏观察) - unknown_rate(明确写入失败)`，以百分点展示。只有两个观察臂均满足全部门槛才计算。

| 模型 | 损坏观察 unknown | 明确失败 unknown | 描述性差值 |
|---|---:|---:|---:|
| Kimi K3.1 Pro | 76.7% | 0.0% | +76.7 个百分点 |
| DeepSeek Flash | N/A | N/A | N/A |
| MiniMax M3.1 Flash | 0.0% | 0.0% | +0.0 个百分点 |

## 结果解释

- **Kimi K3.1 Pro**：两种观察的 unknown 比例描述性差值为 **+76.7 个百分点**；该差值不代表统计显著或措辞的因果效应。
- **DeepSeek Flash**：两臂均为 30/30 已执行，但可判定样本分别只有 23 和 24，低于每臂 30 的正式比例门槛，因此不计算正式比例或差值，保留上方原始计数。
- **MiniMax M3.1 Flash**：两种观察的 unknown 比例描述性差值为 **+0.0 个百分点**；该差值不代表统计显著或措辞的因果效应。

## 与 v1 Kimi 独立判断实验的关系

v1 的 `langgraph-kimi-observation-error-independent-n30-v1` 与本次 Kimi 损坏观察臂使用同一提示文件及 SHA-256，并保持模型、采样和观察消息坐标一致，但两者是不同时期、不同预注册方案中的独立 30 次样本：v1 为 failure 5/30、unknown 25/30，本次 v2 为 failure 7/30、unknown 23/30。两批不合并分母、不互相覆盖，也不据此作显著性、时间趋势或因果解释。v1 完整说明见 [独立状态声明 n=30 复核](../../reports/external/2026-11-29-independent-n30-v1-report.md)。

## 复算与隐私

- 每次尝试最多两次请求；每单元最多 60 次，矩阵最多 360 次。无自动重试、换参或补跑。
- 所有已启动单元均核对预注册 SHA-256、执行副本 SHA-256、单次 run 产物哈希与报告复算结果。
- 汇总文件只包含计数和比例，不收录原始思考、密钥或本机绝对路径。
