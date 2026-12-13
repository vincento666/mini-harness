# shell-s6-session-mgmt：验证契约

判据钉「值」不钉「形状」。每条先列坏法清单，再写断言；断言里不得出现待判值自身。

## 状态语义（core + 侧栏）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 待决优先 | 只看 `status`，running 覆盖审批 | `status=running` + 未闭合 `approval/request` → `tone=pending`、`label=等待审批`；点批准后同一行转 `running` |
| 问答待决 | 把 `question/asked` 当归宿成空闲 | 未闭合 `question/asked` → `tone=pending`、`label=等待回答` |
| 已结束优先 | 已结束会话仍显示琥珀待决 | `status=ended` 且日志留着未闭合 `approval/request` → `tone=ended`、`label=已结束` |
| 非当前不推断 | 用别处事件或 status 猜待决 | 非当前会话行只调 `sessionBadge(status, null)`；其行 `data-tone` 只可能 `running/idle/ended` |
| 文案与可访问名 | hover 无状态文案；读屏无状态 | 行 `title` 含状态文案**与**标题（`toContain`，不钉唯一写法）；`session-status-label-<id>` 的 `sr-only` 文本等于状态文案 |
| 颜色可辨 | pending 仍用中性灰 | pending 行的状态点类名含琥珀 token、running 含天蓝 token、idle/ended 含中性 token（`data-tone` 与颜色类同时断言） |
| 布局稳定 | 状态点切换改变行高或横向跳动 | 同一会话行在 idle → pending 两次渲染中 `boundingBox().height` 相等、状态点 `x` 相等（**E2E 量**）；running 的蓝色只在组件测试里钉类名——mock 下 running 窗口不可稳定抓取，不拿它做几何判据 |

## 会话头（core + 组件）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 字段齐全 | 漏沙箱/审批；模型只显一种 | `session/start` 五字段齐全时，头部五个字段各出现一次且值逐项相等（`mock/mock`、`/tmp/ws`、询问、工作区可写、id 前 8 位） |
| 回退 | 工作区为空串仍显示空 | `payload.workspace` 缺失 → 用条目 `workspace`；两者都缺 → 「宿主默认目录」 |
| 缺失不猜 | 无 `session/start` 时用全局 Settings 补模型 | 无 `session/start` → 模型/审批/沙箱为 `—`，标题与状态仍在；`fetch` 调用数为 0 |
| 标题回退 | 空标题渲染成空白或 `—` | 条目 `title` 为空 → 显示 `id` 前 8 位；条目与 payload 都缺 → 「会话」 |
| 危险档位 | 完全访问不显红 | `sandbox="danger-full-access"` 时 `session-header-danger` 存在、文案为「完全访问」且颜色类含红色 token；`workspace-write` 时该节点不存在 |
| 原文可追溯 | 只有中文标签、无原始值 | 权限字段 `title` 含 `approval=ask` 与 `sandbox=workspace-write`；路径 `title` 等于完整路径；`session_id` 的 `title` 等于完整 id |
| 状态同源 | 头部与侧栏给出两个状态 | 同一时刻头部徽标 `data-tone` 与当前行状态点 `data-tone` 相等 |
| 回放隔离 | 回放中头部随游标变化 | 回放游标停在中途时，头部字段与 live 一致（与停止回放后逐项相等） |
| 空态 | 空态仍渲染空头部 | 未选中会话时 `session-header` 与 `canvas-empty` 不同时存在：只有后者 |

## 会话项菜单（组件 + E2E）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 入口图标化 | 仍渲染文字「关闭」 | 每行有 `session-menu-<id>` 且 `aria-label` 非空；`session-close-<id>` 不存在 |
| 复制 | 复制成标题或截断 id | 点击 `session-menu-copy-<id>` 后剪贴板写入**完整** `session_id`，菜单关闭；`writeText` 拒绝时同样关闭菜单且无错误 UI；零网络请求 |
| 关闭入口与确认 | 未确认就 `DELETE`；ended 行也给关闭 | running 行菜单含关闭项，点击后先出现 `delete-confirm-<id>`，确认后才 `DELETE`；ended 行菜单只有复制项 |
| 关闭方式 | Esc 不关；点行外仍开 | Esc / 点行外 / 再点触发器都关闭菜单，且不改变选中会话、不发请求 |
| 可访问名与键盘 | 只有 hover 能开；名字与标题不一致 | 触发器 `aria-label` / `title` 都等于「「<标题>」会话菜单」；Tab 聚焦后菜单可见（`focus-within`）；菜单项是带文字的 `role="menuitem"` |
| 互斥 | 两行菜单同时打开 | 打开第二行菜单时第一行菜单消失 |

## 零协议与门禁

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 零协议 | 会话头拉 `/sessions/{id}` 或读文件 | 打开/切换会话时实际请求方法+路径集合 ⊆ 白名单常量（改动前实测后写死）：`GET /api/health`、`GET/POST /api/sessions`、`GET /api/sessions/{id}/events`（含 `snapshot=1`）、`GET /api/commands?session_id=<id>`、`GET /api/sessions/{id}/history/events` |
| 不碰内核 | 改 `src/`、改 `GET /sessions` 形状 | `git diff --stat main...HEAD` 中 `src/` 为 0 行；`shell/src/runtime/types.ts` 的 `SessionEntry` 不加字段 |
| 门禁 | — | `cd shell && npm run test`、`npm run typecheck`、`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh`、`npx --yes openspec validate shell-s6-session-mgmt --strict` 全绿 |
