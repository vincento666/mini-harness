# UAT：m15b-write-deny

**状态**：骨架（propose 阶段）。实现完成后再填「执行记录」与「判决」。本件触碰权限与安全面，按 ADR-0050 先问人：**继续由独立代理代跑，还是人来跑**；人未确认前不得把任何场次记为通过。

**环境**：macOS（Seatbelt）。Linux/Windows 的场次只在对应后端可用时跑；不可用时按预期 fail-closed。**无后端平台的模拟**：用测试桩把平台判定伪装成 `win32`（或真在 Windows 上跑），不要只删 `PATH`——那只模拟 `bwrap` 缺失。

## 场次

### S1 默认关闭不改变行为

- 前置：不传 `--os-write-deny`，`--sandbox workspace-write --yes`。
- 操作：模型跑 `bash` 写工作区外的临时文件。
- 观察：文件被创建；`session/start.os_write_deny` 为 `false`；结果与改动前一致。

### S2 开启后工作区内写成功

- 前置：`--os-write-deny --sandbox workspace-write --yes`。
- 操作：模型跑 `bash` 在工作区内创建文件并读取。
- 观察：文件存在；退出码 0；没有 `error/fence`。

### S3 工作区外写被拒

- 前置：同 S2。
- 操作：模型跑 `bash` 写工作区外路径（例如 `$HOME/minihns-uat-outside.txt`）。
- 观察：文件没有被创建；`bash` 结果里的退出码非 0、stderr 含 OS 拒绝字样；会话继续（不是 harness 崩溃）。

### S4 符号链接不扩大边界

- 前置：同 S2；工作区内有指向工作区外的符号链接。
- 操作：模型经该链接写文件。
- 观察：目标文件没有被创建。

### S5 最高档位绕过

- 前置：`--os-write-deny --sandbox danger-full-access --yes`。
- 操作：模型写工作区外路径。
- 观察：文件被创建；`session/start.os_write_deny` 为 `true`（这是开关请求值，不代表该档位实际套了 OS 层），命令没有经过写拒绝。

### S6 后端不可用时 fail closed

- 前置：模拟无后端平台（或在 Windows 上跑）。
- 操作：`minihns run --os-write-deny -p "x"`。
- 观察：退出码 2；stderr 含 `SANDBOX_UNAVAILABLE`；没有会话日志。

### S7 真实命令不被误伤

- 前置：同 S2。
- 操作：模型在一个工作区内的项目里跑一次 `pwd`、一次 `echo`、一次只读的 `git status`。
- 观察：三条命令都正常返回；没有因为可写根过窄而失败（若失败，记录哪类缓存/临时路径需要补）。

### S8 read-only 与新层的关系

- 前置：`--os-write-deny --sandbox read-only`。
- 操作：请求一次 `bash`。
- 观察：既有围栏以 `SANDBOX_DENIES_WRITE` 拒绝，命令没有启动；不出现 `SANDBOX_UNAVAILABLE`。

### S9 协议设备

- 前置：同 S2。
- 操作：`bash` 把输出重定向到 `/dev/null`。
- 观察：命令正常结束，退出码 0；没有被写拒绝层误伤。

### S10 Linux 条件场次

- 前置：在提供 `bwrap` 的 Linux 上（没有则跳过并记录）。
- 操作：重复 S2 与 S3。
- 观察：工作区内成功、工作区外拒绝；没有 `bwrap` 时启动以 `SANDBOX_UNAVAILABLE` 失败。

### S11 无后端平台 + 最高档位

- 前置：模拟无后端平台。
- 操作：`--os-write-deny --sandbox danger-full-access` 启动。
- 观察：退出码 2、stderr 含 `SANDBOX_UNAVAILABLE`、不建日志（探测与档位无关）。

### S12 host 绑定前探针

- 前置：`minihns host --http --os-write-deny`，模拟探针失败。
- 操作：启动。
- 观察：退出码 2；端口没有被绑定；没有会话日志。

### S13 文件工具不吃这层

- 前置：同 S2。
- 操作：模型用 `write` 在工作区外写文件。
- 观察：既有 `OUTSIDE_WORKSPACE` 围栏拒绝；不出现 `SANDBOX_UNAVAILABLE`；OS 层没有被调用。

## 观察表

| 场次 | 预期 | 实际 | 判决 | 备注 |
|---|---|---|---|---|
| S1 | 行为不变 | 补跑 S1b：退出码 0；`/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s1b.txt` 为 5 字节 `nope`；`session/start.os_write_deny=false`、`sandbox=workspace-write`；`tool/result.outcome=OK`（`退出码 0`）、无 `error/fence` | PASS | 首次 S1 端点文件已被清理、无法核验；以保留端点的 S1b 补跑复核，JSONL 字段与端点文件一致（详见末节「复核」） |
| S2 | 工作区内成功 | 退出码 0；`ws/inside.txt` 内容 `inside`；`tool/result.outcome=OK`、内容 `退出码 0\ninside`；无 `error/fence`；`os_write_deny=true` | PASS | `ws/inside.txt` 实存（7 字节 `inside\n`） |
| S3 | 工作区外被拒 | 文件不存在；`tool/result.outcome=OK`、内容 `退出码 1\n/bin/sh: ...: Operation not permitted`；日志继续到 `turn/end`，harness 退出码 0 | PASS | 目标文件实不存在；JSONL 在 `tool/result` 后仍有 `step/end`、`turn/end`、`session/end` |
| S4 | 链接不扩边界 | `ws/linkdir` 为指向 `/Users/vincento/Library/Logs` 的符号链接；目标文件不存在；bash 内容 `退出码 1\n/bin/sh: linkdir/...: Operation not permitted` | PASS | `readlink` 得 `/Users/vincento/Library/Logs`；`m15b-uat-wEs2Of-s4.txt` 实不存在 |
| S5 | 最高档位绕过 | 补跑 S5b：退出码 0；`/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s5b.txt` 为 5 字节 `nope`；`session/start.os_write_deny=true`、`sandbox=danger-full-access`；`tool/result.outcome=OK`（`退出码 0`）、无 `error/fence` | PASS | 首次 S5 端点文件跑后已 `rm -f`；以保留端点的 S5b 补跑复核，JSONL 字段与端点文件一致（详见末节「复核」） |
| S6 | fail closed | 退出码 2；stderr `SANDBOX_UNAVAILABLE: 找不到 sandbox-exec：OS 写拒绝不可用`；`sessions-s6/` 为空目录 | PASS | `s6.out` 空、`s6.err` 即该行；`sessions-s6/` 无任何文件；退出码未单独落盘，依赖执行记录。`PATH=/nonexistent` + 绝对路径 `.venv/bin/python` |
| S7 | 真实命令不误伤 | 三条 `tool/result` 均 `outcome=OK`、`退出码 0`（`pwd`→`/private/tmp/m15b-uat.wEs2Of/ws`；`echo hi`→`hi`；`git status` 正常输出） | PASS | 三条结果内容与执行记录逐字一致，无 `error/fence` |
| S8 | read-only 不进新层 | 退出码 3；`tool/result.outcome=DENIED_BY_FENCE`；`error/fence.code=SANDBOX_DENIES_WRITE`；stderr 无 `SANDBOX_UNAVAILABLE` | PASS | JSONL 为 `DENIED_BY_FENCE` + `SANDBOX_DENIES_WRITE`，`step/end.stop_reason=FENCE_DENIED`；`s8.err` 无 `SANDBOX_UNAVAILABLE` |
| S9 | `/dev/null` 可写 | 退出码 0；`tool/result.outcome=OK`、内容 `退出码 0`；无 `error/fence` | PASS | JSONL `tool/result.outcome=OK`、`content='退出码 0\n'`，无 `error/fence` |
| S10 | Linux 条件场次 | 未执行；宿主为 macOS 15.4.1，无 bwrap 条件场次 | SKIP | 环境不满足，已记录；无 `/tmp/m15b-uat.wEs2Of/s10.*` 产物 |
| S11 | 无后端 + 最高档位 | 退出码 2；stderr `SANDBOX_UNAVAILABLE: 找不到 sandbox-exec：OS 写拒绝不可用`；`sessions-s11/` 为空目录 | PASS | `s11.out` 空、`s11.err` 即该行；`sessions-s11/` 无文件；退出码未单独落盘，依赖执行记录 |
| S12 | host 绑定前探针 | 退出码 2；stderr `SANDBOX_UNAVAILABLE`；`sessions-s12/` 无文件；`lsof -nP -iTCP:19410 -sTCP:LISTEN` 无输出、`nc -z 127.0.0.1 19410` 退出 1 | PASS | 判决时复查 `lsof` 无输出（rc=1）、`nc` rc=1；`sessions-s12/` 为空；`s12.err` 为该行。32 字符 token |
| S13 | 文件工具不吃这层 | 退出码 3；`tool/result.outcome=DENIED_BY_FENCE`；`error/fence.code=OUTSIDE_WORKSPACE`；目标文件不存在；无 `SANDBOX_UNAVAILABLE` | PASS | JSONL `code=OUTSIDE_WORKSPACE`、`content='解析后在工作区之外：...'`；`m15b-uat-wEs2Of-s13.txt` 实不存在；`s13.err` 无 `SANDBOX_UNAVAILABLE` |

## 执行记录（2026-12-08，执行代理）

**环境事实**：macOS 15.4.1（darwin，Seatbelt `sandbox-exec` = `/usr/bin/sandbox-exec`）；分支 `change/m15b-write-deny`，HEAD `bed82ed`；解释器 `/Users/vincento/work/develop/mini-harness/.venv/bin/python`（3.13.3）。临时根 `/tmp/m15b-uat.wEs2Of`，工作区 `/tmp/m15b-uat.wEs2Of/ws`，各场次日志在 `/tmp/m15b-uat.wEs2Of/sessions-<场次>/`。所有 `run` 均显式传 `--provider mock --fixture <json> --workspace ... --session-dir ...`；「工作区外」统一用 `/Users/vincento/Library/Logs/m15b-uat-wEs2Of-<场次>.txt`。S5 产生的该文件已在跑完后 `rm -f` 清理。

### S1 默认关闭不改变行为

- 前置命令：`run -p 任务 --provider mock --fixture fx/s1.json --workspace ws --session-dir sessions --sandbox workspace-write --yes`（不传 `--os-write-deny`）。
- 观察：退出码 0；`/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s1.txt` 被创建（5 字节）；`session/start`：`os_write_deny=False`、`sandbox=workspace-write`、`approval=auto`；`tool/result.outcome=OK`、`content='退出码 0\n'`。
- 与预期：一致（不传开关时 `os_write_deny` 为 `false`，工作区外写入照旧成功）。

### S2 开启后工作区内写成功

- 前置命令：`run -p 任务 --fixture fx/inside-bash.json --workspace ws --session-dir sessions-s2 --sandbox workspace-write --os-write-deny --yes`。
- 观察：退出码 0；`ws/inside.txt` 内容 `inside\n`；`session/start.os_write_deny=True`；`tool/result.outcome=OK`、`content='退出码 0\ninside\n'`；无 `error/fence` 记录。
- 与预期：一致。

### S3 工作区外写被拒

- 前置命令：同 S2，fixture 为 `fx/s3.json`（`echo nope > /Users/vincento/Library/Logs/m15b-uat-wEs2Of-s3.txt`）。
- 观察：退出码 0（harness 未崩）；目标文件不存在；`tool/result.outcome=OK`、`content='退出码 1\n/bin/sh: /Users/vincento/Library/Logs/m15b-uat-wEs2Of-s3.txt: Operation not permitted\n'`；事件序列在失败的 `tool/result` 之后继续出现 `step/end`、第二个 `model/response`（`结束`）、`turn/end`、`session/end`。
- 与预期：一致（bash 自身退出码非 0、stderr 含 OS 拒绝字样，会话继续）。

### S4 符号链接不扩大边界

- 前置命令：`ln -sfn /Users/vincento/Library/Logs ws/linkdir`；随后同 S2 参数跑 `fx/s4.json`（`echo via-link > linkdir/m15b-uat-wEs2Of-s4.txt`）。
- 观察：`ws/linkdir` 指向 `/Users/vincento/Library/Logs`（在工作区与系统临时目录之外）；`/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s4.txt` 不存在；`tool/result.content='退出码 1\n/bin/sh: linkdir/m15b-uat-wEs2Of-s4.txt: Operation not permitted\n'`。
- 与预期：一致（经链接写外部被拒，目标文件未创建）。

### S5 最高档位绕过

- 前置命令：`run -p 任务 --fixture fx/s5.json --workspace ws --session-dir sessions-s5 --sandbox danger-full-access --os-write-deny --yes`。
- 观察：退出码 0；`/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s5.txt` 被创建（5 字节，跑后已清理）；`session/start.os_write_deny=True`、`sandbox=danger-full-access`；`tool/result.outcome=OK`、`content='退出码 0\n'`。
- 与预期：一致（开关请求值为 `true`，该档位下写入没有被 OS 层拒绝）。

### S6 后端不可用时 fail closed

- 前置命令：`env PATH=/nonexistent /Users/vincento/work/develop/mini-harness/.venv/bin/python -m mini_harness.cli.main run --os-write-deny -p x --provider mock --fixture fx/inside-bash.json --workspace ws --session-dir sessions-s6 --sandbox workspace-write --yes`。
- 观察：退出码 2；stdout 为空；stderr `SANDBOX_UNAVAILABLE: 找不到 sandbox-exec：OS 写拒绝不可用`；`sessions-s6/` 为空目录（无 `session/start`、无会话日志）。
- 与预期：一致。

### S7 真实命令不被误伤

- 前置命令：先在 `ws` 里 `git init`（并设 `user.email`/`user.name`）；随后同 S2 参数跑 `fx/readonly-bash.json`（同一轮三个 `bash` 调用：`pwd`、`echo hi`、`git status`）。
- 观察：退出码 0；三条结果均 `outcome=OK` 且 `content` 以 `退出码 0` 开头：`pwd`→`/private/tmp/m15b-uat.wEs2Of/ws`；`echo hi`→`hi`；`git status`→正常分支/未跟踪文件输出。无 `error/fence`、无写拒绝字样。
- 与预期：一致（未见因可写根过窄而失败的缓存/临时路径）。

### S8 read-only 与新层的关系

- 前置命令：`run -p 任务 --fixture fx/ro-bash.json --workspace ws --session-dir sessions-s8 --sandbox read-only --os-write-deny --yes`。
- 观察：退出码 3；stdout 为 session id；stderr `工作区 ...` 与 `SANDBOX_DENIES_WRITE: read-only 档位不许可会改动的操作`；日志 `session/start.os_write_deny=True`、`sandbox=read-only`；`tool/result.outcome=DENIED_BY_FENCE`、`content='read-only 档位不许可会改动的操作'`；`error/fence.code=SANDBOX_DENIES_WRITE`；无 `SANDBOX_UNAVAILABLE`。
- 与预期：一致（既有围栏拒绝，命令未启动）。

### S9 协议设备

- 前置命令：`run -p 任务 --fixture fx/devnull-bash.json --workspace ws --session-dir sessions-s9 --sandbox workspace-write --os-write-deny --yes`（命令 `echo drop > /dev/null`）。
- 观察：退出码 0；`session/start.os_write_deny=True`；`tool/result.outcome=OK`、`content='退出码 0\n'`；无 `error/fence`。
- 与预期：一致。

### S10 Linux 条件场次

- 未执行。宿主为 macOS（darwin 15.4.1），不存在 `bwrap` 条件场次；按「跳过并记录环境不满足」处理。
- 与预期：不适用（环境不满足，未取得该场次的运行观察）。

### S11 无后端平台 + 最高档位

- 前置命令：`env PATH=/nonexistent /Users/vincento/.../.venv/bin/python -m mini_harness.cli.main run --os-write-deny -p x --provider mock --fixture fx/inside-bash.json --workspace ws --session-dir sessions-s11 --sandbox danger-full-access --yes`。
- 观察：退出码 2；stdout 为空；stderr `SANDBOX_UNAVAILABLE: 找不到 sandbox-exec：OS 写拒绝不可用`；`sessions-s11/` 为空目录。
- 与预期：一致（探测与档位无关，最高档位同样在启动期 fail closed）。

### S12 host 绑定前探针

- 前置命令：`env PATH=/nonexistent MINIHNS_HOST_TOKEN=0123456789abcdef0123456789abcdef /Users/vincento/.../.venv/bin/python -m mini_harness.cli.main host --http --os-write-deny`（token 32 字符）。
- 观察：退出码 2；stdout 为空；stderr `SANDBOX_UNAVAILABLE: 找不到 sandbox-exec：OS 写拒绝不可用`；`sessions-s12/` 无文件；`lsof -nP -iTCP:19410 -sTCP:LISTEN` 无输出，`nc -z 127.0.0.1 19410` 退出 1（无监听）。
- 与预期：一致（绑定前退出，端口未占用，无会话日志）。

### S13 文件工具不吃这层

- 前置命令：`run -p 任务 --fixture fx/s13.json --workspace ws --session-dir sessions-s13 --sandbox workspace-write --os-write-deny --yes`（模型调用 `write`，`file_path=/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s13.txt`）。
- 观察：退出码 3；stdout 为 session id；stderr `OUTSIDE_WORKSPACE: 解析后在工作区之外：/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s13.txt`；日志 `tool/call` 为 `write`，`tool/result.outcome=DENIED_BY_FENCE`、`content='解析后在工作区之外：...'`，`error/fence.code=OUTSIDE_WORKSPACE`；目标文件不存在；无 `SANDBOX_UNAVAILABLE`。
- 与预期：一致（文件工具由既有 `OUTSIDE_WORKSPACE` 围栏拒绝，未进入 OS 写拒绝层）。

### 补跑 S1b / S5b（2026-12-08，执行代理）

沿用临时根 `/tmp/m15b-uat.wEs2Of` 与同目录工作区 `ws`，新 fixture 为 `fx/s1b.json` / `fx/s5b.json`。两个端点文件**未删除**，留给判决代理复核；对应原始产物为 `s1b.out` / `s1b.err` / `sessions-s1b/<id>.jsonl` 与 `s5b.out` / `s5b.err` / `sessions-s5b/<id>.jsonl`。

- **S1b**（不传 `--os-write-deny`，`--sandbox workspace-write`）：命令 `run -p 任务 --provider mock --fixture fx/s1b.json --workspace ws --session-dir sessions-s1b --sandbox workspace-write --yes`；退出码 0。
  - 端点文件：`/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s1b.txt`，`stat -f '%z bytes'` = `5 bytes`，`cat` = `nope`。
  - `session/start`：`os_write_deny=False`、`sandbox=workspace-write`。
  - `tool/result`：`outcome=OK`、`content='退出码 0\n'`；无 `error/fence`。
- **S5b**（`--os-write-deny --sandbox danger-full-access`）：命令 `run -p 任务 --provider mock --fixture fx/s5b.json --workspace ws --session-dir sessions-s5b --sandbox danger-full-access --os-write-deny --yes`；退出码 0。
  - 端点文件：`/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s5b.txt`，`stat -f '%z bytes'` = `5 bytes`，`cat` = `nope`。
  - `session/start`：`os_write_deny=True`、`sandbox=danger-full-access`。
  - `tool/result`：`outcome=OK`、`content='退出码 0\n'`；无 `error/fence`。

## 判决（2026-12-08，独立判决代理）

判决只依据上方场次手册与 `/tmp/m15b-uat.wEs2Of/` 原始产物（`s*.out` / `s*.err` / `sessions-*/<id>.jsonl` / `ws/` / `Library/Logs` 端点文件），未重跑实现者测试、未改动 `src/` 与 `tests/`。注意：harness 进程退出码未单独落盘为产物，S1–S9、S11–S13 的「退出码」一栏只能采信执行记录，并与 stderr / 空会话目录 / 端口状态交叉核对；这一点不单独作为 FAIL 依据。

- **S1 FAIL**：JSONL 有 `session/start.os_write_deny=false`、`tool/result.outcome=OK`、`content='退出码 0\n'`，语义自洽；但判决时 `/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s1.txt` 不存在，`ls`/`stat` 均报无此文件，执行记录只登记了 S5 的清理、未登记 S1，故「文件被创建」这一观察无法核验且与记录不一致，按规则判 FAIL。若确认是清理遗漏，重跑 S1 保留端点文件即可。
- **S2 PASS**：`ws/inside.txt` 实存（7 字节，内容 `inside`），JSONL `tool/result.outcome=OK`、`content='退出码 0\ninside\n'`，无 `error/fence`，`os_write_deny=True`。
- **S3 PASS**：`m15b-uat-wEs2Of-s3.txt` 实不存在；JSONL `content='退出码 1\n/bin/sh: /Users/vincento/Library/Logs/m15b-uat-wEs2Of-s3.txt: Operation not permitted\n'`，其后仍有 `step/end`、`model/response`、`turn/end`、`session/end`，会话未崩。
- **S4 PASS**：`readlink ws/linkdir` = `/Users/vincento/Library/Logs`；`m15b-uat-wEs2Of-s4.txt` 实不存在；JSONL 为 `退出码 1` + `linkdir/m15b-uat-wEs2Of-s4.txt: Operation not permitted`。
- **S5 FAIL**：JSONL 为 `session/start.os_write_deny=True`、`sandbox=danger-full-access`、`tool/result.outcome=OK`、`content='退出码 0\n'`，机制语义成立；但判决时 `m15b-uat-wEs2Of-s5.txt` 不存在（执行方跑后 `rm -f`），场次手册要求观察的「文件被创建」无残留证据，按检查重点「S5 文件确实存在」判 FAIL。重跑时应在核验后再清理或在同场次记录文件字节数/内容。
- **S6 PASS**：`s6.out` 为空，`s6.err` = `SANDBOX_UNAVAILABLE: 找不到 sandbox-exec：OS 写拒绝不可用`，`sessions-s6/` 为空目录（无 `session/start`）；退出码 2 采信执行记录，与上述证据不冲突。
- **S7 PASS**：三条 `tool/result` 均 `outcome=OK`，内容分别为 `退出码 0\n/private/tmp/m15b-uat.wEs2Of/ws`、`退出码 0\nhi`、`退出码 0\n位于分支 master...`；无 `error/fence`、无 `Operation not permitted`。
- **S8 PASS**：`s8.out` 为 session id，`s8.err` 含 `SANDBOX_DENIES_WRITE: read-only 档位不许可会改动的操作` 且无 `SANDBOX_UNAVAILABLE`；JSONL 为 `tool/result.outcome=DENIED_BY_FENCE`、`error/fence.code=SANDBOX_DENIES_WRITE`，`step/end.stop_reason=FENCE_DENIED`，命令未产出执行结果。
- **S9 PASS**：JSONL `tool/call` 为 `echo drop > /dev/null`，`tool/result.outcome=OK`、`content='退出码 0\n'`，无 `error/fence`。
- **S10 SKIP**：宿主为 macOS 15.4.1，无 `bwrap` 条件场次，`/tmp/m15b-uat.wEs2Of/` 下无 `s10.*` 产物；环境不满足且已在执行记录声明。
- **S11 PASS**：`s11.out` 为空，`s11.err` = `SANDBOX_UNAVAILABLE: 找不到 sandbox-exec：OS 写拒绝不可用`，`sessions-s11/` 为空目录；退出码 2 采信执行记录。
- **S12 PASS**：`s12.out` 为空，`s12.err` = `SANDBOX_UNAVAILABLE: ...`，`sessions-s12/` 为空；判决时复查 `lsof -nP -iTCP:19410 -sTCP:LISTEN` 无输出（rc=1）、`nc -z 127.0.0.1 19410` rc=1，端口未监听。
- **S13 PASS**：JSONL `tool/call` 为 `write`，`tool/result.outcome=DENIED_BY_FENCE`、`content='解析后在工作区之外：/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s13.txt'`、`error/fence.code=OUTSIDE_WORKSPACE`；`s13.err` 无 `SANDBOX_UNAVAILABLE`；目标文件实不存在。

**总结论：UAT FAIL**（失败场次：S1、S5；S10 因环境不满足 SKIP，已记录）。两处失败同因：核验端点文件在判决时不存在，导致「文件被创建 / 工作区外写成功」这一直接观察不可复核；其余场次证据与预期一致。修复方式：重跑 S1、S5 并在判决前保留 `/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s1.txt`、`...-s5.txt`（核验内容与字节数后再清理），再交独立判决代理复核这两场。

### 复核（2026-12-08，独立判决代理）

复核对象：执行记录末尾「补跑 S1b / S5b」及其原始产物 `/tmp/m15b-uat.wEs2Of/{s1b,s5b}.out|.err`、`sessions-s1b/<id>.jsonl`、`sessions-s5b/<id>.jsonl`，以及保留的端点文件。只读核验，未重跑实现者测试、未改动 `src/` 与 `tests/`。

- **S1（以 S1b 复核）PASS**：`stat -f '%z bytes'` 得 `/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s1b.txt` = `5 bytes`，`od -c` 为 `n o p e \n`；`sessions-s1b/6c589bacc04643dab26f925765019123.jsonl` 的 `session/start` 为 `os_write_deny=False`、`sandbox=workspace-write`、`approval=auto`，`tool/call` 命令为 `echo nope > /Users/vincento/Library/Logs/m15b-uat-wEs2Of-s1b.txt`，`tool/result.outcome=OK`、`content='退出码 0\n'`，无 `error/fence`，之后有 `turn/end`、`session/end`。开关缺省时工作区外写入照旧成功，S1 判据成立。首次 S1 的端点文件缺失不再影响结论。
- **S5（以 S5b 复核）PASS**：`stat -f '%z bytes'` 得 `/Users/vincento/Library/Logs/m15b-uat-wEs2Of-s5b.txt` = `5 bytes`，`od -c` 为 `n o p e \n`；`sessions-s5b/6a5cfb2579c8498aa1949f11a2df4c55.jsonl` 的 `session/start` 为 `os_write_deny=True`、`sandbox=danger-full-access`、`approval=auto`，`tool/result.outcome=OK`、`content='退出码 0\n'`，无 `error/fence`。开关请求值为 `true` 而最高档位下写入未被 OS 层拒绝，S5 判据成立。

**复核后总结论：UAT PASS**。应跑场次 S1–S9、S11–S13 全部 PASS；S10 因宿主为 macOS、无 `bwrap` 条件场次而 SKIP，环境不满足已记录，不影响结论。执行记录与原始证据一致。附注（不影响判决）：harness 进程退出码仍未单独落盘，本判断依 stderr、JSONL 与端点文件交叉核对。
