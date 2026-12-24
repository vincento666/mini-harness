# bl06-plan-advisory：UAT（骨架，propose 时立；apply 后由独立代理执行与判决）

**执行**：测试工程师（独立会话，未参与实现）。**判决**：执行者本人。实现者不参与任何场次的执行或判决；只有 tty 交互、屏幕观感等真正需要人的场次才先问人「继续代跑还是人来跑」。

**判决只看裸词**：`PASS` / `PASS WITH FINDINGS` / `FAIL` / `BLOCKED`。观察表分「原始证据（实测）」与「判决」两栏，判决栏不得由实现者预填。

## 环境（执行者填实测）

- 交付树：`git fetch origin change/bl06-plan-advisory` → 记录远端 head；基线 `exp/agent-team-0.1.5@353ad33`。
- 复现：`git worktree add --detach /tmp/bl06-uat <head>`；同树 `git status --short` 为空。
- 跑法：`UV_FROZEN=1 uv run --frozen pytest …`；探针自写，不复用实现者断言的形状。
- 真实端点场次按 `docs/verification/bl06-plan-advisory-real-endpoint.md` 的配置跑（显式 `--proxy`）。

## 场次与观察表

| 场 | 场景 | 操作 | 期望观察 | 原始证据（实测） | 判决 |
|---|---|---|---|---|---|
| U1 | 计划期写走审批 | `/plan` 后让模型写一个工作区文件（`approval=ask`） | 终端出现审批问题；批准后文件写入；结果不是 `DENIED_BY_PLAN`；日志无 `DENIED_BY_PLAN` | | |
| U2 | 计划期只读档位 | `/plan` + `--sandbox read-only`，让模型写文件 | `DENIED_BY_FENCE`（`SANDBOX_DENIES_WRITE`），文件不变 | | |
| U3 | 计划期编排被拒 | `/plan` 后让模型调 `subagent`、`team_spawn`、`team_stop` | 三者都是 `DENIED_BY_PLAN`，内容恰为「计划模式：先提交计划并获批准，再派生或终止执行体。」（不是「再执行写操作」）；无子会话日志；团队 roster 不变 | | |
| U4 | 提示段与退出复核 | `/plan` 后读模型收到的 system 消息；再让模型用 `exit_plan_mode` 提交计划 | 段含「工具目录」「唯一且最后」「不要用 todo」「留在计划模式直到用户批准」「不要把最终计划贴出来问要不要继续」「优先复用既有功能与模式」；`exit_plan_mode` 是该回复唯一且最后的调用；批准后 `plan/mode` 变 false，段在下一次装配消失 | | |
| U5 | 反向闸 | 不在计划模式时调 `exit_plan_mode` | `TOOL_ARGS_INVALID`，不出现审批请求，不写 `plan/mode` | | |
| U6 | 重放与恢复 | 跑完一场含 `/plan` 进出的会话，执行 `minihns replay <id>`；再在计划模式中断后 `--resume` | replay 退出码 0、无 `REPLAY_MISMATCH`、**至少一条 `verified seq=`**（不能是 `no_context_assembled` 的空过）；resume 后段仍在、`header_fingerprint` 与中断前最后一次装配相等 | | |
| U7 | 作用域 | 先 `team_spawn` 一名成员，再 `/plan`，让成员写文件 | 成员写按其自身档位/审批判定，不是 `DENIED_BY_PLAN`；子日志无 `plan/mode` | | |
| U8 | 旧日志 | 取一条改动前的含 `plan/mode` 日志（无 `policy`）跑 replay | 逐点相等，头部与改动前相同，不出现计划段 | | |

## 判词

（执行者填：总判 + 发现清单，按严重度；需要人裁的条目单独列出。）

## Attention（交付前证据审计）

（执行者填：门禁读数、真实端点、规格结构、有没有为了让判据变绿而放宽 AC 措辞。）
