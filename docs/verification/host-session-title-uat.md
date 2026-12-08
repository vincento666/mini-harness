# host-session-title：UAT 场次与观察表

**性质**：ADR-0025 / ADR-0050 的第三半验收。执行者与判决者都 MUST 不是实现者；本文件只给场次。

**环境**：本机 loopback；`MINIHNS_HOST_TOKEN` ≥32 字符；会话用 mock provider，不需要真实
模型端点。所有文件写进临时目录，不写仓库。

## 场 0：夹具与启动

```bash
work=$(mktemp -d)
mkdir -p "$work/ws/.minihns/skills/review" "$work/sessions"
printf -- "---\nname: review\ndescription: 审查改动\n---\n\n审查正文\n" \
  > "$work/ws/.minihns/skills/review/SKILL.md"
printf '[{"content":"收到","finish_reason":"stop"}]' > "$work/fixture.json"
export MINIHNS_HOST_TOKEN="uat-title-token-$(printf 'x%.0s' {1..32})"
AUTH="Authorization: Bearer $MINIHNS_HOST_TOKEN"
PORT=19581
uv run python -m mini_harness.cli.main host --http --port $PORT \
  --provider mock --fixture "$work/fixture.json" \
  --workspace "$work/ws" --session-dir "$work/sessions" &
```

创建会话并记下 id：

```bash
SID=$(curl -s -X POST -H "$AUTH" -H 'Content-Type: application/json' \
  -d "{\"workspace\":\"$work/ws\",\"provider\":\"mock\",\"fixture\":\"$work/fixture.json\"}" \
  http://127.0.0.1:$PORT/sessions | python3 -c 'import json,sys; print(json.load(sys.stdin)["session_id"])')
```

## 场 1：新会话的兜底标题

```bash
curl -s -H "$AUTH" http://127.0.0.1:$PORT/sessions | python3 -m json.tool
curl -s -H "$AUTH" http://127.0.0.1:$PORT/sessions/$SID | python3 -m json.tool
```

**期望**：两处 `title` 都等于 `$SID` 的前 8 个字符；其余字段与改动前相同。

| 观察项 | 期望 | 实测 | 判定 |
|---|---|---|---|
| 列表 title | `$SID[:8]` | `"title": "86052430"`（SID=`86052430602d48b0885a51c0464b5bc3`） | PASS |
| 详情 title | 与列表相同 | `"title": "86052430"`，与列表一致 | PASS |

## 场 2：首条消息与第二条不覆盖

```bash
curl -s -X POST -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"content":"  帮我\n修一下   这个 bug  "}' \
  http://127.0.0.1:$PORT/sessions/$SID/messages
sleep 1
curl -s -H "$AUTH" http://127.0.0.1:$PORT/sessions/$SID | python3 -c 'import json,sys; print(repr(json.load(sys.stdin)["title"]))'
curl -s -X POST -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"content":"第二条"}' http://127.0.0.1:$PORT/sessions/$SID/messages
sleep 1
curl -s -H "$AUTH" http://127.0.0.1:$PORT/sessions/$SID | python3 -c 'import json,sys; print(repr(json.load(sys.stdin)["title"]))'
```

**期望**：两次都是 `'帮我 修一下 这个 bug'`。

边界：另建一个会话，首条消息恰好等于它的 `session_id[:8]`，再发第二条；标题仍等于该字符串。

```bash
SIDB=$(curl -s -X POST -H "$AUTH" -H 'Content-Type: application/json' \
  -d "{\"workspace\":\"$work/ws\",\"provider\":\"mock\",\"fixture\":\"$work/fixture.json\"}" \
  http://127.0.0.1:$PORT/sessions | python3 -c 'import json,sys; print(json.load(sys.stdin)["session_id"])')
PREFIX=${SIDB:0:8}
curl -s -X POST -H "$AUTH" -H 'Content-Type: application/json' \
  -d "{\"content\":\"$PREFIX\"}" http://127.0.0.1:$PORT/sessions/$SIDB/messages
sleep 1
curl -s -X POST -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"content":"第二条"}' http://127.0.0.1:$PORT/sessions/$SIDB/messages
sleep 1
curl -s -H "$AUTH" http://127.0.0.1:$PORT/sessions/$SIDB | \
  python3 -c "import json,sys; print(repr(json.load(sys.stdin)['title']), '$PREFIX')"
```

**期望**：输出 `'$PREFIX' '$PREFIX'`（第二条没有覆盖）。

| 观察项 | 期望 | 实测 | 判定 |
|---|---|---|---|
| 折叠空白 | `帮我 修一下 这个 bug` | 首条消息后 title=`'帮我 修一下 这个 bug'` | PASS |
| 第二条不覆盖 | 同左 | 第二条消息后 title 仍为 `'帮我 修一下 这个 bug'` | PASS |
| 首条 == id 前缀边界 | 不被第二条覆盖 | SIDB=`2c67b429...`，输出 `'2c67b429' 2c67b429` | PASS |

## 场 3：截断边界与码点

```bash
mk() {
  curl -s -X POST -H "$AUTH" -H 'Content-Type: application/json' \
    -d "{\"workspace\":\"$work/ws\",\"provider\":\"mock\",\"fixture\":\"$work/fixture.json\"}" \
    http://127.0.0.1:$PORT/sessions | python3 -c 'import json,sys; print(json.load(sys.stdin)["session_id"])'
}
python3 -c 'import json; print(json.dumps({"content": "中" * 80}))' > "$work/80.json"
python3 -c 'import json; print(json.dumps({"content": "中" * 81}))' > "$work/81.json"
S80=$(mk)
S81=$(mk)
curl -s -X POST -H "$AUTH" -H 'Content-Type: application/json' --data-binary @"$work/80.json" \
  http://127.0.0.1:$PORT/sessions/$S80/messages
curl -s -X POST -H "$AUTH" -H 'Content-Type: application/json' --data-binary @"$work/81.json" \
  http://127.0.0.1:$PORT/sessions/$S81/messages
sleep 1
curl -s -H "$AUTH" http://127.0.0.1:$PORT/sessions/$S80 | \
  python3 -c 'import json,sys; t=json.load(sys.stdin)["title"]; print(len(t), t.endswith("…"))'
curl -s -H "$AUTH" http://127.0.0.1:$PORT/sessions/$S81 | \
  python3 -c 'import json,sys; t=json.load(sys.stdin)["title"]; print(len(t), t.endswith("…"), t[:-1]=="中"*80)'
```

**期望**：80 码点输出 `80 False`；81 码点输出 `81 True True`。

| 观察项 | 期望 | 实测 | 判定 |
|---|---|---|---|
| 80 码点 | `len == 80`，无 `…` | 输出 `80 False` | PASS |
| 81 码点 | `len == 81`，以 `…` 结尾，前 80 码点不变 | 输出 `81 True True` | PASS |

## 场 4：空消息不占用标题

新建会话（`SID4=$(mk)`），先发 `""` 与 `"   "`（都应 400），再发 `"真正的任务"`：

```bash
curl -s -o /dev/null -w '%{http_code}\n' -X POST -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"content":""}' http://127.0.0.1:$PORT/sessions/$SID4/messages
curl -s -o /dev/null -w '%{http_code}\n' -X POST -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"content":"   "}' http://127.0.0.1:$PORT/sessions/$SID4/messages
curl -s -X POST -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"content":"真正的任务"}' http://127.0.0.1:$PORT/sessions/$SID4/messages
sleep 1
curl -s -H "$AUTH" http://127.0.0.1:$PORT/sessions/$SID4 | \
  python3 -c 'import json,sys; print(repr(json.load(sys.stdin)["title"]))'
```

**期望**：两次 400 都是 `INVALID_ARGUMENT`；最终 `title == '真正的任务'`，不是 id 前 8 位。

| 观察项 | 期望 | 实测 | 判定 |
|---|---|---|---|
| 空消息状态 | 400 | `""` 与 `"   "` 均 `400`，body 均为 `{"code":"INVALID_ARGUMENT","detail":"content 必须是非空字符串"}` | PASS |
| 最终 title | `真正的任务` | `'真正的任务'` | PASS |

## 场 5：技能命令取 raw_input

新建会话（`SID2=$(mk)`），调命令：

```bash
SID2=$(mk)
curl -s -X POST -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"name":"review","arguments":"检查一下"}' \
  http://127.0.0.1:$PORT/sessions/$SID2/commands
sleep 1
curl -s -H "$AUTH" http://127.0.0.1:$PORT/sessions/$SID2 | python3 -c 'import json,sys; print(repr(json.load(sys.stdin)["title"]))'
```

**期望**：`title == '/review 检查一下'`，不是 `<skill_content` 开头，也不是 id 前 8 位。

| 观察项 | 期望 | 实测 | 判定 |
|---|---|---|---|
| 技能命令 title | `/review 检查一下` | 命令 202 返回 `{"queued": false, "turn_id": "s1", "cursor": 2}`；title=`'/review 检查一下'` | PASS |

## 场 6：run 会话与纯空白 prompt

```bash
mkdir -p "$work/ws2" "$work/other" "$work/ended"
uv run python -m mini_harness.cli.main run -p "整理报告" --provider mock \
  --fixture "$work/fixture.json" --workspace "$work/ws2" --session-dir "$work/ended"
uv run python -m mini_harness.cli.main run -p "   " --provider mock \
  --fixture "$work/fixture.json" --workspace "$work/ws2" --session-dir "$work/ended"
PORT2=19582
uv run python -m mini_harness.cli.main host --http --port $PORT2 \
  --workspace "$work/other" --session-dir "$work/ended" &
sleep 2
curl -s -H "$AUTH" http://127.0.0.1:$PORT2/sessions | python3 -c '
import json,sys
for item in json.load(sys.stdin)["sessions"]:
    print(item["session_id"], repr(item["title"]))
'
```

**期望**：一条 `title == '整理报告'`；另一条 `title == 它的 session_id[:8]`。

| 观察项 | 期望 | 实测 | 判定 |
|---|---|---|---|
| run prompt title | `整理报告` | `cda7093e... '整理报告'`（status ended） | PASS |
| 空白 prompt | id 前 8 位 | `f10089757ccb... 'f1008975'` | PASS |

## 场 7：子会话标题是委派任务

```bash
cat > "$work/delegating.json" <<'JSON'
[
  {"content": "派一个子代理", "finish_reason": "tool_calls",
   "tool_calls": [{"id": "c1", "name": "subagent", "arguments": {"task": "子任务"}}]},
  {"content": "子会话的答案", "finish_reason": "stop"},
  {"content": "父结束", "finish_reason": "stop"}
]
JSON
PARENT=$(curl -s -X POST -H "$AUTH" -H 'Content-Type: application/json' \
  -d "{\"workspace\":\"$work/ws\",\"provider\":\"mock\",\"fixture\":\"$work/delegating.json\"}" \
  http://127.0.0.1:$PORT/sessions | python3 -c 'import json,sys; print(json.load(sys.stdin)["session_id"])')
curl -s -X POST -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"content":"任务"}' http://127.0.0.1:$PORT/sessions/$PARENT/messages
sleep 2
curl -s -H "$AUTH" http://127.0.0.1:$PORT/sessions | python3 -c "
import json,sys
for item in json.load(sys.stdin)['sessions']:
    if item.get('parent_session_id') == '$PARENT':
        print(repr(item['title']))
"
```

**期望**：输出 `'子任务'`，不是 id 前 8 位。

| 观察项 | 期望 | 实测 | 判定 |
|---|---|---|---|
| 子会话 title | `子任务` | 子会话 `7e6de7e3`（parent=`fbfc6d45`）title=`'子任务'` | PASS |

## 场 8：注入消息不生成标题

用 `EventLog` 造一条只有注入消息的已结束日志，再用新 session-dir 起 host：

```bash
uv run python - "$work/injected" <<'PY'
import sys
from pathlib import Path
from mini_harness.events import EventLog

session_dir = Path(sys.argv[1])
log = EventLog.create(session_dir=session_dir, session_id="injected-only")
log.append("session/start", {"workspace": str(session_dir), "prompt": "", "provider": "mock"})
log.append("turn/start", {"turn_id": "s1"})
log.append("user/message", {"turn_id": "s1", "content": "AGENTS 正文", "source": "workspace-instructions"})
log.append("user/message", {"turn_id": "s1", "content": "目标轮", "source": {"kind": "goal", "round": 1}})
log.append("turn/end", {"turn_id": "s1", "stop_reason": "MODEL_COMPLETED", "steps": 0})
log.append("session/end", {"stop_reason": "MODEL_COMPLETED", "steps": 0})
PY
PORT3=19583
uv run python -m mini_harness.cli.main host --http --port $PORT3 \
  --workspace "$work/other" --session-dir "$work/injected" &
sleep 2
curl -s -H "$AUTH" http://127.0.0.1:$PORT3/sessions | python3 -c '
import json,sys
for item in json.load(sys.stdin)["sessions"]:
    print(item["session_id"], repr(item["title"]))
'
```

**期望**：该会话 `title == 'injected'`（`injected-only` 的前 8 个字符），不是 `AGENTS 正文` 或 `目标轮`。

| 观察项 | 期望 | 实测 | 判定 |
|---|---|---|---|
| 注入消息 title | `injected` | `injected-only 'injected'`（status ended，turns 1） | PASS |

## 总判定

**执行方式与偏差**（均未改动任何判据或期望）：
- 场 0–5 与场 7 在**同一个 host 进程**内顺序执行（端口 19581）；场 6 单独起 host（19582），场 8 单独起
  host（19583）。host 进程退出会把会话落成 `ended`，重启后再向旧会话发消息得到 404
  `SESSION_NOT_FOUND`，因此依赖「会话仍活着」的场次不能跨进程重启。
- `MAX_SESSIONS = 4`（`src/mini_harness/session/host.py`）限制同一 host 同时活着的会话数；本文场次
  累计需开 7 个以上会话，故场 3–5 在每场观测完毕后用 `DELETE /sessions/{id}` 关闭会话再开下一个。
  关闭只影响额度，不影响各场的标题观测。
- 临时目录：`/tmp/uat-title3.7F1JHp/`；fixture、技能、会话日志均在其中，未写入仓库。

**逐场结果**：场 1 PASS · 场 2 PASS（含 id 前缀边界）· 场 3 PASS · 场 4 PASS · 场 5 PASS ·
场 6 PASS · 场 7 PASS · 场 8 PASS。全部 8 场均无可复现的偏差，无 BLOCKED。

**证据要点**：
- 场 1：`GET /sessions` 与 `GET /sessions/86052430602d48b0885a51c0464b5bc3` 的 title 都是 `86052430`，
  其余字段（status/workspace/created_at/last_seq/turns/parent_session_id/depth）两处一致。
- 场 2：首条 `"  帮我\n修一下   这个 bug  "` → `'帮我 修一下 这个 bug'`；第二条后不变；
  首条恰为 `2c67b429` 的边界会话输出 `'2c67b429' 2c67b429`。
- 场 3：80 码点 `80 False`；81 码点 `81 True True`。
- 场 4：两次空消息均 `400 INVALID_ARGUMENT`；随后 `'真正的任务'`。
- 场 5：技能命令 title `'/review 检查一下'`。
- 场 6：`'整理报告'` 与 `'f1008975'`（空白 prompt）。
- 场 7：子会话 `7e6de7e3`（parent=`fbfc6d45`）title `'子任务'`。
- 场 8：`injected-only` title `'injected'`。

**总判定：全部 PASS。**

执行者/判决者：独立 UAT 代理（非实现者）　日期：2026-12-08
