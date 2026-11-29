# m15a-process-containment — UAT 场次手册（已代跑）

**状态**：**已代跑（2026-11-29，agent；非人跑手感验收）**。五场判据全部符合，读数见「代跑记录」。机器那一半（判据 / 真端点 / 变异）在 apply 阶段补；这一半原本验的是**人眼看 `ps` 的手感**——本次执行环境拒绝 `ps`，改用 `os.kill` / `os.killpg` 的内核原语等价判定（`ps` 显示的就是这份事实；真实人跑时仍可按原判据看 `ps`）。

**管道预跑（2026-11-29，不算手感验收）**：场 1–4 的 fixture 已按本手册原样跑过一遍，读数 2.034s / 5.036s / 后台 pid 消失 / `rc=-15`（shell 记 143），四场机制均成立。人跑时按下面的判据看 `ps` 即可。

**为什么用 `mock` provider**：这几场判的是进程行为，不是模型行为。用 fixture 钉死「哪条命令、几秒超时」，人只需要看墙钟与 `ps`，模型不参与变量。

## 跑之前的准备

```bash
cd /Users/vincento/work/develop/mini-harness
mkdir -p .tmp/uat-m15a/{ws,sessions/s1,sessions/s2,sessions/s3,sessions/s4,sessions/s5}

cat > .tmp/uat-m15a/f1.json <<'JSON'
[
  {"content": "跑一条会超时的命令", "finish_reason": "tool_calls",
   "tool_calls": [{"id": "c1", "name": "bash", "arguments": {"command": "trap 'echo cleaned > cleaned.txt; exit 0' TERM; sleep 60", "timeout_seconds": 2}}]},
  {"content": "收到", "finish_reason": "stop"}
]
JSON

cat > .tmp/uat-m15a/f2.json <<'JSON'
[
  {"content": "跑一条会超时的命令", "finish_reason": "tool_calls",
   "tool_calls": [{"id": "c1", "name": "bash", "arguments": {"command": "trap '' TERM; sleep 60", "timeout_seconds": 2}}]},
  {"content": "收到", "finish_reason": "stop"}
]
JSON

cat > .tmp/uat-m15a/f3.json <<'JSON'
[
  {"content": "起个后台", "finish_reason": "tool_calls",
   "tool_calls": [{"id": "c1", "name": "bash", "arguments": {"command": "sleep 60 >/dev/null 2>&1 & echo $!", "timeout_seconds": 5}}]},
  {"content": "收到", "finish_reason": "stop"}
]
JSON

cat > .tmp/uat-m15a/f4.json <<'JSON'
[
  {"content": "跑一条长命令", "finish_reason": "tool_calls",
   "tool_calls": [{"id": "c1", "name": "bash", "arguments": {"command": "trap '' TERM; sleep 60", "timeout_seconds": 600}}]},
  {"content": "收到", "finish_reason": "stop"}
]
JSON
```

跑场 1/2/3（`time` 打墙钟；场 2 的 `sleep` 最长活 5 秒，场 1 约 2 秒）：

```bash
time uv run minihns run -p "跑一条命令" --provider mock \
  --fixture .tmp/uat-m15a/f1.json \
  --workspace .tmp/uat-m15a/ws --session-dir .tmp/uat-m15a/sessions/s1 \
  --sandbox workspace-write --yes

time uv run minihns run -p "跑一条命令" --provider mock \
  --fixture .tmp/uat-m15a/f2.json \
  --workspace .tmp/uat-m15a/ws --session-dir .tmp/uat-m15a/sessions/s2 \
  --sandbox workspace-write --yes

uv run minihns run -p "跑一条命令" --provider mock \
  --fixture .tmp/uat-m15a/f3.json \
  --workspace .tmp/uat-m15a/ws --session-dir .tmp/uat-m15a/sessions/s3 \
  --sandbox workspace-write --yes
```

场 4/5 要拿**宿主自己的 pid**：直接用 venv 里的 python 启动，`$!` 就是宿主（`uv run` 会多一层进程，`$!` 只是 uv）。

```bash
.venv/bin/python -m mini_harness.cli.main run -p "跑一条命令" --provider mock \
  --fixture .tmp/uat-m15a/f4.json \
  --workspace .tmp/uat-m15a/ws --session-dir .tmp/uat-m15a/sessions/s4 \
  --sandbox workspace-write --yes &
HOST=$!
sleep 2          # 等 bash 起来
kill -TERM $HOST # 场 5 换成 kill -9 $HOST
wait $HOST; echo "退出码 $?"
```

## 场次表

| # | 怎么跑 | 看什么 | 通过判据 | 状态 |
|---|---|---|---|---|
| 1 | fixture：`trap 'echo cleaned > cleaned.txt; exit 0' TERM; sleep 60`，`timeout_seconds: 2` | TERM 友好的命令有没有清理窗口 | 墙钟 ≈ 2.0–2.2 秒（不是 5 秒，说明没走到 SIGKILL；预跑 2.034s）；`ws/cleaned.txt` 存在；结果 `TOOL_TIMEOUT`；`ps` 查不到这条 `sleep` | 代跑通过 |
| 2 | fixture：`trap '' TERM; sleep 60`，`timeout_seconds: 2` | 忽略 TERM 的命令被强杀 | 墙钟 ≈ 5.0–5.2 秒（2 + 3 秒 grace + 收尾；预跑 5.036s）；`ps` 查不到；结果仍是 `TOOL_TIMEOUT` | 代跑通过 |
| 3 | fixture：`sleep 60 >/dev/null 2>&1 & echo $!`，随后一条 `stop` 轮；记 stdout 里的 pid | 正常退出时 atexit 收尾 | `minihns run` 退出后，刚记的 pid 已不存在；退出码 0 | 代跑通过 |
| 4 | fixture `f4.json`（`trap '' TERM; sleep 60`，`timeout_seconds: 600`）；用 `.venv/bin/python -m …` 起宿主并记 `$!` | `run` 收到 SIGTERM | `kill -TERM <宿主 pid>` 后宿主退出码 **143**；`ps` 查不到 `sleep`；stderr 无「仍可见」告警 | 代跑通过 |
| 5（边界记录，**不作判据**） | 同 4，但 `kill -9 <宿主 pid>` | POSIX 硬杀的已知边界 | **预期有残留**（设计 D4：无 pdeathsig、无旁观者）。只记录残留 pid 与清理动作；这场不是通过判据 | 符合预期（有残留，已清理） |

## 代跑记录（2026-11-29，agent；**非手感验收**）

执行环境拒绝 `ps`（有沙箱与无沙箱模式都拒），五场一律用 `os.kill` / `os.killpg` 判定，另用 macOS
`libproc` 只读枚举辅证。fixture 相对手册的唯一偏差：场 2 / 4 / 5 的命令前加 `echo $$ > pidN.txt;`
便于收尾核对（不改变被验行为）。原始报告：`.tmp/uat-m15a-run/report.md`（已 gitignore）。

| 场 | session | 精确耗时（`tool/call`→`tool/result`） | 读数 | 判定 |
|---|---|---|---|---|
| 1 | `938dbac7…` | **2033.831 ms** | `TOOL_TIMEOUT`；`ws1/cleaned.txt` = `cleaned`；组 `84134` 运行后 ESRCH | 通过 |
| 2 | `e472d259…` | **5039.179 ms** | `TOOL_TIMEOUT`；pid/组 `84255` 事后 ESRCH | 通过 |
| 3 | `f5a88b45…` | 11.610 ms | `OK`，退出码 0；后台 pid `84346` 事后 ESRCH | 通过 |
| 4 | `711e305c…` | N/A（宿主被杀于工具调用中） | 宿主 rc **143**；组 `84423` alive → ESRCH；无「仍可见」告警 | 通过 |
| 5 | `40a98a43…` | N/A（同上） | 宿主 rc **137**；组 `84511` +1s 仍 alive（**预期残留**）；手动 `killpg(SIGKILL)` 后 ESRCH | 符合边界 |

复核（主 agent 独立重算）：场 1/2 的时间戳与上表一致；s4/s5 日志最后一条确为 `tool/call`；全部
`pidN.txt` 的 pid 与组现已 ESRCH；`git status --short` 为空。

## 观察记录

（人跑后填：日期、会话 id、墙钟、`ps` 输出、任何偏差。）

## 已知偏差与手册修订

- 场 1/2 的墙钟包含一个 grace（最多 3 秒），`timeout_seconds` 不是墙钟上限——这是设计 D2 的取舍，不是卡死。
- 场 3 的命令必须把后代的 stdout/stderr 重定向掉（`>/dev/null 2>&1`）：不重定向时管道仍被后代握着，`communicate()` 会等到超时（design D6 的 deferred），看到的现象是「命令早就返回了、工具却报超时」。
- Windows 场次另立：本机 macOS 跑不了 job object 的真行为，触发条件是「有人在 Windows 上跑无人值守」。
