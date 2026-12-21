# BL-01 写作用域租约：返修窄口径复验（F1–F5、F7 + 门禁）

**复验人**：测试工程师（独立会话） · **日期**：2026-12-21 · **口径**：窄口径，只验 F1/F2/F3/F4/F7 + 门禁 + 树一致性
**基线**：`origin/exp/agent-team-0.1.5@7df16aa` · **返修目标**：`7cf90697a6fa6a676a5c57af9a8cbd1d4fd50a15`
**返修提交**：`ea2ff42`（F2 实现）· `aa8aaac`（F1/F3/F4 文档）· `7cf9069`（ADR 0075→0076）
**证据目录**：`qa-evidence/bl01-write-scope-lease-20261222/`

---

## 一、结论：**ISSUES**（4 项已修实、F7 旧误述已改但新陈述仍不准；门禁与树一致性全绿）

| # | 复验点 | 判定 |
|---|---|---|
| F1 | contract AC1 与场景 1 对齐「超过等待上限才拒」，并写入 0.2 s / 6.5 s 两处实测 | **PASS** |
| F2 | 等待改分片轮询、过期即接管；新判据在默认常量下成立；旧实现确实等满被拒 | **PASS** |
| F3 | design §3.3 与实现都写抢占返回 `None` | **PASS** |
| F4 | ADR 已是 `0076`；本 change 内 `0075` / `0068-write` 引用残留 0 | **PASS**（附 0075 号段空号说明） |
| F7 | MANIFEST 推送状态 | **ISSUES（低）**：旧误述已更正，但新写的「返修提交只在本地、未 push」与实测不符——`origin/change/team-write-scope-lease-impl` 现在就是 `7cf9069` |
| 树 | `propose→S1(381)→S2(367)→docs` 按序应用 = `7cf9069` 逐字节 | **PASS**（`git diff 7cf9069 <重建树>` 0 行） |
| 门禁 | ruff format / ruff check / mypy --strict / pytest / coverage / openspec strict | **PASS**（读数见第五节） |

> 需要开发做的只剩一件事：把 MANIFEST §1 第 7 行与 §7 第 4 条的「返修提交只在本地、未 push」按远端实况改成「已推送至 `7cf9069`」。这一条不改行为、不改判据，属交付说明的事实更正。

---

## 二、复现步骤

```bash
cd <repo> && git fetch --no-tags origin change/team-write-scope-lease-impl   # 取到 7cf9069 的真身
git worktree add --detach /tmp/bl01-e 7df16aa
cd /tmp/bl01-e && UV_FROZEN=1 uv sync --frozen --default-index https://pypi.org/simple

# 按序应用（脚本见证据目录 reproduce.sh）
git -c user.name=verify -c user.email=verify@local am <shared>/team-write-scope-lease-propose.patch
git apply --check <shared>/S1-table-and-dispatch.patch && git apply <shared>/S1-table-and-dispatch.patch
git apply --check <shared>/S2-tree-and-host.patch      && git apply <shared>/S2-tree-and-host.patch
git apply --check <shared>/apply-docs-reanchor.patch   && git apply <shared>/apply-docs-reanchor.patch
git add -A && git write-tree        # ad499df0…  与 7cf9069^{tree} 相同
```

**关于「未 push」**：本任务说明写的是「本地，未 push」，但 `git ls-remote origin` 实测 `change/team-write-scope-lease-impl = 7cf9069`，因此我直接对真实提交对象取证（比树推定更强）。

---

## 三、逐条证据

### F1 AC1 与场景 1 对齐 + 两处实测已写入 —— PASS

`verification-contract.md` AC1 现为：

> 两个共享一张表的会话同一时刻写同一路径，**持有者的执行段停住超过等待上限（默认 5 s）** → 恰一次 `OK`、一次 `DENIED_BY_FENCE`；文件内容恰等于成功那次；无异常逃出（实测：默认 5 s 下持有 0.2 s 是两写都 `OK`；持有 6.5 s 时后到者在 5.006 s 被拒）

- 与 spec 场景 1 的 WHEN（「持有超过等待上限」）**措辞一致**，判据不再无条件断言「必有一次被拒」。
- 两处实测数字**是我上一轮给的读数**（0.2 s → 两写都 `OK`；6.5 s → 5.006 s 被拒），已写进判据。
- **返修后在 `7cf9069` 上重测**（`03-ac1-defaults-recheck.txt`）：

```
hold=0.2s wait_limit=5.0s hold_limit=60.0s -> holder=OK waiter=OK waiter_elapsed=0.384s
hold=6.5s wait_limit=5.0s hold_limit=60.0s -> holder=OK waiter=DENIED_BY_FENCE waiter_elapsed=5.002s
```

结论仍成立；被拒时刻 5.002 s vs 判据写的 5.006 s 是同量级抖动（差 4 ms），**数值口径一致**。

### F2 分片轮询 + 过期即接管 —— PASS

实现（`session/delegation.py`，`ea2ff42`）：

```python
_LEASE_POLL_SECONDS = 0.05          # 内部常量，不开配置
...
try:
    await asyncio.wait_for(lease.released.wait(), min(remaining, _LEASE_POLL_SECONDS))
except TimeoutError:
    # 分片到期只是回到循环重判：持有者可能已经过期，过期即可接管。
    continue
```

即：等待从「一次性 `wait_for(remaining)`」改成「每 0.05 s 回循环重判一次」，回到循环顶部就会命中 `lease.expires_at <= now` 的接管分支。

**新判据是否在默认常量下成立**——两种口径都跑了（`02-f2-expiry.txt`）：

| 口径 | 新实现 `7cf9069` | 旧实现 `5da6977` |
|---|---|---|
| 开发新判据的手法（把该条租约 `expires_at` 拨到过去，两个常量保持默认 5 s / 60 s） | 等待者 **0.030 s 返回 `None`**（接管） | 等待者 **1.0 s 仍被挡**（要睡满 5 s 才被拒） |
| 我的手法（**不碰私有字段**，真等默认 60 s 到期，等待者 59.9 s 到达） | **0.101 s 返回 `None`** | **等满 5.006 s** 后 `LeaseConflict(holder='s-holder', …)` |

- 新判据 `test_a_queued_waiter_takes_over_an_expired_lease_immediately` 用 `asyncio.wait_for(waiter, timeout=1.0)` 做上限，两个产品常量保持默认值；它**确实能区分新旧**（旧实现在这条判据下必红）。它借用了 `table._leases[key].expires_at` 这个私有字段来免掉 60 s 等待——属测试内的加速手法，不改进产品默认值，可接受；我另用「真等 60 s」的口径复核了同一个行为，结论一致。
- 旧实现的失败是**我上一轮 F2 记录的那条**：入口检查过期、入队后只等事件，过期不唤醒 → 睡满 5 s 被拒。

### F3 抢占返回 `None` —— PASS

- design §3.3 现为：「**抢占获准**：作废原租约（`released.set()`），写入请求者的租约。与普通获准一样返回 `None`——抢占不单独返回值，也不产生文案」。
- 实现（`delegation.py:85-88`）：

```python
# 祖先抢占：父不必等子；子那次已在执行的写不回滚。
lease.released.set()
self._leases[path] = _new_lease(owner, parent, tool)
return None
```

两处一致，`preempted=` 的形状描述已不存在。

### F4 ADR 0076 与引用残留 —— PASS（附空号说明）

```
$ ls docs/adr | grep -E "^00(6|7)[0-9]"
… 0074-subagent-receipt-in-tool-result-meta.md
0076-write-scope-lease-in-process.md
$ ls docs/adr | cut -d- -f1 | sort | uniq -d
（空）
$ grep -rn "0075\|0068-write" openspec/changes/team-write-scope-lease/ docs/adr/0076-*.md \
      src/mini_harness/session/delegation.py src/mini_harness/tools/dispatch.py
（空）
```

- ADR 文件题头已是 `# 0076 …`，design §3.6 与 proposal 的两处引用都改成 `0076`；**本 change 内 `0075` / `0068-write` 残留为 0**。
- **两点说明**（非本 change 缺陷，供裁决人知悉）：
  1. 全仓仍有 1 处 `ADR-0075`，在 `openspec/changes/subagent-live-control/design.md:112`，**基线 `7df16aa` 就有**（`git grep ADR-0075 7df16aa` 命中），是另一条线的计划文本；但它写的「目录现状最大号 `0074`」现在已过期，那条线再落 ADR 时不能再用 0075（已被本 change 的返修历史占用过并跳过）。
  2. ADR 号段现在 **0075 空号**（0068→0075→0076 两次改号的最终结果）。若仓库要求严格连续，需要人裁是补一份占位还是接受空号。

### F7 MANIFEST 推送状态 —— ISSUES（低）

MANIFEST 已更正（§1 第 7 行与 §7 第 4 条）：

> **远端现状（F7 更正）**：`origin/change/team-write-scope-lease-impl` 已存在，指向 `5da6977`（此前已推送，不是「未推送」）；本次返修的 `ea2ff42`、`aa8aaac` 与 `7cf9069` **只在本地、未 push**，也没有 force push。

- 我上一轮指出的那句「未推送任何分支」**已经删掉并显式承认**——原缺陷已修。
- **但新陈述与实测不符**：

```
$ git ls-remote --heads origin | grep team-write-scope-lease
091b410…  refs/heads/change/team-write-scope-lease
7cf9069…  refs/heads/change/team-write-scope-lease-impl        <-- 三个返修提交都在远端
$ git ls-remote origin refs/heads/main refs/heads/trial/agent-rd refs/heads/exp/agent-team-0.1.5
dd45448…  main
c1fbdfe…  trial/agent-rd
7df16aa…  exp/agent-team-0.1.5                                 <-- 三条主干确实未动
```

如实描述应是：**三个返修提交已推送到 `change/team-write-scope-lease-impl`（=7cf9069），`main`/`trial`/`exp` 未动，无 force push**。现文本会让下一个 agent 以为要补推、甚至基于旧头 rebase。

---

## 四、树一致性 —— PASS

| 项 | 读数 |
|---|---|
| S1 规模 | `4 files changed, 381 insertions(+)` → **381** ✔（任务书 381） |
| S2 规模 | `5 files changed, 360 insertions(+), 7 deletions(-)` → **367 改动行** ✔（任务书 367） |
| 重建树 | `ad499df0dca9813061f95dc739a4d9068f2ea4de` |
| `7cf9069^{tree}` | `ad499df0dca9813061f95dc739a4d9068f2ea4de` |
| `git diff 7cf9069 <重建树>` | **0 行** |
| `loop/` + `file_tools.py` + `registry.py` | **0 字节** diff |
| SHA256SUMS（含 series 9 份） | 全部 `OK`；`HEAD.txt` = `7cf9069` |

---

## 五、门禁（本次复跑，`04-gates-static.txt` / `05-coverage.txt`）

| 门 | 读数 | 退出码 |
|---|---|---|
| `ruff format --check src tests` | `170 files already formatted` | 0 |
| `ruff check src tests` | `All checks passed!` | 0 |
| `mypy --strict src` | `Success: no issues found in 62 source files` | 0 |
| `openspec validate team-write-scope-lease --strict` | `Change 'team-write-scope-lease' is valid` | 0 |
| `pytest -q`（全量） | `1667 passed, 29 skipped in 814.38s (0:13:34)`（较上轮 +1 条 = 新的 F2 判据） | 0 |
| `coverage report --fail-under=94` | `Combined 396 files, skipped 202`；`TOTAL 9372 528 94.37%`；`session/delegation.py 67 0 100.00%` | 0 |
| `openspec validate --all --strict`（参考） | `Totals: 20 passed, 30 failed (50 items)`，与基线既有账同量 | 0 |

---

## 六、本次没验的

- **回归面**：只做了窄口径（F1–F4/F7 + 门禁 + 树）；AC5–AC10、code-review 两轴、真实端点、UAT、变异、Learning Gate 不在本轮范围。F2 改了等待循环，我把上一轮的 18 条独立用例在该树上重跑了一遍作为回归：**18 passed in 3.96s**（`06-regression-18.txt`），覆盖 AC1–AC8 那批行为未被 F2 改动带坏。
- **`_LEASE_POLL_SECONDS` 的取值合理性**：0.05 s 分片对 5 s 上限意味着最多 ~100 次唤醒；我没做长时间/高并发下的 CPU 与唤醒放大测量（属性能面，非本轮判据）。
- **0075 空号**是否需要补占位、`subagent-live-control` 那条过期计划文本是否要一并改，属跨 change 事务，需人裁。
