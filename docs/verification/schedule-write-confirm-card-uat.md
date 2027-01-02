# schedule-write-confirm-card：UAT（独立代理跑与判决）

**日期**：2026-12-30（propose 时立骨架）· **2026-12-31 按 ADR-0083 与当日裁决重写场次**。**执行与判决**：待填——执行者与判决者都不是实现者；只有 tty 交互、屏幕观感等真正需要人的场次才升级问人。

> 位置：`docs/verification/schedule-write-confirm-card-uat.md`（仓库惯例位置）。由 change `schedule-write-confirm-card`（分支 `change/schedule-confirm-card`，基线 `origin/main@17a81158`）立骨架；change 目录内的 `uat.md` 只是指向本文件的指针。

## 环境（执行者填实测值，不抄实现者叙述）

- 分支与 HEAD：本次工作树 `feat-auto-20261231-82f6e03b` 上新建分支 `change/schedule-confirm-card`，基线 `origin/main@17a81158`；提交号待填。
- 改动范围实测：`git diff --stat 17a81158 -- src tests shell` → 待填；须与白名单一致（不改 `ask_user` / `question/*` 既有形状、不动壳 undo 栈与收件箱「待确认区」、不碰 `schedule-workbench`、不改 11 契约 / ADR-0082 / 08 契约 / 原型 HTML）。
- 工作区：UAT 开始 / 结束时 `git status --short` 待填。
- 跑法：待填（`uv run pytest ... -q`、宿主 HTTP 探针、`cd shell && npx tsc --noEmit && npx vitest run`）。
- 适配层状态：待填（已落地 / 未落地；未落地时 `toInbox=true` 只验「不降级」规则，U4 记未验）。
- 过期口径：同提问卡（服务端绝对 deadline 权威、客户端只显示倒计时、过期只留「重新生成」），**不持久化**（进程结束即销毁、立刻过期）；惰性判定、无独立定时器。TTL = 1800s。

## 场次与观察表

| 场 | 场景 | 操作 | 原始证据（执行者填） | 判决 |
|---|---|---|---|---|
| U1 | 同一张卡与默认值 | 用两行合法计划调 `schedule_confirm_write_plan`，预读成功 | 待填：`question/asked` 带 `kind: "schedule-plan"`、`round == 1`、`max_rounds == 3`、`expires_at`；卡片 `kind:'schedule'` + `mode:'plan'`；两行采纳勾选默认勾选、落 inbox 开关默认关；delete 行只一个控件 | 待填 |
| U2 | 不展示 A-7 / 摘要 / planId / 意见框 | 渲染计划卡 | 待填：无状态 / schema / 上下文 / 改动理由区块；无「将执行 N 条」摘要；不显示 `plan_id`；无意见输入框；无长按拖动；表头三态开关 + 文字描述，`data-sp-all-inbox` / `data-sp-all-local` 已接上线 | 待填 |
| U3 | 三种结果 | 三行；人取消第 2 行采纳、打开第 1 行落 inbox 后提交 | 待填：写入恰好 2 次（第 1、3 行）；第 2 行零调用；第 1 行写入后 `plainDate` 为空（落 inbox）；第 3 行写入后 `plainDate` 等于 `write` 值（直写） | 待填 |
| U4 | 落 inbox 与不降级 | 某行 `toInbox=true` 且带 `plainDate`；适配层未落地时再造一次 | 待填：已落地 → `plainDate` 为空；未落地 → 结构化失败 `retryable=false` 且 `plainDate` 原值不变 | 待填 |
| U5 | 整批否决与轮次 | 三行全勾，点整批否决（意见留空）；连续三次；换内容新计划；成功提交后再发 | 待填：整批零写入、`reject_all=true` 可空意见；第三次 `PLAN_ROUND_LIMIT`；换内容仍 `round == 3`；成功提交后下一张 `round == 1` | 待填 |
| U6 | 计划态 vs 结果态与单行撤销 | 计划态看行内；执行后看行内 | 待填：计划态无「已排期／已改期」、有 调整时间／去日程；结果态行内 调整时间／去日程／撤销（单行）；无「撤销整批」入口；一次撤销只撤一条 | 待填 |
| U7 | 内存载体与刷新重放 | 发卡后刷新页面；另造进程结束（内存清空） | 待填：日志无计划正文；`GET /sessions/{id}/schedule-plans/{plan_id}` 返回正文并重放同一卡；内存清空后 `GET` 404 → 过期只读态只留「重新生成」；凭证全失效 | 待填 |
| U8 | 过期惰性 | 签发后超过 1800s 再提交；检查有无独立定时器 | 待填：过期仅在读/应答/执行/渲染比较 deadline 时判定（惰性）；提交 `410`；零写入；只留「重新生成」；无独立定时器 | 待填 |
| U9 | 凭证与回落 | 覆盖的写；未采纳 / 整批否决 / 过期 / 伪造引用 / 重复消费 / 跨会话 / 未带引用 / `read-only` 沙箱 | 待填：覆盖 → 不提问 + `approval/request` 带 `source: "plan_card"` + `approval/response{decision: "APPROVED"}`；其余 → 照常提问或行为不变；`read-only` → `DENIED_BY_FENCE` | 待填 |
| U10 | 冲突调整重试 | 造 workbench 冲突码返回；同 intent 调整时间重试；换目标／换操作类型／改落 inbox；超 3 次 | 待填：同 intent 仍 `APPROVED`（不提问、不整批中止）、结果回卡可见；越界回落审批门；第 4 次回落；成功行不重跑 | 待填 |
| U11 | 问不到人 / 预读失败 | 不应答到超时 / 无问答门会话；`GET /schedule/state` 失败 | 待填：`QUESTION_UNAVAILABLE`、零写入、不伪造默认；预读失败 `NETWORK_ERROR`（`retryable=true`）、不发卡 | 待填 |
| U12 | 形状与不回归 | 门禁 + `openspec validate --strict` + 词表 + 既有卡片行为 | 待填：`ruff format --check` / `ruff check` / `mypy --strict src` / 测试原文读数与退出码；`openspec validate schedule-write-confirm-card --strict`；词表 26+6 不变（**无新事件类型**）；`ask_user` / `question/*` 既有判据全绿 | 待填 |

## 判词

待填（执行者与判决者都不是实现者；每场写实际观察值与判决理由，PWF 要写清是判据短板还是行为缺陷）。

## Attention（交付前证据审计）

待填。实现阶段必须写：门禁读数（原文，退出码）、规格结构、真实端点、变异杀死率与存活项、判据是否被放宽、判据 ↔ 规格覆盖缺口、工作区与合并范围、证据可复现性。
