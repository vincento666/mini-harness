# schedule-write-confirm-card：UAT（独立代理跑与判决）

**日期**：2026-12-30（propose 时立骨架；ADR-0025 / ADR-0050）。**执行与判决**：待填——执行者与判决者都不是实现者；只有 tty 交互、屏幕观感等真正需要人的场次才升级问人。

> 位置：`docs/verification/schedule-write-confirm-card-uat.md`（仓库惯例；`openspec/config.yaml` proposal 规则与 `scripts/check-change.sh:19-20` 只认这个位置）。由 change `schedule-write-confirm-card`（分支 `change/schedule-write-confirm-card`，基线 `origin/main@17a81158`）立骨架；change 目录内的 `uat.md` 只是指向本文件的指针。

## 环境（执行者填实测值，不抄实现者叙述）

- 分支与 HEAD：待填（apply 分支 `change/schedule-write-confirm-card-impl` 之类，基线 `origin/main@17a81158`）。
- 改动范围实测：`git diff --stat 17a81158 -- src tests shell` → 待填；须与白名单一致（不改 `ask_user` / `question/*` 既有形状、不动壳 undo 栈与收件箱「待确认区」、不碰 `schedule-workbench`）。
- 工作区：UAT 开始 / 结束时 `git status --short` 待填。
- 跑法：待填（`uv run --frozen pytest ... -q`、宿主 HTTP 探针、`cd shell && npx vitest run`）。
- 适配层状态：待填（已落地 / 未落地；未落地时 `toInbox=true` 只验「不降级」规则，U4 记未验）。
- design §9.1 两项待裁的裁决状态：待填（① 审批门是否消费确认卡结论、② 卡片载荷是否落会话事件日志；未裁则本 UAT 不执行）。
- 观察表只填实际观察到的值，不填期望值。

## 场次与观察表

| 场 | 场景 | 操作 | 原始证据（执行者填） | 判决 |
|---|---|---|---|---|
| U1 | 卡片形状与默认 | 用两行合法计划调 `schedule_confirm_write_plan`，预读成功 | 待填：一条 `schedule/plan_asked`；`rows` 长度 2；`defaults == {adopt: true, to_inbox: true}`；`round == 1`；`max_rounds == 3`；每行 `state` / `schema` / `context` / `reason` 四键非空 | 待填 |
| U2 | 三种结果 | 三行；人把第 2 行取消采纳、第 1 行取消落 inbox 后提交 | 待填：写入调用恰好 2 次（第 1、3 行）；第 2 行零调用；第 1 行写入后 `plainDate` 等于 `write` 值（直写）；第 3 行写入后 `plainDate` 为空（收件箱） | 待填 |
| U3 | 全盘否定 | 三行全勾，人填意见并点全盘否定 | 待填：零写入调用；工具结果 `OK` 且回传 `reject_all=true` + `opinion` + `round`；一条 `schedule/plan_answered`；item 集合前后一致 | 待填 |
| U4 | 落 inbox 与不降级 | 某行 `toInbox=true` 且带 `plainDate`；适配层未落地时再造一次 | 待填：已落地 → `plainDate` 为空；未落地 → 结构化失败 `retryable=false` 且 `plainDate` 原值不变（**不得**出现「勾了落 inbox 却直写」） | 待填 |
| U5 | 轮次上限与重置 | 同一会话连续三次全盘否定；再试一次「换内容的新计划」；另起一段先否决两次、第三次成功提交后再发一张卡片 | 待填：连续三次 → 第三次工具结果 `PLAN_ROUND_LIMIT`、`schedule/plan_asked` 恰好 3 条、无第四张卡片；换内容的新计划仍 `round == 3`；重置段 → 第四张卡片 `round == 1`（`round` = 1 + 连续全盘否定次数），该张被否定后第五张 `round == 2` | 待填 |
| U6 | 空意见 | 意见留空 / 只填空白，点全盘否定 | 待填：提交返回 `400`；卡片保持未决；无 `schedule/plan_answered`；补写意见后可再提交 | 待填 |
| U7 | 问不到人 | 卡片发出后不应答直到超时；再造一次无问答门的会话 | 待填：`QUESTION_UNAVAILABLE`；无 `schedule/plan_answered`；零写入；未以「默认全选」当作答复 | 待填 |
| U8 | 预读失败 | 让 `GET /schedule/state` 失败后调工具 | 待填：`NETWORK_ERROR`、结构化 code、`retryable=true`；无 `schedule/plan_asked`；未提问 | 待填 |
| U9 | 审批门关系 | 卡片覆盖的写调用；再分别造未采纳 / 全盘否定 / 伪造 `planId` / 重复消费 / 未带引用 / `read-only` 沙箱六种情形 | 待填：覆盖 → 不提问 + 一条 `schedule/plan_consumed`；其余五种 → 照常提问或行为不变；`read-only` → `DENIED_BY_FENCE`（引用不绕过沙箱轴） | 待填 |
| U10 | 壳渲染 | 打开会话看 pending 位；改开关；空意见点全盘否定；delete 行；`source: "plan_card"` 的审批请求；两张未应答卡片 | 待填：表格 + 两列开关默认勾选 + 四类信息可见；提交体与操作一致；空意见不可提交；delete 行只一个开关并标注「删除无收件箱落点」；无审批条；只展示先出现的一张；无新增面板页 | 待填 |
| U11 | 端点前缀 | 壳提交确认卡应答；直接打宿主 | 待填：壳侧 URL 为 `/api/sessions/{session_id}/schedule-plans/{plan_id}`；宿主路由为 `/sessions/{session_id}/schedule-plans/{plan_id}`（无 `/api` 前缀，与 approvals / questions 同形）；`202` / `400` / `404` 读数 | 待填 |
| U12 | 形状与不回归 | 四道门禁 + `openspec validate --strict` + 词表 + 既有卡片行为 | 待填：`ruff format --check` / `ruff check` / `mypy --strict src` / `coverage report --fail-under=94` 原文读数与退出码；`openspec validate` 读数；新增 3 个事件类型 `is_known_type` 为真且既有 28 个类型不变；`ask_user` / `question/*` 既有判据全绿 | 待填 |

## 判词

待填（执行者与判决者都不是实现者；每场写实际观察值与判决理由，PWF 要写清是判据短板还是行为缺陷）。

## Attention（交付前证据审计）

待填。实现阶段必须写：门禁读数（原文，退出码）、规格结构、真实端点、变异杀死率与存活项、判据是否被放宽、判据 ↔ 规格覆盖缺口、工作区与合并范围、证据可复现性。
