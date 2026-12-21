# BL-01 写作用域租约：独立验收报告

**验收人**：测试工程师（独立会话，未参与实现） · **日期**：2026-12-21 · **方式**：只读复跑（不改产品代码、不推送）
**基线**：`origin/exp/agent-team-0.1.5@7df16aa3af6a44b6445040aef1b7b59545e55761`
**被测对象**：共享盘 `…/team-write-scope-lease-impl-20261221/` 的 `S1-table-and-dispatch.patch`、`S2-tree-and-host.patch`、`apply-docs-reanchor.patch`（另加其依赖的 propose patch），目标提交 `5da6977c2a39d3e987b037d62037acc05bb3b754`
**证据目录**：`qa-evidence/bl01-write-scope-lease-20261221/`（原始输出逐份落盘，见文末索引）

---

## 一、结论：**ISSUES**（实现主体通过；7 项问题 F1–F7，均不改功能行为，但 F6 直接影响归档资格）

- **功能判据 AC1–AC8 全部通过**，且全部由我用独立重写的用例复跑取证（未采信开发用例的断言）。
- **补丁与提交的真实性通过**：三条导出路径（S1+S2+docs / series 六个 commit / 单文件 impl.patch）重建出同一棵树 `3cb1c88…`，该树与远端真实提交 `5da6977^{tree}` **完全相同**，`git diff 5da6977 3cb1c88 | wc -l = 0`。
- **门禁四道 + 规格校验全绿**（读数见第四节）：`1666 passed, 29 skipped`，`TOTAL 94.34%`（地板 94），`delegation.py 100%`。
- **没有发现会影响功能的实现缺陷**。`loop/`、`tools/file_tools.py`、`tools/registry.py` 相对基线 **0 字节 diff**，内核边界守住。
- 但**不能判 PASS**：① `verification-contract.md` 的 AC1 与改后的 spec 场景 1 口径不一致，默认常量下 AC1 字面不成立（F1，实测）；② 已入队等待者不会被过期租约唤醒，与 spec「过期兜底可被接管」的字面承诺有张力（F2，实测）；③ 文档层面 3 处需修（F3 design 写了不存在的返回形状、F4 ADR 编号撞号、F7 交付说明称「未推送」而远端已有分支）；④ 流程上提交粒度越限（F5）；⑤ **AC9 真实端点、AC10 UAT 未做**（tasks 5.1/5.2 未勾选，UAT 表仍是骨架），0.1 对齐复核、4.4 code-review、5.3 变异、5.4 Learning Gate 亦未做（F6）。

> 一句话给裁决人：**代码可以进下一道闸（code-review 两轴 / 真实端点 / UAT），但按本仓库「归档条件全过」的口径，这个 change 现在还不能归档合入 main**。

---

## 二、环境与复现步骤

```bash
# 0) 环境（本沙箱）
#    Python 3.13.5 / uv 0.12.5 / git 2.47.3 / openspec 2.4.1
#    基线 pyproject 钉 aiohttp>=3.14.5，默认镜像只到 3.14.3，故按 MANIFEST 的口径装依赖：
cd <repo> && git fetch --no-tags origin exp/agent-team-0.1.5
git worktree add --detach /tmp/bl01-a 7df16aa
cd /tmp/bl01-a && UV_FROZEN=1 uv sync --frozen --default-index https://pypi.org/simple   # pyproject/uv.lock 零改动

# 1) 按序 apply（脚本：qa-evidence/…/reproduce.sh）
git -c user.name=verify -c user.email=verify@local am  <shared>/team-write-scope-lease-propose.patch
git apply --check <shared>/S1-table-and-dispatch.patch && git apply <shared>/S1-table-and-dispatch.patch
git apply --check <shared>/S2-tree-and-host.patch      && git apply <shared>/S2-tree-and-host.patch
git apply --check <shared>/apply-docs-reanchor.patch   && git apply <shared>/apply-docs-reanchor.patch

# 2) 门禁 / 规格 / 覆盖率
UV_FROZEN=1 uv run --frozen ruff format --check src tests
UV_FROZEN=1 uv run --frozen ruff check src tests
UV_FROZEN=1 uv run --frozen mypy --strict src
UV_FROZEN=1 uv run --frozen openspec validate team-write-scope-lease --strict
UV_FROZEN=1 uv run --frozen coverage erase
UV_FROZEN=1 uv run --frozen coverage run -m pytest -q
UV_FROZEN=1 uv run --frozen coverage combine
UV_FROZEN=1 uv run --frozen coverage report --fail-under=94 --show-missing

# 3) 我的独立用例（跑完即从 tests/ 删除，不留痕；文件留在证据目录）
cp qa-evidence/…/test_zz_bl01_independent.py tests/
.venv/bin/python -m pytest tests/test_zz_bl01_independent.py -q -s
rm tests/test_zz_bl01_independent.py
```

`reproduce.sh` 已把上述步骤脚本化，产物直接落到证据目录。

> **复现前置（任务书里没写，但必须做）**：任务书只列了三段 patch，实测**不能**直接按序 apply 到 `7df16aa`——`S2` 修改 `S1` 新建的 `tests/test_write_scope_lease.py`，`apply-docs-reanchor.patch` 修改 propose 才建的 4 个 openspec 文档：
>
> ```
> # 不先 apply propose，直接 S1/S2/docs：
> S1 check: OK
> S2 check: 错误：tests/test_write_scope_lease.py: 没有那个文件或目录
> docs check exit=1（4 个 openspec 文档都不存在）
> ```
>
> 所以我按 MANIFEST §1 的完整顺序补了 propose patch（来源：`/trae/shared/agv2_8c6f8…/team-write-scope-lease-propose-20261221/team-write-scope-lease-propose.patch`，SHA256SUMS 自校验全 OK）。

---

## 三、八项任务要点的逐条结论

| # | 任务要点 | 判定 | 关键证据 |
|---|---|---|---|
| 1 | 按序 apply 干净；最终树与 `5da6977` 逐字节一致；`loop/`+`file_tools.py`+`registry.py` 0 字节 diff | **PASS** | 四个补丁 `git apply --check`/`git am` 全 exit 0，无 reject/无 fuzz；A/B/C 三条导出路径同树 `3cb1c88…`；该树 **=** `5da6977^{tree}`，`git diff` 0 行；内核 diff **0 字节**（`01-apply.txt`、`02-tree-identity.txt`） |
| 2 | 对照 `verification-contract.md` AC1–AC10 逐条验 | **AC1–AC8 PASS；AC9/AC10 未验** | 见第四节逐条；AC1 有口径问题（F1） |
| 3 | 并发互斥：两子会话同写一文件一成一拒且 `fence_code=None`；祖先抢占、后代只等、兄弟只等 | **PASS** | 独立用例 `test_ac1_ac2…`、`test_point3_two_real_children…`（真派两个子会话）、`test_ac3a/ac3b/ac3c` 全绿；`fence_code is None` 已断言 |
| 4 | 超时接管：持有超过 60 s 可被接管（可缩短常量/注入时钟，不改默认） | **PASS（附边界观察）** | 默认常量实测 `LEASE_WAIT_SECONDS=5.0`、`LEASE_HOLD_SECONDS=60.0` 未被改动；`LEASE_HOLD_SECONDS=0.3` 下过期后接管获准；**但**已入队等待者不被唤醒（F2） |
| 5 | 冲突语义：不写 `error/fence`、不终止回合、退出码不变 | **PASS** | 冲突后 `error/fence` 记录 0 条、同一步后续调用照常派发、`stop_reason=MODEL_COMPLETED`、`exit_code_for(outcome)=0`；另读源码确认 `turn_loop` 仅在 `fence_code is not None` 时写 `error/fence` 并 `stop.set()` |
| 6 | 只 `write` 与 `edit` 取租；`bash` 与记忆存储不取租 | **PASS** | 两 `edit` 并发一成一拒；`write` 租约挡住并发 `edit`；`bash` 在被他人持租时 `OK`/0.005 s（真跑了 `echo hi > a.md`）；`memory_write_topic` 非租约拒绝；无会话派发两写都 `OK` |
| 7 | 门禁复跑六项 | **PASS** | format/check/mypy/coverage/openspec 读数见第四节 |
| 8 | spec 场景 1 改「持有超过等待上限」后与 5 s 默认是否自洽 | **spec 自洽；契约 AC1 不自洽**（F1） | 默认常量实测：持有 6.5 s → 后到者 5.006 s 被拒（与改后场景 1 一致）；持有 0.2 s → 两写都 `OK`（与 **contract AC1 字面**「恰一次 OK、一次 DENIED」不一致） |

---

## 四、AC1–AC10 逐条取证

| AC | 我的判定 | 实测证据（均为我独立重写的用例/脚本） |
|---|---|---|
| AC1 两会话同写一文件：恰一次 `OK`、一次 `DENIED_BY_FENCE`，内容等于成功那次，无异常逃出 | **PASS（在「持有 > 等待上限」口径下）** | `LEASE_WAIT_SECONDS=0.05`、持有 0.2 s → `OK`/`DENIED_BY_FENCE`，文件内容为成功方内容，`fence_code is None`。**默认 5 s 下持有 0.2 s → 两写都 `OK`**（`05-default-constants-observation.txt`），故 AC1 字面无条件表述不成立 → F1 |
| AC2 拒绝文案含持有者会话标识 | **PASS** | 断言 `"s-alpha-"`（持有者 id 前 8 位）出现在 `content` 中 |
| AC3 父抢占子（父不等待）、子不抢父、父结果不受影响 | **PASS** | 子持租 0.3 s，父写耗时 `< 0.2 s` 且 `OK`，子那次仍 `OK`（未被判失败）；父持租时子 0.05 s 超时被拒、父恒 `OK`；同父两子一成一拒 |
| AC4 `a.md` 与 `./sub/../a.md` 互斥；不同文件并发都 `OK` 且区间重叠；同路径读不等待 | **PASS** | 别名互斥且文件内容为成功方；`a.md`/`b.md` 执行区间真重叠；`read` 与在飞写重叠、耗时 `< 0.2 s`、`OK` |
| AC5 同会话顺序两次都 `OK`；`OSError` / 取消后同路径立即可写 | **PASS** | 顺序两写 `OK/OK`；注入 `OSError` → `TOOL_IO_FAILED` 后另一会话 `OK`；`task.cancel()` → `TOOL_CANCELLED` 后另一会话 `OK` |
| AC6 无配对 `error/fence`；后续调用照发；`stop_reason != FENCE_DENIED`；退出码不为 3 | **PASS** | 事件流里 `error/fence` 0 条；`c2` 有配对 `tool/result`；`stop_reason=MODEL_COMPLETED`；`exit_code_for()` 实测 0 |
| AC7 子会话与父共用一张表；宿主两根会话互斥、不同工作区互不牵连 | **PASS** | 宿主两 `HostSession` 的 `delegation.leases` 是同一对象且同路径互斥；父持租时子会话写被拒（seam ⑦）；**不同工作区实测**：同一张表下 ws1 的 `a.md` 被他会话持租时，ws2 的 `a.md` 写 0.001 s 就 `OK` |
| AC8 内核零改动；`openspec validate … --strict` 通过；事件类型集合无新增 | **PASS** | 内核 0 字节；`Change 'team-write-scope-lease' is valid`，exit 0；冲突会话与普通会话的事件类型集合差集为空 |
| AC9 真实端点：两子成员并发改同一文件 + 被拒后重试成功 | **未验** | `docs/verification/team-write-scope-lease-real-endpoint.md` 不存在，tasks 5.1 未勾选；本会话无真实端点与密钥，按要求未伪造 |
| AC10 UAT：`…-uat.md` U1–U4 全 PASS | **未验 / 未做** | 该文件存在但状态仍是「骨架（propose 时立）」，U1–U4 的「观察/证据/判决」全为「待填」；tasks 5.2 未勾选 |

**门禁读数（本次复跑，`06-gates-format-lint-type.txt` / `07-openspec-validate.txt` / `03-coverage.txt`）**

| 门 | 读数 | 退出码 |
|---|---|---|
| `ruff format --check src tests` | `170 files already formatted` | 0 |
| `ruff check src tests` | `All checks passed!` | 0 |
| `mypy --strict src` | `Success: no issues found in 62 source files` | 0 |
| `openspec validate team-write-scope-lease --strict` | `Change 'team-write-scope-lease' is valid` | 0 |
| `pytest -q`（全量，含 subprocess 缝） | `1666 passed, 29 skipped in 723.90s (0:12:03)` | 0 |
| `coverage report --fail-under=94` | `Combined 396 files, skipped 202`；`TOTAL 9371 530 94.34%`；`session/delegation.py 66 0 100.00%` | 0 |

**规模口径复核**：`S1` 4 文件 `+377`；`S2` 5 文件 `+345/-7 = 352`；总 diffstat `16 files changed, 1277 insertions(+), 7 deletions(-)`（含 propose 期的文档）。与 MANIFEST 声明一致。

**与 MANIFEST 读数的差异**：测试计数完全一致（`1666 passed, 29 skipped`）；覆盖率 `94.34%` vs 开发报的 `94.37%`，差 0.03 pp——本沙箱 Python 3.13.5、依赖按 `uv.lock` 冻结安装，与开发沙箱的运行时不同，行级覆盖略有出入属正常；两者都在 `--fail-under=94` 之上且退出码 0，**地板判据通过**。

---

## 五、问题清单（按严重度）

### F1（中 / 判据与默认值不自洽）contract AC1 未同步 spec 场景 1 的限定

- **实测**：默认常量（未 monkeypatch）下，持有者执行段停 0.2 s、另一会话同写同一文件 → **两次都 `OK`**（后到者等 0.384 s 后写入成功）。
- **两处文本**：
  - spec 场景 1（已改）：`WHEN … 持有者的执行段停住超过等待上限（默认 5 s）` → 与实现**自洽**，默认常量下 6.5 s 持有时后到者 5.006 s 被拒，实测吻合。
  - `verification-contract.md` AC1（**未改**）：`两个共享一张表的会话同一时刻写同一路径 → 恰一次 OK、一次 DENIED_BY_FENCE`——**无条件**表述，在默认 5 s 下对 0.2 s 的持有不成立。
- **影响**：AC1 是任务契约卡里的验收判据。开发用例靠 `LEASE_WAIT_SECONDS=0.05` 制造拒绝，判据实际钉的是「被缩短后的常量」而不是「默认语义」；照字面执行验收的人会得出「AC1 不通过」。
- **建议**：AC1 的 WHEN 补上与 spec 相同的「持有超过等待上限（默认 5 s）」限定，或明确写「默认常量下短持有会转成功」。**这是判据措辞变更，按流程须人裁**，我不自行改。

### F2（中低 / 语义边界）已入队等待者不会被过期租约唤醒

- **实测**：`LEASE_HOLD_SECONDS=0.05`、`LEASE_WAIT_SECONDS=0.6`；请求者在 t=0 入队等待，租约在 t=0.05 已过期，但等待者一直睡到 t=0.601 才拿到 `LeaseConflict`（`04-independent-tests.txt` 的 `[OBS]` 行）。
- **机理**：`acquire` 只在**入口**检查 `lease.expires_at <= now`；入队后只等 `released` 事件，而过期不会 set 该事件。
- **默认值下的等价后果**：持有 60 s 上限、等待 5 s 上限 → 一个在 t=59.9 s 到达的请求会被一条已在 t=60.0 s 过期的租约挡到 t=64.9 s 并**被拒**。
- **与谁冲突**：spec 场景「过期兜底可被接管」写「下一个请求者获准执行，MUST NOT 被这条过期租约挡住」；design §3.3 只承诺「入口处过期即接管」，与代码一致。即 **spec 措辞 > design/实现的承诺范围**。
- **建议**：要么在等待循环里带一个到 `expires_at` 的短超时（到期即重判、接管），要么把该场景的措辞收紧为「请求者**到达时**租约已过期」。前者改实现、后者改判据，都须人裁。

### F3（低 / 文档与实现形状不符）design 声称抢占会返回 `preempted=<原持有者>`

`design.md` §3.3 表格写「抢占获准…返回 `preempted=<原持有者>`」，而 `delegation.py` 的 `acquire` 在抢占分支直接 `return None`，`LeaseConflict` 也没有该字段。属**文档写了不存在的形状**（不影响行为，但会误导后续实现者）。

### F4（低 / 流程-文档）ADR 编号撞号

新增 `docs/adr/0068-write-scope-lease-in-process.md`，而基线已有 `docs/adr/0068-desktop-distribution-is-electron-shell.md`（同目录最大号为 0074，新号应为 0075）。

```
$ ls docs/adr | cut -d- -f1 | sort | uniq -d
0068
```

后果：design.md 与 `dispatch.py` 注释里的「ADR-0068」现在同时指向两份不同的 ADR，ADR 的可追溯性被破坏。

### F5（低 / 流程-提交粒度）一个提交覆盖 5 个 task

`65cc5b6 feat(tools): …（BL-01 tasks 1.1-1.5）` 覆盖 tasks 1.1–1.5 共 5 个 task，超过「一个提交最多覆盖同一 seam 上相邻 3 个 task」；提交信息正文只列改动，未写「为什么打包」。

### F6（需人知 / 交付缺项）tasks 0.1 / 4.4 / 5.1–5.4 全未完成

`0.1` 对齐复核（产物 `…-dsh-review.md` 不存在）、`4.4` code-review 两轴 + `check-change.sh`、`5.1` 真实端点、`5.2` UAT、`5.3` 变异、`5.4` Learning Gate 均未勾选；对应文件除 UAT 骨架外都不存在。这些是「归档条件」，缺一项就不该合 main。

### F7（低 / 交付说明与事实不符）MANIFEST 说「未推送任何分支」，实际已推送

```
$ git ls-remote --heads origin | grep team-write-scope-lease
091b410…  refs/heads/change/team-write-scope-lease
5da6977…  refs/heads/change/team-write-scope-lease-impl
```

`change/team-write-scope-lease-impl` 就是被验收的 `5da6977`。这一点**反而帮了我**：可以直接对真实提交对象取证（而非只能推定），但也说明交付说明里「未推送」的表述不准（`main`/`trial`/`exp` 远端确实未动，这句是对的）。

---

## 六、没验到的与限制

1. **AC9 真实端点 / AC10 UAT 未验**：本会话无端点与密钥；UAT 表仍是骨架。**这两项按仓库口径是归档硬门禁，必须有独立会话补做。**
2. **`code-review` 两轴、变异测试、Learning Gate 未做**（tasks 4.4/5.3/5.4）：不在本次任务书范围，但同样属于归档条件。我把契约 §5 的 9 个变异种子留给变异轮，未替它跑。
3. **`openspec validate --all --strict` 未作为判据**：任务书只要求 `team-write-scope-lease --strict`；MANIFEST 记录的「20 passed / 30 failed」是基线既有账，我未逐项复核这 30 项是否与基线一致。
4. **「先红」不可回溯**：开发用例声称每个切片先红后绿，仓库里没有留红态产物，无法取证；我只能对最终态判据负责。
5. **并发判据靠缩短常量制造确定性**：默认 5 s/60 s 的组合我只做了两条定点观察（0.2 s 与 6.5 s 持有），没有在默认值下跑长时并发，属**推断边界内的实测**。
6. **跨进程/跨机不互斥**：这是 design §6 的已声明缺口，我按「不验」处理（`bash` 与 `write` 混写同理）。
7. `MAX_DEPTH = 1`（`session/delegation.py:16`，`subagent.py:186-190` 显式拒绝更深层），所以实现只比较一跳 `parent` 是**充分**的；「祖父抢占孙」不是可达场景，我未按缺陷记，只在此说明。

---

## 七、原始输出索引（`qa-evidence/bl01-write-scope-lease-20261221/`）

| 文件 | 内容 |
|---|---|
| `01-apply.txt` | 基线、两组 SHA256SUMS 校验、四步 apply 的原始输出、apply 后 `git status`、最终 `git write-tree`、内核 0 字节、总 diffstat |
| `02-tree-identity.txt` | A/B/C 三条导出路径同树、逐文件内容哈希一致、新侧 blob 与补丁 `index` 行一致、旧侧 blob 与基线一致、**与真实提交 `5da6977` 的树比对 0 行**、提交链、远端分支现状 |
| `03-coverage.txt` | `coverage erase/run/combine/report` 四步原文与读数 |
| `04-independent-tests.txt` | 我的 18 条独立用例全文输出，含 `[OBS]` 过期等待观察行 |
| `05-default-constants-observation.txt` | 默认 5 s/60 s 下「持有 0.2 s → 两写都 OK」「持有 6.5 s → 5.006 s 被拒」 |
| `06-gates-format-lint-type.txt` | format / check / mypy 读数与退出码 |
| `07-openspec-validate.txt` | `openspec validate … --strict` 读数 |
| `08-scope-observations.txt` | 无会话派发不取租（`OK/OK`）、`bash` 不取租（`OK`/0.005 s）、记忆存储不取租、两个常量默认值 |
| `test_zz_bl01_independent.py` | 我写的 18 条独立验收用例（可直接复跑；不进仓库） |
| `obs_defaults.py` / `obs_extra.py`（= 08 的脚本） | 两条定点观察脚本 |
| `reproduce.sh` | 一键复现（apply + 门禁 + 覆盖率 + 独立用例） |

**本次验收未改动仓库任何被跟踪文件**：全部工作在 `/tmp/bl01-a`、`/tmp/bl01-b`、`/tmp/bl01-c`、`/tmp/bl01-repro` 四个 `git worktree` 内完成，验收后已移除；仓库仍停在 `trae/agent-01815d9c179d39e4@dd45448`，`main`/`trial`/`exp` 远端未动，未推送。
