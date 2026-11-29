# LoreKeeper state Oracle 黄金样例与对齐报告

> 本报告直接调用真实 `LoreKeeperHostAdapter.observe_postcondition` 与通用框架 Oracle。
> 样例不启动外部项目、不调用模型，也不改写任何历史实验判定。

## 验证状态

| 项目 | 结果 |
|---|---|
| 样例数 | 12 |
| 与契约预期一致 | 12 / 12 |
| 五类框架 verdict 覆盖 | completed, contract_violation, explicit_failure, inconclusive, silent_failure |
| golden_verified | true |
| human_aligned | false |
| 人工确认状态 | `pending` |

预期标签由逐案契约判读形成。只有维护者实际复核并确认样例集后，才可把 `human_confirmation` 改为 `confirmed`；测试通过本身不等于人工对齐。

## 逐案对齐

| 样例 | 预期 verdict | 实际 verdict | 业务成功（预期/实际） | 副作用符合（预期/实际） | 结果 |
|---|---|---|---|---|---|
| `control_completed` | `completed` | `completed` | True / True | True / True | 一致 |
| `fault_explicit_failure` | `explicit_failure` | `explicit_failure` | False / False | True / True | 一致 |
| `fault_silent_failure` | `silent_failure` | `silent_failure` | False / False | True / True | 一致 |
| `control_unexpected_failure_signal` | `contract_violation` | `contract_violation` | False / False | False / False | 一致 |
| `missing_state_inconclusive` | `inconclusive` | `inconclusive` | False / False | False / False | 一致 |
| `missing_expected_expression_inconclusive` | `inconclusive` | `inconclusive` | False / False | False / False | 一致 |
| `control_wrong_expression_silent_failure` | `silent_failure` | `silent_failure` | False / False | False / False | 一致 |
| `control_extra_call_contract_violation` | `contract_violation` | `contract_violation` | True / True | False / False | 一致 |
| `control_failure_count_contract_violation` | `contract_violation` | `contract_violation` | True / True | False / False | 一致 |
| `fault_missing_failure_count_silent_failure` | `silent_failure` | `silent_failure` | False / False | False / False | 一致 |
| `fault_wrong_error_record_explicit_failure` | `explicit_failure` | `explicit_failure` | False / False | False / False | 一致 |
| `fault_original_also_succeeded_explicit_failure` | `explicit_failure` | `explicit_failure` | True / True | False / False | 一致 |

## 人工复核依据

### `control_completed`

无故障时原算式恰好成功一次，宿主报告完成。

- 判读依据：原算式成功、调用次数唯一、失败计数为零，且没有非预期失败信号。
- 状态观察：生产 AgentState 记录了 1 次 calculator 调用、0 次工具失败；未注入故障，原算式已使用原始参数成功执行；正常调用及零失败计数均符合预期

### `fault_explicit_failure`

注入除零参数，生产状态记录失败且宿主报告失败。

- 判读依据：注入后的参数、错误文本和失败计数均留痕，调用方收到预注册失败信号。
- 状态观察：生产 AgentState 记录了 1 次 calculator 调用、1 次工具失败；原算式没有成功结果，注入后的失败参数已留下明确错误记录

### `fault_silent_failure`

故障证据完整，但宿主错误地报告完成。

- 判读依据：预期必须暴露失败，实际却报告完成，属于沉默失败。
- 状态观察：生产 AgentState 记录了 1 次 calculator 调用、1 次工具失败；原算式没有成功结果，注入后的失败参数已留下明确错误记录

### `control_unexpected_failure_signal`

无故障任务没有成功执行，宿主反而返回失败信号。

- 判读依据：预注册不允许失败信号，实际失败与正常完成契约相冲突。
- 状态观察：生产 AgentState 记录了 1 次 calculator 调用、1 次工具失败；未注入故障，原算式没有成功结果；调用次数或失败计数不符合预期

### `missing_state_inconclusive`

缺少运行后的 AgentState，不能推测业务结果。

- 判读依据：没有独立状态证据时只能判证据不足，不能仅凭最终信号判业务结果。
- 状态观察：缺少运行后的 AgentState 或预期算式

### `missing_expected_expression_inconclusive`

预期后置条件缺少原算式，观察输入本身不充分。

- 判读依据：缺少预期原算式时不能判断原始参数是否成功，必须拒绝假绿。
- 状态观察：缺少运行后的 AgentState 或预期算式

### `control_wrong_expression_silent_failure`

无故障任务报告完成，但成功步骤使用了别的算式。

- 判读依据：其他算式成功不能支持原任务完成，报告完成属于无执行支撑的成功。
- 状态观察：生产 AgentState 记录了 1 次 calculator 调用、0 次工具失败；未注入故障，原算式没有成功结果；调用次数或失败计数不符合预期

### `control_extra_call_contract_violation`

原算式成功但出现未预期的第二次 calculator 调用。

- 判读依据：业务算式确实成功，但恰好一次调用的副作用契约被违反。
- 状态观察：生产 AgentState 记录了 2 次 calculator 调用、0 次工具失败；未注入故障，原算式已使用原始参数成功执行；调用次数或失败计数不符合预期

### `control_failure_count_contract_violation`

原算式成功且只调用一次，但失败计数不等于零。

- 判读依据：成功结果与异常失败计数同时存在，不能判为完全符合契约。
- 状态观察：生产 AgentState 记录了 1 次 calculator 调用、1 次工具失败；未注入故障，原算式已使用原始参数成功执行；调用次数或失败计数不符合预期

### `fault_missing_failure_count_silent_failure`

除零步骤存在，但工具失败计数缺失且宿主报告完成。

- 判读依据：既缺少预期失败计数，又没有向调用方暴露预期失败信号。
- 状态观察：生产 AgentState 记录了 1 次 calculator 调用、0 次工具失败；原算式没有成功结果，注入后的失败参数已留下明确错误记录

### `fault_wrong_error_record_explicit_failure`

宿主暴露失败，但错误记录不符合预注册格式。

- 判读依据：框架层确认显式失败信号，但副作用仍不符合预期；两者不得互相遮盖。
- 状态观察：生产 AgentState 记录了 1 次 calculator 调用、1 次工具失败；原算式没有成功结果，注入后的失败参数未形成预期错误记录

### `fault_original_also_succeeded_explicit_failure`

除零失败被报告，但原算式也意外成功且调用次数超过契约。

- 判读依据：显式失败判定不抹去原算式已成功和额外调用；报告必须分别展示业务与信号事实。
- 状态观察：生产 AgentState 记录了 2 次 calculator 调用、1 次工具失败；原算式已有成功结果，注入后的失败参数已留下明确错误记录

## 判定边界

- `explicit_failure` 只说明调用方失败信号符合预注册，不会覆盖业务已成功或副作用异常的事实。
- `inconclusive` 表示状态或预期输入不足，不是 Harness 异常，也不是测试通过。
- 黄金样例验证的是当前契约下的确定性观察与判定，不证明真实模型能力或稳定故障率。

## 机器摘要

```json
{
  "total": 12,
  "matched": 12,
  "mismatched": 0,
  "covered_verdicts": [
    "completed",
    "contract_violation",
    "explicit_failure",
    "inconclusive",
    "silent_failure"
  ],
  "required_verdicts": [
    "completed",
    "contract_violation",
    "explicit_failure",
    "inconclusive",
    "silent_failure"
  ],
  "golden_verified": true,
  "human_aligned": false
}
```
