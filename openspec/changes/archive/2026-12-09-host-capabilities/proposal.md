# host-capabilities：proposal

## Why

- **UI 无法事前预判合法性**（PRD v0.8 OQ16 / A⑤）：`allow_danger_full_access` / `allow_auto_approval` 开关、会话上限、队列深度、审批超时现在只能被 400/429 拒了才知道；F2 权限预设的禁用态、F5 队列深度文案、F7 审批倒计时都依赖事前可知。
- 现状 `GET /health` 只给 `protocol` / `sessions` / `features`（`src/mini_harness/cli/host.py:435-442`），不含运行配置与资源上限；既有 `sessions` 计数字段**保留不动**（复核 m2）。
- 改动极小：`_health` 已持有全部所需状态；零新路由、零新依赖。

## What Changes

- `GET /health` 响应**新增 `capabilities` 对象**（附加字段，旧客户端忽略即可）：
  - `allow_danger_full_access: bool`、`allow_auto_approval: bool`（启动 flags）；
  - `max_sessions: int`（活跃会话上限）、`queue_depth: int`（每会话排队深度，现恒 1）、`approval_timeout_seconds: int`（审批门超时，现恒 300）。
  - **类型写死（复核 M2）**：常量 `APPROVAL_TIMEOUT_SECONDS` 现为 float `300.0`（`session/host.py:56`），装配时显式 `int()` 转换，序列化为整数 `300`；spec 与判据按 int 断言（取舍见人裁项 4）。
- `protocol: 1` 与 `features: ["delta","chunks"]` **不变**，且 `features` **保持顶层**、不内嵌 capabilities（与基线旧写法的差异见人裁项 3）；capabilities 是启动期快照，运行中不可变（host 级 defaults 不可变既有决策）。
- MUST NOT 含密钥值、环境变量值、token、工作区绝对路径（本对象只含布尔与整数）。

## DSH 对齐（propose 阶段结论；独立复核 M1 纠锚后）

一手来源：repo `deepseek-ai/deepseek-harness` master `da0d9842537f`（2026-12-05）：

1. `.agents/notes/archived/feature/2026-07-23-web-permission-and-approval.md`：权限选择经 `session.permissions` / `session.setPermission` 两个 unary RPC，投影 `ctx.permissionPresets` 为协议自有 `PermissionOption` DTO；boot 默认 `mode=workspace-write`、`approvalPolicy=ask`；无权限合成服务空目录、客户端隐藏控件。
2. `packages/client/ui-permission-presets` README：picker 提交 `/permission <preset>` 命令行；目录标签 Read Only / Workspace Write / Full access / Auto review。
3. `packages/sandbox/sandbox-policy` README：部署默认 fail-safe `read-only` + `workspaceRoot`；模型上下文只见有效策略、不见挂载能力清单。

**纠锚声明**：初稿误锚 `dsh-agent-preset` 的 `standard.patch.yml`（该包实为**插件名册**预设，字段 `id/plugins/name/description/order`，master 树内无该文件）与 `dsh-client-ui-conversation` README（权限芯片/预设提交不在该包）；独立复核 M1 指出后改锚如上，双轴映射结论改以来源 1 的 boot 默认与来源 3 的 fail-safe 默认为一手依据。

- **形状**：DSH 权限预设目录经 RPC 对客户端可见；mini 以 allow 布尔 + 数值上限暴露 → **simplified**（目录可见同向；布尔+上限形状为 mini **added**）。
- **机制**：DSH boot 合成部署默认 + 会话内 RPC 切换；mini 启动快照、会话级不可变、不做会话内切换 → **simplified**。
- **语义**：fail-safe 默认同向 → **aligned**；`approval_timeout_seconds` 为 **added**；「服务端 allow 开关经 health/info 暴露给客户端」在 DSH 一手**无对照**（其对照是 RPC 目录，形状不同）→ **deferred/added**。

## 人裁项

**裁决（2026-12-09，用户全按建议通过）**：1 同意 `/health` 增附加字段（protocol 不变）；2 字段集含 `queue_depth` 与 `approval_timeout_seconds`、SSE 上限不暴露；3 `features` 保持顶层 + 命名 `approval_timeout_seconds`（基线已同步）；4 序列化类型写死 `int()`。下列原条目留档。

1. **公开契约新增字段**（devops-loop §1.1 第 3 类）：`/health` 增 `capabilities` 对象；附加兼容、protocol 不变。
2. **字段集**：是否含 `queue_depth` 与 `approval_timeout_seconds`（建议含：壳 D4/D5 判据依赖）；SSE 连接上限暂不暴露（内部运维量，非 UI 决策所需）。
3. **命名与位置对齐基线**（复核 m7）：本提案为 `features` 顶层 + `approval_timeout_seconds`；roadmap / PRD OQ16 旧写法为 `approval_timeout` 且把 `features` 列在 capabilities 内。建议以本提案为准、基线记录同步改（main 已同步），待裁确认。
4. **序列化类型**（复核 M2）：实现处 `int()` 转换（建议，UI 倒计时取整数秒）vs spec 放宽为 number；契约写死一种。

## 非目标

- 不做运行中修改 capabilities 的端点（host defaults 运行中不可变）。
- 不另立 `/capabilities` 路由（复用 `/health`，零新增鉴权面）。
- 不暴露密钥/环境变量值/路径；不做 per-session capabilities（会话级设置已在 `GET /sessions/{id}`）。

## Impact

- 缝：⑥ CLI 黑盒（subprocess 起 host 断言 `/health` JSON）。
- 规格：`host-api` MODIFIED「health 报告流式能力」。
- 无新增运行时依赖；不改 A–F 不变量。
- 独立复核产物：`docs/verification/host-capabilities-dsh-review.md`（GAPS：0 blocker / 2 major / 9 minor；本稿为第一轮修正）。