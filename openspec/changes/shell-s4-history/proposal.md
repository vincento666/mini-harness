# shell-s4-history：proposal

## Why

- PRD §9 把 **S4 回看**定义为「历史会话列表 → 打开续聊（resume）或只读回放事件时间线」。当前壳（`main@3201275`）已能列表、能对已结束会话只读回放全量事件，但**没有续聊入口**：ended 会话的 composer 只写「会话已结束（只读）」，唯一的后续动作缺失。宿主侧前提已齐：`POST /sessions/{id}/resume` 对同进程 ended 会话置回 idle，对跨重启、尾部闭合的索引会话从日志重装配（`host-history-access` 已归档）。
- 同日 UI/UX 全量审计（`docs/verification/shell-ux-audit-2026-12-11.md`）在真实端点环境里量到 4 个 P1 缺陷：暗色次级文本 4.18:1 / 2.53:1、浅色次级文本 4.18:1（AA 线 4.5:1）；375px 视口下中栏只剩 63px、计量条被裁（PRD §4.1 明写「中栏永远可用」）；ended 会话无续聊入口。这些是回看体验的直接组成部分，与 S4 同批修。
- 全部事实来自现有协议与本地状态，**预期零 `src/` 改动、零协议改动、零新增运行时依赖**。

## What Changes

- **只读回放态与续聊入口（S4 本体）**：选中 `status === "ended"` 的会话时，会话头显示「只读回放」徽标，composer 保持禁用并显示「继续此会话」按钮；点击后 `POST /sessions/{id}/resume`，成功后该会话转 `idle`、壳切到活流（snapshot 基线 → 全量 durable 回放），composer 恢复可输入。失败（`SESSION_BUSY` / `SESSION_NOT_FOUND` / `LOG_UNREADABLE` / 其它）在只读条内显示 code + detail，**不得静默**；请求期间按钮禁用防重复提交。只读期间 MUST NOT 发 `/messages`、`/cancel`、审批与问答请求。
- **历史列表信息（PRD §4.2）**：每项补 `turns` 徽标与相对时间（`turns === 0` 时徽标省略），标题加 `title` 悬停全文；首次加载显示「正在加载会话…」，刷新失败保留旧列表并在顶部提示（现有行为不变）。
- **响应式底线（PRD §4.1）**：窗口 < 1000px 时右栏改为覆盖式抽屉（展开不挤压中栏，带遮罩可关闭）；< 720px 时左栏默认收起，由中栏顶部「会话」按钮打开为覆盖层。≥ 断点时行为与现在完全一致。
- **主题对比度（AA）**：`index.css` 暗色 `--n-500` / `--n-600`、浅色 `--n-600` 调整到对各自背景 ≥ 4.5:1；用单测从 CSS 变量计算两套主题的对比度锁住。
- **焦点可见**：全局 `:focus-visible` 2px 环，补上 `outline-none` 输入控件的可见焦点。
- **调试状态码 chip**：`showCodes === true` 时围栏卡的原始码 chip 改中性高对比配色，两主题均 ≥ 4.5:1；`showCodes` 默认仍为 `false`。
- **点击目标**：会话项、会话关闭按钮、记忆与计量切换行的命中区提到 ≥ 24px（纯展示徽标不动）。

## 明确不做

- 不做状态点的「待决琥珀」优先级（`GET /sessions` 无 awaiting 字段，需协议改动，记 B 账）。
- 不做子会话缩进挂父行（OQ13 一并裁）。
- 不做右栏拖宽与 40% 宽度、历史索引轨（PRD P1，另立 change）。
- 不做多标签页 resume 竞态提示（D6 已由 409 `SESSION_BUSY` 文案覆盖）、不做历史会话累计用量（F12 P2）。
- 不改 `src/`、不改宿主协议、不新增运行时依赖、不改 A–F 不变量。

## DSH 对齐（一手：handle-based persistence）

- 一手基线：上游 `deepseek-ai/deepseek-harness` master `da0d9842537f` 的 persistence seam——`open(id,'read')` 只读句柄 + `handle.read(offset?,length?)`、`stat(id)` 免读日志、`list()` 轻量列表；resume 侧 `open(id,'write')` 单写者认领 + 冷恢复闭合（note `2026-08-27-handle-based-session-persistence`）。同一锚已在 `docs/verification/host-history-access-dsh-review.md` 十项对齐中复核。
- 结论只用 aligned / simplified / deferred：
  - **aligned**：只读回放 = 读句柄语义（不发布活会话、不写日志）；续聊 = 单写者认领后恢复 live 流。
  - **simplified**：列表不带「待决琥珀」态（宿主无该字段，不猜）；右栏抽屉不做拖拽/记忆宽度。
  - **deferred**：子会话缩进、历史索引轨、按会话累计用量。
  - **无对照**：WCAG 对比度、焦点环、断点数值——DSH Web UI 无公开一手文本，按 PRD §4.1 与 WCAG 走。
