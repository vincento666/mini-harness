# shell-resume-on-open：design

## 1. 范围与分层

改动只落在壳的 `components/` 与 `stores/`（`core/`、`runtime/`、`src/mini_harness` 零改动）。协议面沿用既有 `POST /api/sessions/{id}/resume`、`GET /api/sessions/{id}/history/events?from=0`、`GET /api/sessions/{id}/events`。

## 2. 打开会话的状态机（谁在何时做什么）

入口是 `stores/app.ts` 的 `startStream(sessionId)`（`selectSession` / `createSession` / `resumeSession` 成功后都经它开流）：

| 会话条目 | 行为 |
|---|---|
| `status !== "ended"` | 既有活会话两段式：`?snapshot=1` 取基线 → 无游标 `/events` 全量回放 + 直播（不变） |
| `status === "ended"` 且 `depth > 0`（子代理子会话） | 既有限只读：`/history/events?from=0` 读到 `stream/end`；连接终态 `history_complete`（画布显示「回放完成」）；**不**发 `/resume` |
| `status === "ended"` 且 `depth === 0`（顶层已结束） | 自动 `POST /resume`（同一 `session_id` 全程至多一个在途请求，见 §3）：成功 → 以响应 `SessionEntry` 替换条目为 `idle` 并重入 `startStream` 走活会话两段式；失败 → `resume-error` + 随后用同一 `AbortController` 尝试拉 `/history/events?from=0` 把历史画出（`onConnection` 传空操作，**不**显示「回放完成」）；回退也失败（如 `SESSION_NOT_FOUND`）时忽略错误、画布为空；输入保持禁用，`resume-retry` 可重试 |

要点：

- 自动恢复发生在 `startStream` 的 ended 分支内，不改 `selectSession` 的调用方（侧栏、子代理目录、通知点击都走同一入口）。
- 顶层 ended 在恢复成功前**不**先拉 `/history/events`，避免成功路径上双重回放与瞬时「回放完成」。
- 自动恢复重入 `startStream` 时 `stopStream()` 会 abort 旧 controller；失败回退历史复用本次开流创建的 controller（`onFrame` 同一入口，仍受「切换会话 abort」约束）；回退请求的 HTTP 错误被吞掉（仅 `UnauthorizedError` 走既有清 token 路径）。
- 删除「只读态」概念：顶层 ended 不再有专属只读 UI；只有子会话保留只读查看（无徽标、无只读条、无继续按钮）。

## 3. `resumeSession` 的在途表、并发与错误语义

- **每会话至多一个在途请求**：store 模块内用 `resumeTasks: Map<sessionId, Promise<Outcome>>` 记录在途恢复。重入同一 `sessionId`（恢复中再次选中它、或点已禁用的重试）返回同一 Promise（或直接忽略），MUST NOT 再发 `POST /resume`；切到别的会话再切回同一 ended 会话也命中同一在途任务，不会发出第二个请求，旧响应也不会被新请求冒认。
- 状态字段 `resuming` / `resumeError` 只描述**当前会话**：发起/命中当前会话的在途任务时 `resuming: true`（重试时保留 `resumeError` 可见，直到成功清空）；请求结束且当前仍是该会话时落 `resuming: false`；若已切走则不碰新会话的 `resuming` / `resumeError`。
- 成功：以响应 `SessionEntry` 替换 `sessions` 中对应条目（无论当前会话是哪个）；当前仍是它时 `resumeError: null` 并重入 `startStream(sessionId)`；已切走 → 不接流。
- 失败：401 沿用既有清 token 路径；其余错误若已切走则丢弃（不写 `resumeError` / `resuming`）；未切走则写分类文案：`SESSION_BUSY` →「会话仍在运行，无法恢复」、`SESSION_NOT_FOUND` →「宿主里找不到这个会话」、其它（含 `WORKSPACE_MISSING`）→ `${code}: ${detail}`。分类按 `code` 不按状态码。任务 settle 后从 `resumeTasks` 删除（之后再次选中/重试可重新发起）。
- 重试：`resume-retry` 调用同一个 `resumeSession(currentSessionId)`，不加新动作；`resuming` 时按钮 `disabled`，即使被调用也命中在途表不发第二个请求。

## 4. 组件层

### `SessionHeader`

- 删除 `status === "ended"` 时的 `readonly-badge`「只读回放」。状态徽标（`session-header-status`，ended 时「已结束」）保留。

### `Composer`

- 删除 `composer-ended` 只读说明块与 `composer-resume`「继续此会话」按钮。
- `resume-error` 行保留并在其后放 `resume-retry`（文案「重试」，`resuming` 时 `disabled`）。
- 输入框禁用条件不变：`ended || replay.active`（轨迹重放既有）。`placeholder` 按状态取值：
  - `replay.active` →「回放中」（既有）
  - `ended` → 子会话（条目 `depth > 0`）「子代理会话（只读查看）」；`resuming`「正在恢复会话…」；否则「会话已结束」
  - 其余 → 既有「输入消息，Enter 发送，Shift+Enter 换行，/ 唤起命令」
- 权限 / 模型 chip：`disabled` 条件不变（`ended || replay.active`）；`ended` 时的 `title` 改「会话已结束：无法切换权限（权限：<全名>）」/「会话已结束：无法切换模型（模型：<全名>）」，正常态仍「权限：<全名>」/「模型：<全名>」。不再出现「恢复后才能切换」。
- 发送 / 停止按钮：`ended` 时都不渲染（既有）。

### `SubagentDirectory`

- 不改代码：`selectSession(child.session_id)` → `depth > 0` 分支只读查看。注释与规格说明同步。

## 5. 通知与静默基线

自动恢复成功后走活会话路径：`?snapshot=1` 的 `last_seq` 仍是静默基线，回放的 `seq <= baseline` 历史帧不触发通知；快照不可得时该次连接保持静默（既有规则）。子会话只读查看与恢复失败回退历史不建立通知（`notifyBaselineSeq === null`，不回放成通知）。桌面通知 Requirement 只改措辞（不再把「已结束会话」统称历史回放）。

## 6. 测试策略（seam 与判据）

- **store（mock controller）**：`shell/tests/stores/resume.test.ts`
  - 选中顶层 ended 会话 → 自动 `requestResume` 一次，成功条目 `idle`、走 `loadSnapshot` + `connectLiveSession`、不调用 `replayHistory`；无 `resumeError`。
  - 选中 `depth > 0` ended 会话 → 不调用 `requestResume`，调用 `replayHistory`。
  - 自动恢复失败（`WORKSPACE_MISSING` 等 code）→ `resumeError` 分类文案正确、调用 `replayHistory` 回退、`connection.status` 不为 `ended`、不重复请求；再调 `resumeSession`（重试）成功后转 `ok` 且 `resumeError === null`。
  - `SESSION_NOT_FOUND` 失败 → `resumeError`「宿主里找不到这个会话」，回退 `replayHistory` 失败被吞、不崩溃、无未处理异常。
  - 等待期间切走：晚到成功 → 列表条目仍被替换为 `idle`、不接流、不覆盖新会话 `resuming`；晚到失败 → 新会话 `resumeError === null`、`resuming` 不被旧响应改写。
  - 在途同一会话切走再切回：`requestResume` 仍只 1 次；并发重入返回同一结果或不发第二个请求。
- **组件（Testing Library）**：
  - `SessionHeader`：ended 条目无 `readonly-badge`，状态徽标仍为「已结束」。
  - `Composer`：ended 顶层不渲染 `composer-ended` / `composer-resume`、输入禁用、placeholder「会话已结束」/`resuming` 时「正在恢复会话…」；`depth > 0` ended 占位「子代理会话（只读查看）」；`resumeError` 渲染 + `resume-retry` 触发 `resumeSession`、`resuming` 时 `disabled`；权限 / 模型 `title` 在 ended 时含「会话已结束」与全名、且无「恢复后才能切换」。
  - 更新受影响的既有单测（`SessionHeader.test.tsx` / `Composer.test.tsx` / `s3/s4` 相关组件测试若断言旧只读锚点）与 `resume.test.ts` 重入语义。
- **E2E（真实 host + `minihns web`）**：
  - 打开已结束顶层会话：恰一次 `POST /resume`、无 `readonly-badge` / `composer-ended` / `composer-resume`、输入可用、发消息可达、成功后不再走 `/history/events`。
  - 恢复失败：路由拦截返回 `WORKSPACE_MISSING` → `resume-error` 文案含 code 与 detail、不含「无法恢复」误报；历史 `message-row` 仍显示；无「回放完成」；`resume-retry` 成功后输入可用、错误消失；`SESSION_NOT_FOUND`（静态缺索引会话或拦截）→ 文案「宿主里找不到这个会话」且画布为空。
  - 子会话只读查看：静态夹具（`parent_session_id` 指向父会话、`depth: 1`）→ 点目录条目后只走 `/history/events?from=0`、不发 `/resume`、无徽标 / 只读条 / 继续按钮、输入禁用且占位「子代理会话（只读查看）」。

## 7. 兼容与回退

- 旧会话日志、旧 `SessionEntry` 均带 `depth`（宿主 `_session_entry` 恒给出；静态扫描缺省为 0）：`depth === 0` 的已结束会话打开即自动恢复；`depth > 0` 的子会话只读查看。
- 不需要数据迁移；回退只需回退代码与规格（无存储格式变化）。
- 对既有静态夹具（如 `0123…jsonl`，工作区 `/tmp/s3-view` 不存在）会话自动恢复会返回 `409 WORKSPACE_MISSING`：走失败回退历史路径，页面仍显示历史与错误文案。
