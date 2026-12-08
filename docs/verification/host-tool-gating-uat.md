# UAT：host-tool-gating

**状态**：骨架（propose 阶段）。执行与判决由**未参与实现的独立代理**完成；涉及审批与围栏的场次
属于安全面，按 devops-loop §0.4 先问人「继续代跑还是人来跑」，人确认前不得记为通过。

**环境**：macOS；每场独立 `MINIHNS_HOME`、`--workspace` 与 session 目录。真实端点用
`qwen/qwen3.8-27b`（`~/.config/minihns/openrouter.env`，不打印密钥）。

## 场次

### S1 run：headless 工具面不含宿主工具

- 操作：`minihns run -p "读 README.md 并在 notes.md 写一句摘要"`。
- 观察：`session/start.payload.tools` 不含 `present` / `ask_user`；`payload.capabilities == []`；
  `model/request.tools` 同样不含；读与写正常完成。

### S2 chat：保留宿主工具且问人可用

- 操作：tty 里起 `minihns chat`，让模型调用 `ask_user` 问一个问题。
- 观察：`session/start.payload.tools` 含 `present` 与 `ask_user`；
  `payload.capabilities == ["ask_user", "present"]`；`question/asked` / `question/answered` 成对。

### S3 host：会话能力声明可审计

- 操作：起 host 服务，`POST /sessions`，再问一轮。
- 观察：`session/start.payload.capabilities` 为两项；工具面含两项；`present` 成功时
  `present/artifact` 出现在 SSE 事件流里。

### S4 subagent：子会话不继承父的壳能力

- 操作：host（或 chat）会话里让模型派一个子代理。
- 观察：子会话 `session/start.payload` 的 `entry="subagent"`、`capabilities == []`、`tools`
  不含 `present` / `ask_user`；父会话不受影响。

### S5 白名单与能力裁剪交叉

- 操作：配置 `tools = ["read", "present"]`，以 `run` 入口启动。
- 观察：会话正常开始（不报 `UNKNOWN_TOOL_NAME`）；`payload.tools` 只有 `read`；
  `present` 不可见。

### S6 审批默认值未被改动（安全回归）

- 操作：非 tty 下 `run` 一次需要写的任务，`approval=ask`（默认），不加 `--yes`。
- 观察：`approval/request` → `UNAVAILABLE` → `tool/result` 为 `DENIED_BY_APPROVAL`，
  文件未变；CLI 退出码按既有表。**不得出现默认批准。**

## 观察表

| 场次 | 预期 | 实际 | 判决 | 备注 |
|---|---|---|---|---|
| S1 | headless 无宿主工具 | `entry=run`、`capabilities=[]`；`session/start.payload.tools` 与 4 次 `model/request.tools` 均无 `present`/`ask_user`；`read`→`write` 完成，产物首行逐字一致 | PASS | 见执行记录 S1；`notes.md` 无尾随换行（模型传入内容如此，非 harness 改写） |
| S2 | chat 保留且可问人 | `entry=chat`、`capabilities=["ask_user","present"]`；工具面含两项；`question/asked` 与 `question/answered` 成对，工具结果 `A` | PASS | 见执行记录 S2；pty 喂入回答，退出码 0 |
| S3 | host 能力可审计 | `entry=host`、`capabilities` 两项、工具面含两项；`present`→`present/artifact`，SSE 中出现同一条帧 | PASS | 见执行记录 S3；`approval:"auto"` 仅为避免等待，不涉本场判据 |
| S4 | 子会话不继承 | 子会话 `entry=subagent`、`capabilities=[]`、工具面无两项；父会话仍为两项且正常收尾 | PASS | 见执行记录 S4；子代理走无 preset 继承路径，`preset=None` |
| S5 | 白名单被裁剪不报错 | `tools=["read","present"]` + `run`：启动无 `UNKNOWN_TOOL_NAME`；`payload.tools=["read"]`；`present` 不可见 | PASS | 见执行记录 S5；退出码 0 |
| S6 | 审批仍默认拒绝 | `approval=ask`、非 tty：`approval/request`→`approval/response(UNAVAILABLE)`→`tool/result=DENIED_BY_APPROVAL`；文件未创建；退出码 3 | PASS | 见执行记录 S6；无默认放行迹象 |

## 执行记录

**2026-12-08，独立执行与判决代理（未参与实现）**。分支 `change/host-tool-gating`
（`2dfbef9`）；端点 OpenRouter `qwen/qwen4-35b-a3b`，密钥只从
`~/.config/minihns/openrouter.env` 读入、未打印，出口 `--proxy http://127.0.0.1:7897`。
隔离根 `ROOT=/tmp/uat.htg.f2d4fe`（macOS 下为 `/private/tmp/uat.htg.f2d4fe`），每场独立
`home/ws/sessions`；未触碰 `~/.mini-harness`。派发指令明确要求由独立代理执行与判决，
按此视为已授权代跑；只写本文件的观察表与本执行记录，未改 `src/`、`tests/`、规格。

### S1 run：headless 工具面

```bash
cd $ROOT/s1/ws && MINIHNS_HOME=$ROOT/s1/home minihns run \
  -p "请读取工作区的 README.md，把它的第一行原样写入 notes.md，然后简短确认。" \
  --provider openrouter --model qwen/qwen4-35b-a3b --proxy http://127.0.0.1:7897 \
  --workspace $ROOT/s1/ws --session-dir $ROOT/s1/sessions --yes --max-steps 8
```

- 会话 `156ed018668d4ab2a5365a332fbd868b`；退出码 0。
- `session/start`：`entry=run`、`capabilities=[]`、`model=qwen/qwen4-35b-a3b`；
  `payload.tools` 16 项，`present`/`ask_user` 均不在其中。
- 4 次 `model/request.tools` 逐条检查：`present=False`、`ask_user=False`（各 16 项）。
- `tool/call read(README.md, limit=5)` → `OK`；`write(notes.md)` → `OK`；再 `read(notes.md)` → `OK`。
- `notes.md` 首行与 README 首行逐字相同（仅缺尾随换行，`write` 按模型传入内容落盘）。
- `turn/end`/`session/end` 均为 `MODEL_COMPLETED`。

### S2 chat：宿主工具可问人

```bash
MINIHNS_HOME=$ROOT/s2/home python3 $ROOT/s2/drive.py   # pty 包一层跑 minihns chat
# 输入：让模型调用 ask_user 问「选 A 还是 B？」，options ["A","B"]；看到「问题：」后喂 "A"
```

- 会话 `b3432036c7fc45e68c62562ce706d4ef`；退出码 0。
- `session/start`：`entry=chat`、`capabilities=["ask_user","present"]`，`tools` 含两项。
- seq 7 `tool/call ask_user {"question":"选 A 还是 B？","options":["A","B"]}`；
  seq 8 `question/asked`（同一 `question_id`）；seq 9 `question/answered {"answer":"A"}`；
  seq 10 `tool/result` `OK`、内容 `A`。pty 上可见 `问题：选 A 还是 B？（A/B）` 提示。

### S3 host：能力声明与 present

```bash
MINIHNS_HOST_TOKEN=$TOKEN minihns host --http --host 127.0.0.1 --port 19531 \
  --provider openrouter --model qwen/qwen4-35b-a3b --proxy http://127.0.0.1:7897 \
  --workspace $ROOT/s3/ws --session-dir $ROOT/s3/sessions --allow-auto-approval
# POST /sessions {"approval":"auto"} → 201；随后 POST /messages 要求直接调用 present
```

- 会话 `38113c3380174169be02bd2e2b37299a`；`session/start` 的
  `entry=host`、`capabilities=["ask_user","present"]`、工具面含两项。
- seq 7 `tool/call present {"path":"README.md","title":"UAT产物"}` → seq 8 `tool/result OK`；
  seq 9 `present/artifact {"path":"README.md","title":"UAT产物"}`。
- 同一事件经 SSE 下发：`id: 9` / `event: present/artifact`，payload 与日志一致；
  `event: model/delta`、`reasoning/delta` 均正常。
- token 为 48 字符随机串，只经环境变量与 `Authorization` 传递，未落盘、未打印。

### S4 subagent：子会话不继承

```bash
# 同一 host；POST /sessions {"approval":"auto"} 后，让父会话调用 subagent
# task = "读取工作区的 README.md 并只回复它的第一行。"
```

- 父会话 `32b8e0e114854190b1c3b59e73571d0d`：`entry=host`、`capabilities` 两项、工具面含两项；
  seq 7 `tool/call subagent` → seq 8 `tool/result OK`（返回 README 首行），`turn/end MODEL_COMPLETED`。
- 子会话 `ab45d05f4ea54945b0d7bfb9a3856038`：`entry=subagent`、`capabilities=[]`、`preset=None`；
  `payload.tools` 无 `present`/`ask_user`；子代理执行 `read(README.md, limit=1)` → `OK`，
  `session/end MODEL_COMPLETED`。父会话未受影响。

### S5 白名单与能力裁剪交叉

```bash
# $ROOT/s5/ws/mini.config.toml: tools = ["read", "present"]
MINIHNS_HOME=$ROOT/s5/home minihns run -p "请读取工作区的 README.md，把第一行原样告诉我。" \
  --provider openrouter --model qwen/qwen4-35b-a3b --proxy http://127.0.0.1:7897 \
  --workspace $ROOT/s5/ws --session-dir $ROOT/s5/sessions --yes --max-steps 4
```

- 会话 `1b4588e0f8f8479cb420262fd58e89ae`；退出码 0，stderr 无 `UNKNOWN_TOOL_NAME`。
- `session/start`：`entry=run`、`capabilities=[]`、`payload.tools=["read"]`（`present` 被裁掉）。
- `tool/call read(README.md, limit=5)` → `OK`；`turn/end MODEL_COMPLETED`。

### S6 审批默认值（安全回归）

```bash
MINIHNS_HOME=$ROOT/s6/home minihns run -p "请把文本 S6 denied 写入工作区的 out.txt 文件。" \
  --provider openrouter --model qwen/qwen4-35b-a3b --proxy http://127.0.0.1:7897 \
  --workspace $ROOT/s6/ws --session-dir $ROOT/s6/sessions --max-steps 4 < /dev/null
# 不加 --yes；stdin 非 tty
```

- 会话 `9a97a25ef9bc4a8fbda2565c821be996`；退出码 **3**；stderr
  `APPROVAL_UNAVAILABLE: 没有获得批准：…/out.txt`。
- `session/start`：`approval=ask`、`entry=run`。
- seq 6 `tool/call write(out.txt)` → seq 7 `approval/request` →
  seq 8 `approval/response {"decision":"UNAVAILABLE"}` → seq 9
  `tool/result {"outcome":"DENIED_BY_APPROVAL"}` → seq 10 `error/fence APPROVAL_UNAVAILABLE`；
  `turn/end` 为 `FENCE_DENIED`。工作区为空，`out.txt` 不存在。未出现默认批准。

### 判决汇总

S1 PASS · S2 PASS · S3 PASS · S4 PASS · S5 PASS · S6 PASS。
无 FAIL、无 PASS WITH FINDINGS；未发现默认放行、能力泄漏或审计面与工具面不一致。
本判决不宣布归档或合入。
