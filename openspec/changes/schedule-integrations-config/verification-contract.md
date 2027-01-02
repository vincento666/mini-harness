# 验证契约

**日期**：2026-12-30。proposal 阶段的人审页；通过后进入实现。**本契约不写实现代码。**

**实现状态（2026-12-30 立，2027-01-01 更新）**：apply 已落地于分支 `change/schedule-integrations-config-impl`（自 `origin/main@6917a46f` 切出，工作树 `.worktrees/feat-auto-20270101-1f0db625`；**已推 origin、PR #291 已开、未合入**）。三条可观察行为的判据都已落测试：`tests/test_cli_config.py` 6 条 seam ⑥ 黑盒、`tests/test_schedule_tools.py` 3 条 seam ②（含 A-7 四类信息）。收尾四项：**UAT（3.2）、变异（3.3）、Learning Gate（3.4）已做**（2027-01-01 / 2027-01-02），**真实端点（3.1）未做**（另起任务 `mvs_96fc07d6756a40efa8e7e7dac3a3aa8c`），**归档 sync（3.5）本轮不做**，见 `tasks.md` §3。

## 目标

给 schedule 集成一个 `mini.config.toml` 里的 `[integrations.schedule]`（`enabled` / `url` / `timeout`），形状与失败口径对齐 config-layering；不改 schedule API/SSE/undo，不改内核、壳与 `schedule-workbench`。

## 可观察行为

1. 配置接受 `[integrations.schedule]` 三键并按表校验失败（对应 config-layering 配置层 / seam ⑥）
2. `enabled = false` 时六个 `schedule_*` 工具不进入 `session/start.payload.tools`；缺省/true 时与现状一致（seam ② / ⑥）
3. `url` / `timeout` 供工具与宿主代理使用，关闭时仍校验形状（seam ② / ⑥）

## 判据（seam 映射 + 证据等级）

| 行为 | 判据 | 证据等级 |
| --- | --- | --- |
| 1 | seam ⑥：合法值退出码 0；未知键/子段退出码 2 + `CONFIG_UNKNOWN_KEY` + 无日志；非法 url / timeout / enabled 退出码 2 + `CONFIG_INVALID_VALUE` + 无日志 | 跑到（`tests/test_cli_config.py`） |
| 2 | seam ②/⑥：`session/start.payload.tools` 缺省含六个工具；`enabled = false` 时一个都不含 | 跑到（`tests/test_cli_config.py` + `tests/test_schedule_tools.py`） |
| 3 | seam ⑥：`enabled = false` 且 `timeout = 0` 仍退出码 2（不静默忽略）；`url`/`timeout` 生效值按已裁 P-3（秒、正有限浮点、缺省 10.0）/ P-4（迁移窗口配置优先、env 兜底，窗口结束移除 env） | 跑到（`tests/test_cli_config.py` 关闭仍校验一例；`tests/test_schedule_tools.py::test_host_schedule_proxy_follows_the_config_switch`） |

## 坏法清单（变异种子）

1. 为了省事把 `enabled` 缺省当 `false`（或非 bool 当 truthy），悄悄改变默认工具面
2. `enabled = false` 时跳过 `url`/`timeout` 校验（静默忽略坏值）
3. `url` 接受非 loopback 或带路径的地址
4. 顶层 `integrations` 未知子段被静默接受

## 不验什么

- schedule API / SSE / undo / `refTaskId` 语义（11 契约与 ADR-0082）
- proposals 不暴露与壳收件箱收窄：契约面不暴露 proposals / approve / reject；壳按 11 §7 方案 A 保留 `Inbox.tsx:5-18` 待排期区、只删待确认子区及数据链路（归壳 change，不在本配置 change）
- mini 审批门内容对齐（A-7 已采纳）：写操作仍 `mutates=True` 走既有审批门；`schedule_*` 写操作进入审批时，审批内容 SHALL 齐备状态 / schema / 上下文 / 改动理由（见下节与 11 §7.1）。**2026-12-30 更新**：现状缺口已在本轮实现并落判据（补法归属＝工具侧生成 + 内核派发钩子 + `approval/request` 载荷 `brief` + 壳审批条渲染，记录在 `tasks.md`「A-7 补法归属（实现记录）」）；本契约的判据表仍只覆盖配置形状与门控，A-7 判据在实现侧，UAT 场次不判 A-7
- `host.py` 代理与工具的详细实现（apply change 的 design 决定）
- `MINIHNS_SCHEDULE_URL` 迁移窗口的实现行为（P-4 已裁 2026-12-30：迁移窗口内配置 `url` 显式优先、env 兜底，窗口结束移除 env；env 优先级已写入 spec，解析实现归 apply change）——**2026-12-30 更新**：解析实现已在 apply 落地（配置 `url` 优先、env 兜底、两者都无才取缺省），判据 `tests/test_schedule_tools.py::test_host_schedule_proxy_follows_the_config_switch`

## 已裁（2026-12-30）

- P-1 `enabled` 默认 `true`（保留现有工具面）
- P-2 `enabled` 同时门控 `schedule_*` 工具与 `host.py` 的 `/schedule/*` 代理
- P-3 `timeout` 秒、正有限浮点、缺省 `10.0`（覆盖读超时；connect/write/pool 维持 2/5/2）
- P-4 `MINIHNS_SCHEDULE_URL` 迁移窗口内配置 `url` 显式优先、env 兜底，窗口结束移除 env；env 优先级写入 spec
- 11 §8 A-8（工具侧 proposals 对齐）已裁：确认入口是专属日程管理助手在会话里发出的消息卡片，形态同 mini 现有审批卡片，属于 mini 侧「选择类询问消息卡片」（询问人类并收集选择与意见的消息）；实质是一张表格，每条日程写入一行，行内两个互相独立的开关——「是否采纳」与「是否落 inbox」，默认两个都勾选；未采纳＝不执行（不写入）、采纳且落 inbox＝生成收件箱条目由人在 workbench 自带 inbox 挑落点、采纳但不落 inbox＝直接落盘写入；agent 按两个开关的结果调用写入 API（落 inbox 用可选「是否落收件箱」参数）；卡片支持「全盘否定」：填写意见后整批作废、一条都不执行（含已勾选），agent 依意见重新生成新的提案卡片并重新走勾选；契约面只要求「整批否决 + 填写意见 + 重新生成」，更细否决粒度、意见是否必填、重生成轮次上限由实现 change 定；卡片即 mini 审批门呈现；A-7 四类信息按 2026-12-31 18:3x 已裁口径保留给非确认卡路径的逐条 mini 审批门，确认卡路径豁免展示（A-7 缺口只对非确认卡路径成立，已在本轮实现补齐）；不新增独立面板页、不恢复壳待确认区（11 §7 不变）；承载方式由实现 change 定；不属本 change

## 已采纳但不属本 change

- A-7（2026-12-30 已采纳）：`schedule_*` 写操作进入 mini 审批门时，审批内容 SHALL 齐备状态 / schema / 上下文 / 改动理由（11 §7.1 / ADR-0082 §2.2）；现状缺口待实现阶段补齐。补法归属（工具侧 / 内核与壳 / 适配层如何组合）由实现 change 决定并记录，不作为本 change 硬判据。
- A-8（2026-12-30 已裁；23:16 补充决定）：工具侧 proposals 改为写入 API 可选「是否落收件箱」参数 + 专属日程管理助手会话内确认卡片——卡片形态同 mini 现有审批卡片，属于 mini 侧「选择类询问消息卡片」（询问人类并收集选择与意见的消息）；实质是一张表格，每条写入一行、行内两个独立开关「是否采纳」与「是否落 inbox」，默认两个都勾选；未采纳＝不执行（不写入）、采纳且落 inbox＝生成收件箱条目由人在 workbench 自带 inbox 挑落点、采纳但不落 inbox＝直接落盘写入；决策/规划/提案全在 mini 侧，agent 按两个开关的结果调用写入 API（落 inbox 用该参数）；卡片支持「全盘否定」：填写意见后整批作废、一条都不执行（含已勾选），agent 依意见重新生成新的提案卡片并重新走勾选；契约面只要求「整批否决 + 填写意见 + 重新生成」，更细否决粒度、意见是否必填、重生成轮次上限由实现 change 定；卡片即 mini 审批门呈现；A-7 四类信息按 2026-12-31 18:3x 已裁口径保留给非确认卡路径的逐条 mini 审批门，确认卡路径豁免展示（A-7 缺口只对非确认卡路径成立，已在本轮实现补齐）；不新增独立面板页、不恢复壳待确认区（11 §7 不变）；承载方式由实现 change 定；细节见 ADR-0082 §8 / 11 §8。

## Attention（交付前证据审计）

**状态（2027-01-01）：交付前证据审计尚未完成，本节待归档前填，不预填未执行的证据。**

apply 已落地，三条可观察行为的判据都已落自动化测试（`tests/test_cli_config.py` 6 条 seam ⑥ 黑盒、`tests/test_schedule_tools.py` 3 条 seam ②）；2027-01-01 在 macOS 实测 `uv run pytest tests/test_cli_config.py tests/test_schedule_tools.py -q` 读数为 46 passed。`tasks.md` §3 的收尾四项（3.1 真实端点 / 3.2 UAT / 3.3 变异 / 3.4 Learning Gate）与 3.5 归档 sync 尚未执行，因此本节现在没有可写的交付证据。

归档前须在此写：门禁四道读数、真实端点的判决来源与可用性、UAT 的执行者与判词、变异存活情况、以及「有没有为了让判据变绿而放宽 AC 措辞」的结论。
