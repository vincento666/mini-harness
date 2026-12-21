# agent-team-cancel-propagation：UAT（独立代理跑与判决）

**日期**：2026-12-21（propose 时立骨架；ADR-0025 / ADR-0050）。**执行与判决**：待独立验收代理填写——执行者与判决者都不得是实现者。

执行者与判决者都不是实现者；只有 tty 交互、屏幕观感等真正需要人的场次才升级问人。本 change 全部场次都可由独立代理用 HTTP / pytest 代跑，不需要人专场。

## 环境（执行者填实测值，不抄实现者叙述）

- 分支与 HEAD：`change/agent-team-cancel-propagation` @ `<sha>`（基线 `exp/agent-team-0.1.5@e121807`）。
- 跑法：`uv run --frozen pytest tests/test_team_cancel_propagation.py -q`；需要独立复核时按场次手搓 `HostServer` + `TestClient`。
- 观察表只填实际观察到的值，不填期望值。

## 场次与观察表

| 场 | 场景 | 操作 | 原始证据（执行者填） | 判决 |
|---|---|---|---|---|
| U1 | 级联主判据 | 根在跑一轮 + 两名成员在跑 → `POST /sessions/{root}/cancel` | 待填：状态码与正文、两成员子日志末条（`type` / `stop_reason`）、`children` 该根名下条数、`GET /sessions` 两条 `status`、根 `turn/end.stop_reason`、根 `status` | 待判 |
| U2 | 根空闲不级联 | 根空闲 + 一名 `idle` 成员 → `POST /sessions/{root}/cancel` | 待填：状态码与正文、成员 `status`、子日志 `last_seq` 与字节数前后 | 待判 |
| U3 | 别的根的成员不受牵连 | 两个根各带一名在跑成员，只取消根 A | 待填：A 成员 `stop_reason`、B 成员 `status` / `last_seq` / 是否出现新 `session/end` | 待判 |
| U4 | 单目标打断不扩散 | 三名成员在跑，`interrupt_agent(to=<中间那个>)` | 待填：目标成员收尾情况、另两名 `last_seq` / `status`、有无旁支 `session/end` | 待判 |
| U5 | 退化路径（单元级） | `children` 有成员、`sessions` 无根句柄 → `stop_members(...)` | 待填：是否抛异常、成员取消位、`wait_for(..., 1.0)` 是否超时 | 待判 |
| U6 | 形状与不回归 | 四道门禁 + `openspec validate --strict` + 词表 | 待填：`seq` 连续性、`session/start` 键集合、事件类型是否都在词表内、门禁四道读数与覆盖率 `TOTAL` | 待判 |

**PWF 的含义**：行为与规格一致（独立复现过），但判据没有把该场对应的规格 Scenario 钉住——判据短板，不是行为缺陷。

## 判词

待独立验收代理填写：逐场依据、判据 ↔ 规格覆盖缺口、跑过的命令原文、与实现者叙述的差异。

## Attention（交付前证据审计）

待独立验收代理填写：门禁读数、真实端点可用性、变异存活情况、以及「有没有为了让判据变绿而放宽 AC 措辞」的结论。
