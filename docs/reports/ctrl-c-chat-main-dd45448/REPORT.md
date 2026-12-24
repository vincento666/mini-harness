# chat 里按 Ctrl-C 之后继续输入：main@dd45448 的真实行为

只读分析，不改代码、不开分支、不开 PR。基线 `main` = `dd45448`（2026-12-16 之后未动）。
对照分支 `origin/exp/agent-team-0.1.5`（`3da2602`，本次只 `git fetch` 到远程跟踪引用，未建本地分支）。

- 静态证据：`file:line` 指向 main 的源码。
- 实测证据：本机 Linux（Python 3.13.5、`uv sync` 装好的 .venv）+ **自建假 OpenAI 兼容端点**（`127.0.0.1`，无真实模型、无真实凭据）+ **真 SIGINT** 发给真 `minihns chat` 进程 + 真 `bash` 子进程 + 真文件写入。
- 复现脚本就在本目录（`fake_provider.py` / `drive.py` / `write_kill.py` / `rlimit_run.py`），第 4 节给了逐条命令。

---

## 0. 结论表

| # | 问题 | 判定 | 一句话依据 |
|---|---|---|---|
| 1a | SIGINT 是否被捕获并传到回合 | **不存在问题**（measured） | `_chat_sigint_handler` 在轮内只置 `asyncio.Event`，经 `run_turn(cancel=…)` 进 `_run_steps`；实测 SIGINT 落进 bash 执行中，0.05 s 回到提示符 |
| 1b | 在途 bash / 工具子进程是否被杀 | **确认存在（窄口）** | 同进程组的树被 TERM→3 s→KILL 收干净（实测 0.05 s / 3.08 s）；但 `setsid` 脱组后代、以及宿主自己被 `kill -9` 时，子树**存活**并继续跑（两条都实测到） |
| 1c | 在途 provider HTTP 是否被取消 | **确认存在** | **没有被取消**：非流式路径整段 `await _post(...)` 不查 `cancel`，实测延迟=服务端剩余延迟（5 s 延迟→4.1 s 才回提示符；连按 7 次 Ctrl-C 仍是 7.11 s）；流式只在“下一行 SSE”到达时才看 `cancel`（3 s 首字节→2.08 s）。读超时 `_TIMEOUT_S=120`，最坏约 2 分钟无响应 |
| 2a | `write` / `edit` 是否原子 | **确认存在（非原子）** | `target.write_text(...)` 是 `open('w')`（先截断）再写，全程无 temp+`os.replace`；写入过程失败时**不回滚**：模拟写满后原文件 3,145,736 B → 变成 104,857,600 B 的半截 `'A'` |
| 2b | Ctrl-C 能不能把文件写坏 | **不存在**（就 Ctrl-C 本身而言） | 轮内 SIGINT 只置事件、从不抛 `KeyboardInterrupt`，同步写不会在中间被打断；能截断的是 ENOSPC / SIGTERM / SIGKILL / 崩溃 |
| 2c | 中断落在 bash 写路径中间留下什么 | **确认存在** | `printf '半截' > notes.txt; sleep 30` 被 Ctrl-C 杀掉后，26 B 的原文件只剩 6 B `半截`；工具结果只说 `TOOL_CANCELLED`，**没有**任何“文件已被改写”的事实 |
| 3 | 会话是否会因为不配对 `tool_call` 被 400 打死 | **不存在**（measured，三条取消路径全配平） | 取消时 `tool/call` 必有配对的 `tool/result`（`TOOL_CANCELLED` / `ABORTED_BEFORE_DISPATCH`），中断的流写 `tool_calls: []`；`fold` 还有 `_closer` 兜底，连“被 kill -9 打断的日志”resume 出来也是配平的 |
| 3′ | 那“会话被打死”还有没有别的路 | **确认存在（另两条）** | ① 日志半条（写满/写中途死）→ `LOG_UNREADABLE`，`replay` 与 `resume` 全废；② 端点持续 400 时每轮都 `PROVIDER_ERROR`，但进程**退出码 0**、历史里那条坏消息永远留在上下文里 |

**一句话总览**：main 的取消语义在“内核/日志/工具配对”这三件事上是干净的，用户继续输入不会被历史噎死；真正会咬人的是**响应性**（模型请求不取消）、**副作用不可逆**（bash 与 write 都没有回滚）、和**脱组/强杀留下的孤儿进程**。

---

## 1. 问题 1：旧任务是否真的停

### 1.1 信号怎么进来的（measured）

`chat` 装处理器在 [main.py:1248](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/cli/main.py#L1248)，处理器本体在 [main.py:569-582](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/cli/main.py#L569-L582)：

- 轮在跑（`signals.active is not None`）→ `loop.call_soon_threadsafe(signals.active.set)`（[main.py:577](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/cli/main.py#L577)）。这里必须走 `call_soon_threadsafe`，注释里记的正是“Ctrl-C 之后 bash 还跑满 30 s”那次真实端点 UAT。
- 提示符上（没有轮）→ `raise KeyboardInterrupt`（[main.py:580](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/cli/main.py#L580)）→ 与 EOF 同一条路收尾（[main.py:1228-1231](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/cli/main.py#L1228-L1231)）；收尾窗口换 `_suppress_sigint`（[main.py:1085](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/cli/main.py#L1085)），不置 `SIG_IGN`。

每轮一个 `asyncio.Event`，进出轮时置/清（[main.py:1131-1143](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/cli/main.py#L1131-L1143)），传进 `run_turn(cancel=cancel)` → `_run_steps(cancel=…)`（[turn_loop.py:1256-1262](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/loop/turn_loop.py#L1256-L1262)）。

注意 `run` / `serve` 走的是另一条更简单的 `sigint_handler`（[main.py:358-365](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/cli/main.py#L358-L365)），同样只置事件、不抛异常。

**实测**（`bash_hang` 场景，agent 正在跑一个 `while True` 的 bash）：

```
SIGINT→提示符回到 0.05 s
tick 在 SIGINT 之后还长了 0 字节
提示符回到时 tick=4，1.5 s 之后 tick=4（相等=子进程已死）
日志：… model/response tool/call tool/result(tool/cancelled) error/abort step/end turn/end …
stderr： [tool] bash -> TOOL_CANCELLED: 工具 bash 的执行被打断 / [轮] 收尾 ABORTED
```

取消到重回提示符 **0.05 s**，子进程在提示符回来之前就没了。

### 1.2 工具子进程怎么被收（measured）

- 派发用 `_race_with_cancel` 包一层，`cancel` 一置位就 `task.cancel()`（[turn_loop.py:274-302](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/loop/turn_loop.py#L274-L302)）；
- `dispatch_tool_call` 把 `CancelledError` 塌成结果词 `TOOL_CANCELLED`（[dispatch.py:191-198](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/tools/dispatch.py#L191-L198)），所以“有 `tool/call` 必有 `tool/result`”不靠工具配合；
- 命令执行器 POSIX 上 `start_new_session=True` 自成一个进程组（[command_runner.py:80-81](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/tools/command_runner.py#L80-L81)），取消时 `terminate_tree`：TERM 整组 → 等 `GRACE_SECONDS=3.0`（[process_containment.py:21](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/tools/process_containment.py#L21)）→ KILL 整组（[process_containment.py:120-138](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/tools/process_containment.py#L120-L138)），**等整组消失才返回**，返回之后工具结果才落盘、才回提示符。

**实测**（子进程 `signal.signal(SIGTERM, SIG_IGN)`）：

```
SIGINT→提示符回到 3.08 s     ← 正好 GRACE_SECONDS
tick 在 SIGINT 之后还长了 15 字节，之后停住
```

所以“前台已回提示符、子进程还在跑”在**同组后代**上不成立；代价是忽略 TERM 的命令要占住 3 s（这 3 s 里连按 Ctrl-C 没有用，见 1.3）。

### 1.3 在途 provider HTTP：没有被取消（measured，这是本节最实质的发现）

模型请求是**直接 await**，没有套 `_race_with_cancel`：[turn_loop.py:1583-1590](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/loop/turn_loop.py#L1583-L1590)。取消只能靠 provider 自己轮询 `signal`：

- 请求发出前查一次（[openai_compat.py:416-417](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/provider/openai_compat.py#L416-L417)）；
- 流式：**每读到一行 SSE 才查一次**（[openai_compat.py:562-568](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/provider/openai_compat.py#L562-L568)）；
- 非流式：`await _post(...)` 整段没有任何检查（[openai_compat.py:459](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/provider/openai_compat.py#L459)），响应回来之后才在 [turn_loop.py:1659](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/loop/turn_loop.py#L1659) 判 `cancel`。
- 读超时 `_TIMEOUT_S = 120.0`（[openai_compat.py:36](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/provider/openai_compat.py#L36)）。

**实测三组**（假端点可控延迟，SIGINT 都在输入后 1.0 s 发出）：

| 场景 | 端点在干什么 | 端点在 SIGINT 后还剩多久 | 回到提示符 |
|---|---|---|---|
| 流式，首字节延迟 3 s | 还没发第一块 | 2.0 s | **2.08 s** |
| `--no-stream`，延迟 5 s | 整个响应还没发 | 4.0 s | **4.1 s** |
| `--no-stream`，延迟 8 s，连按 7 次 Ctrl-C | 同上 | 7.0 s | **7.11 s**（多按没有加速） |

结论：**Ctrl-C 不是“取消请求”，是“请求回来后不再往下走”**。端点越慢，Ctrl-C 越像没反应；最坏一档是端点一直不出数据 → 卡到 120 s 读超时，而且那一轮的收尾理由会变成 `PROVIDER_TIMEOUT`/`PROVIDER_ERROR`（走 [turn_loop.py:1645-1657](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/loop/turn_loop.py#L1645-L1657) 的 `_provider_error`），不是 `ABORTED`（后一条是按代码路径推断，未实测到 120 s）。

### 1.4 “前台退出、子进程还在跑”的两条真窗口（measured）

1. **脱组后代**：`setsid … &` 起的孙子进程不在原进程组里，`killpg` 收不到。实测 `setsid sh -c '… >> leaked.txt …' & sleep 30` + Ctrl-C：提示符 0.05 s 就回来了，`leaked.txt` 仍在长（56 → 76 B / 2 s），孙进程仍活。`REGISTRY.release_if_tree_gone` 只探根所在的组（[process_containment.py:43-50](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/tools/process_containment.py#L43-L50)），组已经没了就注销，退出时的 `kill_all` 也找不到它。
2. **宿主自己被强杀**：`kill -9` 掉 `minihns` 之后，bash 子树（自己的 session/组）继续跑。实测 kill 后 10 s，`tick.txt` 还在长（272 → 277 B），孤儿 PID 仍在；日志停在 `tool/call`，没有 `tool/result`。

第 2 条不是 Ctrl-C 的路径，但它是“前台没了、子进程还在跑”的真实形态，且不可自愈（进程已死，没有收尾者）。

---

## 2. 问题 2：文件是否已被改乱

### 2.1 `write` / `edit` 的写路径（静态 + 实测）

```python
# src/mini_harness/tools/file_tools.py:151
target.write_text(args.content, encoding="utf-8")
# src/mini_harness/tools/file_tools.py:187
target.write_text(body.replace(args.old_string, args.new_string, count), encoding="utf-8")
```

`Path.write_text` = `open(mode='w')`（**这一刻就截断**）+ 写 + 关，没有临时文件、没有 `os.replace`、没有备份。同一个函数里没有任何回滚分支：写失败只把 `OSError` 冒到 [dispatch.py:199-208](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/tools/dispatch.py#L199-L208) 变成 `TOOL_IO_FAILED`。

**实测 A（模拟磁盘写满 `RLIMIT_FSIZE`，写在路径中间失败）**：

```
原文件 3,145,736 B → 写完失败后 104,857,600 B，文件头 b'AAAAAAAA'
write_file 抛出 OSError: [Errno 27] File too large
```

原内容全丢，留下半截新内容，工具只报 I/O 失败。

**实测 B（同样条件下 `edit` 走同一条 `write_text`）**：静态即可判定同一形状，不再重复跑。

### 2.2 Ctrl-C 本身能不能打断写（不能）

轮内 SIGINT 只置 `asyncio.Event`（1.1），且 `write_file` / `edit_file` 是 `async def` 但内部**没有 await**，取消信号只能在它返回之后被消费。所以：

- 面向 `write`/`edit`：Ctrl-C 不会把文件写成半截（**不存在**）；
- 但这个“保护”来自实现细节（同步写 + 事件式取消），不是原子提交；ENOSPC、`SIGTERM`（`sigterm_cleanup` 收完树立刻自杀，[process_containment.py:301-317](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/tools/process_containment.py#L301-L317)）、`SIGKILL`、崩溃都落在同一条非原子路径上。

### 2.3 bash 里的重定向 / 编译器输出（确认存在）

shell 的重定向在命令启动时就截断目标文件；命令被 TERM/KILL 之后什么都不补。

**实测**：`notes.txt` 预置 26 B `ORIGINAL-CONTENT-1234567890`，模型调 `bash` 跑 `printf '半截' > notes.txt; sleep 30`，1.5 s 后 Ctrl-C：

```
notes.txt = 半截   （6 字节）
工具结果：TOOL_CANCELLED
```

模型与人都只知道“命令被打断”，**没有任何一条记录说这个文件已经被改小**；下一轮如果模型没重读这个文件，就会基于旧上下文继续干活。编译器输出（`-o` 覆盖、`tsc --outFile`、`build/` 产物）是同一形状：中断点落在输出文件上，留下半成品或 0 字节文件。

### 2.4 附带发现：日志本身不是原子提交

`EventLog.append` 每条记录一次 `open("a")` + 一行 `write` + `close`，无 fsync（[writer.py:78-102](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/events/writer.py#L78-L102)）。**实测**把会话目录写满（`RLIMIT_FSIZE=9000`）：日志正好 9000 B，最后一行是半条 JSON（`Unterminated string`），进程 `LOG_WRITE_FAILED` 退出码 1，之后 `replay` 与 `resume` 都是 `LOG_UNREADABLE`（见 3′）。

---

## 3. 问题 3：会话是否会被打死

### 3.1 三条取消路径的请求体都配平（measured）

假端点带“严格配对校验”（tool 消息必须紧跟带同名 `tool_call_id` 的 assistant，assistant 的每个 `tool_calls` 后面必须有 tool 结果），不合规就 400 —— 等效于会挑刺的端点。三个场景的**第二次请求**（Ctrl-C 后继续输入）全部 0 错误：

| 取消时机 | 日志收尾 | 第二次请求体 |
|---|---|---|
| bash 执行中 | `tool/result(TOOL_CANCELLED)` + `tool/cancelled` + `error/abort` | `system, user(一), assistant[tool_calls=call_1], tool(call_1), user(二)` |
| 模型还没回任何东西（流式，首字节前） | `model/attempt(aborted)` + `error/abort` | `system, user(一), user(二)`（连续两条 user） |
| 非流式响应已回、还没派发工具 | `tool/call` + `tool/result(ABORTED_BEFORE_DISPATCH)` | `system, user(一), assistant[tool_calls=call_1], tool(call_1), user(二)` |
| 只在“思考”阶段（reasoning 已到、正文没到） | `model/response(finish_reason=interrupted, tool_calls=[])` | `system, user(一), assistant(content="", reasoning_content="让我想想这件事"), user(二)` |

代码侧一一对上：

- 中断的流式回合写 `tool_calls: []`（[turn_loop.py:743-763](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/loop/turn_loop.py#L743-L763)），不制造悬空调用；
- 已声明但没派发的调用补一对 `tool/call` + `ABORTED_BEFORE_DISPATCH`（[turn_loop.py:533-546](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/loop/turn_loop.py#L533-L546)、[turn_loop.py:548-555](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/loop/turn_loop.py#L548-L555)）；
- 被打断的调用写 `TOOL_CANCELLED` 并紧跟 `tool/cancelled`（[turn_loop.py:500-506](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/loop/turn_loop.py#L500-L506)）；
- 就算日志真的缺了配对（比如进程被 `kill -9`），读方 `fold` 会补一条 `TOOL_OUTCOME_UNKNOWN` 的 tool 消息（[fold.py:219-221](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/events/fold.py#L219-L221)、[fold.py:334-342](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/events/fold.py#L334-L342)）。

**实测兜底**：把 1.4 那个被 `kill -9` 打断的会话 `--resume` 起来，第一条请求体是

```
system / user(第一条输入) / assistant[tool_calls=call_1] / tool(call_1)=TOOL_OUTCOME_UNKNOWN / user(继续)
```

校验 0 错误。**“不配对 tool_call → 400 → 会话打死”这条链在 main 上不成立。**

### 3.2 但“被打死”另有两条（measured）

**① 日志半条 = 会话永久不可读。** 见 2.4：写满之后最后一行是半条 JSON，`replay` / `resume` 都返回

```
LOG_UNREADABLE: …: Unterminated string starting at: line 1 column 227 (char 226)   退出码 1
```

这跟取消无关，但它是“会话真死”的唯一形态：日志是唯一真源（不变量 A），坏一行即整份不可用，且没有修复/截断入口。

**② 端点持续 400：不杀进程，但每轮必败且退出码 0。** 假端点对每次请求都回 400：

```
> [轮] 收尾 PROVIDER_ERROR：PROVIDER_HTTP_STATUS HTTP 400：msg[3]: assistant content 不能为空
> [轮] 收尾 PROVIDER_ERROR：…（第二条输入同样）
EXIT=0
```

`PROVIDER_ERROR` 属于 `STOP_REASONS`（[main.py:1148-1155](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/cli/main.py#L1148-L1155) 只拦“不在 STOP_REASONS 里”的），所以会话继续；而那条被端点拒绝的消息**永远留在上下文里**，用户继续输入只是重复同一次 400。对脚本/CI 更糟的是最终退出码仍是 0。

顺带的风险（推断，未连真端点验证）：3.1 表里最后一行的 `assistant(content="", reasoning_content=…)` 会被原样回传（`_wire_messages` 有 blocks 就重建 `content`/`reasoning_content`，tools 侧无过滤，[openai_compat.py:57-100](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/provider/openai_compat.py#L57-L100)）。DeepSeek reasoner 系文档要求不要把 `reasoning_content` 传回下一轮；严格网关也可能拒 `content: ""` 的 assistant。这条只在“在思考阶段被 Ctrl-C”时出现，能自愈的只有等到压缩把那段遮蔽掉。

---

## 4. 最小复现步骤（可执行，全部本地、无真实端点）

前提：`uv sync --frozen`（装好 `.venv`），Linux/macOS。命令里的路径以本目录为 `$R`。

```bash
R=/workspace/mini-harness-ewz45s2t/docs/reports/ctrl-c-chat-main-dd45448
PY=/workspace/mini-harness-ewz45s2t/.venv/bin/python

# ① Ctrl-C 落在 bash 执行中：取消、杀树、配平、退出码
$PY $R/drive.py --scenario bash_hang
# 看：SIGINT→提示符 ~0.05 s；tick 不再增长；日志 tool/result 后跟 error/abort；
#     第二次请求 assistant[tool_calls] + tool 配对；退出码 0

# ② 忽略 SIGTERM 的命令：等满 3 s 的宽限
$PY $R/drive.py --scenario bash_term_ignored

# ③ 流式首字节慢 3 s，输入后 1 s 按 Ctrl-C：等 2 s 才回来
$PY $R/drive.py --scenario slow_stream --sigint-after 1.0 --delay 3.0

# ④ 非流式延迟 5 s：等 4.1 s；连按 7 次 Ctrl-C 也没有加速
$PY $R/drive.py --scenario slow_bash --stream off --sigint-after 1.0 --delay 5.0
$PY $R/drive.py --scenario slow_bash --stream off --sigint-after 1.0 --delay 8.0 --repeat 6

# ⑤ 思考阶段被取消：下一轮请求体带 assistant(content="", reasoning_content=…)
$PY $R/drive.py --scenario reasoning_slow --sigint-after 1.0
python3 -c "import json;[print(m) for m in json.load(open('/tmp/repro-last-body.json'))['messages']]"

# ⑥ bash 重定向 + Ctrl-C：原文件被截断
rm -rf /tmp/repro-run && mkdir -p /tmp/repro-run/ws
printf 'ORIGINAL-CONTENT-1234567890\n' > /tmp/repro-run/ws/notes.txt
$PY $R/drive.py --scenario bash_truncate --sigint-after 2.0
cat /tmp/repro-run/ws/notes.txt        # 只剩「半截」

# ⑦ 脱组后代在 Ctrl-C 之后继续跑
$PY $R/drive.py --scenario bash_detach --sigint-after 2.0
sleep 2 && wc -c /tmp/repro-run/ws/leaked.txt   # 还在长

# ⑧ 宿主被 kill -9：bash 子树变孤儿
$PY $R/drive.py --scenario bash_hang --hard-kill
sleep 10 && wc -c /tmp/repro-run/ws/tick.txt    # 还在长

# ⑨ 半截日志 = 会话永久不可读（磁盘写满）
rm -rf /tmp/tlog && mkdir -p /tmp/tlog/ws /tmp/tlog/sessions
printf '[{"content":"回复一","finish_reason":"stop"},{"content":"回复二","finish_reason":"stop"},{"content":"回复三","finish_reason":"stop"}]' > /tmp/tlog/fx.json
cd /tmp/tlog/ws && printf '一\n二\n三\n' | \
  $PY $R/rlimit_run.py 9000 /workspace/mini-harness-ewz45s2t/.venv/bin/minihns chat \
    --provider mock --fixture /tmp/tlog/fx.json --session-dir /tmp/tlog/sessions
SID=$(basename /tmp/tlog/sessions/*.jsonl .jsonl)
/workspace/mini-harness-ewz45s2t/.venv/bin/minihns replay "$SID" --session-dir /tmp/tlog/sessions   # LOG_UNREADABLE
```

`drive.py` 会在 `/tmp/repro-run/` 留：会话日志、`requests.jsonl`（端点收到的每个请求体）、`repro-last-body.json`；每轮都打“SIGINT→提示符”耗时、子进程是否还在长、退出码、日志类型序列、每个请求的 role/tool_calls 配对表。

---

## 5. “Ctrl-C 后继续输入”实际风险排序

按“会不会让人以为没事、实际已经出事”排序：

1. **慢端点上的假取消**（高频、可感知）：非流式/首字节未到/读超时窗口里 Ctrl-C 看着像没反应，最多约 120 s；连按无效。用户很容易以为卡死，改用 `kill -9` → 直接掉进第 3 条。
2. **bash 侧写副作用不可逆**（高频、不可见）：任何 `> file`、`-o`、`rm`、`mv`、增量写，被中断后留下半截且 `tool/result` 不记这件事；下一轮模型基于旧上下文继续干，比“报错”危险得多。
3. **孤儿进程**（低频、脏）：`setsid`/`nohup`/自身误 `kill -9` 之后，后台命令（含长跑编译、watch、serve）继续占用端口与 CPU，下一次会话可能与它抢资源。
4. **日志半条 = 会话永久报废**（极低频、致命）：写满/写中途崩溃让整份日志不可读，`replay`/`resume` 无入口；`docs/CURRENT` 里的“不变量 A 唯一真源”在这一步没有恢复手段。
5. **`write`/`edit` 半截覆盖**（低频、致命）：Ctrl-C 本身打不断，但同一路径上的 SIGTERM/ENOSPC/崩溃都会把原文件换成半截新文件，没有备份也没有回滚。
6. **思考阶段取消后的“空 assistant + reasoning_content”**（低频、端点相关、可自愈）：可能被严格端点 400，重复失败到压缩遮蔽为止。
7. **不配对 `tool_call` → 400 → 会话死**：**不存在**，无需排期。

---

## 6. 与 `exp/agent-team-0.1.5` 的差异（结论必须分开写）

`#186` **只改测试**，运行时分毫未动：

- `3da2602 test(cli): windows Ctrl-C 改用控制台广播投递（#186）` 与 `b0c7fde` 的全部改动只有 `tests/cli_blackbox.py`（99+/105-）：
  - main 的 `_send_ctrl_c` 是 `FreeConsole()` + `AttachConsole(pid)` + `GenerateConsoleCtrlEvent(CTRL_C_EVENT, pid)`（[cli_blackbox.py:217-237](file:///workspace/mini-harness-ewz45s2t/tests/cli_blackbox.py#L217-L237)）；
  - exp 改成“起一次性 helper：`FreeConsole` → `AttachConsole(目标控制台)` → `GenerateConsoleCtrlEvent(CTRL_C_EVENT, 0)`”，并在 spawn 前 `SetConsoleCtrlHandler(None, False)` 清掉 runner 继承下来的“忽略 Ctrl-C”位。
- `git diff dd45448 origin/exp/agent-team-0.1.5 -- src/mini_harness/cli/main.py`：**没有一处** SIGINT/SIGTERM 相关改动（差异是 `STOP_TEAM_BUDGET_EXCEEDED`、`plan/mode.policy`、`session_stop_reason`）。
- `turn_loop.py` 的 +194 行是 team 消息轮询，取消相关的 `cancel` 用法逐条未变。

所以：**本文所有关于 SIGINT 语义的结论在 main 与 exp 上同时成立**；差别只在“Windows 上那条真 Ctrl-C 黑盒能不能把信号送进去”——main 上送不进去（测试是红的/形同虚设），exp 上送得进去。补充事实：`test_ctrl_c_mid_turn_prints_the_aborted_note` 与 `test_ctrl_c_at_the_prompt_ends_the_session_without_traceback` 都带 `skipif(sys.platform != "win32")`（[test_cli_chat.py:846](file:///workspace/mini-harness-ewz45s2t/tests/test_cli_chat.py#L846)、[test_cli_chat.py:892](file:///workspace/mini-harness-ewz45s2t/tests/test_cli_chat.py#L892)），Linux 门禁上这两条**根本不跑**；Linux 侧只有一条 handler 单测（[test_cli_chat.py:1098](file:///workspace/mini-harness-ewz45s2t/tests/test_cli_chat.py#L1098)）证明“经 `call_soon_threadsafe` 叫醒”，没有真 SIGINT 的黑盒。**“轮内真 Ctrl-C”这条路径在任何平台上都没有被 CI 真正覆盖过**（Windows 上此前送不进、修复只在 exp；Linux 上 skip）。

---

## 7. 边界与未验证

- **没有连真实端点**：400 只来自自建假端点；`reasoning_content` 回传、`content: ""` 被拒，属于按厂商文档推断，不是实测。
- **Windows 未实测**：本机是 Linux；`taskkill`/job object 那条（[process_containment.py:125-128](file:///workspace/mini-harness-ewz45s2t/src/mini_harness/tools/process_containment.py#L125-L128)）只按代码读。
- **`host` 入口（`cli/host.py:1123`）没跟**：结构与 chat 同形（SIGINT/SIGTERM/SIGBREAK 塌成同一个停止事件），但本次没实测。
- **120 s 读超时**那条是代码路径推断，没有真等到 2 分钟。
- 复现脚本是分析用的一次性件，不进仓库、不参与门禁；worktree 里只多了本目录（未提交）。
