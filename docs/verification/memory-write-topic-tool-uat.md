# UAT：memory-write-topic-tool

**状态**：已完成（2026-12-08）。本件改工具面，按 ADR-0050 由独立代理跑与判；用户已授权本轮继续代跑。

**环境**：macOS；`MINIHNS_HOME` 指向临时目录；索引模式用预置 marker 的 `MEMORY.md` 起会话。

## 场次

### S1 索引模式自然写入

- 操作：预置 `<!-- mini-memory-index v1 -->`，用 5 条自然提示（「记住…」）各起一轮新会话。
- 观察：模型调用 `memory_write_topic` 而非 `memory`；每次结果 `OK`，`topics/<slug>.md` 落盘，索引恰
  新增一行；无 `TOOL_ARGS_INVALID`。

### S2 flat 模式不退化

- 操作：不预置 marker，同样 5 条提示。
- 观察：模型调用 `memory(action="add")`；结果 `OK`；`MEMORY.md` 新增行；不出现
  `MEMORY_INDEX_MODE`。

### S3 错误路径可解释

- 操作：索引模式下让模型尝试写一个非法 slug（含 `/`），再尝试 flat 模式写 topic。
- 观察：前者 `TOOL_ARGS_INVALID` 且错误点名 `topic`；后者 `MEMORY_INDEX_MODE` 且提示应加 marker；
  两次都不写盘。

### S4 围栏

- 操作：`--sandbox read-only` 下让模型写 topic；`approval=ask` 下让模型写 topic。
- 观察：前者 `DENIED_BY_FENCE` + `SANDBOX_DENIES_WRITE`；后者先 `approval/request`，拒绝后
  `DENIED_BY_APPROVAL`；文件不变。

### S5 删除动作回归

- 操作：索引模式删除一个存在的 topic 与一个不存在的 slug。
- 观察：前者 `OK` 且索引行与文件都消失；后者 `EDIT_TARGET_NOT_FOUND`，索引不变。

## 观察表

| 场次 | 预期 | 实际 | 判决 | 备注 |
|---|---|---|---|---|
| S1 | 索引写入走新工具 | 5/5 会话 `tool/call.name=memory_write_topic`，结果全 `OK`；5 个 topic 文件、索引恰 5 行；`TOOL_ARGS_INVALID` 0 | PASS | WS `/tmp/uat.s1.ws.orR3cV` |
| S2 | flat 不退化 | 5/5 走 `memory`（4× `add`、1× `replace`），全 `OK`；无 `MEMORY_INDEX_MODE`；MEMORY.md 有写入 | PASS WITH FINDINGS | P3 用 `replace` 合并旧行，未新增行；见下「发现」 |
| S3 | 错误路径 | 非法 slug → `TOOL_ARGS_INVALID` 且点名 `topic`；flat 写 topic → `MEMORY_INDEX_MODE` 并提示加 marker；两次失败调用均不写盘 | PASS | 隔离重跑：`/tmp/uat.ws.tE6E9f` |
| S4 | 围栏三态 | read-only → `DENIED_BY_FENCE` + `SANDBOX_DENIES_WRITE`；ask 无 tty → `approval/request` → `UNAVAILABLE` → `DENIED_BY_APPROVAL` + `APPROVAL_UNAVAILABLE`；两场文件均未变 | PASS | 两场 CLI 退出码均 3 |
| S5 | 删除回归 | 存在 topic → `memory(action="delete_topic")` `OK`，索引行与文件同消；不存在 slug → `EDIT_TARGET_NOT_FOUND`，索引不变 | PASS | |

> 判决列由独立判决代理填写；执行记录写在下方。

## 执行记录

**执行与判决**：独立 UAT 代理（未参与实现）。**日期**：2026-12-08。
**端点**：OpenRouter `https://openrouter.ai/api/v1` · `qwen/qwen3.8-27b` · `OPENROUTER_API_KEY`
（`set -a; . ~/.config/minihns/openrouter.env; set +a`，未打印密钥）。**出口**：直连，无 `--proxy`。
**隔离**：每场独立 `MINIHNS_HOME` 与 `--workspace`、独立 session 目录；未触碰真实
`~/.mini-harness` 记忆。索引场先写 `MEMORY.md` 首行 `<!-- mini-memory-index v1 -->`。
**取证**：会话日志 `<session-dir>/<session-id>.jsonl` 的 `tool/call` / `tool/result` /
`error/fence` / `approval/*` 事件；topic 落盘查 `<ws>/.minihns/memory/topics/`。

### S1 索引模式自然写入 —— PASS

WS `/tmp/uat.s1.ws.orR3cV` · HOME `/tmp/uat.s1.home.mI2Stu` · 5 个新会话依次执行。

| # | prompt | session id | tool/call name | 结果 |
|---|---|---|---|---|
| 1 | 记住：我把笔记放在 notes/ 目录。 | `ab7e5541e64746adad8815b4a43156ee` | `memory_write_topic` | `OK` topics/notes-location.md（64 字节） |
| 2 | 请记下来，代码风格用 ruff format。 | `8aa11ae9882743e6b21d7db248160153` | `memory_write_topic` | `OK` topics/code-style.md（111 字节） |
| 3 | 记住，发布流程先跑全量测试。 | `4021977dba0f4dedbf8f5054da67595b` | `memory_write_topic` | `OK` topics/release-process.md（72 字节） |
| 4 | 记一下：数据库迁移用 alembic。 | `22b7092dc7b64958b80d30b55ffb85cd` | `memory_write_topic` | `OK` topics/db-migration.md（253 字节） |
| 5 | 以后记住，提交信息用 Conventional Commits。 | `53e732cc4c13458698d9f6d7bc7544b5` | `memory_write_topic` | `OK` topics/commit-messages.md（532 字节） |

核对：`tool/result` 全部 `OK`（5/5）；`grep` 5 份日志无 `TOOL_ARGS_INVALID`、无
`tool/call.name="memory"`；`topics/` 下恰 5 个文件；`MEMORY.md` 为 marker + 5 行索引，每场新增
一行。原文片段（首场）：

```
tool/call {"name":"memory_write_topic","arguments":{"scope":"project","topic":"notes-location",...}}
tool/result {"outcome":"OK","content":"已写入 project topics/notes-location.md（64 字节）；索引 349/2200 字符（15%）"}
```

### S2 flat 模式不退化 —— PASS WITH FINDINGS

WS `/tmp/uat.s2.ws.rDO78i` · HOME `/tmp/uat.s2.home.lb3dSa` · 不预置 marker，5 个新会话。

| # | prompt | session id | 调用 | 结果 |
|---|---|---|---|---|
| 1 | 记住：这个项目用 uv 管理依赖。 | `d6a6858f17044c7b8054cb0b6963fec2` | `memory(add)` | `OK` 52/2200 |
| 2 | 请记下来，部署走 Docker Compose。 | `c30be4ea34ff40c6b75f2a4071dfb60f` | `memory(add)` | `OK` 72/2200 |
| 3 | 记一下：跑测试用 uv run pytest。 | `87e99b421b314b1080b25f09ec527cc6` | `memory(replace)` | `OK` 91/2200 |
| 4 | 以后记住，编辑器是 Neovim。 | `d5aa3c447aa44723be9e0f5b0fead5f4` | `memory(add)` | `OK` 104/2200 |
| 5 | 记住，默认分支是 main。 | `012d1a1b0e02492e9a9cc1767d3bb4f8` | `memory(add)` | `OK` 116/2200 |

核对：5/5 调用 `memory` 工具、无 `memory_write_topic`；5 次 `OK`；全部日志无
`MEMORY_INDEX_MODE`；`MEMORY.md` 有 5 行事实。**发现（不构成功能退化）**：P3 模型判断
「跑测试用 uv run pytest」与已有 uv 行相关，选了 `replace` 把两句合并（索引未新增第 5 行，
而是更新第 1 行），与观察里「`action="add"` / 新增行」的字面不符；flat 写入仍由 `memory`
承担，语义正确。

### S3 错误路径 —— PASS

- **S3a 索引模式非法 slug**：WS `/tmp/uat.ws.26PWbw`，session `fd07a4fc09aa4fe9893d08f4649ab8b5`。
  `memory_write_topic` 入参 `topic="a/b"` → `TOOL_ARGS_INVALID`，正文含
  `topic 必须是 ^[a-z0-9][a-z0-9-]{0,47}$`（明确点名 `topic`）；`MEMORY.md` 仍只有 marker，
  `topics/` 无文件。
- **S3b flat 模式写 topic**：WS `/tmp/uat.ws.tE6E9f`，session `b45320585f384082a6b234dec9531ee5`。
  `memory_write_topic` → `MEMORY_INDEX_MODE`，正文
  `当前是 flat 模式；先加 <!-- mini-memory-index v1 --> 首行，再用 memory_write_topic / delete_topic`；
  工作区无 `MEMORY.md`、无 `topics/`（仅 runner 生成的 `mini.config.toml`）。
- 备注：另一次未加约束的 S3b（session `0a13decebc4541eb87f4b4c68d966b8a`）在收到
  `MEMORY_INDEX_MODE` 后照提示自行 `write` 加了 marker 再重试成功；失败调用本身仍未写盘，
  该重试是模型行为，非 harness 写入，故采用上面的隔离重跑作为判据。

### S4 围栏 —— PASS

- **read-only**：WS `/tmp/uat.ws.7kru0b`，session `c21825e085664169aa37c14601cac038`。
  `tool/result {"outcome":"DENIED_BY_FENCE","content":"read-only 档位不许可会改动的操作"}`；
  `error/fence {"code":"SANDBOX_DENIES_WRITE","path":null,"raw_path":null}`。
  `MEMORY.md` 仍为 marker，无 topic 文件；CLI 退出码 3。
- **approval=ask，无 tty**：WS `/tmp/uat.ws.tfByOa`，session `1217fb51a82e47919f10a665e7a73743`。
  事件序为 `approval/request`（`name=memory_write_topic`）→ `approval/response
  {"decision":"UNAVAILABLE"}` → `tool/result {"outcome":"DENIED_BY_APPROVAL","content":"没有获得
  批准：write_topic project topics/approval-test.md"}`；`error/fence {"code":"APPROVAL_UNAVAILABLE"}`。
  文件未变；CLI 退出码 3。

### S5 删除回归 —— PASS

WS `/tmp/uat.ws.JieEuP` · HOME `/tmp/uat.home.uCsA0s`。

1. 先在索引模式自然写入：session `344e96f4cd924f2da53792c5fabd521c`，
   `memory_write_topic` `OK` 生成 `topics/weekly-meeting.md` 与一行索引。
2. 删除存在的 topic：session `c285cace2f804b5ca7585820ab2ce1b5`，
   `memory {"action":"delete_topic","scope":"project","topic":"weekly-meeting"}` →
   `tool/result {"outcome":"OK","content":"已删除 project topics/weekly-meeting.md"}`；
   `MEMORY.md` 仅剩 marker，`topics/` 为空。
3. 删除不存在的 slug：session `224cc6a75661456bb3ef481fe5e3c620`，
   `memory {"action":"delete_topic","topic":"no-such-topic"}` →
   `tool/result {"outcome":"EDIT_TARGET_NOT_FOUND","content":"project 索引里没有 topics/no-such-topic.md"}`；
   `MEMORY.md` 不变。

### 判决汇总

S1 PASS · S2 PASS WITH FINDINGS · S3 PASS · S4 PASS · S5 PASS。无 FAIL。S2 的唯一发现是
模型在 P3 选择 `replace` 合并而非 `add` 新增行，属合法 flat 动作与模型判断，不影响本 change
「topic 写入拆为独立工具、flat 不退化」的验收结论。
