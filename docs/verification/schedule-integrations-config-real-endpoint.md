# 真实端点验收（`schedule-integrations-config` §3.1）

**状态：六个 schedule 工具在真实运行的适配进程上全部往返成功（6/6）；修前对照 0/6 的证据在案。**
本文件是 **2027-01-02 本轮实跑**的记录（跑场命令、端口、每个判据的真实输出与错误原文、修前修后对照），
**不是**上一轮 `feat/auto-20270102-7345b4ed` 那份记录的复制——上一轮的唯一未过项正是本轮要复验的对象。

**跑法**：真进程、真 HTTP、真数据文件。真服务三个：真实日程服务（schedule-workbench 的 Next 应用）、
适配进程（F1 分支 sidecar）、适配进程（修前对照，origin/main@6917a46f 的 sidecar）。**没有 mock 服务、没有 loopback 桩。**
模型侧用 mini 自带的 `mock` provider + JSON fixture **只驱动工具调用**（`--provider mock --fixture …`），
被测对象——`schedule_*` 六个工具与其背后的 `[integrations.schedule]` 配置层——全部走真实网络到真实进程。

**判据来源**：`openspec/changes/schedule-integrations-config/specs/config-layering/spec.md`（ADDED 3 条：
`[integrations.schedule]` 配置段 / 开关与工具面 / `MINIHNS_SCHEDULE_URL` 迁移窗口优先级）、ADR-0022（真实端点
是硬判据）、ADR-0024（mock 与真实两端都绿才算验收）、11 契约 §2（canonical 上游路径 = `/api/*`）。

---

## 1. 版本与分支

| 角色 | 位置 | 版本 / 提交 |
|---|---|---|
| 客户端（被测，mini 侧） | `/Users/vincento/work/develop/mini-harness/.worktrees/feat-auto-20270101-1f0db625` | 分支 `change/schedule-integrations-config-impl`（PR #291），`fcb17ecd` |
| 上游适配进程（修后） | `/Users/vincento/work/develop/mini-harness/.worktrees/feat-auto-20270102-eb8ec0cb` | 分支 `change/schedule-adapter-canonical-route`，`b66ad800`（实现提交 `5f8770e8`） |
| 上游适配进程（修前对照） | 临时工作树 `/tmp/mh-sched-v3/wt-prefix`（跑完 `git worktree remove` 清理） | `6917a46f`（= `origin/main`，#286 合入点），detached HEAD |
| 真实日程服务（workbench） | `/Users/vincento/work/develop/schedule-workbench` | `main@04b6e1e`；Next.js `16.2.11` / Node `v23.11.0` / pnpm `10.28.2` |
| Python | 主仓 `.venv`（`/Users/vincento/work/develop/mini-harness/.venv`，Python 3.13.3） | **editable 安装、`.pth` 指向主目录 `src`（修前代码）**，故本轮一律用 `PYTHONPATH=<工作树>/src` 覆盖 |

`PYTHONPATH` 覆盖的实测证据（否则读数无意义）：

```
$ cd /tmp/mh-sched-v3/run
$ PYTHONPATH=$WT/src /Users/vincento/work/develop/mini-harness/.venv/bin/python \
    -c "import mini_harness;print('module:',mini_harness.__file__)"
module: /Users/vincento/work/develop/mini-harness/.worktrees/feat-auto-20270101-1f0db625/src/mini_harness/__init__.py
```

**端口**（避开 3210／3211）：适配进程（修后）`3220`、适配进程（修前对照）`3221`、真实日程服务 `3222`。

---

## 2. 跑场命令

### 2.1 构建两个适配进程

```bash
export PATH=/opt/homebrew/bin:$PATH
RUN=/tmp/mh-sched-v3
mkdir -p $RUN/{logs,adapter-ws,adapter-pre-ws,wb-ws,run,run-prefix,fixture}

# 修后（F1 分支）
cd /Users/vincento/work/develop/mini-harness/.worktrees/feat-auto-20270102-eb8ec0cb/sidecar/schedule-adapter
pnpm build            # tsc → dist/

# 修前（origin/main@6917a46f）：临时 detached 工作树
cd /Users/vincento/work/develop/mini-harness
git worktree add --detach $RUN/wt-prefix 6917a46f
cd $RUN/wt-prefix/sidecar/schedule-adapter
ln -s <F1 工作树>/sidecar/schedule-adapter/node_modules node_modules
pnpm build            # tsc → dist/
```

### 2.2 起三个真进程

```bash
# 适配进程（修后，canonical /api/* + 兼容 /schedule/*）
cd <F1 工作树>/sidecar/schedule-adapter
SCHEDULE_WORKBENCH_ROOT=$RUN/adapter-ws SCHEDULE_ADAPTER_PORT=3220 \
  nohup node dist/src/main.js > $RUN/logs/adapter-fixed.log 2>&1 &

# 适配进程（修前对照，只暴露 /schedule/*）
cd $RUN/wt-prefix/sidecar/schedule-adapter
SCHEDULE_WORKBENCH_ROOT=$RUN/adapter-pre-ws SCHEDULE_ADAPTER_PORT=3221 \
  nohup node dist/src/main.js > $RUN/logs/adapter-prefix.log 2>&1 &

# 真实日程服务（Next 应用）
cd /Users/vincento/work/develop/schedule-workbench
SCHEDULE_WORKBENCH_ROOT=$RUN/wb-ws SCHEDULE_WORKBENCH_TODAY=2027-01-02 \
  nohup pnpm --filter @schedule-workbench/web exec next dev -p 3222 > $RUN/logs/workbench.log 2>&1 &
```

数据根播种（两个适配进程各一份，`workspace.json` + `projects/items/proposals/audit` 目录，core 的
`ensureWorkspaceDirectories` 约定），随后各建一条项目：

```
$ curl -s -X POST http://127.0.0.1:3220/api/projects -H 'content-type: application/json' \
       -d '{"id":"proj-v3","title":"V3 验收项目"}' -w " fixed HTTP %{http_code}\n" -o /dev/null
 fixed HTTP 201
$ curl -s -X POST http://127.0.0.1:3221/schedule/projects -H 'content-type: application/json' \
       -d '{"id":"proj-v3","title":"V3 验收项目"}' -w " prefix HTTP %{http_code}\n" -o /dev/null
 prefix HTTP 201
```

### 2.3 客户端：mini 侧真实调用六个 schedule 工具

配置（修后场 `/tmp/mh-sched-v3/run/mini.config.toml`；修前对照场只改 url 为 `3221`）：

```toml
[integrations.schedule]
enabled = true
url = "http://127.0.0.1:3220"
timeout = 5
```

fixture（`/tmp/mh-sched-v3/fixture/turns-final.json`；写工具按 A-7 口径带 `reason`）：

```json
[
 {"finish_reason":"tool_calls","tool_calls":[{"id":"t1","name":"schedule_get_state","arguments":{}}]},
 {"finish_reason":"tool_calls","tool_calls":[{"id":"t2","name":"schedule_create_item","arguments":{"id":"v3-item-1","title":"V3 真实端点条目","kind":"task","projectId":"proj-v3","plainDate":"2027-01-03","reason":"V3 复验：创建一条真实条目并读回"}}]},
 {"finish_reason":"tool_calls","tool_calls":[{"id":"t3","name":"schedule_get_item","arguments":{"id":"v3-item-1"}}]},
 {"finish_reason":"tool_calls","tool_calls":[{"id":"t4","name":"schedule_list_items","arguments":{"projectId":"proj-v3"}}]},
 {"finish_reason":"tool_calls","tool_calls":[{"id":"t5","name":"schedule_update_item","arguments":{"id":"v3-item-1","title":"V3 真实端点条目（已更新）","reason":"V3 复验：改标题后读回同一份"}}]},
 {"finish_reason":"tool_calls","tool_calls":[{"id":"t6","name":"schedule_get_item","arguments":{"id":"v3-item-1"}}]},
 {"finish_reason":"tool_calls","tool_calls":[{"id":"t7","name":"schedule_delete_item","arguments":{"id":"v3-item-missing","reason":"V3 复验：对不存在的条目写入应结构化失败"}}]},
 {"finish_reason":"tool_calls","tool_calls":[{"id":"t8","name":"schedule_get_item","arguments":{"id":"v3-item-missing"}}]},
 {"finish_reason":"tool_calls","tool_calls":[{"id":"t9","name":"schedule_get_item","arguments":{"id":"bad id!"}}]},
 {"finish_reason":"tool_calls","tool_calls":[{"id":"t10","name":"schedule_delete_item","arguments":{"id":"v3-item-1","reason":"V3 复验：删除后复读应 404"}}]},
 {"finish_reason":"tool_calls","tool_calls":[{"id":"t11","name":"schedule_get_item","arguments":{"id":"v3-item-1"}}]},
 {"content":"V3 复验：六个 schedule 工具跑完","finish_reason":"stop"}
]
```

跑法（`--max-steps 20`：默认 `max_steps=8` 会在第 8 步以 `MAX_STEPS` 截断，本轮 fixture 需要 11 次工具调用）：

```bash
WT=/Users/vincento/work/develop/mini-harness/.worktrees/feat-auto-20270101-1f0db625
cd /tmp/mh-sched-v3/run
PYTHONPATH=$WT/src /Users/vincento/work/develop/mini-harness/.venv/bin/python \
  -m mini_harness.cli.main run -p "V3 复验：六个 schedule 工具真往返（修后适配进程 /api 前缀）" \
  --provider mock --fixture /tmp/mh-sched-v3/fixture/turns-final.json --max-steps 20 --yes
# 退出码 0；工具返回在 sessions/<id>.jsonl 的 tool/result 事件里
```

修前对照场只改一处：`mini.config.toml` 的 `url = "http://127.0.0.1:3221"`，fixture、mini 侧工作树、
命令其余部分**逐字相同**。

---

## 3. 判据逐条实测

### J1 六个 schedule 工具在真实适配进程（修后）上全部往返成功 —— **6/6 通过**

工具返回原文（session `451140d7636443be94284823ec20b3e6`，`tool/result` 事件，逐条未改写）：

| 步 | 工具 | outcome | 返回原文（截取） |
|---|---|---|---|
| t1 | `schedule_get_state` | OK | `{"ok": true, "tool": "schedule_get_state", "epoch": "3306284b-ffb0-430e-be15-d22d6c2a96b8", "revision": 1, "state": {…,"projects":[{"id":"proj-v3","title":"V3 验收项目",…}],"items":[],"stages":[],"activeTimer":null}}` |
| t2 | `schedule_create_item` | OK | `{"ok": true, "tool": "schedule_create_item", "epoch": "3306284b-…", "revision": 2, "status": "applied", "item": {"id": "v3-item-1", "projectId": "proj-v3", "title": "V3 真实端点条目", "kind": "task", "plainDate": "2027-01-03", "status": "planned", "schemaVersion": 1, "version": 1, …}}` |
| t3 | `schedule_get_item` | OK | `{"ok": true, "tool": "schedule_get_item", "epoch": "3306284b-…", "revision": 2, "item": {"id": "v3-item-1", …, "title": "V3 真实端点条目", …, "version": 1}}` |
| t4 | `schedule_list_items` | OK | `{"ok": true, "tool": "schedule_list_items", "epoch": "3306284b-…", "revision": 2, "items": [{"id": "v3-item-1", "title": "V3 真实端点条目", "kind": "task", "status": "planned", "projectId": "proj-v3", "plainDate": "2027-01-03", "version": 1}]}` |
| t5 | `schedule_update_item` | OK | `{"ok": true, "tool": "schedule_update_item", "epoch": "3306284b-…", "revision": 3, "status": "applied", "item": {"id": "v3-item-1", …, "title": "V3 真实端点条目（已更新）", …, "version": 2}}` |
| t6 | `schedule_get_item` | OK | `{"ok": true, "tool": "schedule_get_item", "epoch": "3306284b-…", "revision": 3, "item": {…, "title": "V3 真实端点条目（已更新）", …, "version": 2}}` |
| t10 | `schedule_delete_item` | OK | `{"ok": true, "tool": "schedule_delete_item", "epoch": "3306284b-…", "revision": 4, "deleted": true, "id": "v3-item-1"}` |

**判定：6/6 全过（创建 → 读 → 改 → 删 → 复读，五步闭环全在真实进程上完成；写工具均走真实写路由并拿到
`status":"applied"`）。**

### J2 真读写真数据：写进去能读回同一份（服务端 / 状态接口 / 磁盘三处交叉核对）

留一条不删的条目，用**同一个真实适配进程**从三条独立路径核对（工具写入 → 服务端 `/api/state` → 适配进程数据根磁盘文件）：

```
$ curl -s http://127.0.0.1:3220/api/state | python3 -c "…print(json.dumps(d['items'],ensure_ascii=False,indent=1))"
[
 {
  "id": "v3-item-keep",
  "projectId": "proj-v3",
  "title": "V3 留存条目",
  "kind": "milestone",
  "plainDate": "2027-01-04",
  "status": "planned",
  "schemaVersion": 1,
  "version": 1,
  "createdAt": "2027-01-02T00:26:10.602Z",
  "updatedAt": "2027-01-02T00:26:10.602Z"
 }
]

$ ls /tmp/mh-sched-v3/adapter-ws/items && cat /tmp/mh-sched-v3/adapter-ws/items/*.json
v3-item-keep.json
{
  "id": "v3-item-keep",
  "projectId": "proj-v3",
  "title": "V3 留存条目",
  "kind": "milestone",
  "plainDate": "2027-01-04",
  "status": "planned",
  "schemaVersion": 1,
  "version": 1,
  "createdAt": "2027-01-02T00:26:10.602Z",
  "updatedAt": "2027-01-02T00:26:10.602Z"
}
```

工具回显（`schedule_create_item` / `schedule_get_item` 的 `item` 字段）、服务端 `/api/state`、服务端磁盘文件
三处逐字段一致 ⇒ **写入真的落到真实进程的磁盘，不是本地假象。**

**判定：J2 通过。**

### J3 epoch / revision 头透传

真实响应头（直接探测适配进程）：

```
$ curl -s -D - -o /dev/null http://127.0.0.1:3220/api/state | grep -i "x-schedule"
X-Schedule-Epoch: 3306284b-ffb0-430e-be15-d22d6c2a96b8
X-Schedule-Revision: 1
```

工具返回里的 `epoch` / `revision` 与之逐次一致：

- `epoch` 恒为 `3306284b-ffb0-430e-be15-d22d6c2a96b8`（一次运行一个进程一个 epoch）；
- `revision` 随每次提交写 +1：种子项目后 `1` → create `2` → update `3` → delete `4`
  （同场另有留存条目 create `5` 与 CAS 探测两次写 `6`／`7`，见 F8）；
- 错误返回也带 epoch/revision（如 t8 的 `"epoch": "3306284b-…", "revision": 3`）。

**判定：J3 通过（epoch/revision 头透传正常，revision 随写推进）。**

### J4 错误路径：不静默、不假装成功（错误原文照录）

| 场景 | 步 | outcome | 错误原文 |
|---|---|---|---|
| 读不存在的条目 | t8 | `TOOL_IO_FAILED` | `{"ok": false, "tool": "schedule_get_item", "error": {"code": "SCHEDULE_ITEM_NOT_FOUND", "detail": "item not found", "retryable": false, "field": null, "details": {}, "epoch": "3306284b-ffb0-430e-be15-d22d6c2a96b8", "revision": 3}}` |
| **写被拒**：删除不存在的条目 | t7 | `TOOL_IO_FAILED` | `{"ok": false, "tool": "schedule_delete_item", "error": {"code": "SCHEDULE_ITEM_NOT_FOUND", "detail": "item not found", "retryable": false, "field": null, "details": {}, "epoch": "3306284b-ffb0-430e-be15-d22d6c2a96b8", "revision": 3}}` |
| 删后复读（契约要求的 404 语义） | t11 | `TOOL_IO_FAILED` | `{"ok": false, "tool": "schedule_get_item", "error": {"code": "SCHEDULE_ITEM_NOT_FOUND", "detail": "item not found", "retryable": false, "field": null, "details": {}, "epoch": "3306284b-ffb0-430e-be15-d22d6c2a96b8", "revision": 4}}` |
| 非法参数（入参不合法，未发出请求） | t9 | `TOOL_ARGS_INVALID` | `工具 schedule_get_item 的入参不合法：1 validation error for GetItemArgs` / `id` / `  String should match pattern '^[A-Za-z0-9][A-Za-z0-9_-]*$' [type=string_pattern_mismatch, input_value='bad id!', input_type=str]` / `    For further information visit https://errors.pydantic.dev/2.14/v/string_pattern_mismatch` |

四种失败都是 `ok:false` + 结构化 error（code / detail / retryable / epoch / revision），**没有一次返回 `ok:true`**；
删后复读返回的是 `SCHEDULE_ITEM_NOT_FOUND`（不是「删除静默成功」）。

**判定：J4 通过。**

### J5 修前对照：同一套 mini 侧打修前适配进程 —— **0/6**

修前适配进程（`origin/main@6917a46f` 的 sidecar，只暴露 `/schedule/*`）的路由探测：

```
$ curl -s -m 5 -w "\nHTTP %{http_code}\n" http://127.0.0.1:3221/api/state
{"error":"no route for GET /api/state","errorDetail":{"code":"SCHEDULE_NOT_FOUND","detail":"no route for GET /api/state","retryable":false,…,"epoch":"373093ed-cf10-469e-8c45-0b013ca8ae2a","revision":0}}
HTTP 404

$ curl -s -m 5 -w "\nHTTP %{http_code}\n" http://127.0.0.1:3221/schedule/state
{"error":"workspace not found","errorDetail":{"code":"SCHEDULE_UNAVAILABLE",…,"epoch":"373093ed-…","revision":0}}
HTTP 503
```

同一套 mini 侧（同一工作树、同一 fixture、同一命令，只改配置里的 `url`）打到修前适配进程，**六个工具全部打空（0/6）**，
错误原文逐条照录：

| 步 | 工具 | outcome | 错误原文（detail 原文） |
|---|---|---|---|
| t1 | `schedule_get_state` | `TOOL_IO_FAILED` | `{"code": "SCHEDULE_NOT_FOUND", "detail": "no route for GET /api/state", "retryable": false, …, "epoch": "373093ed-cf10-469e-8c45-0b013ca8ae2a", "revision": 1}` |
| t2 | `schedule_create_item` | `TOOL_IO_FAILED` | `{"code": "SCHEDULE_NOT_FOUND", "detail": "no route for POST /api/items", …}` |
| t3 | `schedule_get_item` | `TOOL_IO_FAILED` | `{"code": "SCHEDULE_NOT_FOUND", "detail": "no route for GET /api/items/v3-item-1", …}` |
| t4 | `schedule_list_items` | `TOOL_IO_FAILED` | `{"code": "SCHEDULE_NOT_FOUND", "detail": "no route for GET /api/state", …}` |
| t5 | `schedule_update_item` | `TOOL_IO_FAILED` | `{"code": "SCHEDULE_NOT_FOUND", "detail": "no route for PUT /api/items/v3-item-1", …}` |
| t6 | `schedule_get_item` | `TOOL_IO_FAILED` | `{"code": "SCHEDULE_NOT_FOUND", "detail": "no route for GET /api/items/v3-item-1", …}` |
| t7 | `schedule_delete_item` | `TOOL_IO_FAILED` | `{"code": "SCHEDULE_NOT_FOUND", "detail": "no route for DELETE /api/items/v3-item-missing", …}` |
| t8 | `schedule_get_item` | `TOOL_IO_FAILED` | `{"code": "SCHEDULE_NOT_FOUND", "detail": "no route for GET /api/items/v3-item-missing", …}` |
| t10 | `schedule_delete_item` | `TOOL_IO_FAILED` | `{"code": "SCHEDULE_NOT_FOUND", "detail": "no route for DELETE /api/items/v3-item-1", …}` |
| t11 | `schedule_get_item` | `TOOL_IO_FAILED` | `{"code": "SCHEDULE_NOT_FOUND", "detail": "no route for GET /api/items/v3-item-1", …}` |

（t9 的入参校验失败与上游无关，两场一致：`TOOL_ARGS_INVALID`，未发出请求。）

**修前 0/6 → 修后 6/6，落差完全归因于 F1 改动**（适配进程补 canonical `/api/*` 别名；mini 侧一行未改）。
对照产物（对照场 session `2fd4d6ac40ca4c09ad2821f6f0c5618b`、临时工作树、临时数据根）跑完已清理。

**判定：J5 通过（对照在案）。**

### J6 兼容前缀未回归（F1 的另一半口径）

播种前（数据根为空）两条前缀都命中路由、都给同一条「workspace not found」：

```
$ curl -s -m 5 -w "\nHTTP %{http_code}\n" http://127.0.0.1:3220/api/state
{"error":"workspace not found","errorDetail":{"code":"SCHEDULE_UNAVAILABLE",…,"epoch":"c78b1df8-…","revision":0}}
HTTP 503
$ curl -s -m 5 -w "\nHTTP %{http_code}\n" http://127.0.0.1:3220/schedule/state
{"error":"workspace not found","errorDetail":{"code":"SCHEDULE_UNAVAILABLE",…,"epoch":"c78b1df8-…","revision":0}}
HTTP 503
```

播种后（同一进程）两条前缀命中**同一实现**，响应体与头逐字相同：

```
$ curl -s -m 5 -D - -o /dev/null http://127.0.0.1:3220/schedule/state | head -4
HTTP/1.1 200 OK
X-Schedule-Epoch: 3306284b-ffb0-430e-be15-d22d6c2a96b8
X-Schedule-Revision: 5
Content-Type: application/json

$ curl -s -m 5 -D - -o /dev/null http://127.0.0.1:3220/api/state | grep -i x-schedule
X-Schedule-Epoch: 3306284b-ffb0-430e-be15-d22d6c2a96b8
X-Schedule-Revision: 5

$ curl -s -m 5 -w "\nHTTP %{http_code}\n" http://127.0.0.1:3220/api/items/v3-item-keep
{"item":{"id":"v3-item-keep",…,"title":"V3 留存条目","kind":"milestone","plainDate":"2027-01-04",…}}
HTTP 200
$ curl -s -m 5 -w "\nHTTP %{http_code}\n" http://127.0.0.1:3220/schedule/items/v3-item-keep
{"item":{"id":"v3-item-keep",…,"title":"V3 留存条目","kind":"milestone","plainDate":"2027-01-04",…}}
HTTP 200
```

修前对照进程对 `/api/*` 一律「无路由」（对照证据见 J5）⇒ F1 的改动是**加别名**，不是**换路径**。

**判定：J6 通过（旧 `/schedule/*` 不废弃）。**

### J7 F2：真实日程服务（workbench 直连）仍缺 `GET /api/items/{id}` —— **未解决**

```
$ curl -s -m 20 -o /dev/null -w "HTTP %{http_code}\n" http://127.0.0.1:3222/api/items/nonexistent-probe
HTTP 405
```

- **影响面**：只影响 **workbench 直连**那一支（`[integrations.schedule].url` 指向 `3222` 的 Next 应用时，
  `schedule_get_item` 返回 `HTTP 405` / `SCHEDULE_INVALID_ARGUMENT`）。
- **不影响**适配进程那一支：适配进程已实现 `GET /api/items/{id}`（本轮 t3/t6/t8/t11 全部命中该路由，
  错误语义是 `SCHEDULE_ITEM_NOT_FOUND`，不是「无路由」）。
- **归属**：冻结源 workbench 缺这条路由（`web/app/api/items/[id]/route.ts` 只有 PUT/DELETE），
  按 ADR-0082 §1 / 09 §8 该仓是**只读冻结源**，回改不在本轮范围 ⇒ **如实标为未解决**。

**判定：J7 未解决（但不是本轮六个工具 6/6 的阻塞项）。**

---

## 4. findings

### F2（未解决｜workbench 直连那一支）冻结源服务端缺 `GET /api/items/{id}`

- 证据：J7（`HTTP 405`）。
- 影响：对着冻结源 workbench 跑时 `schedule_get_item` 不可用；其余五个工具不受影响。
- 与本轮结论的关系：**不影响**适配进程那一支的 6/6（适配进程实现了该路由）。
- 最小修法：给冻结源补 GET 路由（需解冻该仓）或统一走适配进程；**本轮未做**。

### F8（次要｜本轮新发现）适配进程**忽略** `expectedVersion`（无 CAS）

- 证据（同一真实适配进程上的一组对照写，session `daa6f0e558b84dbd9981ae797b2af514`）：
  先无条件改一次把条目版本推到 `2`，再用**过期**的 `expectedVersion=1` 写：

  ```
  [c1] OK  {"ok": true, "tool": "schedule_update_item", "epoch": "3306284b-…", "revision": 6, "status": "applied",
            "item": {"id": "v3-item-keep", "title": "V3 留存条目（先无条件改一次）", …, "version": 2}}
  [c2] OK  {"ok": true, "tool": "schedule_update_item", "epoch": "3306284b-…", "revision": 7, "status": "applied",
            "item": {"id": "v3-item-keep", "title": "V3 留存条目（过期版本写入）", …, "version": 3}}
  ```

  过期版本写入**照写成功**（`version` 2 → 3），服务端**没有** 409 `SCHEDULE_VERSION_CONFLICT`。
- 影响：写冲突不会被服务端挡住；mini 侧工具描述里已写明「适配层可能忽略，不能假定 CAS」，故不算契约违反，
  但**乐观并发保护在适配进程这一层实际不存在**（与 11 契约 §2「core 的 CAS 语义」有落差）。
- 最小修法：在适配进程写路由上校验 `expectedVersion`（属适配层 change，本轮不动 `src/`）。

### F9（登记｜分支口径）#291 分支的 `schedule_get_state` 仍带 `includePending`

- 证据：本轮被测的 #291 分支（`fcb17ecd`）`src/mini_harness/tools/schedule_tools.py` 仍有
  `includePending` 入参与 `GET /api/proposals` 分支；F7（删该入参）只在 F1 分支 `5f8770e8` 上，**未合入 #291**。
- 影响：本轮 fixture 未传 `includePending`（缺省 false），**不触发** `/api/proposals` 请求，六工具判据不受影响；
  但 #291 合入 F1 分支前，`includePending=true` 仍是死路（该路由在 workbench 与适配进程上都不存在）。
- 最小修法：合 F1 分支时一并带上 F7（同一分支同一改动面）。

---

## 5. 结论

| 判据 | 结论 |
|---|---|
| J1 六个 schedule 工具在真实适配进程上全部往返 | **通过 6/6**（创建 / 读 / 改 / 删 / 删后复读） |
| J2 真读写真数据（工具 / `/api/state` / 磁盘三处一致） | **通过** |
| J3 epoch / revision 头透传 | **通过**（epoch 恒定、revision 随写 +1） |
| J4 错误路径结构化失败（含被拒写入、非法参数、删后复读） | **通过** |
| J5 修前对照 0/6 在案 | **通过**（同一套 mini 侧，只换上游进程） |
| J6 兼容前缀 `/schedule/*` 未回归 | **通过** |
| J7 F2 workbench 直连缺 `GET /api/items/{id}` | **未解决**（只影响 workbench 直连那一支） |

**总判定：上一轮的唯一未过项——「六个 schedule 工具在同一真实服务上全部往返成功」——本轮复验通过（6/6）；
修前 0/6 的对照证据在案，落差归因于 F1（适配进程补 canonical `/api/*`）。**
F2 仍未解决（影响 workbench 直连那一支，不影响适配进程这一支）；F8（适配进程无 CAS）为新发现，次要；
F9（#291 未含 F7）为分支口径登记。

**本轮未做**：归档 sync（§3.5，仍未勾）；未改 `src/` 任何代码；未改 PR #291 描述正文；未合入 main。

---

## 6. 跑后清理

- 数据根：三个数据根（`adapter-ws` / `adapter-pre-ws` / `wb-ws`）与全部日志、会话、fixture 都在
  `/tmp/mh-sched-v3/` 下，跑完整体删除；**未碰用户自己的 `schedule-workbench/.local-data`**。
- 进程：适配进程（3220 / 3221）与 Next dev（3222）全部停掉。
- 临时工作树：`git worktree remove /tmp/mh-sched-v3/wt-prefix`（`git worktree list` 已无该条）。
- 仓库改动：只在 #291 分支新增本文件 + 改 `openspec/changes/schedule-integrations-config/tasks.md` §3.1；
  `sidecar/schedule-adapter/{node_modules,dist}` 为构建产物（`.gitignore` 覆盖），未提交。
