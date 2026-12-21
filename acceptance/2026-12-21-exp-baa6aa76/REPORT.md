# 独立验收报告：`exp/agent-team-0.1.5@baa6aa76`

**结论：ISSUES**（门禁该绿的地方全绿；规格门禁与发布门禁未齐，且有 1 条规格↔实现相反）

- 验收角色：测试工程师（独立上下文，未参与实现）
- 验收对象：`refs/heads/exp/agent-team-0.1.5` = `baa6aa76100e33d74922c7b9a68b7c19d12d1926`（2026-12-21 08:43:41 +0800，`merge: change/subagent-archive-sync-1.2-1.3 … 进 exp/agent-team-0.1.5`）
- 相对 `origin/main@dd454487`：243 commits ahead，722 files changed，+77262 / −2453
- 执行方式：只读浅克隆到 `/tmp/accept`（单分支 + 单独 fetch main），归档模拟在 `/tmp/archivesim` 的 `openspec/` 副本里做；**未改 /workspace 仓库代码、未 push、未 merge、未 force**
- 环境：Linux x86_64 / Python 3.13.5（项目 `>=3.12`，CI 用 3.12）/ uv 0.12.5 / node v22.23.4 / npm 10.9.9 / vitest 2.1.9 / @playwright/test 1.65.2（chromium-1255 已缓存）
- 证据目录：`logs/`（7 份原始日志：四道 + 覆盖率、openspec 分支/主规格对照、两次 Playwright、带 `UV_FROZEN` 的 vitest、归档模拟 transcript；附 `SHA256SUMS`）

---

## 1. 门禁实测

| # | 门禁 | 命令 | 退出码 | 结果 |
| --- | --- | --- | --- | --- |
| 1 | ruff format | `uv run --frozen ruff format --diff src tests` | 0 | `168 files already formatted` |
| 2 | ruff check | `uv run --frozen ruff check src tests` | 0 | `All checks passed!` |
| 3 | mypy --strict | `uv run --frozen mypy --strict src` | 0 | `Success: no issues found in 62 source files` |
| 4 | pytest 全量 | `coverage run -m pytest -q` | 0 | **1634 passed, 29 skipped** in 788.15s |
| 5 | 覆盖率地板 | `coverage report --fail-under=94.2` | 0 | **TOTAL 9183 stmts / 519 miss / 94.35%** |
| 6 | 壳 tsc | `npx tsc --noEmit` | 0 | 无输出 |
| 7 | 壳 vitest | `npx vitest run`（`UV_FROZEN=1`） | 0 | **84 files / 688 tests 全 passed** |
| 8 | Playwright 主套件 · 第 1 次 | `npx playwright test`（`UV_FROZEN=1`） | 0 | **69 passed (3.4m)** |
| 9 | Playwright 主套件 · 第 2 次 | 同上 | 0 | **69 passed (3.5m)**（两次计数与耗时一致，稳定） |

四道 Python 门禁 + 覆盖率地板 + 壳三道全部退出码 0；覆盖率 94.35% ≥ 94.2（`pyproject.toml` 的地板是 94，AGENTS.md 与任务书用的是 94.2，两个口径都过）。

### 1.1 环境漂移（必须记：AGENTS.md 的命令逐字不可跑）

在新环境里 **任何 `uv run`（不带 `--frozen`）都会失败**：

```
× No solution found when resolving dependencies for split (markers: python_full_version >= '3.15'):
╰─▶ Because aiohttp>=4.0.0a0 was yanked … and only the following versions are available:
        aiohttp<3.14.5 / aiohttp>=4.0.0a0
    … your project depends on aiohttp>=3.14.5 → requirements are unsatisfiable.
```

- 根因：`aiohttp 3.14.5` 已被 PyPI yank，而 `uv.lock` 里留着 `python_full_version >= '3.15'` 的分割；`uv run` 会重新解析 → 直接失败。`uv sync --frozen` / `UV_FROZEN=1` 可绕开（CI 就是这么做：`gates.yml` 用 `uv sync --frozen`，vitest 步骤显式设 `UV_FROZEN: "1"`）。
- 影响 1：壳 `tests/core/kernel-diff.test.ts` 内部 `execFileSync("uv", ["run", …])` **裸跑必红**——本机实测 `1 failed / 687 passed`；加 `UV_FROZEN=1` 后 `1 passed`，整包 `688 passed`。**这是环境问题，不是逻辑缺陷**，但会把本地门禁和 CI 结果拉出差异。
- 影响 2：任务书/AGENTS.md 列的 `uv run ruff …` 等命令在新环境里逐字复制会失败，需要补 `--frozen` 或 `UV_FROZEN=1`。属于**未消化的依赖漂移**（锁文件里钉着一个已被撤回的版本），不是本分支引入，但不修就会反复咬人。

---

## 2. `openspec validate --all --strict`

```console
$ npx -y @fission-ai/openspec@2.4.1 validate --all --strict
…
Totals: 19 passed, 30 failed (49 items)      # exit 1
```

**数字与文档声称的 19 passed / 30 failed 完全一致**（`docs/CURRENT.md`、`subagent-structured-receipt/tasks.md` 4.6 都写 19/30、49 items）。

对照组：把 `origin/main@dd454487` 的 `openspec/` 树单独取出跑同一条命令：

```
Totals: 7 passed, 27 failed (34 items)，0 条 [ERROR]
```

逐项比对失败集合：

| 口径 | 结果 |
| --- | --- |
| 分支失败 30 项 = main 既有 27 项 + **本分支新增 3 项** | `change/app-auto-update`、`change/interaction-summary-collapse`、`change/subagent-live-entry-shape` |
| 被修好的失败项 | **0 项**（27 条旧 warning 一条没消） |
| 含 `[ERROR]` 的项 | **2 项 / 3 条**（见下） |

**「失败是否既有 `>500 字符` 类」→ 不成立。** 30 项里 28 项确实只是 warning 类（`overview` 占位 13 处、`>500 characters` 108 处），但另有 3 条是 ERROR 级：

1. `change/interaction-summary-collapse`
   `✗ [ERROR] web-shell/spec.md: ADDED "交互容器与总标题" must include at least one scenario`
   —— ADDED 要求没有 Scenario，是纯规格缺陷（现行主规格没有这个 change，main 的 `changes/` 是空的，所以这是本分支带进来的）。
2. `change/subagent-live-entry-shape`（C-03）
   `✗ [ERROR] host-api/spec.md: MODIFIED "会话列表与状态" omits scenario(s) the current spec still has: "父日志正文含子 id 不算转发", "运行中子会话的 turns 是活的"`（delta 20 条 Scenario / 主规格 17 条，且新增 5 条主规格里没有的）
3. 同 change
   `✗ [ERROR] host-api/spec.md: MODIFIED "运行中子会话的活登记" omits … "运行中子会话的读面仍是九键"`

→ 因此「失败集合只少本 change 一行、无新增失败」这类**单步**结论在每一步都成立，但**分支整体**相对 main 是「新增 3 项失败，其中 2 项含 ERROR」，`validate --all --strict` 全绿这个发布门禁**不可达**。

---

## 3. 归档口径：1.1 / 1.2 / 1.3（PASS）

做法：`cp -a` 分支的 `openspec/` 到 `/tmp/archivesim`（源树不动），按 1.1 → 1.2 → 1.3 顺序跑 `archive --yes`，每次前后对两份主规格取 sha256。

```console
=== archive subagent-live-registration ===
Totals: + 0, ~ 0, - 0, → 0
Specs already in sync; no files changed.
Change 'subagent-live-registration' archived as '2026-12-21-subagent-live-registration'.   EXIT=0
=== archive subagent-live-visibility ===
Warning: 2 incomplete task(s) found. Continuing due to --yes flag.
Totals: + 0, ~ 0, - 0, → 0
Specs already in sync; no files changed.                                                  EXIT=0
=== archive subagent-structured-receipt ===
Warning: 1 incomplete task(s) found. Continuing due to --yes flag.
Totals: + 0, ~ 0, - 0, → 0
Specs already in sync; no files changed.                                                  EXIT=0
```

| 检查 | 结果 |
| --- | --- |
| 三次归档是否报 already in sync | **是**，三次都是 `Specs already in sync; no files changed.` |
| 主规格是否回滚 | **否**。`specs/host-api/spec.md` = `23f7852a87e4…`、`specs/subagent-delegation/spec.md` = `15061fefc831…`，三次前后一字不变 |
| 1.2 / 1.3 的未完成任务 | 1.2 有 2 个、1.3 有 1 个未勾（与「1.2 真实端点 BLOCKED」「1.3 `PROVIDER_ERROR` 未验证」的记录一致，不是隐瞒） |
| 三个 change 自身 `validate --strict` | 全部 ✓（在 19 passed 里） |

**结论：1.1 / 1.2 / 1.3 的 delta 与主规格一致，归档幂等，主规格不回滚。PASS。**

### 3.1 对照：C-03 的 delta 归档会被拒（实测）

同一只读副本里接着对 `subagent-live-entry-shape`（C-03）跑归档：

```console
$ npx -y @fission-ai/openspec@2.4.1 archive subagent-live-entry-shape --yes
host-api MODIFIED failed for header "### Requirement: 会话列表与状态" - current spec contains scenario(s)
not present in the modified block: "父日志正文含子 id 不算转发", "运行中子会话的 turns 是活的".
The modified block has 20 scenarios; the current spec has 17 scenarios. It adds 5 scenarios not in the
current spec: "收尾后标题与 parent_tool_call_id 逐字不变", "根会话的 parent_tool_call_id 是 null",
"只读九键的旧客户端仍能渲染" and 2 more. Refresh the change spec before archiving to avoid dropping scenarios.
Aborted. No files were changed.        EXIT=1
--- hashes after ---
23f7852a87e4378f   (host-api/spec.md，与归档前相同)
```

→ **失败是安全的（拒写、不回滚）**，但 C-03 在 rebase delta 之前无法归档；这同时说明它「漏掉的两条 Scenario 正是 1.2 sync 进去的」，即 delta 基线早于 1.2。

---

## 4. 证据链抽查（记录 ↔ 代码）

| 抽查项 | 记录 | 代码 | 判定 |
| --- | --- | --- | --- |
| **C-03 十键** | `tasks.md` 1.1–3.1 全 `[x]`；delta 写十键 | `session/host.py:201-230` `_session_entry` 返回十键（含 `parent_tool_call_id`）；四个调用点同源：启动扫描 `:257`、`ChildEntry.view` `:330`、`register_child_session` `:578`、`HostSession.view` `:1031`；`HostSession.view` 就是 `GET /sessions` / `GET /sessions/{id}` 的那条（`:1024-1043`） | **代码 ✓ / 记录 ✓，但与主规格相反 → ISSUE-1** |
| **C-03 与主规格** | `docs/agent-team/README.md:24` 自述「C-03 … 主规格尚未 sync」 | `openspec/specs/host-api/spec.md:291` 仍写「`GET /sessions` 与 `GET /sessions/{id}` **MUST NOT 返回该字段**、MUST NOT 因此新增键（读面仍是九键）」，`:305` 还有 Scenario「运行中子会话的读面仍是九键」 | **矛盾成立**（见下「ISSUE-1」） |
| **C-06 三态** | spec delta `team-member-surface/specs/subagent-delegation/spec.md` 三条 Scenario（running / idle / ended），MUST NOT 新造状态词 | `host.py:88-91` `SessionStatus = idle\|running\|ended`；`derive_member_status`（`:345-363`）对成员只产 `idle`/`running`（`ended` 由列表条目给出）；`roster_of`（`:379-400`）只读投影、不写记录 | **一致 ✓** |
| **C-06 `MAX_MEMBERS` 8** | spec：「SHALL 是 `MAX_ACTIVE_SUBAGENTS`（默认 8）的同一个额度，MUST NOT 另抄常量；第 9 个 SHALL 返回 `ACTIVATION_LIMIT_REACHED`」 | `session/delegation.py:17-20` `MAX_ACTIVE_SUBAGENTS = 8`；`MAX_MEMBERS = MAX_ACTIVE_SUBAGENTS`（引用，非另抄）；`tests/test_subagent.py:1785` 断言 `MAX_MEMBERS == MAX_ACTIVE_SUBAGENTS == 8`，`:833` 断言 `ACTIVATION_LIMIT_REACHED` | **一致 ✓** |
| **C-07 Team 工具 opt-in 默认关** | `[team] enabled` 缺省 false（D2） | `config/assembly.py:229-241` `build_team_enabled` 缺省 `False`，非布尔即配置失败；`session/host.py:1223` 只有 `env.settings.team_enabled` 为真才 `with_team(...)`；`tools/subagent.py:208` 无 channel 时 `CAPABILITY_TEAM` 为空集；测试 `test_team_messaging.py:544 / 906 / 922` | **一致 ✓** |
| **C-08 `TEAM_BUDGET_EXCEEDED`** | D11 + spec delta | `loop/turn_loop.py:105` 词表、`:1806-1835` 步末记账且预算优先于 `MAX_STEPS` 与模型收尾；`cli/main.py:98,109,1259` 退出码 6；`shell/src/core/groups.ts:195`「团队预算超限」、`shell/src/core/notify.ts:43`「本轮已停止：团队预算超限」；测试 `notify.test.ts:145`、`groups.test.ts:186` | **一致 ✓** |
| **C-08 壳失败态** | 同上 | 壳对 8 个 `stop_reason` 各有文案，预算词不落 `已完成` 兜底 | **一致 ✓** |
| **C-09 17 行 dsh 对齐表** | `agent-team-dsh-parity-review.md:9-15` 汇总 6 / 6 / 5 = **17** | 明细在 `subagent-live-registration-dsh-review.md` 第 31–62 行，实测恰 **17 行**（`71-1…6`、`72-1…5`、`73-1…3`、`2-1…3`） | **行数与汇总一致 ✓** |
| **C-09 抽样判定** | `71-3` aligned（Team 默认关）、`72-1` aligned（`user/message`）、`72-3` aligned（不新增 `message/*`）、`73-2` deferred（无任务实体）、`2-1` simplified（扁平 roster）、`2-2` simplified（轮边界投递） | 默认 `false` ✓；`AgentMessage.source()` 写 `{"kind": "agent", …}`、轮首落 `user/message` ✓；`src` 无 `task_board`/`TeamTask` 实体 ✓；`roster_of` 扁平派生 ✓ | **抽样一致 ✓**（DSH 上游一手资料未联网复核，按记录采信） |

---

## 5. 仍不满足发布门禁的项

| # | 缺口 | 证据 | 性质 |
| --- | --- | --- | --- |
| G1 | **三端 `gates` 无任何证据** | `.github/workflows/gates.yml` 只在 `push: [main, integration/**]`、PR、`workflow_dispatch` 触发；`exp/**` 推送不触发；分支无 PR；本机 `gh auth status` = 未登录 | 未验证（不是红）——发布门禁要求 `gates (ubuntu/windows/macos-latest)` 全绿 |
| G2 | **1.2 真实端点 BLOCKED** | `docs/verification/subagent-live-visibility-real-endpoint.md` **文件不存在**；`subagent-live-visibility/tasks.md` 4.1 / 4.2 未勾；U3「`turns` 单调增长」记「未验证（场次缺口）」 | 完成判据「真实那一半」缺失 → 不可归档 |
| G3 | **1.3 `PROVIDER_ERROR` 未验证** | `subagent-structured-receipt-real-endpoint.md:3,42-46,60-61`：R1/R3 与 `invalid_args`/`MAX_STEPS`/`APPROVAL_UNAVAILABLE` 已实测，`PROVIDER_ERROR` 需故障注入、**未验证** | 同上；change 自述「不具归档条件」 |
| G4 | **`openspec validate --all --strict` 红** | 19 passed / 30 failed；其中 2 个 item、3 条 `[ERROR]`（§2） | 发布门禁「全绿才进 main」不满足 |
| G5 | **主规格与实现相反（ISSUE-1）** | 主规格九键 + `MUST NOT 返回`（`host-api/spec.md:291,305`）vs 代码十键（`host.py:201-230,1024-1043`）；C-03 delta 已与 1.2 sync 后的主规格错位，直接 `archive` 会被校验拒绝 | 需先 rebase C-03 的 delta 再 sync；在此之前按主规格写的新测试必然红 |
| G6 | **15 个 change 未归档** | `openspec/changes/` 下 15 个（`agent-team-policy-and-roster`、`harness-feedback-loop`、`shell-agent-team-mvp`、`team-model-tiering` 为 0/N；其余 11 个部分完成） | 触发流程「工作区脏或未归档 change 使合并范围不明」的停止条件 |
| G7 | **UAT 独立判决覆盖不全** | C-09 §4 自述：1.1 的复核与 dsh-review 由实现者同一上下文重建，「独立验收人审」仍缺；1.2 的 U2/U3/U4/U6 按同一轮 `u1-u5.json` 回填，判决栏注明「非该场单独委派判决」 | 完成判据「UAT 那一半」部分成立 |
| G8 | **依赖不可复现（环境）** | `aiohttp>=3.14.5` 被 yank + 锁内 `>=3.15` 分割 → 裸 `uv run` 全部失败；壳 `kernel-diff` 测试裸跑必红（CI 用 `UV_FROZEN=1` 规避） | 本分支未引入，但会让本地门禁与 CI 分叉；建议另开 change 换掉被撤回的钉版 |

---

## 6. 复现命令

```bash
# 只读副本
git clone --single-branch -b exp/agent-team-0.1.5 https://github.com/vincento666/mini-harness.git /tmp/accept
cd /tmp/accept && git fetch origin main:refs/remotes/origin/main
uv sync --frozen && (cd shell && npm ci)

# 四道 + 覆盖率（uv run 必须带 --frozen，见 §1.1）
uv run --frozen ruff format --diff src tests
uv run --frozen ruff check src tests
uv run --frozen mypy --strict src
uv run --frozen coverage erase
uv run --frozen coverage run -m pytest -q
uv run --frozen coverage combine
uv run --frozen coverage report --fail-under=94.2 --show-missing

# 壳
cd shell && npx tsc --noEmit
UV_FROZEN=1 npx vitest run
UV_FROZEN=1 npx playwright test          # 主套件，连跑两次

# 规格
cd /tmp/accept && npx -y @fission-ai/openspec@2.4.1 validate --all --strict

# 归档模拟（只读副本，源树不动）
mkdir -p /tmp/archivesim && cp -a /tmp/accept/openspec /tmp/archivesim/
cd /tmp/archivesim
for c in subagent-live-registration subagent-live-visibility subagent-structured-receipt; do
  npx -y @fission-ai/openspec@2.4.1 archive "$c" --yes
  sha256sum openspec/specs/host-api/spec.md openspec/specs/subagent-delegation/spec.md
done
```

---

## 7. 判决

| 维度 | 判决 | 依据 |
| --- | --- | --- |
| mock 那一半（四道 + 覆盖率地板 + 壳三道） | **PASS** | 9 项全部退出码 0；覆盖率 94.35% |
| 归档口径（1.1 / 1.2 / 1.3） | **PASS** | 三次 `already in sync`、两份主规格 sha256 不变 |
| 证据链（C-03 / C-06 / C-07 / C-08 / C-09） | **ISSUES** | C-06 / C-07 / C-08 / C-09 记录与代码一致；C-03 代码与记录一致，但**主规格与之相反** |
| 规格门禁 | **ISSUES** | 19/30 数字对得上，但失败不是「仅 >500 字」：新增 3 项失败、2 项含 ERROR，`--all --strict` 全绿不可达 |
| 发布门禁 | **ISSUES** | G1–G8 未齐（三端 CI 无证据、1.2 真实端点 BLOCKED、1.3 `PROVIDER_ERROR` 未验证、15 change 未归档、UAT 独立判决覆盖不全、依赖钉版被撤回） |

**总判决：ISSUES**——不判 BLOCKED，因为每个缺口都有明确修复路径、产物可复现、代码门禁与归档口径经实测成立；但**当前状态不可合入 main、不可发布**。

建议修复顺序：
1. C-03 的 delta 按 1.2 sync 后的主规格 rebase（补回被漏掉的两条 Scenario、改掉「九键/MUST NOT 返回」），然后 sync 进主规格 → 同时消掉 G4 的 2 条 ERROR 与 G5；
2. `interaction-summary-collapse` 的 ADDED 要求补一条 Scenario → 消掉 G4 剩下 1 条 ERROR；
3. 补 1.2 真实端点（要 key）与 1.3 的 `PROVIDER_ERROR` 故障注入 → 解 G2 / G3；
4. 开 PR 跑三端 `gates` → 解 G1；
5. 另开 change 处理 `aiohttp` 被撤回的钉版 → 解 G8。
