---
status: accepted
---

# 计划模式只硬拦编排类工具，写类交给审批与档位

本 ADR **推翻** [ADR-0041](0041-plan-mode-blocks-writes-before-dispatch.md)（计划模式在派发前硬拦写类工具）：从 `bl06-plan-advisory`（A 案）起，计划模式 active 时只硬拦 `subagent`、`team_spawn`、`team_stop`——三者 `mutates=False`，审批轴与 `read-only` 档位都看不见，plan 是唯一闸；`write` / `edit` / `bash` / `memory` / `memory_write_topic` 照常派发，强制力交给 approval、`read-only` 档位、工作区边界、写前必读 + CAS 与写作用域租约；约束的主要载体改为由 `plan/mode` 推导的提示段（不写进 `session/start`，工具目录不变，`exit_plan_mode` 唯一且最后，不用 `todo` 跟踪规划）。理由是 DSH 的 plan mode 本就是软引导（`@deepseek-ai/dsh-plan-mode@0.3.0-rc.2` 的 `src/index.ts:5-7`、`README.md:32` 明写 sandbox 与 approval 不读写 plan state、every tool stays callable），mini 自己也有档位与审批两条独立执法轴（ADR-0008），plan 再拦写类是重复执法；真正需要 plan 兜住的是**执行体的存续**（派生与终止不在任何执法轴视野里），那是相对 DSH 的必要加强，不是对齐项。

Considered options：照 DSH 一个都不拦——否，mini 没有把 sandbox/approval 与编排动作绑起来的策略层，`subagent` / `team_spawn` 会派生不受本会话 plan 约束的执行体；维持全拦八名——否，审批与档位已能兜住写，plan 再拦是重复执法且让「计划期写草稿」失真；顺手把 `send_message` 也拦上——本次不做，收敛为三条，投递绕行口作为已知代价记账（触发条件：出现计划期指挥成员动手的真实事故，或团队面下一次评审）。

Cost：① 安全性弱于全拦——`approval=auto` + `workspace-write` 下模型可在计划期直接写文件（该组合要显式 `--yes` 或 `--allow-auto-approval` 才成立），这是 A 案接受的取舍：真正的闸是审批与档位；② `DENIED_BY_PLAN` 保留且 `ToolOutcome` 仍 39 词（`OK` + 38 个非 OK）不缩；③ 提示段一进日志就是 durable，文本冻结、改文案必须升 `PLAN_POLICY_VERSION`（`plan/mode` 带 `policy: "v1"` 版本位，缺该位的旧日志头部逐字节不变、重放照旧）；④ 已知缺口：G-1 `send_message` 在计划期仍可投递、能让 idle 成员开新轮；G-2 父会话进 plan 不约束已派生成员（plan 是会话级，子会话 `plan_active` 恒 false）；G-4 成员会话不提供 plan，将来可见性挂任务账本的任务字段（ADR-0073）。行为与边界以 `openspec/specs/assistant-tools` 的 `plan` 相关 Requirement 与 `bl06-plan-advisory` 的 delta 为准；`docs/reference/plan-and-todo.md` 随该 change apply 同步。
