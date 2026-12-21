# mini-harness 静态原型（2026-12-21 精简版）

- 来源：`docs/prototype` 树 `243bc796`，即 `integration/nightly-2026-12-20` 的 `docs/prototype`，最后改动 `91920d1`；同一棵树也在 `change/ui-dsh-residual-alignment`。
- 打开方式：浏览器直接打开 `index.html`。
- 本目录只做静态演示，页面顶部始终标注「静态原型，非真实运行」；数值、日志与连接状态均为示例。

## 场景页（16 个）

| # | 页面 | 场景 |
|---|---|---|
| 01 | [first-run-preset.html](scenes/01-first-run-preset.html) | 首次启动 · 预设 |
| 02 | [first-run-custom.html](scenes/02-first-run-custom.html) | 首次启动 · 自定义 |
| 03 | [first-run-advanced.html](scenes/03-first-run-advanced.html) | 首次启动 · 高级 |
| 04 | [access-token-modal.html](scenes/04-access-token-modal.html) | 访问令牌弹窗 |
| 05 | [empty-shell-desktop.html](scenes/05-empty-shell-desktop.html) | 开始页 · 无会话 |
| 06 | [empty-shell-narrow.html](scenes/06-empty-shell-narrow.html) | 开始页 · 窄屏 |
| 07 | [chat-message-flow.html](scenes/07-chat-message-flow.html) | 消息流 |
| 08 | [thinking-tool-running.html](scenes/08-thinking-tool-running.html) | 思考与工具运行 |
| 09 | [tool-failed-collapsed.html](scenes/09-tool-failed-collapsed.html) | 工具失败折叠 |
| 10 | [approval-sandbox.html](scenes/10-approval-sandbox.html) | 审批与沙箱 |
| 11 | [session-list-states.html](scenes/11-session-list-states.html) | 会话列表状态 |
| 12 | [settings-model-service.html](scenes/12-settings-model-service.html) | 设置 · 模型服务 |
| 13 | [model-list-states.html](scenes/13-model-list-states.html) | 模型列表三态 |
| 14 | [context-usage.html](scenes/14-context-usage.html) | 上下文与用量 |
| 15 | [connection-error.html](scenes/15-connection-error.html) | 连接错误 |
| 16 | [restricted-access.html](scenes/16-restricted-access.html) | 完全访问受限 |

16 个页面都被 [index.html](index.html) 与页面顶部的场景切换器引用。

## 逐页核对：壳里有没有实现

主产品只有三组界面：**初次启动选模型**、**主会话**、**设置**。下表按 `shell/src` 的组件逐页核对；「无实现」的页面已删除。

| # | 页面 | 壳内对应实现 | 结论 |
|---|---|---|---|
| 01 | 首次启动 · 预设 | `StartDialog.tsx` + `ProviderForm.tsx`（`provider-presets`） | 有实现 |
| 02 | 首次启动 · 自定义 | `ProviderForm.tsx`（端点 / 模型 / 凭据） | 有实现 |
| 03 | 首次启动 · 高级 | `ProviderForm.tsx` 的 `provider-advanced-toggle` / `provider-proxy`；页内的请求头与超时字段壳里没有 | 有实现（请求头 / 超时为缺口） |
| 04 | 访问令牌弹窗 | `TokenModal.tsx`（`token-dialog`） | 有实现 |
| 05 | 开始页 · 无会话 | `SessionCanvas.tsx` 空态 + `SessionSidebar.tsx` | 有实现 |
| 06 | 开始页 · 窄屏 | `shell.css` 响应式（≤720 侧栏转覆盖层） | 有实现 |
| 07 | 消息流 | `SessionCanvas.tsx` / `TurnGroup.tsx` / `UsageBar.tsx` | 有实现 |
| 08 | 思考与工具运行 | `ReasoningRow.tsx` / `ProcessRow.tsx` / `ToolRow.tsx` / `Composer.tsx` 附件 | 有实现 |
| 09 | 工具失败折叠 | `ToolRow.tsx` 失败态与折叠 | 有实现 |
| 10 | 审批与沙箱 | `Composer.tsx` 审批接管（`approval-*`） | 有实现 |
| 11 | 会话列表状态 | `SessionSidebar.tsx` 状态点、行菜单、锚定浮层 | 有实现 |
| 12 | 设置 · 模型服务 | `SettingsPanel.tsx`（providers / defaults / approval / skills） | 有实现 |
| 13 | 模型列表三态 | `Composer.tsx` 的 `model-select` 与模型菜单三态 | 有实现 |
| 14 | 上下文与用量 | `UsageBar.tsx` + `UsageBillPanel.tsx` + `ContextBanner.tsx` | 有实现 |
| 15 | 连接错误 | `ContextBanner.tsx` / `runtime/connection.ts` | 有实现 |
| 16 | 完全访问受限 | `Composer.tsx` 的 `FULL_REASON` + `workspaces.ts` 的 capabilities 回落 | 有实现 |
| 17 | 新建会话浮窗（目标分组 / 目录 / 预设） | 无。壳的「新建会话」是**零表单**（`new-session-open`），规格明文 MUST NOT 再有 `new-session-custom` 或多字段「自定义新建」面板；`NewWorkspacePanel.tsx` 是「新建分组」浮窗，不是本页 | **无实现，已删除** |

## 与 signature §5.1 的 12 场景验收矩阵

12 场景见 `docs/design/dsh-alignment-mini-signature.md` §5.1（第 376–391 行）。对应关系：

| 验收场景 | 原型页 | 保留截图 |
|---|---|---|
| 1 空态 hero 1440 | 05 | [05-empty-shell-desktop.png](screenshots/05-empty-shell-desktop.png) |
| 2 会话（工具行/统计行）1440 | 07、08、14 | [07-chat-message-flow.png](screenshots/07-chat-message-flow.png)、[08-thinking-tool-running.png](screenshots/08-thinking-tool-running.png)、[14-context-usage.png](screenshots/14-context-usage.png) |
| 3 工具卡展开 1440 | 07、09 | [07-chat-message-flow-expanded.png](screenshots/07-chat-message-flow-expanded.png)、[09-tool-failed-collapsed.png](screenshots/09-tool-failed-collapsed.png) |
| 4 轨迹 1440 | 无专属页 | 无（缺口） |
| 5 设置 1440 | 12 | [12-settings-model-service.png](screenshots/12-settings-model-service.png) |
| 6 错误（工具级 + 协议级）1440 | 09、15 | [09-tool-failed-collapsed.png](screenshots/09-tool-failed-collapsed.png)、[15-connection-error.png](screenshots/15-connection-error.png) |
| 7 审批待决 1440 | 10 | [10-approval-sandbox.png](screenshots/10-approval-sandbox.png) |
| 8 加载（首屏 + 发送中）1440 | 08、13 | [08-running-expanded.png](screenshots/08-running-expanded.png)、[13-model-list-states.png](screenshots/13-model-list-states.png) |
| 9 720 空态 + 会话 | 05、06 | [05-portal-720.png](screenshots/05-portal-720.png)、[06-empty-shell-narrow.png](screenshots/06-empty-shell-narrow.png) |
| 10 720 设置/菜单 | 12、13 | 只有 1440 截图（720 缺口） |
| 11 460 空态 + 会话 | 05、06 | 无 460×900 截图（缺口） |
| 12 1364 桌面空态 | 05 | 无 1364×980 截图（缺口） |

与 12 场景矩阵的差集是 6 个页面：01、02、03、04、11、16。它们都有入口、都是现行场景且有壳内实现，按本轮规则保留（17 已因无实现删除）。

当前树里没有 `scenario-acceptance-12/` 目录；仓库已拉取分支与共享盘均未找到同名目录，因此本包无法收录该套件。这一点需要在后续补齐或由人确认。

## 截图证据（21 张）

| 文件 | 用途 |
|---|---|
| [00-index.png](screenshots/00-index.png) | 场景总览页 |
| [05-empty-shell-desktop.png](screenshots/05-empty-shell-desktop.png) | 空态 hero（1440） |
| [05-portal-720.png](screenshots/05-portal-720.png) | 空态窄屏（720） |
| [05-profile.png](screenshots/05-profile.png) | profile 菜单 |
| [06-empty-shell-narrow.png](screenshots/06-empty-shell-narrow.png) | 窄屏空态（760） |
| [07-chat-message-flow.png](screenshots/07-chat-message-flow.png) | 消息流（1440） |
| [07-chat-message-flow-expanded.png](screenshots/07-chat-message-flow-expanded.png) | 消息流展开（1440） |
| [07-turn-hover.png](screenshots/07-turn-hover.png) | 轮次标题 hover |
| [07-user-fold.png](screenshots/07-user-fold.png) | 折叠只含步骤事件 |
| [08-thinking-tool-running.png](screenshots/08-thinking-tool-running.png) | 思考与工具运行（1440） |
| [08-running-expanded.png](screenshots/08-running-expanded.png) | 运行中展开（1440） |
| [08-live-step.png](screenshots/08-live-step.png) | 流式步骤扫光 |
| [09-tool-failed-collapsed.png](screenshots/09-tool-failed-collapsed.png) | 工具失败折叠（1440） |
| [10-approval-sandbox.png](screenshots/10-approval-sandbox.png) | 审批待决（1440） |
| [11-sidebar-hover.png](screenshots/11-sidebar-hover.png) | 侧栏分组 hover |
| [12-settings-model-service.png](screenshots/12-settings-model-service.png) | 设置（1440） |
| [13-model-list-states.png](screenshots/13-model-list-states.png) | 模型列表三态（1440） |
| [14-context-usage.png](screenshots/14-context-usage.png) | 上下文与用量（1440） |
| [14-bottom-bar.png](screenshots/14-bottom-bar.png) | 输入卡下统计行近景 |
| [14-context-ring.png](screenshots/14-context-ring.png) | 上下文占用环 |
| [15-connection-error.png](screenshots/15-connection-error.png) | 连接错误（1440） |

## 统计行速率口径（2026-12-21 已同步）

- 八个页面（07、08、09、10、12、13、14、16）底部的 `.usage` 原为静态「思考 12 tok/s · 正文 43 tok/s」，现改为 `TPOT 43 tok/s · TTFT 820 ms`，与壳一致。
- 壳内口径（`shell/src/components/UsageBar.tsx`）：`usage-tpot` 显示 `TPOT <N> tok/s`（`metering.ts` 的 `sessionRate`，会话内已定稿步 `output` 之和 ÷ 生成秒数之和），`usage-ttft` 显示 `TTFT <值>`（`sessionTtft`，已完成步「请求 → 首个 chunk」均值）；两项同组、只有一个 timer 图标。轨迹页每步只有总数（`TrajectoryView.tsx` 的 `step-speed`）。
- 规格侧的改动走 change `statusbar-ttft-tpot-only`（delta 修 `web-shell` 的计量需求），PRD F12 同步，ADR-0063 由 ADR-0072 取代。

## 本轮删页记录（2026-12-21）

- 删除 1 个场景页：`scenes/17-new-session-panel.html`（新建会话浮窗）——壳里没有多字段新建会话面板，规格明文禁止。
- 删除其专属截图 1 张：`screenshots/17-new-session-panel.png`。
- 同步清理：`index.html` 的快捷入口卡与画廊卡、16 个页面场景切换器里的 `17` 选项、上表与截图索引、`N / 17` 计数改为 `N / 16`。
- 保留组内页面不动：初次启动选模型（01–03）、主会话（05–11、13–16）、设置（12）。

## 上一轮精简记录（同日，截图）

- 精简前：71 个文件，3,923,064 字节。
- 上一轮后：45 个文件，2,471,795 字节；删 27 张截图（精确重复 / 被取代的旧命名 / 无引用细节裁切 / 12 场景矩阵外的整页截图）。
- 本轮后：43 个文件，2,322,951 字节（页 16、截图 21、共享资源 5 个、README 1 个）。
- 共享资源 `app.css`、`app.js`、`tokens.css`、`tokens.json` 保留；前三个被所有页面引用，`tokens.json` 是 token 源文件。
