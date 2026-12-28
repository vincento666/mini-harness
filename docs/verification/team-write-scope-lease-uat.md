# team-write-scope-lease：UAT 场次与判决（5.2）

**执行者 / 判决者**：独立 UAT 会话（`agv2_f0ca96fb17e8e9211f600817ed9261cdb3a0e84a`，测试工程师），不是实现者、不是同一上下文（ADR-0050）。**只读**：`src/` 与产品代码一行未改；本会话唯一的代码文件是自写的 UAT 驱动（`team-write-scope-lease-uat-evidence/uat_lease_driver.py`，不进 `src/`）。

**总判决：PASS WITH FINDINGS**（判据全过；四处证据强度限制与一处规格空白见「发现」）。逐场证据见下表与 `team-write-scope-lease-uat-evidence/`。

| 项 | 值 |
|---|---|
| 总判决 | PASS WITH FINDINGS |

## 0. 被测树与环境（实测）

| 项 | 值 |
|---|---|
| 基线 | `exp/agent-team-0.1.5@7b8e3eb`（`git cat-file -t 7b8e3eb` → commit；与本分支 HEAD 的父提交一致） |
| 复现方式 | `git apply W1-W5-review-fixes.patch`（269 行 / 5 文件）于 `7b8e3eb`，提交为用户分支 `uat/team-write-scope-lease-5.2` 的 `51040b2` |
| 树一致性 | 应用后 `git write-tree` = `75c69d09de3189b42704b5f95a1b95d86bc05bbc`；开发 HEAD `00e1015^{tree}` = 同值 → **逐字节一致**；`git diff 00e1015` 0 行 |
| patch 校验 | `sha256sum W1-W5-review-fixes.patch` = `d718adaf9e6c6b886cfd0b8fdb36230dc112a0378ce7ac1945af0d52e16aca24`（与共享盘 `SHA256SUMS` 一致） |
| 端点（真实那一场） | provider `deepseek`，model `deepseek-flash`（`GET /models` 实测存在），出口显式 `--proxy http://127.0.0.1:18080`，密钥只从 `DEEPSEEK_API_KEY` 读 |
| 端点（其余场次） | 脚本化 fixture provider（`--provider mock --fixture`）或 `FixtureProvider`，用来把并发窗口钉死 |
| 运行环境 | Linux（`Python 3.13.5`，uv 0.12.5，`UV_FROZEN=1 uv run --frozen`），单进程单事件循环 |
| 驱动 | `uat_lease_driver.py`（本会话自写，`PYTHONPATH=tests` 只用 `tests/tool_harness.py` 的建环境 helper） |

**注入声明（证据强度的来源，必须先读）**：租约的互斥窗口只有「一次文件工具调用」那么长；真模型的 `write` 实耗毫秒级，**任何两个成员的自然写都不会重叠**（见 U1 实测：两次真写相隔 0.68 s）。因此除 U1 外，所有「制造冲突」的场次都在 `file_tools.write_file` / `edit_file` 外再包一层 `asyncio.sleep`，**按会话 id 只让持有者慢**；租约表、`dispatch_tool_call`、turn loop、宿主装配**一行未改**。后到者的耗时因此可直接读成「等待了多久」（等待发生在执行段之前）。

## 1. 场次（六列：场 / 场景 / 操作 / 观察值 / 原始证据 / 判决）

### U1 · 真实端点、真 CLI：两个子成员同一批写同一文件（骨架原 U1）

| 列 | 内容 |
|---|---|
| **场** | U1 |
| **场景** | 父会话在同一批里派两个 `subagent`，两边都要求「先 `read notes.md` 三次，再 `write` 覆盖并追加自己那行」（骨架原 U1 的构造） |
| **操作** | `minihns run --provider deepseek --model deepseek-flash --proxy http://127.0.0.1:18080 --workspace /tmp/uat-lease/real-ws --session-dir /tmp/uat-lease/real-sessions --max-steps 14 --yes -p "…同一回合同时发出两次 subagent 调用…"` |
| **观察值** | 父日志两条 `tool/call` 的 ts 相差 **0.0003 s**（真并行）；子 A 的 `write` 在 `22:57:51.047`、子 B 在 `22:57:50.363`（相隔 **0.68 s**，未重叠）；两次 `tool/result` 都是 `OK`；`notes.md` 最终 `起始\nB行\nA行\n`（两次追加都在、无半行）；三个日志 `error/fence` 均为 0；`stop_reason` 三个都是 `MODEL_COMPLETED`；exit **0** |
| **原始证据** | `real-cli/1f514b92….jsonl`（父）：`{"type":"tool/call","ts":"2026-12-21T22:57:48.850600+00:00",…"name":"subagent"}` 与 `{"type":"tool/call","ts":"2026-12-21T22:57:48.850925+00:00",…"name":"subagent"}`；`real-cli/8a6160b1….jsonl`：`{"type":"tool/result",…"outcome":"OK","content":"写了 notes.md（9 个字符）"}`；`real-cli/notes.md` = `起始 / B行 / A行` |
| **判决** | **PASS**（骨架的「两次写都成功且无交错」这一半；同时暴露下面的发现 F1：冲突未被自然触发） |

### U2 · 并发互斥 + 5 s 有界等待（默认常量）：一成一拒、`fence_code=None`（骨架原 U1 的判据本体）

| 列 | 内容 |
|---|---|
| **场** | U2 |
| **场景** | 两个会话共用一张 `WriteLeaseTable`，同一时刻各写 `a.md`；持有者执行段停 6.5 s（超过默认 5 s 上限） |
| **操作** | `PYTHONPATH=tests uv run --frozen python docs/verification/team-write-scope-lease-uat-evidence/uat_lease_driver.py`（场次 U1；holder 先起，waiter 0.3 s 后到） |
| **观察值** | holder `write` = `OK`（6.505 s）；waiter `write` = **`DENIED_BY_FENCE`**（**5.002 s**，落在 5 s 上限上）；文案含持有者前 8 位 `uat-u1-h`；waiter 同一步之后无异常，下一调用 `write b.md` = `OK`；两侧 `error/fence` 0 条、`stop_reason` 均 `MODEL_COMPLETED`；磁盘 `a.md` = `holder\n`（等于成功那次） |
| **原始证据** | `sessions/U1/uat-u1-waiter.jsonl`：<br>`{"type":"tool/result","ts":"2026-12-21T22:59:16.557561+00:00","payload":{"step_id":"t2","tool_call_id":"w2","outcome":"DENIED_BY_FENCE","content":"文件 a.md 正被会话 uat-u1-h 的 write 写入，等待 5 秒后仍未释放；稍后重试或换别的文件。"}}`<br>`{"type":"tool/result",…"tool_call_id":"w3","outcome":"OK","content":"写了 b.md（5 个字符）"}`；`evidence.json` → `U1.waiter.results[1].elapsed_s = 5.002`、`U1.file_a = "holder\n"` |
| **判决** | **PASS**（`fence_code=None` 由「日志无 `error/fence`」等价取证：turn loop 只在 `fence_code is not None` 时写它） |

### U3 · 父抢占子 / 子等父 / 兄弟只有等待（骨架 U2 的判据本体）

| 列 | 内容 |
|---|---|
| **场** | U3 |
| **场景** | ① 子持 `a.md` 0.3 s，父 0.15 s 后写同一键；② 父持 0.3 s，子 0.1 s 后到；③ 同一父下两个子会话，兄持 0.3 s、弟 0.1 s 后到。父子以 `parent_session_id` 关联，三对共用一张表 |
| **操作** | 同上驱动（场次 U2a / U2b / U2c） |
| **观察值** | ① 父 `write` = `OK`、耗时 **0.001 s**（远小于 5 s，未等待），子那次 `write` 照常跑完 = `OK`（0.303 s），磁盘最终 `child\n`（子未被回滚）；② 父 `OK`（0.302 s）、子 `OK` 但**等了 0.203 s**（不抢占）；③ 兄 `OK`（0.303 s）、弟 `OK` 且**等了 0.202 s**（兄弟无抢占） |
| **原始证据** | `evidence.json` → `U2a.parent.results[1] = ("write","OK",0.001)`、`U2a.child.results[1] = ("write","OK",0.303)`；`U2b.child.results[1].elapsed_s = 0.203`；`U2c.second.results[1].elapsed_s = 0.202`；日志 `sessions/U2a/*.jsonl`、`sessions/U2b/*.jsonl`、`sessions/U2c/*.jsonl` |
| **判决** | **PASS**（祖先不等待、后代只等待、兄弟互不抢占，三条方向都对上） |

### U4 · 过期兜底可被接管：排队者不睡满 5 s

| 列 | 内容 |
|---|---|
| **场** | U4 |
| **场景** | `LEASE_HOLD_SECONDS` 钉 1.0 s（模块常量，脚本内临时改并还原），holder 执行段 3 s（远超持有上限），waiter 0.1 s 后到同一键 |
| **操作** | 同上驱动（场次 U3） |
| **观察值** | waiter `write` = `OK`、耗时 **0.904 s**（≈ 1 s 到期即接管，没有睡到 3 s 的释放、也没有 5 s 被拒）；holder 仍 `OK`（3.005 s，已在执行的写不被拦）；无 `error/fence` |
| **原始证据** | `evidence.json` → `U3.waiter.results[1] = ("write","OK",0.904)`、`U3.holder.results[1] = ("write","OK",3.005)`；`sessions/U3/uat-u3-waiter.jsonl` |
| **判决** | **PASS**（默认 60 s 上限未按真实 60 s 跑，见「未验到」第 4 条） |

### U5 · `write` 与 `edit` 同键互斥

| 列 | 内容 |
|---|---|
| **场** | U5 |
| **场景** | 会话甲 `write a.md`（内容不变，执行段 0.3 s），会话乙 0.15 s 后 `edit` 同一文件（`base` → `edited`） |
| **操作** | 同上驱动（场次 U4） |
| **观察值** | 甲 `write` = `OK`（0.303 s）；乙 `edit` = `OK` 但**等了 0.152 s**（= 甲释放时刻）；磁盘 `a.md` = `edited\n`（乙的编辑落在甲写完之后，没有交错）；无 `error/fence` |
| **原始证据** | `evidence.json` → `U4.editor.results[1] = ("edit","OK",0.152)`、`U4.file_a = "edited\n"`；`sessions/U4/uat-u4-editor.jsonl`：`{"type":"tool/result",…"outcome":"OK","content":"替换了 1 处：a.md"}` |
| **判决** | **PASS**（同键、两种工具共用一把锁） |

### U6 · `bash` 不取租（已声明缺口，只确认行为与 design §6 一致）

| 列 | 内容 |
|---|---|
| **场** | U6 |
| **场景** | 会话甲 `write a.md` 持租 3 s；会话乙 0.2 s 时用 `bash` 追加同一文件（骨架 U4） |
| **操作** | 同上驱动（场次 U5） |
| **观察值** | `bash` = `OK`、耗时 **0.005 s**（不等待、不被拒）；甲随后 `write` = `OK`（3.006 s）把 `bash` 的追加**覆盖掉**，最终 `a.md` = `write-wins\n`（丢失更新，正是 design §6 声明的缺口）；无租约判定、无 `error/fence` |
| **原始证据** | `evidence.json` → `U5.basher.results[0] = ("bash","OK",0.005)`、`U5.file_a = "write-wins\n"`；`sessions/U5/uat-u5-bash.jsonl`：`{"type":"tool/result",…"outcome":"OK","content":"退出码 0\n"}` |
| **判决** | **PASS**（行为与 design §6 一致；丢更新是**已声明缺口**，不计失败，记为发现 F3） |

### U7 · 记忆存储不取租

| 列 | 内容 |
|---|---|
| **场** | U7 |
| **场景** | 会话甲 `write a.md` 持租 0.6 s；会话乙 0.1 s 时 `memory add`（project 作用域，真 `FileMemoryStore`） |
| **操作** | 同上驱动（场次 U6） |
| **观察值** | `memory` = `OK`、耗时 **0.002 s**（不等待、不被拒）；`MEMORY.md` 写入成功；无 `error/fence` |
| **原始证据** | `evidence.json` → `U6.memorizer.results[0] = ("memory","OK",0.002)`、`U6.memory_file = "UAT 记忆条目\n"`；`sessions/U6/uat-u6-memory.jsonl` |
| **判决** | **PASS** |

### U8 · 冲突不写 `error/fence`、不终止回合、退出码不是 3（骨架 U3 + O3/O4）

| 列 | 内容 |
|---|---|
| **场** | U8 |
| **场景** | 以 U2 / U9 的冲突会话为观察对象；另用 CLI 黑盒把「围栏拒绝」的退出码打成对照 |
| **操作** | 冲突侧：同 U2；对照侧：`minihns run --provider mock --fixture fx-fence.json --workspace /tmp/uat-lease/cli-ws2 … --yes`（写 `../outside.md`）；无冲突侧：`… --fixture fx-mixed.json`（write→read→edit→bash） |
| **观察值** | 冲突会话：`error/fence` **0 条**、`stop_reason = MODEL_COMPLETED`（不是 `FENCE_DENIED`）、同一步后续调用 `OK`；对照侧越界写：`error/fence` 1 条（`code=OUTSIDE_WORKSPACE`）、`stop_reason=FENCE_DENIED`、**exit 3**；无冲突侧：`stop_reason=MODEL_COMPLETED`、**exit 0**。事件类型集合与基线树（`7b8e3eb`）同 fixture 跑出的集合**逐项相同**（11 类，无新增） |
| **原始证据** | `cli-fence/52949cad….jsonl`：`{"type":"error/fence",…"code":"OUTSIDE_WORKSPACE",…}` + `{"type":"session/end",…"stop_reason":"FENCE_DENIED","steps":1}`，stdout `fence exit=3`；`cli-mixed/stdout.txt` = `mixed exit=0`；`cli-baseline/c8af1b3f….jsonl` 与 `cli-mixed/0a1eff0737….jsonl` 的 `types` 都是 `['context/assembled','model/request','model/response','session/end','session/start','step/end','step/start','tool/call','tool/result','turn/end','turn/start']` |
| **判决** | **PASS**（退出码不是 3：冲突走 `MODEL_COMPLETED`，与 `FENCE_DENIED` 的 3 分属两条路径） |

### U9 · W1：批准过的写撞上租约冲突，`approval` request/response 仍 1:1

| 列 | 内容 |
|---|---|
| **场** | U9 |
| **场景** | 会话乙 `approval=ask` + 批准门恒 `APPROVED`，同一步声明「写 `a.md`」与「写 `c.md`」；`a.md` 被甲持租 6.5 s |
| **操作** | 同上驱动（场次 U7） |
| **观察值** | `approval/request` **2** 条、`approval/response` **2** 条（`a2`/`a3` 各一对，`decision=APPROVED`）；`a2` = `DENIED_BY_FENCE`（5.003 s）；同一步的 `a3` = `OK`（0.002 s，`c.md` 写入）；`error/fence` 0 条、`stop_reason=MODEL_COMPLETED` |
| **原始证据** | `sessions/U7/uat-u7-approved.jsonl`：<br>`{"type":"approval/request","ts":"…26.237269","payload":{"step_id":"t2","tool_call_id":"a2","name":"write",…}}`<br>`{"type":"approval/response","ts":"…31.238251","payload":{"step_id":"t2","tool_call_id":"a2","decision":"APPROVED"}}`<br>`{"type":"tool/result","ts":"…31.239218","payload":{"step_id":"t2","tool_call_id":"a2","outcome":"DENIED_BY_FENCE",…}}`<br>`{"type":"approval/request",…"tool_call_id":"a3"}` / `{"type":"approval/response",…"tool_call_id":"a3","decision":"APPROVED"}` / `{"type":"tool/result",…"tool_call_id":"a3","outcome":"OK"}` |
| **判决** | **PASS**（W1 的返修在用户动作层可观察：冲突结果带上了 `approval`，事件对没有缺一条） |

### U10 · 宿主两个根会话共用一张表

| 列 | 内容 |
|---|---|
| **场** | U10 |
| **场景** | 一个 `HostState` 里 `create_session` 两次 |
| **操作** | 同上驱动（场次 U8） |
| **观察值** | `first.env.delegation.leases is second.env.delegation.leases` = **true**；`… is state.leases` = **true**（两个根会话拿到的就是宿主那张表） |
| **原始证据** | `evidence.json` → `U8.lease_table_is_same_object = true`、`U8.table_is_host_table = true`；两个会话日志 `sessions/U8/*.jsonl` |
| **判决** | **PASS WITH FINDINGS**（只验到装配身份 + U2 那种「同表行为」；未走 `minihns host` HTTP 端到端，见「未验到」第 2 条） |

### U11 · 真实端点：真模型自己的 `write` 撞上租约，被拒后**自己重试成功**

| 列 | 内容 |
|---|---|
| **场** | U11 |
| **场景** | 两个真实 provider 会话（`deepseek/deepseek-flash`，显式代理）共用一张表；甲的 `write` 执行段注入 6.5 s，乙 1.5 s 后开始，两个会话都由真模型自己决定 `read → write` |
| **操作** | `PYTHONPATH=tests uv run --frozen python …/uat_lease_driver.py --real`（场次 U9） |
| **观察值** | 甲 `read` = `OK`、`write` = `OK`（6.502 s）；乙 `read` = `OK`、`write` = **`DENIED_BY_FENCE`（5.002 s，文案含甲的前 8 位 `e17dac73`）**，随后**真模型自己重试**，第二次 `write` = `OK`；两侧 `error/fence` 0 条、`stop_reason` 均 `MODEL_COMPLETED`；磁盘 `notes.md` = `起始\nwaiter行\n` |
| **原始证据** | `evidence-real.json` → `U9.waiter.results = [("read","OK",0.001), ("write","DENIED_BY_FENCE",5.002), ("write","OK",0.001)]`，日志 `sessions/U9/5a0769f1….jsonl`、`sessions/U9/e17dac73….jsonl` |
| **判决** | **PASS**（这是 AC9「被拒后重试成功」在真模型下的对应物；但仍依赖执行段注入，见 F1） |

### U12 · 补充观察（不在场次判据内）：同一会话同批两次写同一文件

| 列 | 内容 |
|---|---|
| **场** | U12 |
| **场景** | 一个会话在同一步声明两次 `write a.md`（内容不同，执行段各 0.2 s） |
| **操作** | 同上驱动（场次 U10） |
| **观察值** | 两次调用**同时执行**（各 0.202 s，无互斥）；第一次 `OK`，第二次 `WRITE_WITHOUT_READ`（文件已被第一次建出来，第二次没有读过它）；最终 `a.md` = `第一笔\n` |
| **原始证据** | `evidence.json` → `U10.session.results = [("write","OK",0.202), ("write","WRITE_WITHOUT_READ",0.202)]`、`U10.file_a = "第一笔\n"`；`sessions/U10/uat-u10-solo.jsonl` |
| **判决** | **PASS WITH FINDINGS**（重入语义按 design §3.3 是刻意的；本次被「写前必读」挡住，未造成交错。规格只承诺会话间互斥，会话内并发写是**规格空白**——发现 F2） |

## 2. 观察表（逐条判据）

| # | 判据 | 是 | 否 | 证据 |
|---|---|---|---|---|
| O1 | 两次并发写同一文件时，文件内容恰等于两次成功写入的叠加，没有交错或半行 | ☑ | ☐ | U1（真 CLI/真模型）：`起始 / B行 / A行`，两次追加都在 |
| O2 | 冲突方的 `tool/result.outcome` 是 `DENIED_BY_FENCE`，文案含持有者会话标识 | ☑ | ☐ | U2：`文件 a.md 正被会话 uat-u1-h 的 write 写入…`；U9 / U11 同形 |
| O3 | 冲突的调用**没有**配对的 `error/fence` | ☑ | ☐ | U2 / U9 / U11 的 `error_fence = []`；对照侧越界写才有 1 条 |
| O4 | 冲突方所在会话的 `stop_reason` 不是 `FENCE_DENIED`，进程退出码不是 3 | ☑ | ☐ | 全部冲突会话 `stop_reason=MODEL_COMPLETED`；CLI 对照：无冲突 exit 0、围栏拒绝 exit 3 |
| O5 | 同一批里排在冲突调用之后的调用照常派发并有配对 `tool/result` | ☑ | ☐ | U9：同一步 `a2` 被拒 → `a3` = `OK`（`c.md`）；U2：下一步 `w3` = `OK` |
| O6 | `bash` 写的场次里没有任何租约判定（已知缺口，行为与 design §6 一致） | ☑ | ☐ | U6：`bash` 0.005 s 不被拦，且其追加被随后的 `write` 覆盖（丢更新） |
| O7 | 租约不落事件、不改事件类型集合 | ☑ | ☐ | U8：同 fixture 在基线与本树上事件类型集合逐项相同（11 类） |

## 3. 发现（FINDINGS）

| # | 严重度 | 发现 | 证据 | 是否本 change 的缺陷 |
|---|---|---|---|---|
| F1 | 证据强度（非产品缺陷） | **真实端点 / 真 CLI 的自然并发不复现租约冲突**：两次真模型写相隔 0.68 s，写本身毫秒级。所有「一成一拒」的证据（含真实端点的 U11）都依赖执行段注入；注入只改执行时长，租约与派线一行未改 | U1 三条日志的 `tool/call` / `tool/result` ts | 否（机制本身可测；是 UAT 手段的限制，propose 骨架已预告） |
| F2 | 低（规格空白） | **同一会话内并发写不受互斥**：重入直接获准（design §3.3 刻意），本次后果被「写前必读」掩盖（第二次 `WRITE_WITHOUT_READ`）；若同一会话先 `read` 再同批两次 `write`，两次都会获准并互相覆盖 | U12 | 否（spec 只承诺会话间互斥）；建议在 spec 或 ADR 写明「会话内并发写不在承诺内」 |
| F3 | 已声明缺口 | `bash` 与 `write` 混写同一文件**丢更新**（`bash` 的追加被随后的 `write` 覆盖） | U6：最终 `write-wins\n` | 否（design §6 第 1 条已接受） |
| F4 | 证据覆盖 | 「宿主两个根会话互斥」只验到装配身份（同一张表对象）+ 同表下的互斥行为（U2），**未走 `minihns host` HTTP 端到端** | U10 + U2 | 否（宿主 HTTP 面不在本 change 白名单内） |

## 4. 未验到（明确列出）

1. **跨进程 / 跨机互斥、fencing token**：非目标（design §6 第 2、3 条），未验。
2. **`minihns host` HTTP 端到端两个根会话**：未跑（只验到 `HostState`/`create_session` 的表身份与同表行为）。
3. **`LEASE_HOLD_SECONDS = 60 s` 的真实时长**：为控时把常量钉成 1.0 s 验「过期可接管」；60 s 的算术与 1 s 同构，但**没有真等 60 s**。
4. **Windows / macOS 平台**：本机仅 Linux；`path_key` 在 Windows 的 `normcase` 折叠（`# pragma: no cover`）与 `--os-write-deny` 的 bash 路径未验。
5. **自然并发下的真实端点一成一拒**：未触发（F1）；真实端点的冲突证据来自 U11 的注入构造。
6. **跨调用的读后写丢失更新**：非承诺范围（design §6 第 4 条），未验。
7. **`serve` / `chat` 两个入口**：本场只覆盖 `run` 入口与进程内 turn loop / 宿主装配；`serve` / `chat` 与 `run` 共用 `run_session_env`，未单独跑。

## 5. 总判决

**PASS WITH FINDINGS。** 用户任务书点名的七项在用户动作层全部可观察且符合规格：并发互斥（一成一拒、`fence_code=None`）、祖先抢占与后代等待、5 s 有界等待（5.002 s）与过期接管（0.904 s）、`write` 与 `edit` 同键、`bash` 与记忆存储不取租、冲突不写 `error/fence` 且不终止回合、W1 的 approved+冲突 → approval 1:1。

判定为 PASS WITH FINDINGS 的理由**不是**判据失败，而是：冲突证据全部依赖执行段注入（F1）、宿主端到端未走 HTTP（F4）、会话内并发写是规格空白（F2）、`bash` 丢更新是已声明缺口（F3）。若要收成裸 PASS，需要先造出「真模型自然重叠」的场次或补 `minihns host` 端到端——两者都不在本次任务书范围内。

## 6. 证据清单（`team-write-scope-lease-uat-evidence/`）

| 路径 | 内容 |
|---|---|
| `uat_lease_driver.py` | 本会话自写的 UAT 驱动（进程内 turn loop / 宿主 / 真实端点 + 执行段时长注入） |
| `evidence.json` | U1–U10 的实测值（结果词、耗时、事件类型计数、`error/fence`、`stop_reason`、磁盘内容） |
| `evidence-real.json` | U11（真实端点）的实测值 |
| `sessions/U*/` | 进程内各场次的会话日志（JSONL，原始事件） |
| `real-cli/` | U1 的三个真实端点会话日志 + `stdout.txt` + `notes.md` |
| `cli-mixed/`、`cli-fence/`、`cli-baseline/` | CLI 黑盒三组：混合工具（exit 0）、越界写（exit 3）、基线树同 fixture（事件类型对照） |
| `fx-mixed.json`、`fx-fence.json` | CLI 两组 fixture 原文（可重跑） |
| `workspaces/U*/` | 各场次结束后磁盘上的文件（`a.md` / `b.md` / `MEMORY.md` 等） |
