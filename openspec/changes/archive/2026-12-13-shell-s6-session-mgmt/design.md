# shell-s6-session-mgmt：design

## 1. 数据形状（core，纯 TS）

```ts
// shell/src/core/session-view.ts
import type { EventRecord } from "./events";
import type { PhaseView } from "./phases";

export type SessionTone = "pending" | "running" | "idle" | "ended";

export interface SessionBadge {
  tone: SessionTone;
  label: string;          // 「等待审批」「等待回答」「运行中」「空闲」「已结束」
  detail: string | null;  // 审批工具名 / 问题首行；非待决为 null
}

export interface SessionHeaderView {
  title: string;                // 条目 title → id 前 8 位
  shortId: string;              // id.slice(0, 8)
  workspace: string | null;     // session/start.payload.workspace → session.workspace
  model: string | null;         // "provider/model"；缺任一项为 null
  approval: string | null;      // 原始 "ask" / "auto"
  sandbox: string | null;       // 原始三值
  badge: SessionBadge;
}

export function sessionBadge(
  status: string,
  phase: PhaseView | null,
): SessionBadge;

export function deriveSessionHeader(
  records: readonly EventRecord[],
  session: { session_id: string; title: string; status: string; workspace: string } | null,
  decidedApprovals?: ReadonlySet<string>,
): SessionHeaderView;
```

`deriveSessionHeader` 取**第一条** `session/start` 的 payload；`session === null`（列表尚未刷新）时只用 payload 与 `session/start.session_id`；两者都取不到时 `shortId` 为空串、`title` 为「会话」。

## 2. 状态优先级（语义）

```
ended（status === "ended"）
  > phase === "approval"   → 琥珀「等待审批」detail = 工具名
  > phase === "question"   → 琥珀「等待回答」detail = 问题首行
  > status === "running"   → 蓝「运行中」
  > 其余（idle）            → 灰「空闲」
```

- `ended` 最高：会话结束后即使日志里留着未闭合的 `approval/request`，也不显示待决。
- 侧栏与头部都传 `decidedApprovals`（与画布同一乐观集合）：点下批准、durable `approval/response` 尚未到达的窗口里，画布、头部、状态点一致地不再显示琥珀。
- 侧栏只给**当前会话**传 `phase`；其它行 `phase = null`，因此只按 `status` 分类。规格里显式写「不得伪造其它会话的待决态」。
- 回放中侧栏与头部仍按 live 投影判待决（回放只影响画布，不改变「当前事实」）。

## 3. 会话头的字段来源与回退

| 字段 | 来源 | 回退 | 缺失渲染 |
|---|---|---|---|
| 标题 | 会话条目 `title` | `session_id` 前 8 位 → 「会话」 | 「会话」 |
| `session_id` 短形 | `session_id` | — | `—` |
| 工作区 | `session/start.payload.workspace` | 会话条目 `workspace` | 「宿主默认目录」 |
| 模型 | `provider` + `/` + `model` | — | `—` |
| 审批 | `approval` | — | `—` |
| 沙箱 | `sandbox` | — | `—` |
| 状态 | `sessionBadge(session.status, derivePhase(records, decidedApprovals))` | — | 必显示 |

- 权限标签映射：`ask` → 询问、`auto` → 自动；`read-only` → 只读、`workspace-write` → 工作区可写、`danger-full-access` → 完全访问。未知值原样显示。
- 每个字段的 `title` 给原始值或全文（标题、路径、`approval=ask` / `sandbox=...`），保证「界面元素可追溯到日志」。
- 只读/已结束会话同样从历史投影里的 `session/start` 取；该记录不在已加载窗口内时按缺失渲染 `—`，MUST NOT 发请求补。

## 4. 组件与布局

`SessionHeader`（根节点 `data-testid="session-header"`）放在 `SessionCanvas` 的 tablist 之前，**取代现有的「会话 <title>」那一行**（`SessionCanvas.tsx` 第 228–246 行的左半），并保留两个既有锚点：标题元素继续带 `data-testid="canvas-current"`，`status === "ended"` 时继续渲染 `readonly-badge`「只读回放」。右侧的 `MemoryBadge` 与 `SubagentDirectory` 留在原处，不并入头部。该行 SHALL `flex-wrap`，窄屏换行而不挤压标题。`currentSessionId === null` 时 `SessionCanvas` 不渲染（空态由 `App` 的 `canvas-empty` 承担），因此不存在「无会话的头部」。

```
[标题（canvas-current，截断，title 全文）] [#1a2b3c4d] [工作区路径（截断）]
[provider/model] [审批：询问 · 沙箱：工作区可写] [完全访问（危险时红）] [● 等待审批] [只读回放]
```

- 复用现有 CSS 变量与中性色；琥珀只用于待决徽标，蓝只用于运行中，红只用于 `danger-full-access` 安全徽标（PRD §10 R4），不进入状态点。
- 状态徽标：`data-tone` ∈ `pending|running|idle|ended`；`pending` 用琥珀、`running` 用天蓝、其余中性灰。危险档位徽标用独立 `data-testid="session-header-danger"`，不借用状态 `data-tone`。
- 头部只读 store 的 `sessions`、`projection.records` 与 `decidedApprovals`，MUST NOT 使用画布按回放裁剪后的 `shownRecords`，MUST NOT 触发 fetch；切换会话时头部内容重算，画布与 composer 的 DOM 身份不变（resident shell）。

## 5. 会话项菜单

- 触发器：行内 `IconButton`（`icon="more"`，`dense`，命中区 24px），`aria-label` / `title` 均为「<标题>」会话菜单；行容器用 `group-hover` + `group-focus-within` 显示（`display:none` 的元素不可聚焦，只用 hover 会挡住键盘）。触屏常显。
- 菜单结构：`role="menu"` 的 `<div>` + 两个 `role="menuitem"` 按钮；`data-testid` 为 `session-menu-<id>` / `session-menu-panel-<id>` / `session-menu-copy-<id>` / `session-menu-close-<id>`。
- 复制：`navigator.clipboard.writeText(session_id)`；成功后关闭菜单；Promise 拒绝时静默（无 toast、无日志），同样关闭菜单。
- 关闭：仅 `status !== "ended"` 渲染；点击后关闭菜单并展开既有 `delete-confirm-<id>`（文案与确认/取消按钮不变），确认走既有 `deleteSession`。
- 关闭条件：Esc、点击菜单外、再次点触发器。菜单状态是组件内部 `useState`，不持久化、不进 store。
- 文字按钮 `session-close-<id>` 退役；整行按钮仍只负责选中会话。

## 6. 测试接缝

- ① core：`tests/core/session-view.test.ts`（node 环境）覆盖状态优先级全表、字段回退全表、缺失不猜、压缩/只读无影响。
- ② 组件：`tests/components/SessionHeader.test.tsx`（jsdom）覆盖字段渲染、`title` 原文、`—` 占位、空态不渲染；`tests/components/SessionSidebar.test.tsx` 扩状态点、颜色类、菜单与剪贴板。**行高与状态点横坐标属几何判据，只在 E2E 量 `boundingBox`**，jsdom 只断言状态槽元素常驻（L-183）。
- ③ E2E：`shell/e2e/s6-session.spec.ts`（真实 host + web，mock provider）覆盖头部字段、待决琥珀 → 批准后转蓝、行高与状态点横坐标不变、菜单关闭与复制、已结束行无关闭项、请求集合与改动前一致。

## 7. 关键取舍与代价

1. **跨会话待决不可见**：只有当前会话有 durable 投影。代价：多会话并跑时，别处等审批只能看到 `running/idle`。缓解：宿主 `/sessions` 增 `pending_interaction` 记 B 账，另立 change；本轮规格显式写清，避免 UI 假装知道。
2. **头部铺开事实 vs DSH 的 Session panel**：PRD 已定头部字段，本轮不引入浮动面板、可拖拽 section 与 section 顺序的 localStorage 持久化（`dsh.sessionPanel.sectionOrder` 那套整体放弃）。代价是头部信息密度更高，窄屏换行；记 `simplified`。
3. **`idle` 灰点 vs DSH 空槽**：PRD 要求灰点；空槽更安静但会丢「存在且空闲」的信息。按 PRD。
4. **菜单只有两项**：mini 没有 rename/archive/fork 协议；把「关闭」从行内文字挪进菜单后，菜单动作数量少，但换来了误触隔离与后续扩展位。代价是关闭多一次点击。
5. **不新增 ADR**：以上四条都是可逆的界面取舍，离开本 change 的上下文不会误导后来者，代价已在本节写明；红色「完全访问」徽标直接依 PRD §10 R4。
