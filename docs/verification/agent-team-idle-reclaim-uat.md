# agent-team-idle-reclaim：UAT（独立代理跑与判决）

**日期**：2026-12-22（propose 时立骨架；ADR-0025 / ADR-0050）。**执行与判决**：待独立验收代理填——执行者与判决者都必须不是实现者（实现者 = 开发工程师，`agv2_dc7d3d02…`）。

本 change 全部场次都可由独立代理用 pytest / HTTP / 自写探针代跑，没有需要人专场的 tty 交互或屏幕观感，因此**不升级给人**。

## 环境（执行者填实测值，不抄实现者叙述）

- 分支与 HEAD：`change/agent-team-idle-reclaim` @ `____`（填实测短 SHA）；基线 `exp/agent-team-0.1.5@7b8e3eb`。
- 改动范围实测：`git diff --stat 7b8e3eb -- src tests` 的原文。
- 工作区：UAT 开始时 `git status --short` 的原文。
- 跑法：`UV_FROZEN=1 uv run pytest tests/test_team_idle_reclaim.py -q`（本沙箱的 `uv run` 不带 `--frozen` 会去重解析依赖并失败，`UV_FROZEN=1` 是等价前缀）。
- 观察表只填实际观察到的值，不填期望值。

## 场次与观察表

| 场 | 场景 | 操作 | 原始证据（执行者填） | 判决 |
|---|---|---|---|---|
| U1 | 超时真的回收 | 配 `[team] idle_timeout_seconds = N`，Lead 派 1 名成员、任务收尾后不发消息 | 期望观察：≤5N 内子日志末条 `session/end`；`GET /sessions` 为 `ended`；活登记表不含它；`delegation.active` 与 `member_tasks` 收敛；Lead 恰好 1 条 agent 来源 `user/message` | 待填 |
| U2 | 默认关闭 | 配置里**不写**那个键，成员收尾后 3 s 静默窗口 | 期望观察：`status == "idle"`、`last_seq` 不变、无 `session/end`、条目仍在（判「没发生」用静默窗口，不只看一次） | 待填 |
| U3 | 超时前有消息 | 配 `N`，成员 `idle` 后在 `N` 之内发一条团队消息 | 期望观察：`turn/start` 计数 +1、此刻无 `session/end`、条目仍在 | 待填 |
| U4 | 终态词沿用最后一轮 | 回收发生后读子日志 | 期望观察：`session/end.stop_reason` == 最后一轮 `turn/end.stop_reason`（取实际值）；`session/end` 键集合 `["steps","stop_reason"]`；全事件在词表内、无 `team/*` | 待填 |
| U5 | 取消优先 / 收尾唯一 | 两个子场：① `N` 极小、`idle` 时置取消位；② `N = 5 s`、`idle` 时置取消位 | 期望观察：两场都在 1 s 内收尾（远早于 `N`）；`session/end` **恰 1 条**；词 == 最后一轮 `turn/end` 的词，与 `team_stop` 对 `idle` 成员逐字段同形 | 待填 |
| U6 | 配置取值域与闸门 | 单元级 `build_team_idle_timeout` / `build_team_budget` | 期望观察：缺省 / 缺键 → `0.0`；`0` / `0.5` / `2` 接受（整数读成浮点）；`-1` / `true` / `"1"` → `CONFIG_INVALID_VALUE`；`[team] max_members = 2` 仍 `CONFIG_UNKNOWN_KEY`；负数配置在会话开始前失败且不建日志 | 待填 |
| U7 | 形状与不回归 | 四道门禁 + `openspec validate --strict` + `session/start` 键集合 | 期望观察：门禁四道退出码 0、`TOTAL` ≥ 94%；`openspec validate agent-team-idle-reclaim --strict` valid；根 `session/start` 键集合 == `ROOT_START_KEYS`；`team_idle_seconds` 不出现在任何 payload | 待填 |

**判决只用裸词**：`PASS` / `PASS WITH FINDINGS` / `FAIL` / `BLOCKED`。

## 判词

待独立代理填：总判、每场理由、与实现者叙述的差异、判据 ↔ 规格覆盖缺口。

## Attention（交付前证据审计）

- **门禁读数（原文，退出码全 0）**：待填。
- **规格结构**：`openspec validate agent-team-idle-reclaim --strict` 待填。
- **真实端点**：实现沙箱无 `DEEPSEEK_API_KEY` / `OPENROUTER_API_KEY`（实测 `env` 无匹配），本 change 的真实端点场未跑；若由有密钥的会话补跑，判据见 `verification-contract.md` §1 的 I1 / I4。
- **变异**：见 `docs/verification/agent-team-idle-reclaim-mutation.md`。
- **契约缺口**：design §7 的 D-1（`[team]` 键闸门在 `build_team_budget` 里，必须加一个词）与 D-2（任务卡 I5 的 `ABORTED` 与基线实测矛盾）。UAT 应独立复核这两条：D-1 是否只动了字面量、D-2 的实测是否复现。
