# m15a-process-containment — UAT 场次手册（骨架，待人跑）

**状态**：**待人跑**。机器那一半（判据 / 真端点 / 变异）在 apply 阶段补；这一半验的是**人眼看 `ps` 的手感**：树到底死没死、超时到底等了多久。

**管道预跑（2026-11-29，不算手感验收）**：场 1–4 的 fixture 已按本手册原样跑过一遍，读数 2.034s / 5.036s / 后台 pid 消失 / `rc=-15`（shell 记 143），四场机制均成立。人跑时按下面的判据看 `ps` 即可。

**为什么用 `mock` provider**：这几场判的是进程行为，不是模型行为。用 fixture 钉死「哪条命令、几秒超时」，人只需要看墙钟与 `ps`，模型不参与变量。

## 跑之前的准备

```bash
cd /Users/vincento/work/develop/mini-harness
mkdir -p .tmp/uat-m15a/{ws,sessions}
cat > .tmp/uat-m15a/fixture-timeout.json <<'JSON'
[
  {
    "content": "跑一条会超时的命令",
    "finish_reason": "tool_calls",
    "tool_calls": [
      {"id": "c1", "name": "bash", "arguments": {"command": "trap 'echo cleaned > cleaned.txt; exit 0' TERM; sleep 60", "timeout_seconds": 2}}
    ]
  },
  {"content": "收到", "finish_reason": "stop"}
]
JSON
```

跑法（每场换 fixture 与 `--session-dir`，避免日志串场；下面以场 1 为例，场 2/3/4 把 `s1` 换成对应编号）：

```bash
uv run minihns run -p "跑一条命令" --provider mock \
  --fixture .tmp/uat-m15a/fixture-timeout.json \
  --workspace .tmp/uat-m15a/ws --session-dir .tmp/uat-m15a/sessions/s1 \
  --sandbox workspace-write --yes
```

## 场次表

| # | 怎么跑 | 看什么 | 通过判据 | 状态 |
|---|---|---|---|---|
| 1 | fixture：`trap 'echo cleaned > cleaned.txt; exit 0' TERM; sleep 60`，`timeout_seconds: 2` | TERM 友好的命令有没有清理窗口 | 墙钟 ≈ 2.0–2.2 秒（不是 5 秒，说明没走到 SIGKILL；预跑 2.034s）；`ws/cleaned.txt` 存在；结果 `TOOL_TIMEOUT`；`ps` 查不到这条 `sleep` | 未跑 |
| 2 | fixture：`trap '' TERM; sleep 60`，`timeout_seconds: 2` | 忽略 TERM 的命令被强杀 | 墙钟 ≈ 5.0–5.2 秒（2 + 3 秒 grace + 收尾；预跑 5.036s）；`ps` 查不到；结果仍是 `TOOL_TIMEOUT` | 未跑 |
| 3 | fixture：`sleep 60 >/dev/null 2>&1 & echo $!`，随后一条 `stop` 轮；记 stdout 里的 pid | 正常退出时 atexit 收尾 | `minihns run` 退出后，刚记的 pid 已不存在；退出码 0 | 未跑 |
| 4 | 同 2 的 fixture 但 `timeout_seconds: 600`；起进程时 `uv run … & echo $!` 记宿主 pid | `run` 收到 SIGTERM | `kill -TERM <宿主 pid>` 后宿主退出码 **143**；`ps` 查不到 `sleep`；stderr 无「仍可见」告警 | 未跑 |
| 5（边界记录，**不作判据**） | 同 4，但 `kill -9 <宿主 pid>` | POSIX 硬杀的已知边界 | **预期有残留**（设计 D4：无 pdeathsig、无旁观者）。只记录残留 pid 与清理动作；这场不是通过判据 | 未跑 |

## 观察记录

（人跑后填：日期、会话 id、墙钟、`ps` 输出、任何偏差。）

## 已知偏差与手册修订

- 场 1/2 的墙钟包含一个 grace（最多 3 秒），`timeout_seconds` 不是墙钟上限——这是设计 D2 的取舍，不是卡死。
- 场 3 的命令必须把后代的 stdout/stderr 重定向掉（`>/dev/null 2>&1`）：不重定向时管道仍被后代握着，`communicate()` 会等到超时（design D6 的 deferred），看到的现象是「命令早就返回了、工具却报超时」。
- Windows 场次另立：本机 macOS 跑不了 job object 的真行为，触发条件是「有人在 Windows 上跑无人值守」。
