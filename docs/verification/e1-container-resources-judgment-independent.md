# e1-container-resources UAT 独立判决

**执行与判决**：独立执行代理（非实现者）
**日期**：2026-12-02
**被测对象**：`scripts/eval/tb2_docker.py`（commit `c6531df`，分支 `change/e1-container-resources`）
**判据来源**：`docs/verification/e1-container-resources-uat.md`、`docs/verification/e1-container-resources-contract.md`
**原始证据**：`docs/verification/e1-container-resources-uat-evidence/`（清单见其 `README.md`）

## 总判定

| # | 场次 | 判定 |
|---|---|---|
| 1 | 资源对照（审计既有证据 + 独立复跑 1x） | **PASS** |
| 2 | infra 隔离（`--docker-binary /bin/false`） | **PASS** |
| 3 | 人读报告 | **PASS WITH FINDINGS** |

无 FAIL。

## 场 1：资源对照 —— PASS

**既有证据审计**（`docs/verification/e1-container-resources-evidence/`）：

| 来源 | resources | cpu | mem_limit | image_digest | infra_error / infra_red | success |
|---|---|---|---|---|---|---|
| `1x/` | `1x` | `1.0` | `2048m` | `sha256:61e431c0…`（非空） | `0` / `false` | True |
| `3x/` | `3x` | `3.0` | `6144m` | 同 digest（非空） | `0` / `false` | True |
| `1x-repeat3/trial-1..3` | `1x` | `1.0` | `2048m` | 同 digest（非空） | `0` / `false` | True / True / True |
| `3x-repeat3/trial-1..3` | `3x` | `3.0` | `6144m` | 同 digest（非空） | `0` / `false` | True / True / False |

`task.toml` 的 `environment.cpus=1`、`memory_mb=2048`，与 1x=`1.0/2048m`、3x=`3.0/6144m` 完全对应；两档 `timeout_s` 均为 `900.0`，digest 一致，说明差异只在资源倍率。

**独立复跑 1x**（`e1-container-resources-uat-evidence/scene1/`）：

| 判据 | 实测 | 结论 |
|---|---|---|
| 进程退出码 0 | `exit.txt` = `0` | 通过 |
| `env` 五键齐全 | `backend=docker`、`cpu=1.0`、`mem_limit=2048m`、`timeout_s=900.0`、`image_digest=sha256:61e431c0…` | 通过 |
| `image_digest` 非空 | 非空 | 通过 |
| `infra_error=0` | `0`，`infra_red=false` | 通过 |
| 报告可解释 1x/3x 差异 | `resources`、`env.cpu`、`env.mem_limit` 三处均随档位变化 | 通过 |

复跑读数：`success=true`、`reward=1`、`steps=18`、`tool_calls=24`、`stop_reason=MODEL_COMPLETED`、`cost_usd=0.029134`（`provider_bill`）。判据全部满足。**PASS**。

## 场 2：infra 隔离 —— PASS

命令见 `e1-container-resources-uat-evidence/scene2/command.txt`，`--docker-binary /bin/false`。

| 判据 | 实测 | 结论 |
|---|---|---|
| 进程退出码 3 | `exit.txt` = `3` | 通过 |
| `success=false` | `false` | 通过 |
| `infra_error=1` | `1` | 通过 |
| `infra_reason=docker_unavailable` | `docker_unavailable` | 通过 |
| `infra_red=true` | `true` | 通过 |
| metrics 全 0 | `steps/tool_calls/tokens/peak_context/compaction` 均 `0`；`cost_usd=null`；`stop_reason=null`；`final_answer=null` | 通过 |
| `failure` 不被写成模型失败 | 报告无 `failure` 类字段；`agent_exit=-1`、`verifier_exit=-1`、`reward=null`，失败原因由 `infra_error/infra_reason` 单独承载 | 通过 |

stderr 只有一行 `[fix-git] infra error (docker_unavailable): …/report.json`，stdout 为空；报告照常落盘。`report.md` 第 10 行把 `infra_error / infra_reason / infra_red` 与 `success` 并列，没有把这次失败叙述成 agent 或 verifier 的失败。**PASS**。

## 场 3：人读 —— PASS WITH FINDINGS

阅读对象：`e1-container-resources-uat-evidence/scene3/` 下 1x/3x 单次报告与两次 repeat3 汇总。

| 问题 | 判断 |
|---|---|
| 能否区分「没跑成」与「跑失败」 | **能**。`report.md` 有独立一行 `infra_error / infra_reason / infra_red`：infra 未跑成时为 `1 / docker_unavailable / True` 且 `agent exit=-1`、`verifier exit=-1`、metrics 全 0；任务跑失败时为 `0 / None / False`，`agent exit=0`、`verifier exit=1`（`3x-repeat3/trial-3` 即此形态）。 |
| 资源倍率是否一眼可辨 | **能**，但要翻到报告。`report.md` 的 `resources` 与 `env cpu/mem_limit` 两行足以确认 1x=`1.0/2048m`、3x=`3.0/6144m`。 |
| 是否需要重跑策略 | **需要，且应作为阅读报告时的默认动作**。1x repeat3 为 3/3、3x repeat3 为 2/3（唯一失败是 `trial-3` 的 `verifier_exit=1`，不是 infra），n=3 不足以把差异归因给资源；两档 steps 分布 `13.667±2.055` vs `13.0±4.32` 同样落在随机波动范围。 |

**findings**：

1. **顶层 `success` 一词两义。** 单看 `success: False` 无法区分 infra 未跑成与任务跑失败，必须再读 `infra_error/infra_reason` 那一行；报告未提供单一的 `failure_kind` 字段。现状「可区分」成立，但依赖读者不跳过 infra 行。
2. **summary 不含 `env` 明细。** 每个档位的 `summary.md` 只有 `resources` 倍率，没有 `cpu/mem_limit/digest`；要并排比较两档资源，仍需回到各自 `report.json`。契约要求的「summary 记录两组 env 的 resources 倍率与结果差异」在现有产物里只能靠人手工对照，没有跨档汇总。
3. **重复运行的失败原因未在 summary 展开。** `3x-repeat3/summary.md` 只给出 `trial_success=[True, True, False]`，未指出失败 trial 的 `verifier_exit=1`；读者需逐个打开 trial 报告。
4. **本场未直接观察 `docker run` 实参。** 报告里的 `env` 是计算值落盘，UAT 产物无法证明 `--cpus/--memory` 真的进了命令行；该点由 `scripts/eval/tests/` 契约测试覆盖，UAT 只能确认字段与档位一致。
5. **阅读结论**：不建议引入自动重跑（契约 §6 明确不做）；建议阅读时以 n≥3 的 `pass^k` 与 `infra_red` 为准，单次成功/失败不用于资源归因。

## 其它观察（不影响判定）

- 既有证据的 `commit` 为 `36935af`，本次复跑与场 2 为 `c6531df`；同一 change 分支、同一实现路径，属提交先后差异，不影响读数。
- 场 2 报告 `session_log` 指向的 `session.jsonl` 不存在（infra 路径本就不产生会话日志），与「未跑成」的语义一致。

## 结论

三场判据全部满足，无 FAIL。场 3 的 findings 属可读性与证据组织层面的改进点，不阻断本 change 的 UAT 一半通过。
