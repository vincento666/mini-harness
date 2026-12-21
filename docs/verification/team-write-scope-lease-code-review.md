# team-write-scope-lease 代码审查（两轴）

**日期**：2026-12-22。**范围**：`git diff 7df16aa..7cf9069`（本 change 的 `src` / `tests` / spec delta / design / ADR-0076 / 验收记录）。**基线**：`exp/agent-team-0.1.5@7b8e3eb`（本 change 已合入 exp；行号按 `7b8e3eb` 读）。两轴：Standards 与 Spec，口径照 `docs/process/devops-loop.md` §4。

**审查者**：独立验收会话（测试工程师 Agent，非实现者）。**未起独立子代理**，属同上下文自审，按 devops-loop §4.6 标注「未隔离」——隔离的是「实现者 / 判决者」这一条，不是「另起一个模型」。

**裁决**：`ISSUES`（1 条 major、4 条 minor）。W1 是已合入规格里的 MUST 级缺陷，行为可复现，**4.4 因此不勾选**，待修复后重审。

## Standards

| # | 发现 | 证据 | 严重度 | 处置 |
| --- | --- | --- | --- | --- |
| W3 | `stages("execute")` 落在 `try/finally` 之外：取租之后、`try` 之前的任何抛异常都会漏租，租约要等 `LEASE_HOLD_SECONDS`（60 s）到期才失效 | `src/mini_harness/tools/dispatch.py:220`（`stages("execute")`）、`:221`（`try`）、`:262-265`（`finally` 释放）。`on_stage` 是调用方注入的观测钩子；它抛异常时 `definition.run` 从未执行，`finally` 也不会跑 | minor | 记账：把 `stages("execute")` 挪进 `try`，或把 `finally` 的 `try` 起点提到 `:220` 之前。当前只在观测钩子自身故障时可达，不阻塞 4.4 以外的判据 |

Standards 轴逐项核过、判为无问题：**命名**（`WriteLease` / `WriteLeaseTable` / `LeaseConflict` 与既有 `DelegationState` 同族，未混用「锁 / fence」）；**依赖方向**（`tools/dispatch.py` 只多引 `fences.path_key`，`fences.py` 对 `WriteLeaseTable` 走 `TYPE_CHECKING` 断环，`session/delegation.py` 不依赖 `tools`）；**常量与可配置性**（两个上限是模块常量，未开 CLI / 配置，`design.md:63-70` 写明理由）；**注释纪律**（`dispatch.py:191`、`:263`、`delegation.py:62-70`、`:80-84` 都解释 why）；**词表与事件**（`ToolOutcome` / `FenceCode` / 事件类型零新增，`fences/spec.md:7` 把「同一个 `DENIED_BY_FENCE` 两个来源」写进规格）；**范围**（`loop/`、`tools/file_tools.py`、`tools/registry.py` 零改动，tasks 4.3 用基线提交比证明）。重入分支（`delegation.py:81-83` 同一 owner 直接获准）在 `write` / `edit` 上是 `concurrency="exclusive"`（`tools/file_tools.py:289`、`:297`），同会话不会并发两次，故「先完成者撤掉后者仍在用的租约」这条路径当前不可达，不作为发现。

## Spec

| # | 发现 | 证据 | 严重度 | 处置 |
| --- | --- | --- | --- | --- |
| W1 | **批准过的写撞上租约冲突时，`approval/request` 没有配对的 `approval/response`**：冲突返回只构造了 `ToolResult`，把已经拿到的 `approval` 丢了。会话继续正常收尾（非 `ABORTED`），因此违反 `event-log` 的 MUST「每条 `approval/request` MUST 有且只有一条配对的 `approval/response`」 | `src/mini_harness/tools/dispatch.py:205-218`（`return finished(DispatchOutcome(ToolResult(...)))`，无 `approval=approval`）；对照同一函数里 `:226-231`、`:242-248`、`:252-261` 三条失败路径都带 `approval=approval`。`approval/request` 在提问前由 `ask_logged` 落盘（`src/mini_harness/loop/turn_loop.py:478-480`），`approval/response` 只在 `dispatched.approval is not None` 时写（`:522-533`）。规格 `openspec/specs/event-log/spec.md:97` | **major** | **必须修**：冲突返回补 `approval=approval`（与其它失败路径同形）；补一条判据「`approval="ask"` + 批准 + 租约冲突 → 日志里 request / response 各一条且 `outcome=DENIED_BY_FENCE`」。可达路径不是理论：宿主同进程多会话 + `approval=ask` 由人批准（BL-01 的存在理由就是宿主多会话），单会话 CLI 不可达所以现有判据全绿也照样漏 |
| W2 | 「取消也释放」这条 Scenario 的判据写的是**另一个路径**，杀不死「取消路径不释放租约」的变异 | `tests/test_write_scope_lease.py:146-163`：被取消的写是 `a.md`（`:156`），随后的验证写的是 `b.md`（`:160`），于是 `a.md` 上的租约是否释放根本没被观察。与 `openspec/changes/team-write-scope-lease/tasks.md:16` 写的「取消一次在飞的写后**同路径**可写」也不一致 | minor | 记账：把 `:160` 改成写 `a.md`（并给 `reads=` 或先建文件），先确认「取消不释放」的变异下它变红。行为本身是对的，缺的是牙 |
| W4 | 规格写「请求者是持有者的**祖先**」，实现只认**直接父**（`lease.parent == owner`）；`design.md:59` 记了 `MAX_DEPTH = 1` 的前提，但 spec delta 没写，读规格的人会以为祖父也抢占 | `openspec/changes/team-write-scope-lease/specs/write-scope-lease/spec.md:76`；`src/mini_harness/session/delegation.py:84-88`；`openspec/changes/team-write-scope-lease/design.md:59` | minor | 记账：要么在 Scenario 里点明「深度上限 1，祖先即直接父」，要么把 Requirement 的措辞收成「父」。当前深度确实只 1，行为不受影响 |
| W5 | 两个 Scenario 没有直接判据：「无会话运行时的派发不取租」（`spec.md:17-20`）与「bash 不取租」（`spec.md:107-110`） | 全量套件里大量 `dispatch_context(workspace)`（`session=None`）的派发会间接踩到第一条，但没有一条用例点名断言；`bash` 一条只靠 `design.md:101` 的「`target_path()` 为 `None` 所以跳过」声明，`tests/` 里搜不到 bash 与租约同场的用例 | minor | 记账：第一条可补一行黑盒式断言（`session=None` 的 `write` 仍 `OK`）；第二条是已声明缺口，若不想补判据，应在 `tasks.md` 5.x 的缺口清单里点名，而不是留在 Scenario 里看起来已被覆盖 |

Spec 轴其余逐条核过：**取租时点**（围栏 + approval 之后、`definition.run` 之前，`dispatch.py:191-204`）与 **判据复用**（`mutates = definition.mutates and args.mutates()`，`dispatch.py:108`；`path_key`，`tools/fences.py:147-162`）通过；**键与粒度**（realpath + 大小写折叠，`a.md` 与 `./sub/../a.md` 同锁）有两向判据；**释放**（`finally`，覆盖正常 / 结果词 / `OSError` / 取消）有三条判据，其中取消那条见 W2；**冲突是结果词**（`fence_code` 保持 `None` → `turn_loop.py:564`、`:592` 不写 `error/fence`、不置 `FENCE_DENIED`）有判据，`stop_reason` 与后续调用照发都钉住；**树内共享与抢占**（父抢子 / 子不抢父 / 兄弟只等待 / 宿主两根会话 / 不同工作区不牵连）五条判据齐；**不扩词表与事件**（`error/fence` 零条、事件类型都在词表内）通过；**过期兜底**（`delegation.py:76-80` 接管 + `tests/test_write_scope_lease.py:375-421` 两条判据，含「等待者不睡满上限」）通过。

## 两轴结论

- **Standards**：实现克制、边界清楚，唯一结构性问题 W3（`finally` 覆盖面）是可达性很窄的健壮性欠账。
- **Spec**：W1 是**已合入规格的 MUST 被违反**，且是「现有判据全绿也发现不了」的那一类；W2 让最关键的一条释放判据失去牙；W4 / W5 是规格与判据的口径漂移。W1 不修，本 change 的 4.4 不能勾，归档与进 `main` 都不能走。

## 复跑证据

- 判据绿：`UV_FROZEN=1 uv run --frozen pytest -q tests/test_write_scope_lease.py` → 与另两支合跑 `27 passed in 24.84s`（2026-12-22，本基线）。只证明当前代码与既有判据绿，不证明真实端点或 UAT。
- W1 复现（一次性脚本，不入库）：两个会话共享一张表、`approval="ask"` + 批准 gate、另一会话先持 `a.md` 租约 → `stop_reason = MODEL_COMPLETED`、`approval 事件 = ['approval/request']`、`tool/result = [('c1','DENIED_BY_FENCE')]`、`error/fence 条数 = 0`、`request 条数 = 1 / response 条数 = 0`。
- 门禁：`UV_FROZEN=1 scripts/check-change.sh team-write-scope-lease` 仍红，红项**不止 4.4**——另缺 `docs/verification/team-write-scope-lease-mutation.md`、UAT 表无判决、`tasks.md` 的 0.1 / 5.1 / 5.2 / 5.3 / 5.4 未勾。那些不在本次 4.4 的补写范围内，也不得代填。

## 第二轮复查（2026-12-22，`change/team-write-scope-lease-impl@00e1015`）

**范围**：`git diff 7b8e3eb..00e1015`（五个返修提交 `327e7a6` / `97d9bef` / `76277bc` / `f138fca` / `00e1015`：`dispatch.py` +5/−2、`tests/test_write_scope_lease.py` +143、`specs/write-scope-lease/spec.md` 4 行、两份新验收记录）。**只核两件事**：W1–W5 是否真解决、新增 5.1/5.3/5.4 文档是否自洽。同一审查者（独立验收会话，非实现者，未隔离）。

**裁决**：`PASS`（W1–W5 五条全部关闭）。三条 minor 记账；另有一条**归档阻断**不属于两轴（5.2 的 UAT 判决未落进本分支的文件）。

### W1–W5 逐条

| # | 上轮问题 | 现在的状态 | 证据 | 判据有牙的方式 |
| --- | --- | --- | --- | --- |
| W1 | 冲突返回丢了 `approval` → `approval/request` 无配对 `approval/response`（违反 `event-log` 的 MUST） | **已修**：冲突的 `DispatchOutcome` 补 `approval=approval` | `src/mini_harness/tools/dispatch.py:217`（`approval=approval` 紧随 `ToolResult` 之后） | 新判据 `test_an_approved_write_blocked_by_a_lease_still_gets_its_response`（`tests/test_write_scope_lease.py:456-497`）同时断 `len(requests)==1`、`len(responses)==1`、两者 `tool_call_id` 相同、`decision=="APPROVED"`、`outcome=="DENIED_BY_FENCE"`、无 `error/fence`。M1 把 `approval=approval` 删掉 → 该判据红（`-mutation.md` M1：`1 failed`，`approval/response` 0 条） |
| W2 | 「取消也释放」的判据写的是 `b.md`，杀不死「取消路径不释放」 | **已修**：改成同路径 `a.md` | `tests/test_write_scope_lease.py:166`（`after = await _write(second, "a.md", …)`） | 若取消路径不释放，第二次写会等到 `LEASE_WAIT_SECONDS`（0.05）后被拒 → 断言 `OK` 红。M2 把 `release` 变 no-op → 该判据红 |
| W3 | `stages("execute")` 在 `try` 外，观测钩子抛异常会漏租 | **已修**：`stages("execute")` 移进 `try` 首句 | `src/mini_harness/tools/dispatch.py:221-222`（`try:` → `stages("execute")`） | 新判据 `test_a_raising_stage_observer_still_releases_the_lease`（`:500-524`）用 `on_stage` 在 `execute` 抛 `RuntimeError`，随后另一会话写同路径必须 `OK`；旧写法下异常在 `try` 之前抛出，租约留到 60 s 过期 → 第二次写被拒 → 红 |
| W4 | 规格写「祖先」，实现只认直接父 | **已修**：Requirement 与正文都改成「直接父会话 / 直接子会话」，并写明 `MAX_DEPTH = 1` 下不存在更远的祖先 | `openspec/changes/team-write-scope-lease/specs/write-scope-lease/spec.md:74-76` | 规格与实现现在同口径（`session/delegation.py` 的 `lease.parent == owner` 就是直接父）；`test_a_descendant_does_not_preempt_an_ancestor` 仍钉「子不抢占父」 |
| W5 | 「无会话不取租」「bash 不取租」两个 Scenario 没有判据 | **已修**：各补一条 | `tests/test_write_scope_lease.py:527-545`（`dispatch_context(tmp_path)` 带一张有主的表、`session=None`，写入仍 `OK`）、`:548-571`（`bash` 执行段快照里只有预持的 `a.md`，没有工作区根键） | M4（条件去掉 `context.session is not None`）→ 第一条红（`DENIED_BY_FENCE != OK`）；M5（`raw_target = args.target_path() or "."`）→ 第二条红（快照多出根键）。两条都不是「绿了就算」的空断言 |

### 新增 5.1 / 5.3 / 5.4 文档自洽性

- **5.1 真实端点**（`-real-endpoint.md`）：端点 / 模型 / 密钥变量 / 代理 / 证据路径齐全，`tool/result` 原文两段（拒绝与成功）与耗时都记了；**诚实降格**——写明「两个真成员的毫秒级写窗口无法在真实端点稳定重叠」，改用「按成员 B 的 `session_id` 预持租约 + 成员 A 的真模型 `write`」，并在文末「未验证项」点名并发语义由 seam ② 的注入延迟判据覆盖。**自洽，无 overclaim**；但 5.1 任务文字的字面场景（两个子成员并发改同一文件）确实没跑，5.1 的框不宜按字面勾。注：文中的提交号 `76277bc` 是写该记录时的 HEAD，早于 `f138fca`/`00e1015` 两个纯文档提交。
- **5.3 变异**（`-mutation.md`）：10 个变异，每个都带「改法（文件:符号）+ 变红的判据 + 变异期读数」，M2 的 `1 failed, 1 passed` 与「同会话重写因 owner 匹配不受影响」对得上；还原后 `84 passed in 11.04s` 的配对读数也在。**内部自洽、无存活变异**成立。**但与 tasks 5.3 点名的八个对不上**：见 N1。
- **5.4 Learning Gate**：`NO-PROMOTION` 的四条理由分别落在「可执行已有执行器（M1/M4/M5/M10）」「判断类与 Active L-181/L-182 同族」「收件箱 15/15 已到顶」「一次性 = 真实端点的模型名与 `--proxy`」上，与 `docs/lessons.md` 的预算口径一致，**自洽**。

### 本轮新发现（都是 minor，不改变 PASS）

| # | 发现 | 证据 | 严重度 | 处置 |
| --- | --- | --- | --- | --- |
| N1 | 5.3 的变异清单没覆盖 tasks 5.3 点名的三个：「释放别人的租约」「后代抢占祖先」「无界等待」；现有的 10 个是另一套自选组合（M6 一条同时盖住「写 `error/fence`」与「终止回合」） | tasks：`openspec/changes/team-write-scope-lease/tasks.md:43`；记录：`docs/verification/team-write-scope-lease-mutation.md:28-39`。行为本身有判据（`test_releasing_someone_elses_lease_does_not_release_it`、`test_a_descendant_does_not_preempt_an_ancestor`、`test_a_conflict_is_a_result_word_and_the_turn_continues` 都在），缺的是**变异证据** | minor（挡 5.3 的勾，不挡 4.4） | 记账：补三个变异（`release` 的 `owner == owner` → `True`；`lease.parent == owner` → 让后代也抢占；去掉分片等待的 `remaining <= 0` 出口），或把 tasks 5.3 的清单改成实际跑的那 10 个（改判据要人裁） |
| N2 | `test_bash_does_not_take_a_lease` 钉的是 `table._leases` 私有属性，与本文件开头「不钉 `WriteLeaseTable` 的私有返回值」的纪律相反 | `tests/test_write_scope_lease.py:560`（`seen.append(set(table._leases))`）与 `:3-4` 的模块 docstring | minor | 记账：换成可观察面（例如注入的 `run` 里断言自己没被等待、或用一个只有 `acquire` 计数的假表），保持「判据只钉外部后果」 |
| N3 | W4 只改了 spec delta，`design.md` 仍用「祖先」（§3.3 两处、坏法表两处、切段一节），与规格新措辞不一致 | `openspec/changes/team-write-scope-lease/design.md:54-55`、`:58`、`:132-133`、`:155` | minor | 记账：语义不冲突（同文件 `:59` 已写 `MAX_DEPTH = 1`），归档前顺手把 design 的「祖先」改成「直接父会话」即可 |

### 归档阻断（不属于两轴，但必须报）

`docs/verification/team-write-scope-lease-uat.md` 在 `00e1015` 上**仍是骨架**：第 5 行状态写「骨架（propose 时立）」，第 19 行的五列表头有「判决」列但四场 U1–U4 没有任何判决词。`check-change` 因此仍报 `UAT 表没有判决`。**「UAT 判 PASS WITH FINDINGS」这件事没有落进本分支**——若判决已在别处产出，需要把它提交进这个文件后才能关 5.2；否则归档走不通。本轮的 4.4 只覆盖「两轴审阅」那一半，`check-change` 另一半仍红在 0.1 / 5.1–5.4 与这条 UAT 判决上。

### 复跑证据

- `UV_FROZEN=1 uv run --frozen pytest -q tests/test_write_scope_lease.py` → **20 passed in 7.54s**（2026-12-22，`00e1015`；上轮同文件 15 条，本轮新增 4 条判据 + W2 改路径）。
- `UV_FROZEN=1 scripts/check-change.sh team-write-scope-lease` → 勾 4.4 前红项：`UAT 表没有判决` + tasks 的 0.1 / 4.4 / 5.1 / 5.2 / 5.3 / 5.4；勾后只剩前者与 5.x（见交付说明的原始输出）。
