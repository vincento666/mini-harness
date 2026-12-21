# team-write-scope-lease：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。分支 `change/team-write-scope-lease`。

## 0. 落码之前（不进代码）

- [ ] 0.1 对齐复核（`docs/process/devops-loop.md` §0.4，子代理执行）：逐条核对 proposal / design / spec / tasks ↔ 一手资料，产物 `docs/verification/team-write-scope-lease-dsh-review.md`；重点核三条——①「DSH 只有 OS 级文件锁、没有成员级写作用域」这一结论的证据强度；② 复用 `DENIED_BY_FENCE` 不写 `error/fence` 是否与 `event-log` 的「围栏拒绝写 error/fence」冲突；③ `LEASE_WAIT_SECONDS=5` / `LEASE_HOLD_SECONDS=60` 是否有更贴既有先例的取值。
- [ ] 0.2 基线重锚：在 `exp/agent-team-0.1.5` 基线上按**符号名**（`DelegationState`、`DispatchContext.from_settings`、`dispatch_tool_call` 执行段、`HostState.__init__`、`_session_env`、`spawn` 的 `child_env`）重新定位 design §4 的 7 个接线点，行号以该基线为准改写表；若基线里这些符号已被改造，先报偏差再落码。
- [ ] 0.3 BL-04 原文核对：确认 `exp-bottom-layer-backlog.md` 的 BL-01 条目未反向声明「依赖 BL-04」；若声明了，回到 proposal §依赖 改结论。

## 1. seam ②（工具注册与管线）：表与执行期互斥

判据文件 `tests/test_write_scope_lease.py`（新）。

- [ ] 1.1 两个共享一张表的 `DispatchContext` 同一时刻各 `write` 同一路径（执行段停 0.2 s）→ 恰一次 `OK`、一次 `DENIED_BY_FENCE`，文件内容等于成功那次；先红（现两写都 `OK`）→ 转绿
- [ ] 1.2 释放：同会话顺序两次写同一文件都 `OK`；一次 `write` 在执行段抛 `OSError`（注入一个抛错的 `run`）后另一会话立刻写同路径得 `OK`；取消一次在飞的写后同路径可写；先红 → 转绿
- [ ] 1.3 键：`a.md` 与 `./sub/../a.md` 互斥、`a.md` 与 `b.md` 并发都 `OK`、同路径一读一写时 `read` 不等待不失败；先红 → 转绿
- [ ] 1.4 冲突结果：把 `LEASE_WAIT_SECONDS` 钉成 `0.05` 并让持有者停住 → 后到者 `DENIED_BY_FENCE`、文案含持有者会话前 8 位、日志无 `error/fence`、同一步后续调用照常派发、`stop_reason` 不是 `FENCE_DENIED`；先红（现在会写 `error/fence` 并终止）→ 转绿
- [ ] 1.5 树内优先级：合成 `parent_session_id` 两个 `DispatchContext`——祖先抢占后代（祖先 `OK` 且**不等待**：耗时远小于等待上限）、后代不抢占祖先（后代等到释放后 `OK` 或超时被拒，祖先恒 `OK`）、兄弟互不抢占；先红 → 转绿

判据只钉 `tool/result.outcome`、文件最终内容、`error/fence` 有无、`stop_reason` 与执行区间重叠，不钉 `WriteLeaseTable` 的私有返回值。

## 2. seam ⑦（委派与目标）：会话树共用一张表

- [ ] 2.1 `tests/test_subagent.py` 追加：父会话的 `write` 在飞时子会话写同一路径 → 子的 `tool/result` 是 `DENIED_BY_FENCE`（现为两个都 `OK`）；先红 → 转绿
- [ ] 2.2 同一父下两个子会话并发写同一路径 → 一次 `OK`、一次 `DENIED_BY_FENCE`；先红 → 转绿

## 3. 宿主共享表（宿主测试面，seam ⑥）

- [ ] 3.1 `tests/test_host_tool_gating.py` 追加：宿主进程里两个根会话对同一工作区同一路径各派发一次 `write` → 互斥（一次 `OK`、一次 `DENIED_BY_FENCE`）；两个不同工作区的会话写入各自路径都 `OK`（MUST NOT 因为共用一张表而互相牵连）；先红 → 转绿

## 4. 门禁与规格

- [ ] 4.1 `uv run ruff format --diff src tests`、`uv run ruff check src tests`、`uv run mypy --strict src` 退出码 0
- [ ] 4.2 `uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine && uv run coverage report --fail-under=94 --show-missing`（三步不可拆），`TOTAL` ≥ 94
- [ ] 4.3 `openspec validate team-write-scope-lease --strict` 与 `openspec validate --all --strict` 全绿；`git diff --name-only main...HEAD -- src/mini_harness/loop/` 为空（内核零改动这条要能被命令验证）
- [ ] 4.4 `code-review` 两轴（Standards / Spec）与 `scripts/check-change.sh team-write-scope-lease`

## 5. 收尾（change 末尾固定四项）

- [ ] 5.1 真实端点验收：接真实端点跑「两个子成员并发改同一文件」与「租约拒绝后重试成功」，证据 `docs/verification/team-write-scope-lease-real-endpoint.md`
- [ ] 5.2 UAT 验收：独立代理跑并独立判决（场次与观察表见 `docs/verification/team-write-scope-lease-uat.md`），U1–U4 全 PASS 才能归档；需要询问人裁决的场次先问人「继续代跑还是人来跑」
- [ ] 5.3 变异测试一轮：至少覆盖「去掉 `finally` 释放」「释放别人的租约」「改用入参写法当键」「冲突时写 `error/fence`」「冲突时终止回合」「子会话拿新表」「后代抢占祖先」「无界等待」八个变异，记录 `docs/verification/team-write-scope-lease-mutation.md`，全部被至少一条测试杀死；还原前先看 `git status`
- [ ] 5.4 Learning Gate：可执行 / 判断 / 一次性三类写进 `docs/lessons.md` 收件箱，无则 `NO-PROMOTION`；可执行的必须带执行器（本 change 至少一条候选：把「租约冲突不写 `error/fence`」做成 lint 或规格可达性测试，防止下一个 agent 统一掉）
