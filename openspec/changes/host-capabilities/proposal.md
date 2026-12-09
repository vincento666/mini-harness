# host-capabilities：proposal

## Why

- **UI 无法事前预判合法性**（PRD v0.8 OQ16 / A⑤）：`allow_danger_full_access` / `allow_auto_approval` 开关、会话上限、队列深度、审批超时现在只能被 400/429 拒了才知道；F2 权限预设的禁用态、F5 队列深度文案、F7 审批倒计时都依赖事前可知。
- 现状 `GET /health` 只给 `protocol` / `features` / 版本类信息（`src/mini_harness/cli/host.py` `_health`），不含运行配置与资源上限。
- 改动极小：`_health` 已持有全部所需状态；零新路由、零新依赖。

## What Changes

- `GET /health` 响应**新增 `capabilities` 对象**（附加字段，旧客户端忽略即可）：
  - `allow_danger_full_access: bool`、`allow_auto_approval: bool`（启动 flags）；
  - `max_sessions: int`（活跃会话上限）、`queue_depth: int`（每会话排队深度，现恒 1）、`approval_timeout_seconds: int`（审批门超时，现恒 300）。
- `protocol: 1` 与 `features: ["delta","chunks"]` **不变**；capabilities 是启动期快照，运行中不可变（host 级 defaults 不可变既有决策）。
- MUST NOT 含密钥值、环境变量值、token、工作区绝对路径之外的敏感信息（本对象只含布尔与整数）。

## DSH 对齐（propose 阶段结论）

一手来源：repo `dsh-agent-preset`（standard.patch.yml，PRD 附录 D 引）；官方产品页权限预设形态；npm `@deepseek-ai/dsh-client-ui-conversation` README（权限芯片即时提交 `/permission`）。

- **形状**：DSH 预设表（read-only / workspace-write / danger-full-access）对客户端可见，芯片按预设提交；mini 以 capabilities 暴露「哪些预设被服务端允许」+ 资源上限。
- **机制**：DSH 预设映射 sandbox+approval 双轴（与 mini PRD v0.8 D1 修法同构）；服务端 allow 开关的**暴露面**在 DSH 一手资料中无对照（桌面壳同进程可信，无需暴露）。
- **语义**：mini 远程单用户需要事前可知 → 本字段为 **added**（mini 增补，非照抄）；DSH 对照结论 `deferred`（无一手暴露面）+ `added`（mini 自有需求）。
- 结论：`aligned`（预设双轴映射）、`deferred/added`（capabilities 暴露面）——**待人裁后记账**。

## 人裁项

1. **公开契约新增字段**（devops-loop §1.1 第 3 类）：`/health` 增 `capabilities` 对象；附加兼容、protocol 不变。
2. **字段集**：是否含 `queue_depth` 与 `approval_timeout_seconds`（建议含：壳 D4/D5 判据依赖）；SSE 连接上限暂不暴露（内部运维量，非 UI 决策所需）。

## 非目标

- 不做运行中修改 capabilities 的端点（host defaults 运行中不可变）。
- 不另立 `/capabilities` 路由（复用 `/health`，零新增鉴权面）。
- 不暴露密钥/环境变量值/路径；不做 per-session capabilities（会话级设置已在 `GET /sessions/{id}`）。

## Impact

- 缝：⑥ CLI 黑盒（subprocess 起 host 断言 `/health` JSON）。
- 规格：`host-api` MODIFIED「health 报告流式能力」。
- 无新增运行时依赖；不改 A–F 不变量。