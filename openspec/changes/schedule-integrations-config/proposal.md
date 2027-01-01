# schedule-integrations-config：proposal

> 基线 `origin/main@6917a46f`（`change/workbench-migration-s2c` 已推 origin、未合）。**只写规格，不含实现代码**；不改 `src/`、`tests/`、`shell/`、`schedule-workbench`。配套 ADR-0082（schedule 适配层 = Node 适配进程 + workbench core 可改副本）。
>
> **实现状态（2026-12-30 立，2027-01-01 更新）**：apply 已落地于分支 `change/schedule-integrations-config-impl`（自 `origin/main@6917a46f` 切出，工作树 `.worktrees/feat-auto-20270101-1f0db625`；**已推 origin、PR #291 已开、未合入**）。本文仍是 propose 阶段的规格文本；任务勾选、判据与 A-7 补法归属见 `tasks.md` / `verification-contract.md`。

## 术语

- **`[integrations.schedule]`**：`mini.config.toml` 的集成配置段，三键 `enabled` / `url` / `timeout`。
- **`schedule_*`**：现有六个日程工具（`tools/schedule_tools.py`）。
- **适配层**：ADR-0082 的 Node 适配进程 + workbench core 副本。

## Why

1. **没有配置形状**：日程地址只从环境变量 `MINIHNS_SCHEDULE_URL` 读，缺省 `http://127.0.0.1:3210`（measured：`schedule_tools.py:21-22,52-54`）；`schedule_*` 工具在 `config/assembly.py:109` **无条件注册**，未配置 `tools` 白名单时 `session/start.payload.tools` 恒含六个工具（配置了白名单时按既有筛选过滤，measured：`session/assembly.py:524`、`config/assembly.py:756-757`）。
2. **与 config-layering 主规格不符**：主规格「配置文件只承载设置类字段」的键表没有 `integrations`，`config/load.py:13-47` 的 `SETTINGS_FIELDS` 也没有——现在写 `[integrations.schedule]` 是 `CONFIG_UNKNOWN_KEY`（measured）。
3. **契约要求走规格变更**：11 契约 §7 写明配置形状 `[integrations.schedule]`（enabled / url / timeout）属 `openspec/specs/config-layering` 的规格变更 → 走 change + 人审，本轮不做（measured：`docs/agent-team/11-schedule-adapter-contract-2026-12-30.md:82`）。09 §9 把「`schedule_*` 工具默认暴露还是按配置 opt-in」列为待核（measured：09 §9）；P-1 已于 2026-12-30 裁为 `enabled` 缺省 `true`。
4. **形态已定**：ADR-0082 落 A-1 为 Node 适配进程 + vendored core，配置需要声明启用、地址与超时。

## What Changes

1. **新增配置段**：`mini.config.toml` 接受顶层键 `integrations`，只接受 `schedule` 子段（顶层与子段都是表）；`[integrations.schedule]` 只接受 `enabled`（bool）、`url`（仅 loopback 的 `http(s)://host[:port]` 绝对地址，path 为空或 `/`）、`timeout`（正有限秒数，`bool` 不算数字）。未知键/未知子段 → `CONFIG_UNKNOWN_KEY`；类型或形状错 → `CONFIG_INVALID_VALUE`；都在会话开始前退出码 2、不创建日志。
2. **缺省值**：`enabled = true`（**已裁（2026-12-30）P-1**：保留现状）、`url = "http://127.0.0.1:3210"`、`timeout = 10.0`（**已裁（2026-12-30）P-3**：秒、正有限浮点、缺省 `10.0`，覆盖读超时；connect/write/pool 维持 2/5/2）。
3. **开关语义**：`enabled = false` 时六个 `schedule_*` 工具不注册、不在 `session/start.payload.tools`，且 `host.py` 的 `/schedule/*` 代理同时门控（**已裁（2026-12-30）P-2**）；缺省或 `true`（且未配置 `tools` 白名单）时与现状相同注册六个工具。`url` 与 `timeout` 供日程工具客户端与宿主 `/schedule/*` 代理使用；`url` 在迁移窗口内按 P-4 已裁规则配置显式优先、env 兜底（见 spec）。
4. **只改规格**：`openspec/changes/schedule-integrations-config/specs/config-layering/spec.md` 一条 MODIFIED + 三条 ADDED（其中把原 `[memory]` 规则拆成独立 Requirement 以保持每条正文 <500 字符，规则与场景原文不丢）；不动其他规格、不改代码。

## 明确不做

- 不实现配置解析、工具注册门控、`host.py` 代理或适配层代码。
- 不实现 `MINIHNS_SCHEDULE_URL` 兼容解析代码；P-4 已裁（2026-12-30）：迁移窗口内配置 `url` 显式优先、env 兜底，窗口结束移除 env，env 优先级规则已写进 spec。
- 不定义 schedule API / SSE / undo 语义（归 11 契约与 ADR-0082），不新增其他 `[integrations.*]`。
- 不改 mini 内核、壳、`schedule-workbench`；不引入插件容器、生命周期或热更新。
- 不改 mini 审批门内容对齐（11 §7.1 A-7 已采纳）：`schedule_*` 写操作进入审批时，审批内容 SHALL 齐备状态 / schema / 上下文 / 改动理由；补法归属由实现 change 决定并记录，不作本 change 硬判据。
- 不实现契约里 A-2 / A-3 / A-4 / A-6 等已裁项（2026-12-30 已裁，见 ADR-0082 §8 / 11 §8）；本 change 只做配置层。

## DSH 对齐

- 无 DSH 对应物：DSH 没有 `[integrations.schedule]`；这是 mini 自定配置层扩展（inferred）。失败口径沿用 config-layering 既有 `CONFIG_UNKNOWN_KEY` / `CONFIG_INVALID_VALUE` 与「退出码 2、不创建日志」，不新造码。

## 可执行验收

| # | 判据 | 怎么跑 |
| --- | --- | --- |
| A1 | 缺省无该段：会话正常开始，`session/start.payload.tools` 含六个 `schedule_*` 工具 | seam ⑥ CLI 黑盒 |
| A2 | `enabled = false`：`session/start.payload.tools` 不含六个工具 | seam ⑥ + seam ② 工具表 |
| A3 | 未知键/未知子段 → 退出码 2、`CONFIG_UNKNOWN_KEY`、无新日志；非 loopback url / 非正 timeout → `CONFIG_INVALID_VALUE`、无新日志 | seam ⑥ CLI 黑盒 |

## 已裁（2026-12-30，proposal 阶段）

- **P-1 `enabled` 默认值**：**已裁 `true`**（保留现状、不悄悄改变现有工具面）。
- **P-2 `enabled` 覆盖面**：**已裁同时门控** `schedule_*` 工具注册与 `host.py` 的 `/schedule/*` 代理。
- **P-3 `timeout` 单位与语义**：**已裁秒**（正有限浮点，缺省 `10.0`，覆盖读超时；connect/write/pool 维持 2/5/2）。
- **P-4 `MINIHNS_SCHEDULE_URL` 兼容**：**已裁**迁移窗口内配置 `url` 显式优先、env 兜底，窗口结束移除 env；env 优先级已写入 spec。
