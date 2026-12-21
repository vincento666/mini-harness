# agent-team-idle-reclaim：验证契约（任务契约卡）

**日期**：2026-12-22（propose 时立）。本页是实施契约，也是任务契约卡：apply 前由人审、apply 中逐条对照、收尾时逐条取证。

## 0. 目标与非目标

**一句话目标**：给成员补一条可关、默认关的运行期存活上限——配了 `[team] idle_timeout_seconds` 且成员在轮边界等消息超过该时长，成员按**既有收尾路径**自己结束，额度与活表自动收敛。

**非目标（逐条列为不可做）**：

1. 不加 `stop_reason` / `ToolOutcome` / 错误码新词；不新增事件类型；不改 `protocol`（仍 `1`）。
2. 不改 `stop_members` / `cancel_session` / `team_stop` / `interrupt_agent` 的既有语义（BL-04 / BL-05 冻结面）。
3. 不改 `MEMBER_POLL_SECONDS`；超时判定用单调时钟，不用轮询次数推算。
4. 不做回收后自动重建、成员排队 / 优先级、Lead 侧回收提醒。
5. 不碰 `session/host.py`（只读核对）、`tools/**`、`events/**`、`cli/host.py`、UI / 壳。
6. 不改读面十键、`GET /sessions` 形状、`session/start` 键集合、`/health` 能力面。

## 1. 可执行验收标准

跑法：`uv run --frozen pytest tests/test_team_idle_reclaim.py -q`。时间预算取 `N = 0.3 s`；所有等时判据用 `asyncio.wait_for(..., 5 * N)` 这类宽松上限，不用固定 `sleep` 猜时刻。

| # | 场景 | 期望值（钉死） | 证据等级 |
|---|---|---|---|
| I1 | `[team] idle_timeout_seconds = N`，Lead 派 1 名成员、任务收尾后不再发消息 | ≤5N 内：成员子日志末条 `session/end`；`GET /sessions` 该条 `status == "ended"`；`state.children` 不含它；`delegation.active == 0`；`delegation.member_tasks == {}`；Lead 日志恰 1 条 `source.kind == "agent"` 的 `user/message`（收尾通知） | 跑到（主判据） |
| I2 | **默认**（配置里不写 `idle_timeout_seconds`） | 成员收尾后 10N（=3 s）静默窗口内：`status == "idle"`、子日志 `last_seq` 不变、无 `session/end`、`children` 仍含它 —— 证明「关」与基线逐点等价 | 跑到（关键反例） |
| I3 | 超时前收到消息 | 消息到达后 ≤5N：`turn/start` 计数 +1；此刻子日志**没有** `session/end`；`status` 不为 `ended`、条目仍在（未被误回收） | 跑到（race 护栏） |
| I4 | 回收后的终态词 | `session/end.stop_reason` == 该成员**最后一轮** `turn/end.stop_reason`（取实际值比对）；`session/end` payload 键集合 == `["steps", "stop_reason"]`；全事件类型都在词表内、无 `team/*` | 跑到（钉「不新增词」） |
| I5 | 取消优先 + 收尾唯一 | `N` 极小（0.05 s）、成员 `idle` 时置取消位：≤1 s 内收尾（远早于任何等待上限）；`session/end` **恰 1 条**；其 `stop_reason` == 最后一轮 `turn/end.stop_reason`，且与 `team_stop` 路径产生的逐字段同形 | 跑到（收尾唯一性 + 不新增词） |
| I6 | 配置取值域 | 缺省 / 缺键 → `0.0`；`0` / `0.5` / 整数 `2` → 对应浮点；`-1` / `true` / `"1"` / `nan` / `inf` / `-inf` → `CONFIG_INVALID_VALUE`（非有限值不得静默退化成关闭）；`[team] max_members = 2` 仍 `CONFIG_UNKNOWN_KEY`（闸门没被放宽）；负数与非有限值都在会话开始前失败且不建日志 | 跑到 |
| I7 | 无形状漂移 | 根 `session/start` 键集合 == `ROOT_START_KEYS`（`tests/test_team_restart_semantics.py`）；`team_idle_seconds` 不出现在 payload 任何位置 | 跑到 |
| I8 | 不回归 | 四道门禁全绿（`ruff format --check` / `ruff check src tests` / `mypy --strict src` / `coverage report --fail-under=94`）；`pytest -q` ≥1678 passed | measured（基线 1678 passed / 94.37%） |

**能杀死实现的变异（收尾时至少跑这三条，记入 `-mutation.md`）**：

1. `wait_team_message` 忽略 `timeout`、恢复无限等待 → I1 必须红。
2. 默认值从 `0` 改成任意正数（`settings.py` 的字段默认 / `build_team_idle_timeout` 的缺省）→ I2 必须红。
3. 超时路径写专用 `stop_reason`，或补一次 `end_session` → I4 / I5 必须红。

## 2. 改动白名单

允许：

- `openspec/changes/agent-team-idle-reclaim/**`（本 change 文档与 delta）
- `src/mini_harness/loop/turn_loop.py`（**仅** `wait_team_message` 签名与循环、`:2085` 的调用传参）
- `src/mini_harness/loop/settings.py`（**仅** 新增 `team_idle_seconds: float = 0.0`）
- `src/mini_harness/config/assembly.py`（新增 `build_team_idle_timeout`；`build_team_budget` 的已知键字面量加一个词——契约缺口 D-1）
- `src/mini_harness/session/assembly.py`（装配点：调新 builder + 填 `SessionSettings`）
- `tests/test_team_idle_reclaim.py`（新）
- `docs/verification/agent-team-idle-reclaim-{uat,mutation}.md`
- `docs/lessons.md`（Learning Gate 收件箱）

**禁止**（出现即停手回报）：`session/host.py`、`tools/**`、`events/**`、`cli/host.py`、`components.py`、任何新词 / 读面新键 / UI 目录。

## 3. 依赖与阻塞

- **已满足**：C-10（成员生命周期、`on_child_finished`、`drop_child`、`team_member_name`）、C-08（`[team]` 节与「0 表示关闭」的既有约定）、BL-01 / BL-04 / BL-05（已在 `7b8e3eb`）。
- **基线**：`exp/agent-team-0.1.5@7b8e3eb`；本分支自它切出，行号以它为准。
- 无新增运行时依赖；不动 `pyproject.toml` 与覆盖率地板。
- **阻塞上报项**：contract 缺口 D-1（必须动 `build_team_budget` 一行字面量）与 D-2（I5 的 `ABORTED` 与实测矛盾）已在 design §7 记明，按实测语义实施，待人裁。

## 4. 回滚与可逆性

- **回滚方式**：`git revert` 该 change 的提交；或只删配置 `[team] idle_timeout_seconds` 即回到关闭态（不需要改任何既有键）。
- **验回滚有牙**：revert 后 I1 必须红（成员不再回收）、I2 必须仍绿（默认关闭）。
- **数据**：不新增事件类型、不改 `session/start` 形状、不写新字段 → 已回收成员的日志与 `team_stop` 产生的完全同形，回滚后无需修复。

## 5. 坏法清单（变异种子，收尾必跑）

见 design §8 的九行表；至少执行三条：忽略 `timeout` / 默认值改成正数 / 超时路径写专用词或二次收尾。另加一条「死线判定挪到取件之前」可选。

## 6. 不验什么

- 不验「回收后自动重建同成员」（非目标）。
- 不验读面能区分「被回收」与「自己结束」（本卡取舍：不区分）。
- 不验 UI（无 UI 改动）。
- 不验 `[team]` 未知键校验口径的改造（既有债，另记）。

## Attention（交付前证据审计，apply 收尾填）

- **门禁读数（原文，退出码全 0）**：`ruff format --diff src tests` → `173 files already formatted`；`ruff check src tests` → `All checks passed!`；`mypy --strict src` → `Success: no issues found in 62 source files`；`coverage report --fail-under=94` → `TOTAL 9391 530 94.36%`（最终树全量 `1687 passed, 29 skipped in 824.42s`，基线 1678 / 94.37%）。`openspec validate agent-team-idle-reclaim --strict` → valid。
- **跑法偏差**：本沙箱 `uv run` 不带 `--frozen` 会重解析依赖并失败（`aiohttp>=3.14.5` 与锁文件口径冲突），所有命令前缀改成 `UV_FROZEN=1`；与 CI 用同一份锁，不改仓库脚本。`--basetemp=.tmp/…` 在本沙箱不可用（父目录不存在，1313 条 ERROR），全量跑用默认 basetemp。
- **真实端点**：**未跑**——`env` 里没有 `DEEPSEEK_API_KEY` / `OPENROUTER_API_KEY`，也没有显式 `--proxy`。I1 / I4 的判据在 mock 与 HTTP 面上已过，真实端点留给有密钥的会话。
- **UAT**：**待独立代理**（骨架 U1–U7 已立）；实现者未自我判定。
- **变异**：3/3 全杀、存活 0，记录 `docs/verification/agent-team-idle-reclaim-mutation.md`；三轮还原后最终树全量复跑回到 `1687 passed` / `TOTAL 94.36%`。
- **有没有为了让判据变绿而放宽 AC 措辞**：有**两处按实测改口径**、一处加强，均已记在 design §7：① I5 的终态词从任务卡的 `ABORTED` 改成「== 最后一轮 `turn/end.stop_reason`，且 `session/end` 恰 1 条」（实测基线对 `idle` 成员写 `MODEL_COMPLETED`；照抄卡上措辞只能靠改 BL-04/05 冻结语义或新增词）；② D-1 必须动 `build_team_budget` 的一行字面量（否则新键在真实配置下不可用）；③ 加强项：I1 的「Lead 收到恰 1 条通知」钉在 Lead 日志的 `user/message(source.kind=agent)` 上，而不是卡上写的「Inbox 深度 1」——后者在 Lead 空闲时会被立刻消费（`deliver_to_session` 的唤醒路径），钉不住。
- **code-review 收口（2026-12-22，父级另派，判 PASS）**：B1 真漏洞——`nan` / `inf` 曾能穿过 `build_team_idle_timeout`（`timeout <= 0` 与死线比较对 `nan` 都为假 → 死线永不成立、功能静默退化成关闭），已改用 `math.isfinite` 拦截并把判据补进 I6；A2 规格矛盾——BL-05 delta 的 `session/end(ABORTED)` 原措辞覆盖了 `idle` 成员，已限定成「正在跑一轮的成员」并在同一句写明 `idle` 成员沿用最后一轮词（不改实现）；A1 文档账——design §8 原把「取件先于死线」记成被 I3 杀死，实际 I3 的消息在死线之前到达、挪序仍全绿，已改成「无判据，靠审阅 + UAT 缺口记录」。
- **回滚有牙**：删 `[team] idle_timeout_seconds` 即关闭；变异 M1 就是「实现侧回滚」，它让 I1 / I4 变红而 I2 仍绿，与 §4 的回滚判据一致。

