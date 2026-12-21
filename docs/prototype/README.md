# mini-harness 静态原型（2026-12-21 精简版）

- 来源：`docs/prototype` 树 `243bc796`，即 `integration/nightly-2026-12-20` 的 `docs/prototype`，最后改动 `91920d1`；同一棵树也在 `change/ui-dsh-residual-alignment`。
- 打开方式：浏览器直接打开 `index.html`。
- 本目录只做静态演示，页面顶部始终标注「静态原型，非真实运行」；数值、日志与连接状态均为示例。

## 场景页（17 个，全部保留）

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
| 17 | [new-session-panel.html](scenes/17-new-session-panel.html) | 新建会话浮窗 |

17 个页面都被 [index.html](index.html) 与页面顶部的场景切换器引用；没有历史版本页，也没有无入口页面，因此本轮页面零删除。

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

与 12 场景矩阵的差集是 7 个页面：01、02、03、04、11、16、17。它们都有入口、都是现行场景，不属于「历史版本」或「无引用」，所以按本轮规则保留；其未被引用的整页截图按截图规则删除。

当前树里没有 `scenario-acceptance-12/` 目录；仓库已拉取分支与共享盘均未找到同名目录，因此本包无法收录该套件。这一点需要在后续补齐或由人确认。

## 截图证据（22 张）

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
| [17-new-session-panel.png](screenshots/17-new-session-panel.png) | 新建会话浮窗（1440） |

## 统计行与 tok/s 现状（只记录，未改动）

- 8 个场景页的底部 `.usage` 硬编码了「思考 12 tok/s · 正文 43 tok/s」：07、08、09、10、12、13、14、16。它是静态示例文案，不是按日志计算的值。
- 壳内实现的可比值在 `shell/src/components/UsageBar.tsx`：底部显示 `TPOT <N> tok/s` 与 `TTFT <时长>`，由 `shell/src/core/metering.ts` 的 `sessionRate` 与 `sessionTtft` 从 durable 日志计算；轨迹页每步另有 `tok/s`。
- [14-bottom-bar.png](screenshots/14-bottom-bar.png) 是当前统计行近景，保留作对照证据。

## 精简记录

- 精简前：71 个文件，3,923,064 字节。
- 精简后：45 个文件（含本 README），2,471,808 字节（约 2.4 MiB）。
- 删除 27 张截图，分四类：
  - 精确重复：`05-portal-1440.png`、`06-portal-760.png`、`07-collapsed.png`。
  - 被取代的旧命名/旧裁切：`07-message-flow.png`、`17-new-session-dialog.png`、`12-profile.png`、`05-flat.png`、`05-sidebar.png`、`05-portal-closeup.png`。
  - 无引用的细节裁切：`07-fold-arrow.png`、`07-more-menu.png`、`07-session-head-right.png`、`07-top-right.png`、`07-turn-collapsed.png`、`07-turn-expanded.png`、`08-running-collapsed.png`、`08-running-label.png`、`08-running-row.png`、`10-approval-closeup.png`。
  - 12 场景矩阵外的整页截图：`01-first-run-preset.png`、`02-first-run-custom.png`、`03-first-run-advanced.png`、`04-access-token-modal.png`、`11-session-list-states.png`、`16-restricted-access.png`；以及矩阵外的视口变体 `05-portal-760.png`、`06-portal-1440.png`。
- 共享资源 `app.css`、`app.js`、`tokens.css`、`tokens.json` 保留；前三个被所有页面引用，`tokens.json` 是 token 源文件。
