# subagent-live-registration 代码审查（两轴）

**日期**：2026-12-20（重建稿）。**按 `cc714f1` 重核**：2026-12-21（C-09）。**范围**：`edba530` 上 1.1 的实现与既有验收记录（`session/delegation.py`、`session/host.py`、`tools/subagent.py`、`cli/host.py`、`tests/test_subagent.py`、`tests/test_cli_subagent.py`、`design.md`、`mutation.md`）。**重建说明**：原提交 `17ab62b` 在本 sandbox 已丢失，本文件从 `edba530` 重建，不冒充原提交；原审查结论按同一范围重新落盘。

**裁决**：`PASS WITH FINDINGS`。四条 finding 均不改变 1.1 的运行时行为；两条是设计 / 规格文字与判据缺口，两条是命名与派生字段的一致性。

## Standards

| # | 发现 | 证据 | 严重度 | 处置 |
| --- | --- | --- | --- | --- |
| C1 | 运行中条目的 `created_at` 与收尾后的 `created_at` 来自两个不同事实源，同一个 `session_id` 会漂移 | `src/mini_harness/session/host.py:300` 用 `datetime.now(UTC).isoformat()`；`:324` 用 `records[0].ts`（子日志首条记录时间）。`tests/test_cli_subagent.py:405` 的九键判据只断键集合，未断值稳定 | minor | 记账：`created_at` 在 `running → ended` 期间可能从登记时刻切到日志起始时刻；若后续 UI 依赖该字段排序，需在 1.2 统一口径并补「同一 id 两次读取值相等」的判据 |
| C2 | 新函数的 docstring 仍引用 `M12 design D7`，与本次 1.1 的 change 编号不一致 | `src/mini_harness/session/host.py:288`、`:311` 的 docstring 均写「M12 design D7」 | minor | 记账：注释不改变行为；下次触碰这两个函数时改成 `subagent-live-registration design D7`，避免下一位读者把 1.1 当成 M12 |

## Spec

| # | 发现 | 证据 | 严重度 | 处置 |
| --- | --- | --- | --- | --- |
| S1 | design 的因果句「放在 `create_task` 之后会漏掉窗口」被变异 M1 证伪：M1 把回调挪到 `create_task` 之后仍存活，被判 dud | `openspec/changes/subagent-live-registration/design.md:75` 写「放在之后会漏掉『子会话已经开始但回调还没跑』的窗口」；`docs/verification/subagent-live-registration-mutation.md` 的 M1 记录「单事件循环里 `create_task` 与紧随的回调之间没有 await 点，子会话不可能先跑；语义等价」；M1b 把登记推迟到 `finally` 才被杀死 | major（文档因果句） | 记账：代码的「先登记后起跑」仍成立，但 design 的理由句不成立；归档前应把该句改成「登记必须在子日志写出 `session/start` 之前，且与 `create_task` 之间不得插入 await」或直接引用 M1/M1b 的结论。1.1 的判据不受影响 |
| S2 | 「重启后不伪造运行中」只有实现事实（`children` 只在进程内存、`_scan_session_index` 只索引尾部闭合日志），没有一条直接判据 | `src/mini_harness/session/host.py:760` 的 `children` 是内存字典；`:219` 的 `_scan_session_index` 只收尾部闭合的日志；`tests/test_cli_host.py:2816` 只断「重启后列出 ended 会话」，`tests/test_cli_subagent.py` 没有「子会话运行中硬杀宿主 → 重启 → 断言不出现 `running`」的用例 | minor | 记账：ADR-0071 的 R-1 已把「硬杀后不可见」写成已知代价；若要把它变成判据，需新增「运行中子会话 + 宿主 kill + 重启 + `GET /sessions` 无该 id / 无 `running`」的黑盒测试。当前不阻塞 1.1，但归档证据不能声称这条已被判据覆盖 |

## 两轴结论

- **Standards**：命名、错误处理、回调成对性、`suppress(Exception)` 口径与既有 `on_child_finished` 一致；`ruff` / `mypy --strict` 未在本轮重跑，代码审查只针对可读性与一致性。两条 minor 都是记账项，不要求改实现。
- **Spec**：十项对照与 verification-contract 的判据映射完整；S1 是 design 文字与变异结论冲突，S2 是判据缺口。两条都不推翻 1.1 的行为，但 S1 必须改文字、S2 必须在归档说明里保留为缺口，不能写成「已覆盖」。
- **复跑证据**：`uv run --frozen pytest -q tests/test_subagent.py tests/test_cli_subagent.py` → `57 passed in 21.12s`（本重建环境，2026-12-20）。该结果只证明当前代码与既有判据绿，不证明真实端点或 UAT。

## 按 `cc714f1` 重核（2026-12-21）

四条 finding 全部仍成立，只有引用位置与一处判据口径变化：

| # | 重核结论 | `cc714f1` 上的位置 |
| --- | --- | --- |
| C1 | 仍成立：`started_at()` 在子日志写出首条记录后把 `created_at` 换成 `records[0].ts`，`register_child_started` 用 `datetime.now(UTC)`，两个来源仍在 | `src/mini_harness/session/host.py:288-294`（原稿 `:324`）、`:332`（原稿 `:300`） |
| C2 | 仍成立：两处 docstring 仍写 `M12 design D7` | `src/mini_harness/session/host.py:319`、`:357` |
| S1 | 仍成立：design 的因果句未改 | `openspec/changes/subagent-live-registration/design.md:75` |
| S2 | 仍成立：`children` 是内存字典、`_scan_session_index` 只收尾部闭合日志，且 `tests/` 里没有「运行中子会话 + 宿主硬杀 + 重启 + 断言不出现 `running`」的用例 | `src/mini_harness/session/host.py:806`（原稿 `:760`）、`:219`；`tests/cli_blackbox.py:390` 的 `kill()` 是夹具清理，不是重启判据 |

**新增一条口径变化（不影响上述结论）**：1.2 的 `62aa933` 把运行中 `turns` 从常量 `0` 改成 `live_turns()` 现算（`host.py:276-282`），所以「`turns == 0`」不再是当前基线的行为；1.1 的九键判据改为「两处同值且是合法轮数」，在 1.2 的 tasks 里记账。C1 的 `created_at` 漂移与这条无关。

**复跑证据（2026-12-21，本基线）**：`uv run --frozen pytest -q tests/test_subagent.py tests/test_cli_subagent.py` → `80 passed in 56.93s`。只证明当前代码与既有判据绿，不证明真实端点或 UAT；真实端点另见 `docs/verification/subagent-live-registration-real-endpoint.md`。

**在 `exp/agent-team-0.1.5@6ad2b75` 上的行号差异**（结论不变，引用仍以 `cc714f1` 为准）：`live_turns()` 在 `host.py:306`、`started_at()` 在 `:315`、两处 `M12 design D7` docstring 在 `:507` / `:562`、`_scan_session_index` 在 `:237`、活登记表 `state.children` 在 `:382` 起；该分支已含 C-07 的消息实现，行号整体下移。

## 结论

`PASS WITH FINDINGS`：无阻塞代码缺陷；四条 finding 按上表记账。1.1 的运行时行为、九键读面、成对回调与配额语义均未被这四条推翻；归档前需处理 S1 的 design 文字，并把 S2 保留为未覆盖缺口。
