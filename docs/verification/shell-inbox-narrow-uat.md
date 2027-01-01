# shell-inbox-narrow：UAT 场次骨架

**日期**：2026-12-30。**状态**：骨架（与实现同步跑）；**本轮未执行**——本地演示服务 19460–19463 已停。
**判据来源**：`openspec/changes/shell-inbox-narrow/verification-contract.md`。
**跑法约定**：由**非实现者**的独立代理跑与独立判决；每场记 PASS / PASS WITH FINDINGS / FAIL / PWF（平台故障），FAIL 写清观察到的值而不是「看起来不对」。

## 场次

| # | 场次 | 前置 | 观察什么 |
| --- | --- | --- | --- |
| U1 | 收件箱只有待排期区 | 壳已连宿主，日程里有一个 `plainDate` 为空的非里程碑条目 | 打开收件箱：只有待排期条目与「排今天 / 排明天」；没有「待确认」标题；没有 `pending-*` 锚点 |
| U2 | 无 proposals 请求 | 同 U1，打开浏览器网络面板 | 打开收件箱、切换视图、写入条目、计时开始/停止，全程没有 `/api/schedule/proposals*` 请求 |
| U3 | 收件箱入口保留 | 选中一个已排期条目 | 点「回收收件箱」后 `plainDate` 清空、收件箱自动打开并出现该条目；`SchedulePane` 的收件箱按钮仍可开关收件箱 |
| U4 | 提案事件不再改动界面 | 用宿主 / 调试手段推一条 `entity === "proposal"` 的 `schedule/changed`（或直接调 store 的 `applyChanged`） | 条目列表不变；`revision` 前进；仅非跳号 proposal 事件不触发重载，跳号仍按既有规则整表重载 |
| U5 | undo 栈未受影响 | 在检查器改一个条目标题 | 点撤销仍发逆写 `PUT`，标题回到写前值；撤销后按钮禁用态与改动前一致 |
| U6 | 范围取证 | 分支 `change/shell-inbox-narrow` | `git diff --name-only origin/main...HEAD -- src/ tests/` 为空；宿主侧 proposals 代码零改动 |

## 观察表

| 场次 | 判据（值） | 原始证据（实测） | 判决 |
| --- | --- | --- | --- |
| U1 | `schedule-inbox-pop` 可见；`inbox-item-*` ≥ 1；「待确认」文案计数 0；`pending-*` 计数 0 | | |
| U2 | 含 `/schedule/proposals` 的请求数 = 0 | | |
| U3 | 回收后 `plainDate` 为空且 `inbox-item-<id>` 可见；收件箱按钮可开关 | | |
| U4 | 事件前后 `items` 逐项相同；仅非跳号 proposal 事件不触发重载（该事件下 `GET /schedule/state` 请求数 0；跳号仍按既有规则整表重载） | | |
| U5 | 撤销后标题等于写前值；`PUT` 请求体含 `expectedVersion` | | |
| U6 | `git diff --name-only origin/main...HEAD -- src/ tests/` 输出为空 | | |

## 不在本轮判

- 宿主侧 `schedule_get_state(includePending=true)` 的行为（未改）。
- 服务端 undo / redo（等 A-2 / A-6 与 P2）。
- A-7 审批内容对齐、A-8 会话内确认卡片。

## Attention（交付前证据审计）

- 本轮**未执行 UAT**：本地演示服务已停，场次 U1–U6 的「原始证据」与「判决」两栏均为空。
- 判据 1–5 已由实现者在 vitest / tsc / git diff 上跑到（见验证契约「Attention」段）；UAT 与真实端点验收须由独立代理在服务可用时补跑，补跑前本 change 不得归档、不得合入 `main`。
