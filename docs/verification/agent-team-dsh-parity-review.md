# agent-team-dsh-parity 收口复核（C-09）

**日期**：2026-12-21。**基线**：`exp/agent-team-0.1.5@6ad2b75`（本 change 分支 `change/agent-team-c09-dsh-parity-exp`；C-09 的增量按文件重建，不复用 `cc714f1` 线的同路径副本）。**性质**：流程 change，无 `src/**` 改动。**一手口径**：DSH 上游 `fcc0ad46`（`deepseek-ai/deepseek-harness`），逐条 URL 见 `docs/verification/subagent-live-registration-dsh-review.md` 的来源表与 ADR 表。

## 1. 结论计数

按「每行取最弱结论」计（`deferred > simplified > aligned`），内部分项写在备注列：

| 对象 | aligned | simplified | deferred | 合计 |
| --- | --- | --- | --- | --- |
| ADR-0071（6 条） | 4（71-1/2/3/4） | 1（71-5） | 1（71-6） | 6 |
| ADR-0072（5 条） | 2（72-1/3） | 2（72-2/4） | 1（72-5） | 5 |
| ADR-0073（3 条） | 0 | 1（73-1） | 2（73-2/3） | 3 |
| Phase 2 三形状（3 条） | 0 | 2（2-1/2-2，各自含 aligned 子项） | 1（2-3） | 3 |
| **合计** | **6** | **6** | **5** | **17** |

「mini 设计选择」出现 11 处：ADR / 三形状表 10 处（71-2 的策略对象、72-2 轮边界、72-4 进程内队列、72-5 人发消息入口、73-1/2/3 会话派生账本、2-1 扁平 roster、2-2 投递时机、2-3 任务板）+ 十项表 1 处（`parent_tool_call_id`）。每处都带 `deferred` 触发条件或 `simplified` 代价，没有一处写成 `aligned`。

## 2. 相对 2026-12-20 重建稿的改判（依据：一手可达）

| 行 | 原判 | 现判 | 一手依据 |
| --- | --- | --- | --- |
| 71-3 Team opt-in / 默认关 | deferred + 无依据 | **aligned** | `2026-10-20-session-team-mode.zh.md`（根 Session 选择、新 Session 默认关）、`packages/team/agent-team/README.zh.md`（`defaultEnabled=false`） |
| 72-1 消息载体 | deferred + 无依据 | **aligned** | `docs/subsystems/subagent.zh.md`：`user/message` + `source.kind='agent-message'` |
| 72-3 不新增消息事件 | deferred + 无依据 | **aligned** | 同上 + `TeamProjection` 只含任务与模式 |
| 72-2 投递时机 | deferred + 无依据 | **simplified** | DSH 运行中目标收 Steer（`agent/inbox/spliced`） |
| 73-1 任务板派生面 | simplified「与 DSH 同向」 | **simplified（mini 自定）** | `docs/subsystems/agent-team.zh.md`：`TeamTaskSnapshot` 持久任务 DAG + `agentTeam` 投影 |
| 73-2 无任务实体 | deferred + 无依据 | **deferred（DSH 已选 A）** | 同上：每次任务变更追加带快照的 task event，`revision` 为 CAS |
| 2-1 roster | deferred | **simplified** | 「没有独立名册，成员由 subagent 目录派生；`maxMembers` 已移除」 |
| 2-2 消息/等待/打断 | deferred + 无依据 | **simplified** | `send_message` / `interrupt_agent` / `wait_agent` 均有一手定义 |
| 2-3 任务板 | simplified | **deferred** | DSH 走 A 案（持久账本），mini 走 B 案（派生视图） |

另外两处**不是改判、是更正**：`[P]` 的一手路径改为 `packages/subagent/subagent-spawn-in-process/README.zh.md`（原路径 404）；`turns` 在 `cc714f1` 上已由 1.2 的 `62aa933` 改为现算（1.1 冻结的九键形状不变）。

## 3. 三形状 × 一手出处（速查）

| 形状 | 一手（`fcc0ad46`） | 结论 |
| --- | --- | --- |
| 共享底座、无 `TeamSession` / `TeamLoop` | `.agents/notes/implemented/architecture/2026-10-15-agent-teams-as-subagents.zh.md` | aligned |
| Team 模式默认关、根 Session 选择 | `.agents/notes/implemented/architecture/2026-10-20-session-team-mode.zh.md`、`packages/team/agent-team/README.zh.md` | aligned |
| 扁平 roster | 同 `2026-10-15` + `docs/subsystems/agent-team.zh.md`（历史名册只解码） | simplified（mini 设计选择） |
| 消息在轮边界 | `docs/subsystems/subagent.zh.md`（`send_message`、Steer） | 载体 aligned / 时机 simplified |
| 任务板投影 | `docs/subsystems/agent-team.zh.md`、`packages/team/tool-agent-team/README.zh.md` | deferred（mini 设计选择，触发条件见 ADR-0073） |

`docs/agent-team/02-architecture-and-boundaries.md` §12.1 已按同一结论落表，删掉了无限定的「只取共同内核形状」。

## 4. 1.1 可否归档

**判决：暂不可归档（真实端点这一项已补齐）。** 三半判据的现状：

| 判据 | 现状 |
| --- | --- |
| mock 四道门禁 | 已过（2026-12-19 全量 1551 passed / 29 skipped、`TOTAL 94.17%`、ruff / `mypy --strict` 绿） |
| 真实端点 | **PASS（2026-12-21 补跑）**：`scripts/real-endpoint-verify.py` 退出码 0，R1–R3 十五项判据全 PASS，见 `docs/verification/subagent-live-registration-real-endpoint.md` |
| UAT（独立代理） | 4 场 mock 全 PASS，但证据在独立分支 `evidence/subagent-live-registration-uat@afe73fc`，仓库内 `subagent-live-registration-uat.md` 仍是未填骨架 |
| 变异 / Learning Gate | 已落盘（7 种子，M4/M5 补判据后杀死） |

**还差三项**，都在 1.1 自己的分支上做，不在本 change：

1. **4.5 主规格 sync**：把 `openspec/changes/subagent-live-registration/specs/host-api/spec.md` 的 delta sync 进 `openspec/specs/host-api/spec.md`，跑 `openspec validate --all --strict`（本机 `npx @fission-ai/openspec@2.4.1` 可用，基线与实测见下）。
2. **UAT 记录回填**：把独立分支的观察表填回仓库那份文件，或在 PR 正文给出该分支链接与判决，不得把骨架当已跑。
3. **独立验收人审**：本文件的复核与 1.1 的 dsh-review 都由实现者同一上下文重建，不满足「复核者与撰写者不共享上下文」。

> **后续注记（2026-12-21，1.1 归档包 `a8df7d5`，rebase 到 exp `7f23008`）**：上表第 1、2 项已在 1.1 归档包完成——`openspec/specs/host-api/spec.md` 已含 1.1 的 delta（含「父 SSE 只镜像父日志」），`validate --all --strict` 失败集合无新增；`docs/verification/subagent-live-registration-uat.md` 已按 `evidence/subagent-live-registration-uat@afe73fc` 回填观察表。所以「还差三项」现只剩第 3 项（独立验收人审）待办，本节的旧结论以本注记为准。

## 5. 门禁与校验

- `npx -y @fission-ai/openspec@2.4.1 validate --all --strict`：本分支重建前 `12 passed / 33 failed（45 items）`，重建后 `13 passed / 33 failed（46 items）`，**失败集合逐项相同**（多出的 1 个 item 是本 change 自己，`skip_specs: true`，判 ✓）。本 change 只改 `docs/**` 与 `openspec/changes/**` 的正文。
- `git diff --name-only` 只含 `docs/**` 与 `openspec/changes/**`；`src/**` / `shell/**` / `tests/**` / `openspec/specs/**` 零改动。
- 定向复跑（只在验证 1.1 的既有判据仍绿）：`uv run --frozen pytest -q tests/test_subagent.py tests/test_cli_subagent.py` → `80 passed in 56.93s`（本分支基线）。

## 6. Learning Gate

**NO-PROMOTION（本轮未入收件箱）**：候选 1 条属判断类，但 `docs/lessons.md` 收件箱已满 15 条、全文正好 260 行预算（`scripts/check-lessons.py` 硬上限），按 AGENTS.md「收件箱超 15 条先消化」本轮不新增。候选原文暂存于此，下轮消化后入箱：

> **「一手不可达」是会过期的结论，复核记录必须带可重跑的核验命令。** 1.1 的三份重建稿里，6 行 `deferred + mini 设计选择` 与一条 404 的引用路径，都是因为当时没跑 `git ls-tree` 就写了「一手不在可复核范围内」。执行器建议：dsh-review 类文件里每条 `aligned` 必须带 `blob/<40 位 commit>/<路径>` 形式的 URL，且归档前用 `curl -o /dev/null -w '%{http_code}'` 逐条核一遍。
