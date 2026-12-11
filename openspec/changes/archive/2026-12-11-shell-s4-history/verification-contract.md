# 验证契约

**日期**：2026-12-11。这是人审的那一页；通过后进入 apply。

## 目标

已结束的历史会话能在壳里**继续对话**，只读回放与活会话的边界一眼可辨；窗口变窄时对话中栏始终可用；两套主题的次级文字都能读清。

## 可观察行为

1. 打开一个 `ended` 会话：标题旁有「只读回放」徽标，composer 不可输入但提供「继续此会话」；点击后 `POST /sessions/{id}/resume` 成功，该会话转 idle，composer 恢复可输入，后续消息走活流。
2. resume 失败时只读条内显示明确原因（busy / not-found / 其它 code），按钮不会重复提交，界面不静默；`SESSION_BUSY` 与同为 409 的 `WORKSPACE_MISSING` 不得混为一谈。
3. 375px 与 900px 视口：中栏可用（见判据 3 的自定阈值）；左栏在 <720px 默认收起且可由「会话」按钮打开；右栏展开时覆盖而不挤压中栏。
4. 两套主题下次级/更次级文字对背景对比度 ≥ 4.5:1；键盘 Tab 到的控件有可见焦点环。
5. 会话列表项显示 `turns` 与相对时间；首次加载有加载文案。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | store 单测：`resumeSession` 成功后 `sessions` 条目 `status="idle"` 且以 idle 路径重开连接（断言 `loadSnapshot` 与 `connectLiveSession` 都被调用）；Playwright：ended 会话点「继续此会话」→ `composer-input` 不再 disabled，mock 流到达消息。 |
| 1/不回落只读 | Playwright：resume 成功后监听请求，断言不再出现 `/history/events`，后续帧来自 `/events`。 |
| 1/只读不越权 | Playwright：ended 会话下把 `/messages`、`/cancel`、`/approvals`、`/questions` 列为**禁用断言**（一次都不应出现）；RTL：ended 时 `composer-send`/`composer-stop` 不存在。 |
| 1/切换清错 | store 单测：先制造 `resumeError`，再 `selectSession`，断言 `resumeError === null`、`resuming === false`。 |
| 2 | store 单测按 `ApiError.code` 分支断言：`SESSION_BUSY`→`busy` 且文案「会话仍在运行，无法恢复」；`SESSION_NOT_FOUND`→`not-found` 且文案「宿主里找不到这个会话」；`WORKSPACE_MISSING` 与未知 code→`error` 且 `resumeError` 为 `code: detail`（**不得**显示 busy 文案）。 |
| 2/重复提交 | store 单测：`resuming === true` 时重入 `resumeSession` 返回 `no-session`，不发起第二次请求，且不改变列表条目 `status`。 |
| 3 | Playwright：375px 下 `canvas-scroll` 宽度 ≥ **300px**（本 change 自定阈值：PRD 只要求「中栏永远可用」，此处取 375 − 右栏收起 40 − 边距的保守值，不是 PRD 定值）、`session-sidebar` 不可见、点「会话」后可见、点遮罩后隐藏；900px 下先记 `canvas-scroll` 宽度，再展开右栏，断言宽度**逐像素相等**（抽屉覆盖）；1440px 下左栏常显、右栏展开后中栏变窄（占位布局不变）。 |
| 4 | vitest 读 `src/index.css`：两主题 `--n-500`/`--n-600` 对 `--n-950` 计算比 ≥ 4.5；Playwright：Tab 后 `getComputedStyle(activeElement).outlineWidth === "2px"`。 |
| 5 | RTL：turns=3 显示「3 轮」、turns=0 不显示；`relativeTime` 单测固定值（`0s→刚刚`、`90s→1 分钟前`、`7200s→2 小时前`、`2d→2 天前`）；`sessions-loading` 在首次加载时可见。 |

## 坏法清单（变异种子）

1. resume 成功但只替换列表、没重开流 —— 界面仍是只读投影，消息发不出去。
2. 只读条按钮允许多击，第二次 `409` 把成功状态覆盖成错误 —— 必须由 resuming 守卫挡住。
3. 抽屉展开时仍用 `shrink-0` 占位 —— 中栏被压到 63px（复现审计 U4）。
4. 只改浅色 `--n-600`、漏掉暗色两档 —— 暗色仍 4.18 / 2.53。
5. `turns` 徽标对所有值都渲染（含 0）—— 与新会话占位行矛盾。
6. 按 HTTP 409 而不是按 `code` 分类 —— `WORKSPACE_MISSING` 被误显示成「会话仍在运行」。
7. resume 成功后仍从 `/history/events` 读帧 —— 新消息不出现、画布停在旧回放。

## 不验什么

- 不做「待决琥珀」状态点（宿主无字段）、子会话缩进、右栏拖宽、历史索引轨。
- 不验多标签页并发 resume 的竞态动画（只验 code 文案与守卫）。
- 不验移动端触屏手势与 44px 命中区（PRD 桌面优先）。
- 不验跨重启 resume 的宿主行为（已由 `host-history-access` 归档验收；本 change 只在 UAT 场次 U3 做端到端观察，不进 CI）。
- 不验真实模型的多轮续跑质量（UAT 另立场次）。

## 待裁决

- 无。断点与失败码由 PRD §4.1 与宿主失败映射表定值；窄屏「中栏宽度 ≥ 300px」是本 change 自定的保守阈值（PRD 只写「中栏永远可用」），已在判据 3 与 spec 场景中标注。
