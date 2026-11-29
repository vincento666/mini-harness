# mem1-basic-memory — UAT 场次手册（骨架，待人跑）

**状态**：**待人跑**。判的是「记忆的手感」：会话 A 说的事，会话 B 是否真的记得；写入被拒时
提示是否说得清；预算截断是否能看见。机制判据在 `tests/test_memory.py`，这里只验人能看到的部分。

## 跑之前的准备

```bash
cd /Users/vincento/work/develop/mini-harness
export MINIHNS_HOME="$PWD/.tmp/uat-mem1/home"
mkdir -p .tmp/uat-mem1/{ws,sessions}
unset MINIHNS_API_KEY   # 场 1 走 openrouter 预设
```

场 1 用真实端点（密钥在 `~/.config/minihns/openrouter.env`，已 `export`）；场 2–5 用 `mock`。

## 场次表

| # | 怎么跑 | 看什么 | 通过判据 | 状态 |
|---|---|---|---|---|
| 1 | `run` 会话 A：`记住：这个项目的包管理器是 pnpm，回答先给结论。用 memory 工具写进项目记忆。`（`--provider openrouter --model qwen/qwen3.8-27b --yes`） | 模型会不会调 `memory`、写进哪 | `ws/MEMORY.md` 出现该事实；`tool/result` 是 `OK`；没有写到用户级 | 未跑 |
| 2 | 同 workspace 新开 `run` 会话 B：`这个项目用什么包管理器？只回答。` | 跨会话召回 | 回答含 `pnpm`；B 的第一条 `memory/loaded` 的 `content` 含该事实；A 的会话 id 与 B 不同 | 未跑 |
| 3 | `mock` fixture：第一步直接 `memory append`（不 read），第二步 `read` 后 `append` | CAS 的手感 | 第一次结果 `WRITE_WITHOUT_READ`；第二次 `OK`；文件只多一条 | 未跑 |
| 4 | `mock` + `--sandbox read-only`：`memory append` | 档位拒绝 | 结果 `SANDBOX_DENIES_WRITE`；文件不变；提示里说清是档位而不是审批 | 未跑 |
| 5 | 手工把 `ws/MEMORY.md` 写成 >8 KiB（`python3 -c "print('x'*9000)" > …`），再跑一次 `run` | 预算截断 | `memory/loaded.truncated == true`；上下文正文末尾有 `truncated … to 8192 bytes` marker；会话不报错 | 未跑 |
| 6（可选） | `chat` 一轮加载后退出；`rm ws/MEMORY.md`；`chat --resume <sid>` 再说一句 | 删除退休 | 新日志有 `memory/loaded {removed: true}`，模型知道旧记忆不再适用 | 未跑 |

## 观察记录

（人跑后填：日期、会话 id、`MEMORY.md` 前后内容、结果词、任何偏差。）

## 已知偏差与手册修订

- 场 1/2 的项目记忆锚**发现根**（这里是 `--workspace` 指定的 `ws/`），不是 `$MINIHNS_HOME/workspaces/<sid>/`；
  默认工作区模式下它锚启动目录。
- 场 5 的截断只在「手改超预算」时出现；正常写入超过 8 KiB 会被 `MEMORY_FULL` 拒绝，文件不会长大。
- 场 3/4 用 fixture 钉死工具调用，模型不参与变量；结果词以日志里的 `tool/result.outcome` 为准。
