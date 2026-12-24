# agent-team-cancel-propagation：验证契约（任务契约卡）

**日期**：2026-12-21（propose 时立）。本页是实施契约，也是任务契约卡：apply 前由人审、apply 中逐条对照、收尾时逐条取证。

## 0. 目标与非目标

**一句话目标**：人按下「停止」时，Lead 这一轮连同它名下正在跑的成员一起收尾（A 案），并把「根空闲不级联」「别的根的成员不受牵连」「根句柄缺失只置位不等待」三条退化路径钉成判值判据。

**非目标（逐条列为不可做）**：

1. 不加 `stop_reason` / `ToolOutcome` / 错误码新词；不改 `POST /sessions/{id}/cancel` 的 `202 {"cancelled": true}` / `200 {"cancelled": false}` 口径。
2. 不改 `interrupt_agent` 的单目标语义，不改 M12 `subagent` 的 `shield` + 二次等待，不把两者抽成公共抽象。
3. 不做暂停 / 恢复、不做成员级联的进度上报、不写新事件、不改 `protocol`（仍 `1`）。
4. 不改 `team_stop` 行为；不做空闲回收（BL-03）。
5. 不碰 UI / 壳，不改 `cli/host.py`，不碰 `tools/**`、`loop/**`、`config/**`、`events/**`、`components.py`。

## 1. 可执行验收标准

| # | 判据（钉值） | 证据等级 |
|---|---|---|
| C1 | 根在跑 + 两成员在跑 → `POST /cancel` 立即 `202 {"cancelled": true}`；≤30 s 内两成员子日志末条 `session/end` 且 `stop_reason=="ABORTED"`；`children` 该根名下归零；`GET /sessions` 两条 `ended`；根该轮 `turn/end.stop_reason=="ABORTED"`、根仍 `idle` | 跑到（本 change 主判据） |
| C1b | 两个根各带一名在跑成员，只取消根 A → A 的成员 `ABORTED`；B 的成员 `status` 与 `last_seq` 不变、子日志无新 `session/end` | 跑到（反例：筛选必须按 `roster_root`） |
| C2 | 根空闲 + 一名 `idle` 成员 → `POST /cancel` 是 `200 {"cancelled": false}`；成员仍 `idle`、`last_seq` 不变、日志逐字节相等 | 跑到（关键反例：不误杀） |
| C3 | 三成员在跑，`interrupt_agent(to=<中间那个>)` → 只有目标收尾；另两个 `last_seq` / `status` 不变、无旁支 `session/end` | 跑到（既有行为，防回归） |
| C4 | 单元级：`children` 有成员、`sessions` 无根句柄 → `stop_members(...)` 不抛异常、成员取消位为真、`asyncio.wait_for(..., 1.0)` 不超时 | 跑到（既有语义，防回归） |
| C5 | 成员子日志 `seq` 从 1 连续；`session/start` payload 键集合 = 既有 23 键；夹具事件类型都在词表内、无 `team/*` | 跑到（形状防漂移） |
| C6 | 四道门禁全绿：`ruff format --check` / `ruff check src tests` / `mypy --strict src` / `coverage report --fail-under=94`；`pytest -q` 全绿 | 跑到 |

**反例（必须有判据、且能杀死实现）**：

- 删掉级联 → C1 红（成员不写 `session/end`、条目残留）。
- 级联条件放宽成「全部 `children`」→ C1b 红（别的根的成员 `last_seq` 变了）。
- 根空闲时也级联 → C2 红（`cancelled` 应为 `false`、日志应零写入）。

## 2. 改动白名单

- `openspec/changes/agent-team-cancel-propagation/**`（本 change 文档与 delta）
- `src/mini_harness/session/host.py`（**仅** `cancel_session` 的级联、新增 `cancel_members`、`stop_members` 复用与注释，≤45 行）
- `tests/test_team_cancel_propagation.py`（新）
- `docs/verification/agent-team-cancel-propagation-{uat,mutation,real-endpoint}.md`
- `docs/lessons.md`（Learning Gate 收件箱，流程要求）

白名单外一律不碰；确需越界先停手并上报。**不碰** `session/delegation.py`：`member_tasks` 的只读遍历已够用，本 change 不需要新增辅助。

**唯一写者**：一个 apply 会话独占上述文件；与 BL-04 同写域，BL-04 已合入基线，无并行写者。

## 3. 依赖与阻塞

- **已满足**：C-02（`cancel_child` 通道）、C-10（`DelegationState.member_tasks` 与 `children.roster_root`）、`MEMBER_STOP_TIMEOUT_SECONDS` 常量、BL-01 / BL-04 已合入基线。
- **基线**：`exp/agent-team-0.1.5@e121807`；本分支自它切出，行号以它为准。
- 无新增运行时依赖；不动 `pyproject.toml` 与覆盖率地板。

## 4. 回滚与可逆性

- **回滚方式**：`git revert` 该 change 的提交；级联删掉即回到基线行为（只停根轮、成员继续跑）。不新增配置项、不写迁移。
- **验回滚有牙**：revert 后 C1 / C1b 必须红，C2 / C3 / C4 必须仍绿（后三条是「不误杀」的护栏，回滚不该影响它们）。
- **数据**：不新增事件类型、不改 `session/start`、不写新字段 → 回滚后旧日志可读，无需修复；级联多写的 `session/end` 与 `team_stop` 产生的完全同形。

## 5. 坏法清单（变异种子，收尾必跑）

见 design §8 的九行表；至少执行八条：删级联 / 放宽成全部 `children` / 根空闲也级联 / 级联改成等待 / 成员收尾词写成 `MODEL_COMPLETED` / `interrupt_agent` 也级联 / 收尾后不摘条目 / `stop_members` 退化路径变成等待。

## 6. 不验什么

- 不验「`202` 之后成员立即已收尾」——A 案明确不等（design §3.3）。
- 不验空闲回收（BL-03）、暂停恢复、成员级联进度上报（非目标）。
- 不验已收尾根会话的取消面 `404`（BL-04 已记的既有不一致，design §7）。
- 不验 UI 表现（无 UI 改动）。

## Attention（交付前证据审计，apply 收尾填）

propose 阶段无交付证据；apply 收尾时在此写：门禁四道读数、真实端点的判决来源与可用性、UAT 的执行者与判词、变异存活情况、以及「有没有为了让判据变绿而放宽 AC 措辞」的结论。
