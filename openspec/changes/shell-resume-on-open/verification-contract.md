# shell-resume-on-open：验证契约

**日期**：2026-12-15 形成，2026-12-16 修正决策状态。本页是实施契约；原 AskUserQuestion 因 502 未完成，因此不标记为「人审通过」，两条细分按 proposal 记录的推荐默认推进。

## 0. 目标与证据等级

**一句话目标**：去掉单独成态的「已结束会话只读回放」——打开已结束的顶层会话即自动 `POST /resume` 续聊（不再有「只读回放」徽标、只读说明与「继续此会话」按钮），子代理子会话保持只读查看但不显示只读徽标与说明；失败只报错误并可用历史兜底与重试。

**可观察行为（按层）**：

1. **顶层已结束会话打开即恢复（store + E2E）**：点击 `status/ended` 且 `depth === 0` 的会话 → 自动恰发一次 `POST /api/sessions/{id}/resume`；成功时列表条目转 `idle`、走活会话两段式（`?snapshot=1` → 无游标 `/events`）、**不**调 `/history/events`；画布无 `readonly-badge`、无 `composer-ended`、无 `composer-resume`；composer 可输入，发消息可送达。
2. **恢复失败的提示与兜底（store + 组件 + E2E）**：`SESSION_BUSY` →「会话仍在运行，无法恢复」、`SESSION_NOT_FOUND` →「宿主里找不到这个会话」、其它 code（如 `WORKSPACE_MISSING`）→ `${code}: ${detail}`；显示于 `resume-error`，不误报；同时尝试用 `/history/events?from=0` 把历史消息画出（不显示「回放完成」终态；`SESSION_NOT_FOUND` 时回退端点也 404，画布为空但不崩溃）；composer 保持禁用、占位「会话已结束」，且不渲染 `readonly-badge` / `composer-ended` / `composer-resume`；`resume-retry` 可重试（`resuming` 时 `disabled` 且重试中 `resume-error` 仍可见），成功转活且错误清空。
3. **子代理子会话只读查看（store + E2E）**：点击 `depth > 0` 的子会话（无论 `status`）→ 只走 `/history/events?from=0`，**不**发 `/resume`；无徽标 / 只读条 / 继续按钮；composer 禁用、占位「子代理会话（只读查看）」；历史消息正常渲染。
4. **并发与竞态（store）**：恢复在途时重复触发不发第二个请求；等待期间切走会话，晚到的成功不把旧流接回新画布、晚到的失败不把 `resumeError` / `resuming` 写到新会话；成功/失败只清当前会话的 `resuming`。
5. **范围与零协议改动（命令取证）**：`git diff --name-only main...HEAD -- src/` 为空；真实 host `GET /api/health` 的 `protocol == 1`；无新增 durable 事件类型。

**证据等级**：1–3 = 跑到（vitest/store mock + Playwright 真实 host/web）；4 = 跑到（vitest）；5 = 跑到（git / 真实 host 子进程 `/api/health`）；真实端点与 UAT 见收尾文档。**安全/正确性所依赖的事实**：本 change 不改 `src/` 与协议、自动恢复只发既有 `POST /resume` 且受并发守卫约束，以命令与网络记录取证。

**判据钉「值」不钉「形状」**：每条判据先列坏法清单，再写具体断言（请求次数、锚点数量、文本值、状态值）。

## 判据（按行为）

| 行为 | 坏法清单 | 断言（值） |
|---|---|---|
| 1 自动恢复 | 点了 ended 会话却只拉 `/history/events` 不发 resume；发两次 resume；仍渲染 `readonly-badge` / `composer-ended` / `composer-resume`；成功后仍走 history；输入仍禁用 | store：`selectSession(ended 顶层)` 后 `requestResume` 调用 1 次、`loadSnapshot` 1 次、`connectLiveSession` 1 次、`replayHistory` 0 次；条目 `status === "idle"`；`resumeError === null`。E2E：点击后 `POST …/resume` 计数 1；`readonly-badge` / `composer-ended` / `composer-resume` 计数均 0；`composer-input` enabled；填入消息发送后画布出现该消息；点击之后再无新增 `/history/events` 请求 |
| 2 失败与重试 | 失败无 `resume-error` 或文案误报「正在运行」；失败后画布空白（有历史可回退时）；失败后显示「回放完成」；失败态仍渲染 `readonly-badge` / `composer-ended` / `composer-resume`；失败占位不是「会话已结束」；`resume-retry` 重复并发或 `resuming` 时未 disabled；重试成功后输入仍禁用 / 错误未清 | store + 组件：各 code 的 `resumeError` 精确等于：「会话仍在运行，无法恢复」/「宿主里找不到这个会话」/`WORKSPACE_MISSING: 工作区不存在`；失败后 `replayHistory` 调用 1 次且 `connection.status !== "ended"`；回退 Promise reject 时无未处理异常、`resumeError` 不变；组件断言失败态 `composer-input` disabled + placeholder「会话已结束」+ `readonly-badge` / `composer-ended` / `composer-resume` 计数 0 + `resume-error` 文案 + `resume-retry` 存在；`resuming` 时 `resume-retry` disabled、`resume-error` 仍可见。E2E：路由拦截 `WORKSPACE_MISSING` → `resume-error` 文本含 `WORKSPACE_MISSING` 且不含「无法恢复」、`message-row` ≥ 1、无 `stream-end[data-reason=history_complete]`；改为成功响应后点 `resume-retry` → `composer-input` enabled 且 `resume-error` 消失；`SESSION_NOT_FOUND` 拦截 → `resume-error` 文本「宿主里找不到这个会话」、`message-row` 计数 0、页面不崩 |
| 3 子会话只读 | 子会话也被自动 resume；子会话出现徽标 / 只读条 / 继续按钮；子会话输入可用；占位不是「子代理会话（只读查看）」；历史不显示 | store：`selectSession(depth=1)`（含 `idle` 条目）后 `requestResume` 调用 0 次、`replayHistory` 调用 1 次、不走活流；`resumeSession(depth=1)` 返回 `no-session` 且不发请求。组件：`depth=1` 条目下 `composer-input` disabled + placeholder「子代理会话（只读查看）」，模型/权限控件禁用并带只读原因。E2E：点 `subagent-entry` → 请求记录无 `/resume`、有 `/history/events?from=0`；`readonly-badge` / `composer-ended` / `composer-resume` 计数 0；`composer-input` disabled 且 `placeholder` 为「子代理会话（只读查看）」；`message-row` 可见 |
| 4 竞态与去重 | 在途重入发第二个 POST；切走后晚到失败污染新会话 `resumeError`；切走后晚到成功不更新列表条目或把旧流接到新会话；切走后覆盖新会话 `resuming`；切走再切回同一会话发出第二个 POST | store：并发两次 `resumeSession` 只发 1 个请求（第二次返回同一结果或不发请求）；成功后 `resuming === false`；等待期间 `selectSession(other)`（other 的 `resuming=true` 构造）再 resolve 成功 → 旧条目在 `sessions` 中变为 `idle`、`connectLiveSession` 未以旧 id 调用、other 的 `resuming` 仍为 `true`；reject 失败 → 新会话 `resumeError === null`；切到 other 再切回旧会话期间 `requestResume` 仍只 1 次 |
| 5 范围 | 顺手改 `src/` 或日志字段；新增 durable 事件；新增协议字段 | `git diff --name-only main...HEAD -- src/` 输出为空；真实 host `/api/health` `protocol == 1`；事件类型集合无新增 |

## 坏法清单（变异种子）

1. **只去徽标不去只读行为**：删了 `readonly-badge` / `composer-ended` / `composer-resume`，但 `startStream` 对顶层 ended 仍只走 `replayHistory`、不发 `/resume`（页面看起来「正常」但会话仍是只读）。
2. **自动恢复吞掉失败**：失败只 `resumeError` 不回退历史（画布空白），或回退时 `onConnection` 照常置 `history_complete` 显示「回放完成」。
3. **子会话误恢复**：`startStream` 的 ended 分支未按 `depth` 分流，子会话也自动 `/resume`（或子会话仍显示旧徽标）。
4. **竞态未守卫**：`resumeSession` 失败路径在切走后仍 `set({ resumeError })` / 成功路径无条件 `resuming: false`，旧响应污染新会话。
5. **重试并发**：`resume-retry` 不受 `resuming` 守卫（连点发两个 POST），或 `resuming` 成功后不复位导致重试按钮永久禁用。

## 不验什么

- 不验 host / `src/mini_harness` / 协议行为（零改动，只按行为 5 取证未改）。
- 不验「恢复后自动重发消息」与自动起轮（不在本 change）。
- 不验左栏会话行 / 菜单、会话头其余字段、子代理目录数据源、运行中子会话「不伪造」（既有测试回归即可）。
- 不验子会话恢复（明确不做；宿主重装配不保证保留父子字段）。
- 不验子会话是否应显示「回放完成」终态的审美观感（保持既有 `stream/end(history_complete)` 呈现）。
- 不验审美与像素级观感（UAT 场次人/独立代理按观察表判）。

## 待裁决

无未实现分叉；两条细分按 proposal 记录的推荐默认实施。原弹窗未完成，不标记为「人裁已定」。
