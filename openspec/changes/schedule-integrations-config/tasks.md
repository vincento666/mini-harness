# schedule-integrations-config：tasks

> **状态（2026-12-30 立，2027-01-02 更新）**：apply 已落地（分支 `change/schedule-integrations-config-impl`，自 `origin/main@6917a46f` 切出，工作树 `.worktrees/feat-auto-20270101-1f0db625`；**已推 origin、PR #291 已开、未合入**）；收尾四项：**真实端点（3.1）、UAT（3.2）、变异（3.3）、Learning Gate（3.4）已做**（3.1 于 2027-01-02 实跑，六个 schedule 工具在真实适配进程上 6/6，修前对照 0/6），**归档 sync（3.5）本轮不做**。
> 每个任务是一个 red → green 单切片，括号里是它测的 seam；不新增 seam（11 §7：落既有 seam ② 工具契约与 ⑥ CLI 黑盒）。
> P-1..P-4 已于 2026-12-30 裁并写回 `proposal.md` / `design.md` §5；判据按已裁口径写。

## 0. 开工前置

- [x] 0.1 人审通过本 proposal 与 ADR-0082；P-1（`enabled` 默认 `true`）、P-2（同时门控 `/schedule/*` 代理）、P-3（秒、正有限浮点、缺省 10.0）、P-4（迁移窗口配置 url 优先、env 兜底，窗口结束移除 env）已于 2026-12-30 裁并写回 design §5
- [x] 0.2 确认实现 change 的写域与分支（不触碰 `schedule-workbench`、不改内核）——写域＝工作树内 `src/mini_harness/{config,session,tools,loop,cli}` + `shell/src` + `tests/`；分支 `change/schedule-integrations-config-impl`（基线 `origin/main@6917a46f`）
- [x] 0.3 对齐边界：本 change 保留 mini 审批门（写操作 `mutates=True`）；壳收件箱收窄归**独立壳 change**（2026-12-30 已裁：先做收件箱收窄，undo 改服务端等 A-2/A-6 与 P2 落地后再做），11 §7 方案 A（保留待排期区、只删待确认子区）保持不变（与 A-8 参数口径不冲突）；审批内容对齐（A-7 已采纳，11 §7.1 / 11 §8）要求审批内容 SHALL 齐备状态 / schema / 上下文 / 改动理由——**本轮已实现并落判据**，补法归属见下「A-7 补法归属（实现记录）」

## 1. 配置形状与校验（seam ⑥ CLI 黑盒 / 配置层）

- [x] 1.1 red：`[integrations.schedule]` 合法值被拒（或未知键被接受）的 CLI 黑盒判据先行；green：`load.py` 接受 `integrations` 顶层键与 `schedule` 子段，三键形状校验落装配期（`config/load.py` `SETTINGS_FIELDS` + `config/layering.py` `BUILTIN_DEFAULTS`/`EffectiveSettings` + `config/assembly.py` `build_schedule_integration` + `session/assembly.py` 装配期失败→`INVALID_ARGUMENT`/退出码 2）
- [x] 1.2 失败路径：未知键/未知子段 → `CONFIG_UNKNOWN_KEY`；非 loopback url、带路径 url、非正/非数字 timeout、非 bool enabled → `CONFIG_INVALID_VALUE`；均退出码 2、stderr 含 `INVALID_ARGUMENT`、不建日志（判据：`tests/test_cli_config.py::test_schedule_integration_bad_shapes_are_argument_errors` 10 例 + `test_schedule_integration_top_level_type_is_an_argument_error`；detail 里带码后缀，使 seam ⑥ 黑盒可判码）
- [x] 1.3 关闭时仍校验 `url` / `timeout`（不静默忽略）（同上 10 例里的 `enabled = false` + `timeout = 0` 一例；`build_schedule_integration` 不因 `enabled=false` 提前返回）
- [x] 1.4 配置段只有配置文件一个来源，无新增 CLI flag（P-4 已裁 2026-12-30：迁移窗口内配置 `url` 显式优先、env 兜底，窗口结束移除 env；env 优先级已在 spec）——本轮未加任何 CLI flag；env 只在配置没给 `url` 时兜底（判据：`tests/test_schedule_tools.py::test_host_schedule_proxy_follows_the_config_switch`）

## 2. 工具面门控（seam ② 工具注册 / ⑥ CLI 黑盒）

- [x] 2.1 red：缺省时工具面含六个 `schedule_*`（保留现状）的判据；green：默认装配与现状逐项相同（判据：`tests/test_cli_config.py::test_schedule_integration_defaults_keep_the_six_tools`、`tests/test_schedule_tools.py::test_schedule_integration_gates_the_catalog_and_the_read_timeout`）
- [x] 2.2 `enabled = false`：`session/start.payload.tools` 与模型工具面都不含六个工具名（判据：CLI 黑盒 `test_schedule_integration_disabled_drops_the_six_tools`；工具目录 `build_registry(..., schedule=ScheduleIntegration(enabled=False))` 一个都不含；白名单与 `[subagent]` preset 引用 schedule 工具 → `UNKNOWN_TOOL_NAME`）
- [x] 2.3 `enabled = true`：六个工具名与现状一致（判据：`test_schedule_integration_valid_section_is_accepted`）
- [x] 2.4 `url` / `timeout` 传入日程工具客户端与宿主 `/schedule/*` 代理（已裁 P-2/P-3：`enabled = false` 时工具与 `/schedule/*` 代理同时门控；`timeout` 秒、正有限浮点、缺省 10.0）——工具客户端读超时取配置（connect/write/pool 维持 2/5/2）；宿主代理非 SSE 请求读超时取配置、SSE 恒 `read=None`（长连接不被掐断）；`enabled = false` 与地址无效共用既有 `_schedule_url is None` → 400 `SCHEDULE_INVALID_ARGUMENT`（未新造错误码）
- [x] 2.5 `MINIHNS_SCHEDULE_URL` 兼容窗口按已裁 P-4 落定（迁移窗口配置 `url` 显式优先、env 兜底，窗口结束移除 env）并加判据（判据：`test_host_schedule_proxy_follows_the_config_switch`：配置 url 优先于 env、配置无 url 时取 env、关闭与坏配置都门控、读超时取配置）

> 边界：本 change 只做配置形状与工具面门控；保留 mini 审批门（写操作 `mutates=True`）；A-7 已采纳——`schedule_*` 写操作进入审批时，审批内容 SHALL 齐备状态 / schema / 上下文 / 改动理由（11 §7.1），现状缺口待实现阶段补齐，补法归属由实现 change 决定并记录、不作硬判据（**2026-12-30 更新：缺口已在本轮补齐，见下「A-7 补法归属（实现记录）」**）；不改壳 proposals 收件箱收窄（11 §7 方案 A 保持不变）；A-8 已裁（2026-12-30，23:16 补充决定）：确认入口是专属日程管理助手在会话里发出的消息卡片，形态同 mini 现有审批卡片，属于 mini 侧「选择类询问消息卡片」（询问人类并收集选择与意见的消息）；实质是一张表格，每条日程写入一行，行内两个互相独立的开关——「是否采纳」与「是否落 inbox」，默认两个都勾选；逐条结果：未采纳＝不执行（不写入）、采纳且落 inbox＝生成收件箱条目由人在 workbench 自带 inbox 挑落点、采纳但不落 inbox＝直接落盘写入；agent 按两个开关的结果调用写入 API（落 inbox 用可选「是否落收件箱」参数）；除逐条开关外，卡片支持「全盘否定」——填写意见后整批写入计划作废、一条都不执行（包括已勾选的），agent 依意见重新生成新的日程安排提案卡片并重新走勾选；契约面只要求「整批否决 + 填写意见 + 重新生成」，更细否决粒度（如部分否决）、意见是否必填、重新生成轮次上限由实现 change 定；卡片即 mini 审批门呈现；A-7 四类信息按 2026-12-31 18:3x 已裁口径保留给非确认卡路径的逐条 mini 审批门，确认卡路径豁免展示（A-7 缺口只对非确认卡路径成立，已在本轮实现补齐）；不新增独立面板页、不恢复壳待确认区（11 §7 不变）；承载方式由实现 change 定；归后续 change。

## A-7 补法归属（实现记录，2026-12-30）

> 契约面只定「审批内容 SHALL 齐备状态 / schema / 上下文 / 改动理由」（11 §7.1 / ADR-0082 §2.2），补法归属由本实现 change 决定并记录在此。**归属＝工具侧生成 + 内核派发钩子 + `approval/request` 载荷新字段 + 壳审批条渲染**；适配层不参与（本轮没有适配层）。

- **工具侧**（`src/mini_harness/tools/schedule_tools.py`）：三个写工具的 args 基类 `_WriteArgs` 增 `reason`（1–500 字符；**非确认卡路径必填，确认卡路径（带 `planId`/`rowId`）禁带**，由 `_reason_matches_the_path`（`model_validator(mode="after")`）保证两条路径互斥；只服务 mini 审批门，`_write_payload()` 保证它不进发给日程服务的载荷）；写工具的 `ToolDefinition.approval_brief` 在**提问前**现读一次 `GET /api/state`，产出四行 `【状态】/【schema】/【上下文】/【改动理由】`——**确认卡路径（无 `reason`）不读状态、直接返回空串**（派发侧见空串不落 `brief`）；状态含目标 item 当前字段、`version`、epoch/revision 与读取时间，并写明「适配层忽略 expectedVersion，不能假定 CAS」；schema 写本次真正写出的字段名/类型/约束、core `itemBaseSchema` 非 strict 会静默丢弃未知字段、本工具只写单条 item 不触发级联；上下文含日期范围、日程视图范围、所属项目/阶段、`refTaskId` 关联任务摘要。
- **内核**（`tools/registry.py` · `tools/dispatch.py` · `loop/turn_loop.py`）：`ToolDefinition` 增 `approval_brief: ApprovalBrief | None`；`NEEDS_APPROVAL` 分支在提问前 `await definition.approval_brief(args, context)`，简报并入 `detail` 与 `on_approval_request(call, brief)`（`ApprovalAsked` 变两参，`exit_plan_mode` 传 `None`）；`approval/request` 落盘载荷新增 `brief` 字段（没有简报的工具载荷逐字节不变）。
- **壳**（`shell/src/core/pending.ts` · `components/Composer.tsx` · `shell.css`）：`PendingApproval` 增 `brief: string | null`；审批条渲染 `<pre data-testid="approval-brief">`。
- **读不到状态时不静默跳过**：状态行如实写「读取失败：…（审批内容不完整）」，上下文标注「只取自本次入参」，仍走审批门（人可拒）；非 `_Fail` 的异常不吞。
- **判据**：`tests/test_schedule_tools.py::test_schedule_write_approval_brief_carries_the_four_sections`（四类信息齐备、读不到状态如实标注、三个写工具有钩子而读工具没有）；`tests/test_approval_gate.py`（简报进审批门与 `approval/request` 落盘、无简报时载荷不变）；`shell/tests/core/pending.test.ts`（`brief` 有/无两条）。
- **不在本轮**：A-8 会话内确认卡（另立 change）；壳收件箱「待确认区」收窄（另立壳 change）。

## 3. 收尾

- [x] 3.1 真实端点验收（记录 `docs/verification/schedule-integrations-config-real-endpoint.md`）——2027-01-02 实跑：起真进程（真实日程服务 workbench `3222`、修后适配进程 `3220`、修前对照适配进程 `3221`），mini 侧用 #291 分支工作树（`PYTHONPATH` 指向该工作树 `src`，非主目录修前代码）；**六个 schedule 工具在真实适配进程上 6/6 全过**（创建→读→改→删→删后复读 `SCHEDULE_ITEM_NOT_FOUND`），**修前对照 0/6**（同套 mini 侧、只换上游进程，全部 `SCHEDULE_NOT_FOUND` / `no route for …`）；epoch 恒定、revision 随写 +1；错误路径结构化失败（不存在 id、被拒写入、非法入参）；F2（workbench 直连缺 `GET /api/items/{id}`，实测 405）**已随 PR #297 合入 main**（适配进程补 canonical `GET /api/items/{id}`，提交 `4f84dbad`）；当时只影响 workbench 直连那一支、不影响适配进程 6/6；新发现 F8（适配进程忽略 `expectedVersion`，无 CAS）
- [x] 3.2 UAT 验收（独立代理跑与独立判决，非实现者；场次手册 `docs/verification/schedule-integrations-config-uat.md`）——2027-01-01 由独立子代理执行并判决，总判决 `PASS WITH FINDINGS`（U1–U6 逐场原始证据与判决齐全）；唯一 finding：U4 `integrations = true` 的 stderr 未带 `CONFIG_INVALID_VALUE` 字面量（退出码 2 与不建日志均符合）
- [x] 3.3 变异测试一轮（记录 `docs/verification/schedule-integrations-config-mutation.md`）——2027-01-02 跑完 15 条变异，最终 15/15 杀死；存活 1 条（M7：`url` 不再拒 userinfo / query / fragment），已按规则补判据（`tests/test_cli_config.py` 既有用例表新增 3 例）后复验杀死；实验在临时副本 `.tmp/mutation/src` 内完成，仓库源码未被写入
- [x] 3.4 Learning Gate：可复用教训写进 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`——2027-01-02 写 L-205「变异锚点必须先核对源码当前文本：锚点 0 次是『施加失败』，不是『存活』」（Class: 可执行）；收件箱 15/15、全文 258/260，预算内
- [ ] 3.5 归档时 sync delta 进主规格 `openspec/specs/config-layering/spec.md`，重跑 `openspec validate --all --strict`，不手改主规格假绿——**未做**（本轮不做）
