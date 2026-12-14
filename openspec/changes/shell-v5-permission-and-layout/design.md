# shell-v5-permission-and-layout：design

## 1. 端点契约（形状）

`POST /sessions/{session_id}/permission`

请求体（JSON 对象，两个键都必填）：

```json
{ "sandbox": "workspace-write", "approval": "ask" }
```

- `sandbox` ∈ `read-only` / `workspace-write` / `danger-full-access`；`approval` ∈ `ask` / `auto`。取值不在词表、键缺失、非字符串、或出现任何其它键 → `400 INVALID_ARGUMENT`。
- **能力门控**（与创建口径同源，许可只在宿主启动期给）：`sandbox == danger-full-access` 而宿主没有 `--allow-danger-full-access` → `400 PERMISSION_UNAVAILABLE`；`approval == auto` 而没有 `--allow-auto-approval` → `400 PERMISSION_UNAVAILABLE`。`detail` 分别写明缺哪个启动开关。
- 六种组合都合法（两条轴独立，不变量 E）：`read-only + auto` 仍然拒绝一切会改动的操作，`danger-full-access + ask` 仍然逐次问人。
- 会话不存在或已结束 → `404 SESSION_NOT_FOUND`；运行中的会话 MUST 接受（下一次轮边界生效），MUST NOT 返回 `SESSION_BUSY`。

响应：

```json
{
  "permission": { "sandbox": "danger-full-access", "approval": "auto" },
  "applies": "next_turn",
  "cursor": 42
}
```

- `permission` 是解析后（= 请求体）的生效值，不回显任何路径或密钥（本端点没有这两类字段）。
- `applies` 恒为 `"next_turn"`。
- 没有 `GET`：当前值由 durable 记录派生（§4），同路径 `GET` 是 `405`。
- 与其他变更类请求同受 120 次/分与 1 MiB 体量上限约束。

`PERMISSION_UNAVAILABLE` 是新增错误码，按 `host-protocol`「新增带通用兜底的错误码」属加法演进，`protocol` 仍为 `1`。

## 2. 内核（谁在何时做什么）

```python
PermissionAxes = tuple[SandboxLevel, ApprovalMode]   # (sandbox, approval)

@dataclass
class HostSession:
    ...
    pending_permission: PermissionAxes | None = None
```

- `select_permission(state, handle, body)`（`session/host.py`）：校验形状 → 查词表 → 查能力门控 → 写 `handle.pending_permission`。任何失败只返回 `Failure`，**不改 `pending_permission`、不改 `env.settings`**。
- `_apply_pending(handle)`（唯一的轮边界入口，人类消息 / 队列消息 / 目标续轮都经过 `_begin_turn`）在装模型 pending 的同一处装权限：

```python
permission, handle.pending_permission = handle.pending_permission, None
if permission is not None:
    settings = replace(settings, sandbox=permission[0], approval=permission[1])
    handle.env = replace(handle.env, settings=settings)
    handle.settings = settings
```

- 顺序：先模型后权限，二者都进同一份 `settings`，一次 `replace` 不够就两次——两份 pending 都在 `create_task` 之前落地，正在跑的轮整轮仍用旧值。
- 再次切换覆盖 `pending_permission`（后者胜），不排队、不报错；与模型 pending 同一条规则。
- 围栏（`tools/fences.py`）、子代理宽度（`tools/subagent.py`）、bash 沙箱参数都只读 `settings`/`env.settings`，**不新增判定路径**；`approval` 门与 `--yes` 的口径不变。
- 组件组合与 `session/start.payload.components` 是创建期快照，不因权限切换改写（与模型切换同口径）。

## 3. 日志与 resume

### 3.1 `turn/start`

payload 追加两个字段（恒出现）：

| 字段 | 类型 | 语义 |
|---|---|---|
| `sandbox` | string | 该轮实际生效的档位 |
| `approval` | string | 该轮实际生效的审批模式 |

- 值来自该轮实际的 `env.settings`，不是 `session/start` 的创建快照。
- 旧日志缺这两个字段是**合法历史**：`fold` / `replay` / 壳投影 MUST NOT 因此失败；读取方回落 `session/start.payload`。
- 切换本身不落独立事件：没有后续轮就没有这次切换的 durable 痕迹（代价同 ADR-0065，见 §8）。
- 不新增 durable 事件类型，`protocol` 仍为 `1`。

### 3.2 resume

`_reassemble_session` 在既有「最后一条带 `provider` 的 `model/request`」之后，追加：找最后一条带 `approval` 的 `turn/start`，用它的 `sandbox` / `approval` 覆盖恢复集；没有则沿用 `session/start`。

## 4. 读取方（壳与 resume 共用一条派生规则）

「当前权限」= **最后一条带 `approval` 的 `turn/start`** 的 `{sandbox, approval}`；没有这样的记录时回落 `session/start.payload`。resume 落在 `session/host.py`，壳落在 `core/permission.ts`，两处只共享规则、不共享代码。

壳侧模式反查（`modeOf(sandbox, approval)`）：

| sandbox | approval | 模式 |
|---|---|---|
| `read-only` | `ask` | `readonly`（只读） |
| `workspace-write` | `ask` | `standard`（工作区可写） |
| `danger-full-access` | `auto` | `full`（完全访问） |
| 其它组合 | — | `custom`，文案为「<档位名> · <审批名>」 |

`full` 的能力前置与既有 `planSessionBody` 同源：`allow_danger_full_access && allow_auto_approval` 才可选，否则该项禁用并给原因（`title` + 行内说明）。

## 5. 壳：composer 权限控件

- 位置：模型控件同一行（`model-select` 右侧），`data-testid="permission-select"`。
- 形态（对齐 DSH 一手值，见 proposal「DSH 对齐」）：与模型控件**共用同一个 chip 形态**——28px 高、**无边框**、`rounded`（= DSH `radius-sm` 语义）、`gap-1`、`px-2`、`text-xs font-medium`、`text-fg-secondary`、hover `bg-surface-hover`；16px 图标 + 文案 + 旋转 chevron。现有模型控件是「带描边 + 14px 图标」，本 change 一并对齐到同一 chip（行为不变），否则两个相邻控件一个描边一个不描边。
- 窄容器：给模型与权限所在的工具行加 `container-type: inline-size`（`index.css` 里新增一条容器查询类，不新增颜色变量），`@container (max-width: 460px)` 时隐藏 chip 文案、只留图标；MUST NOT 用视口断点（侧栏展开会改变可用宽度）。
- 文案：模式名；`custom` 显示两条轴。缺记录时显示 `—`。
- 下拉：三项（只读 / 工作区可写 / 完全访问），当前项高亮 + `data-active`；不可用项 `disabled` + 原因；候选是壳侧常量，不依赖设置。点击当前项只关闭下拉，不发请求、不弹确认。
- 选择：
  - `readonly` → `{sandbox:"read-only", approval:"ask"}`
  - `standard` → `{sandbox:"workspace-write", approval:"ask"}`
  - `full` → 先弹**风险确认浮窗**（正文说明可绕过工作区边界与审批；复选「我已了解这些风险，并愿意继续」；确认按钮在勾选前禁用），确认后才 `{sandbox:"danger-full-access", approval:"auto"}`。
- 成功后显示「待生效」（`data-testid="permission-pending"`），直到出现一条 `seq > cursor` 的 `turn/start`；MUST NOT 在响应返回时宣称已生效。
- 失败（`PERMISSION_UNAVAILABLE` / `INVALID_ARGUMENT`）显示人话并保留原值，不回落、不重试。
- 已结束会话 / 只读回放：控件禁用并给 `title` 原因（同模型控件）。
- 切换 MUST NOT 新建会话、清空草稿或画布、改分组默认值。

## 6. 壳：侧栏结构与浮层

### 6.1 标题行

```
┌──────────────────────────────┐
│ 会话            [+] [▣+] [⚙] │   ← 28px 行，图标按钮 24×24
├──────────────────────────────┤
│ ▸ 分组A                  [＋][…] │
│   ● 会话1            2 轮  [⋯] │
└──────────────────────────────┘
```

- 标题行 `data-testid="sidebar-header"`，左侧标题文字，右侧四个 `IconButton`（dense）：`new-session-open`（`plus`）、`new-session-custom`（`edit`）、`new-workspace-open`（`folder-plus`）、`settings-open`（`gear`）。`aria-label` 与 `title` 必填。保留自定义入口是因为主规格要求它是唯一能覆盖全部请求体字段的表单。
- 删除底部「新建工作区」「设置」两个文字按钮与它们的占位容器；侧栏不再有底部动作区。
- 组头 `+` / `…`、会话行 `…` 的 testid 与 `aria-label` 保持（`new-session-in-<key>`、`workspace-menu-<key>`、`session-menu-<id>`），文案改「分组」。
- 行几何按 DSH：组头与会话行 `min-h-7`（28px）、`px-1.5`、`rounded`；行尾菜单按钮 24×24；图标列 16px。

### 6.2 浮层菜单

新增 `components/Popover.tsx`：

- 入参 `anchor: DOMRect`（由触发器 `event.currentTarget.getBoundingClientRect()` 取）、`onClose`、`children`；根节点 `position: fixed`，左对齐锚点、`top = anchor.bottom + 4`，右越界时右对齐锚点；`z-40`。
- 视觉：`rounded-lg border border-line bg-surface-raised p-1 shadow-xl`，`min-w-40`，进出 `160ms ease-out`（`prefers-reduced-motion` 下不动画）。
- 关闭：Esc、点击浮层与触发器以外、侧栏滚动（`scroll` capture）、再次点触发器。打开时触发器保持 `aria-expanded="true"` 与高亮底。
- 菜单项：`role="menuitem"`、`h-7 px-2 rounded text-xs text-fg-secondary hover:bg-surface-hover hover:text-fg`；危险项用 `text-red-400`。
- 分组菜单与会话菜单都改用它；**不再**在文档流里展开（删掉 `workspace-menu-panel-*` / `session-menu-panel-*` 的行内容器语义，testid 保留在浮层根上）。

### 6.3 浮窗（Dialog）

新增 `components/Dialog.tsx`：

- `role="dialog"` + `aria-modal="true"` + `aria-labelledby`；遮罩 `fixed inset-0 z-50 bg-black/50`；卡片居中，`max-h-[80vh] w-[min(560px,calc(100vw-32px))] overflow-y-auto rounded-lg border border-line bg-surface p-4 shadow-2xl`。
- 关闭：Esc、点遮罩、右上角 `close` 图标按钮；打开时焦点进卡片（关闭按钮），关闭后焦点还给触发器。
- Tab 在卡片内循环（首尾两个可聚焦元素之间回绕）。
- 承载三个面：设置（`settings-panel` 根 testid 保留）、新建会话自定义表单（`new-session-panel`）、新建分组表单（`new-workspace-panel`）。三者内容字段不变，只换外壳。

## 7. 视觉 token

- 本 change 触碰的文件只用语义角色类：`bg-surface` / `bg-surface-raised` / `hover:bg-surface-hover` / `border-line` / `border-line-strong` / `text-fg` / `text-fg-secondary` / `text-fg-muted`；amber / red 仍用语义色阶。MUST NOT 新增一次性色值或新 CSS 变量。
- 不改 `tailwind.config.js` 与 `index.css` 的变量值；`tests/theme-contrast.test.ts` 现有判据继续守门。
- 焦点环沿用全局 `focus-visible` 规则，MUST NOT 单独 `outline-none`。
- 动效只有一个：浮层/浮窗进出 160ms；`prefers-reduced-motion` 下退化。

## 8. 关键取舍与代价

1. **切换以 `turn/start` 为每轮真相**：不新增 durable 事件类型（否则 `protocol` 要加到 2）；代价是「切了但没发消息」不可回放，与模型切换同一条（ADR-0067）。
2. **双轴进协议、单控件出 UI**：协议给两条轴，壳只暴露三模式；用户无法在 composer 调到 `read-only + auto` 这类组合。好处是规格与 DSH 的 preset 形状一致、内核不多一层；代价是「独立调轴」要等后续 UI（记 deferred）。
3. **能力门控仍在宿主**：壳把不可用项禁用只是 affordance，宿主 MUST 拒绝越权请求；两个入口共用同一对启动开关。**错误码不同层**：创建会话时越权是 `INVALID_ARGUMENT`（既有口径），会话内切换是 `PERMISSION_UNAVAILABLE`（新码）；壳对两者都显示人话，不把码当文案。
4. **设置与两个新建表单都进浮窗**：比「只改设置」多改两个壳；好处是侧栏彻底不再被撑开、DOM 不再随面板高度跳动；代价是这三个表单的 E2E 要按 dialog 作用域改一遍（判据值不变，定位器换根）。
5. **菜单用 fixed 定位 + 滚动即关**：避免 `overflow-y-auto` 裁切与浮层被别的行覆盖；代价是滚动时菜单不会跟随（DSH 的浮动层会跟随，mini 不做）。
6. **分组文案改、实体名不改**：存储键、类型、规格实体仍是 `Workspace`，只改界面字符串；代价是读代码的人要经 `docs/glossary` 换算一次。
7. **不做自动审查档**：`auto` 在 DSH 是「同模型审查每次调用」，mini 没有这条管线；不放假选项。
8. **resume 落在未开双开关的宿主上会失败**：最后一条 `turn/start` 是 `danger-full-access` / `auto`、而重启的宿主没给对应 flag 时，重装配按既有路径 fail-loud（`INVALID_ARGUMENT`），MUST NOT 静默降档。这是「权限是启动期许可」的必然代价，UAT 与真实端点都要覆盖一次。

## 9. 测试接缝

- **① 回合循环**：`turn/start` 一定带当轮 `sandbox` / `approval`；切换后下一轮的记录是新值、上一轮不变。
- **③ 文件工具契约 / 围栏**：切到 `read-only` 后下一轮的 `write` 被 `FENCE_DENIED`；切回 `workspace-write` 后可写；`approval=auto` 时改动不再产生 `approval/request`。
- **④ 日志追加与折叠**：旧日志（`turn/start` 无权限字段）`fold` / `replay` 结果不变。
- **⑥ CLI 黑盒（真实 host 子进程）**：端点 200 / 400 / 404 / 405；未开启动开关时 `PERMISSION_UNAVAILABLE`；被拒后下一条消息仍是旧权限；运行中切换不打断当前轮；resume 后恢复到最后一条 `turn/start` 的权限。
- **壳**：`core/permission.ts` 的派生与模式反查（node）；composer 控件、待生效、确认浮窗（组件测试）；侧栏标题行图标按钮、浮层菜单、设置浮窗（组件测试 + E2E）；几何（28px 行、24px 命中区、浮层不撑开侧栏高度）只在 Playwright 量。

## 10. 评审结论（2026-12-14，独立复核后）

- 保留「权限模式」三选一（不做两条轴各自的控件）；协议仍是双轴。
- 保留「完全访问」的风险确认（DSH 有；宿主启动开关之外再加一层人工确认，代价小）。
- 标题行保留自定义新建入口，共四个图标（复核发现三图标会丢掉主规格要求的唯一全字段入口）。
- 原评审的其余阻断项已在 proposal / design / 规格 delta / tasks 里逐条修正；详见 `docs/verification/shell-v5-permission-and-layout-dsh-review.md`。
