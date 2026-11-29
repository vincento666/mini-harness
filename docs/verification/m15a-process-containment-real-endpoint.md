# m15a-process-containment — 真端点验证（契约 5.1）

**口径**：真实端点 OpenRouter `qwen/qwen3.8-27b`，管道喂提示词（本 change 的手感判据在人跑的 UAT，
这里只验「真模型真调用时收尾行为成立」）。所有进程读数用 syscall 复核：执行环境的沙箱拒绝 `ps`，
`ps | fallback` 会产出假阴性（见「连带发现」第 3 条）。

## 场次

| 场 | session | 目的 | 结果 |
|---|---|---|---|
| 1 | `5615a37552484dcd9a384849faa93aa3` | 超时阶梯：命令捕获 TERM 后继续循环 | 通过 |
| 2 | `756da609a511411889fdfea7afe36b81` | 会话内 `ps` 查 pgid | **方法失败**，不作判据（沙箱拒绝 `ps`） |
| 3 | `84815d3a277f4ac5a76f1fcaf69be1d3` | 宿主侧观察 pgid（契约第 1 条） | 通过 |

### 场 1：超时阶梯

提示词要求模型用 `bash` 执行（`timeout_seconds=8`）：

```sh
echo $$ > pid.txt; trap 'echo TERM >> term.txt' TERM; while :; do sleep 1; done
```

读数（`sessions/5615a375….jsonl`）：

- `tool/call` → `tool/result`：**11.045 秒** = 8 秒超时 + 3 秒宽限 + 约 45ms 收尾轮询。
  —— 若直接 SIGKILL 或只等直接子进程，这个数会明显偏小。
- `tool/result.outcome` = `TOOL_TIMEOUT`，内容为「命令超过 8 秒没有结束：…」。
- `ws/term.txt` = `TERM`：**SIGTERM 确实送达**，命令自己记录下来后才被 SIGKILL。
- `ws/pid.txt` = `80506`：`os.kill(80506, 0)` 抛 `ProcessLookupError`；`os.killpg(80506, 0)` 抛
  `ProcessLookupError`（ESRCH）——**根进程与整组都已消失**。
- `err.txt` 只有 `工作区 …` 一行，没有「进程树 … 仍可见」告警。

### 场 3：进程组归属（契约第 1 条）

提示词要求模型执行 `echo $$ > pid.txt; sleep 8`（`timeout_seconds=20`）。宿主侧 Python 驱动在
`pid.txt` 出现后立即读 `os.getpgid`：

| 对象 | pid | pgid |
|---|---|---|
| 宿主（`uv` 进程） | 81045 | 81029 |
| bash 子进程 | 81056 | **81056** |

子进程 `pgid == pid`（自成一组，即 `start_new_session` 生效），且不等于宿主组；宿主退出后
`os.getpgid(81056)` 抛 `ProcessLookupError`。

## 命令形状

```zsh
zsh -lc 'set -a; . "$HOME/.config/minihns/openrouter.env"; set +a; \
  cd <repo> && uv run python -m mini_harness.cli.main run \
  -p "$(cat .tmp/uat-m15a-51/prompt.txt)" \
  --provider openrouter --model qwen/qwen3.8-27b --yes --max-steps 4 \
  --workspace .tmp/uat-m15a-51/ws --session-dir .tmp/uat-m15a-51/sessions'
```

## 连带发现

1. **`~/.config/minihns/openrouter.env` 没有 `export`**：变量只在 source 它的那个 zsh 里可见，
   子进程（`uv run` / harness）读不到。首跑因此 `INVALID_ARGUMENT: 环境变量 OPENROUTER_API_KEY 未设置`。
   本次用 `set -a` 包一层绕过；建议在该文件里改成 `export OPENROUTER_API_KEY=…`（未改，属个人配置）。
2. **执行环境拒绝 `ps`**：会话内 `ps` 返回 `/bin/ps: Operation not permitted`。mini 自身没有
   seatbelt 包装，判断是 agent 执行环境的沙箱所致，不是产品行为；UAT 手册不依赖 `ps`，人跑不受影响。
3. **`ps … || echo 不存在` 会造假阴性**：场 1 第一次核对时 `ps` 被拒，`||` 分支打印了「pid 不存在」，
   与真实结论（确实已退出）恰好同形。改用 `os.kill` / `os.killpg` 复查后才有可信读数。
   教训：判据命令的失败必须与「条件不成立」区分开。
