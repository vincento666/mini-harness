# agent-team-idle-reclaim 代码审查（两轴）

**日期**：2026-12-22。**范围**：`git diff 7b8e3eb..106e193`（`src` 六个文件、`tests/test_team_idle_reclaim.py`、`subagent-delegation` / `config-layering` 两份 delta、design、UAT / 变异记录）。**基线**：`exp/agent-team-0.1.5@7b8e3eb`，**HEAD**：`106e193`（分支 `change/agent-team-idle-reclaim`）。两轴：Standards 与 Spec，口径照 `docs/process/devops-loop.md` §4。

**审查者**：独立验收会话（测试工程师 Agent，非实现者；本 change 的 UAT 也由同一验收身份的前一轮会话跑与判）。**未起独立子代理**，属同上下文自审，按 devops-loop §4.6 标注「未隔离」。

**裁决**：`PASS`（无 blocker / major；3 条 minor 记账）。4.4 勾选，`check-change.sh` 转绿。

## Standards

| # | 发现 | 证据 | 严重度 | 处置 |
| --- | --- | --- | --- | --- |
| B1 | `idle_timeout_seconds` 只拦 `bool` / 非数字 / 负数，不拦 `nan` / `inf`：TOML 里 `idle_timeout_seconds = nan` 是合法写法，读过闸门后 `timeout <= 0` 为假、`time.monotonic() >= nan` 恒为假 → 死线永不成立，功能**静默退化成关闭**，而配错了的人以为开了 | `src/mini_harness/config/assembly.py:276-287`（判据只有 `isinstance(value, bool) or not isinstance(value, int \| float) or value < 0`）；`src/mini_harness/loop/turn_loop.py:2040`、`:2045` | minor | 记账：若想把「配错」和「关掉」分开，取值域加一条 `math.isfinite(value)` 即回到 `CONFIG_INVALID_VALUE`（`[team.budget]` 那套也有同样的空白，属既有口径，不在本 change 单独修） |

Standards 轴逐项核过、判为无问题：**分层与边界**（配置层只加 builder + 一个键字面量、设置面一个字段、等待面一个参数；`session/host.py`、`tools/**`、`events/**`、`cli/host.py` 零改动，与 design §1 白名单逐条相符）；**默认值**（`0.0` = 关闭，`timeout <= 0` 不建死线，循环体与基线逐点相同——由 I2 的 10N 静默窗口钉住而不是靠审阅背书）；**继承**（`_child_settings` 用 `replace(parent, …)`，`team_idle_seconds` 自动随父；普通 `subagent` 也继承但 `member` 为假走不到等待，`turn_loop.py:2063` 那一条成员判据是全仓唯一的一处）；**依赖方向**（`config` 不反向依赖 `loop`；`session/assembly.py` 只是调用方）；**单一真源**（「谁被回收」仍只有 `wait_team_message` 一个出口 + 既有 `break`，没有第二条收尾路径、没有后台定时器）；**错误语义**（零新增词；配置失败沿用 `CONFIG_INVALID_VALUE` / `CONFIG_UNKNOWN_KEY`，`assemble` 映射 `INVALID_ARGUMENT` + 退出码 2，且在 `create_session` 之前失败、不建日志）；**注释纪律**（`turn_loop.py:2034-2038` 写清「0 = 关闭、取件先于死线、取消先于两者」，`config/assembly.py:41-43` 写清「闸门在 `build_team_budget`，新键必须登记」）；**测试 harness**（真实配置链路 `mini.config.toml` → `SessionSettings`、真实 `HostServer._application` + `TestClient`、真实成员后台任务，未自造装配；判「没发生」用静默窗口，判「发生了」用轮询 + ≤5N 硬上限）。

## Spec

| # | 发现 | 证据 | 严重度 | 处置 |
| --- | --- | --- | --- | --- |
| A1 | **「取件先于死线」这条顺序承诺没有判据**，而 design §8 的坏法表把它记成被 I3 杀死。I3 的消息在死线**之前**到达（`N = 0.3 s`，消息紧跟 `_idle_member` 之后发出），两种顺序都取得到那条消息 → 把死线判定挪到取件之前仍然全绿。本 change 自己的 UAT 也把「死线与消息同时到达」列为不可确定性复现的覆盖缺口 | 承诺在 `openspec/changes/agent-team-idle-reclaim/specs/subagent-delegation/spec.md:9`；实现 `src/mini_harness/loop/turn_loop.py:2041-2046`；判据 `tests/test_team_idle_reclaim.py:216-238`（`test_a_message_before_the_deadline_opens_a_new_turn`）；overclaim 在 `openspec/changes/agent-team-idle-reclaim/design.md:126`；缺口自述在 `openspec/changes/agent-team-idle-reclaim/tasks.md:40` | minor | 记账（二选一）：① 把 design §8 那一行改成「无判据，靠代码审阅与 UAT 观察」，与 UAT 的缺口清单同口径；② 补一条单元级判据直接调 `wait_team_message`，把死线钉在近零并让消息在死线之后第一个轮询前入队，断言取到消息而不是返回 `None` |
| A2 | **与 BL-05 的 host-api delta 字面冲突**：BL-05 写「每个成员 SHALL 走自己的取消路径以 `session/end(ABORTED)` 收尾」，本 change 的实测与规格是「`idle` 成员被取消时 `stop_reason` 仍是它最后一轮 `turn/end` 的词」（本判据里是 `MODEL_COMPLETED`），且本 delta 仍把这条路叫「取消路径」。两份 delta 归档后会同时进主规格 | BL-05：`openspec/changes/agent-team-cancel-propagation/specs/host-api/spec.md:5`、`:15`；本 change：`openspec/changes/agent-team-idle-reclaim/specs/subagent-delegation/spec.md:26-29`；实测与裁决在 `agent-team-idle-reclaim/design.md:111-118`（D-2） | minor | 记账：BL-05 那句把「成员」限定成「正在跑一轮的成员」（`idle` 成员没有可打断的轮，`ABORTED` 无从产生），或在本 delta 的 Scenario 里加一句「`idle` 成员不产生 `ABORTED`」。**不改实现**——实现与 D-2 的实测一致，且本 change 的判据已把「与 `team_stop` 对 `idle` 成员收尾逐字段同形」钉住 |

Spec 轴其余逐条核过：**ADDED「成员的空闲上限」** 四条 Scenario 全有判据——到点收尾（`tests/test_team_idle_reclaim.py:155-187`，含活条目摘除、额度归还、Lead 恰 1 条通知）、默认关闭（`:190-213`，10N 静默窗口 + 字节全等）、到点前有消息（`:216-238`）、取消优先且收尾唯一（`:271-321`，`N = 0.05` 与 `N = 5 s` 两场，`session/end` 恰一条）；**两条 MODIFIED** 与原规格逐句比对，只加「等待的上限由「成员的空闲上限」规定（默认 `0` = 关闭）」与把回收路径从三条改四条、并把 Scenario「空闲不随时间改变状态」的 WHEN 补上「没有配置空闲上限」这个前提——其余句子与既有 Scenario 一字未动，`session/start` 键集合（I7）、词表、`protocol` 都不受影响；**config-layering MODIFIED** 的「`[team]` 只接受 `enabled` / `budget` / `idle_timeout_seconds`」与 `_TEAM_KEYS`（`config/assembly.py:43`）逐词相符，`max_members` / `maxTokens` / `presets` 仍 `CONFIG_UNKNOWN_KEY` 有判据（`:340-349`），负数在会话开始前失败且不建日志（`:351-356`）；**与既有语义的冲突清单**（design §6）逐条核对无遗漏：预算熔断那条 `break` 在等待之前、取消「MUST NOT 等待」仍在取件之前判、读面十键与 `GET /sessions` 形状不变。

## 两轴结论

- **Standards**：改动面小、默认关闭、单一回收出口、零新词零新事件；B1 是取值域的一个空档（与既有 `[team.budget]` 同款），不影响行为正确性。
- **Spec**：两条 MODIFIED 改得克制（只动必要句），ADDED 的语义与实现逐点一致；A1 是判据牙口的自述与事实不符，A2 是跨 change 的措辞冲突（实现侧无需改）。按「无 blocker / major」判 `PASS`，三条 minor 记账，4.4 可勾。

## 复跑证据

- 判据绿：`UV_FROZEN=1 uv run --frozen pytest -q tests/test_team_idle_reclaim.py` → `9 passed in 5.16s`（2026-12-22，`106e193`）。只证明当前代码与既有判据绿，不证明真实端点或 UAT；全量读数见 tasks 4.2（`1687 passed / 29 skipped`、`TOTAL 94.36%`）。
- `UV_FROZEN=1 scripts/check-change.sh agent-team-idle-reclaim`：勾 4.4 之前红项只有 `tasks.md:35` 的 4.4；勾后 `归档检查通过：agent-team-idle-reclaim`（exit 0）。
