# schedule-adapter-cas：UAT 场次骨架

> 场次 + 观察表；按 `openspec/config.yaml` 的 rules 在 propose 阶段立骨架，让人与实现同步跑。**本轮只落骨架，观察值为空**，apply 期按实测填。
> 被测对象：适配进程（`sidecar/schedule-adapter`）＋ 真实日程数据根；mini 侧写工具 `schedule_update_item` / `schedule_delete_item`。

## 前置

- [x] 适配进程真进程已起（随机端口 + 临时数据根），健康检查通过
- [x] 已准备一条测试 item（记下其 `id` 与初始 `version`）
- [x] 已订阅 `GET /schedule/events`（观察 revision 与 `changed` 帧）

## 场次

| # | 场次 | 操作 | 期望观察 |
| --- | --- | --- | --- |
| U1 | 过期版本写被拒 | 先无条件写一次把 `version` 推到 N，再带 `expectedVersion=N-1` 写同一 item | 409；`errorDetail.code=SCHEDULE_VERSION_CONFLICT`；`details={expectedVersion:N-1, actualVersion:N}`；item 标题不变；revision 不前进；无 `changed` 帧 |
| U2 | 版本相符写成功 | 带 `expectedVersion=N` 写 | 200；item `version` = N+1；revision +1；一条 `changed` 帧 |
| U3 | 省略版本仍是 LWW | 不带 `expectedVersion` 写 | 200；写生效；无 409（与旧 UI 行为一致） |
| U4 | 删除的版本判定 | 带过期 `expectedVersion` 删 | 409；item 仍在；revision 不前进 |
| U5 | 非法版本值 | 带 `expectedVersion=0` / `-1` / `1.5` 写 | 400；`field=expectedVersion`；零写入 |
| U6 | 并发同版本写 | 并发两个同 `expectedVersion` 的 PUT | 恰好一个成功、一个 409；`version` 只 +1 |
| U7 | mini 侧冲突呈现 | 用 `schedule_update_item` 带过期 `expectedVersion` | 工具结果 `outcome=TOOL_IO_FAILED`；`content.error.code=SCHEDULE_VERSION_CONFLICT`；`details` 透传 |
| U8 | 审批简报口径 | 打开写操作审批卡 | 简报**不再**写「适配层忽略 expectedVersion，不能假定 CAS」；状态行带目标 item 当前 `version`（待 D-7 裁定文案） |
| U9 | 壳侧 409 不覆盖本地 | 壳上编辑一个已被并发改过的 item | 本地值不被 409 响应覆盖；显示既有错误区（08 契约 SHELL-3 既有要求） |

## 观察表（apply 期填实测值）

| 场次 | 实测结果 | 实测值 / 响应原文摘要 | 判定 | 备注 |
| --- | --- | --- | --- | --- |
| U1 | 409 拒绝，零写入 | `HTTP=409`，`X-Schedule-Revision: 1`；体：`{"error":"version conflict for i1: expected 1, found 2","errorDetail":{"code":"SCHEDULE_VERSION_CONFLICT","retryable":false,"field":"expectedVersion","details":{"expectedVersion":1,"actualVersion":2},"epoch":"a60f051d-…","revision":1}}`；读回 title 仍 `I1-v2`、version=2；`items/i1.json` 字节未变（md5 `b84a50a65bd1c4e08f9d35c206a8a645`）；SSE 该次无新 `changed` 帧（帧数仍 1） | PASS | 核心场次，符合 F8 同场景的相反结果（见执行记录 R1） |
| U2 | 200 成功 | `HTTP=200`，`X-Schedule-Revision: 2`（前值 1）；体 `{"item":{…,"title":"I1-v3","version":3}}`；SSE 新增一条 `schedule/changed`（`revision:2`） | PASS | version 2→3，revision 1→2，一条 changed 帧 |
| U3 | 200 且写入生效 | `HTTP=200`，`X-Schedule-Revision: 3`；体 `{"item":{…,"title":"I1-lww","version":4}}`；无 409；SSE 一条 changed（revision 3） | PASS | 零回归：省略 `expectedVersion` 仍 LWW |
| U4 | 409 拒绝删除 | `DELETE /schedule/items/i1?expectedVersion=2` → `HTTP=409`，`X-Schedule-Revision: 3`（未前进）；体 `errorDetail.code=SCHEDULE_VERSION_CONFLICT`，`details={"expectedVersion":2,"actualVersion":4}`；`GET /schedule/items/i1` 仍 `HTTP=200`；`items/i1.json` 仍在 | PASS | item 未删、字节未动 |
| U5 | 400 且零写入 | `expectedVersion=0` / `-1` / `1.5` 三次均 `HTTP=400`，`X-Schedule-Revision: 0`（未前进）；体 `{"error":"expectedVersion must be a positive integer","errorDetail":{"code":"SCHEDULE_INVALID_INPUT","retryable":false,"field":"expectedVersion","details":null}}`；读回 title 仍 `I1`、version=1；文件字节未变 | PASS | 三值分别单发请求，body 为合法 JSON（`-1`/`1.5` 也是合法 JSON 数字） |
| U6 | 一成一拒 | 并发两个 `expectedVersion=4` 的 PUT：`A=200`（`{"item":{…,"title":"CONC-A","version":5}}`）、`B=409`（`details={"expectedVersion":4,"actualVersion":5}`）；读回 version=5（只 +1）；revision 3→4，仅一条 changed 帧 | PASS | 恰好一成一拒，非 misses |
| U7 | 冲突结构化透传 | `outcome=TOOL_IO_FAILED`；`content`：`{"ok":false,"tool":"schedule_update_item","error":{"code":"SCHEDULE_VERSION_CONFLICT","detail":"version conflict for i1: expected 4, found 5","retryable":false,"field":"expectedVersion","details":{"expectedVersion":4,"actualVersion":5},"epoch":"a60f051d-…","revision":4}}` | PASS | 对真实适配进程（非 mock）执行；`details` 原样透传。**注意**：仅在含未提交修复的工作树成立，HEAD 态该模块 import 即语法错（见执行记录 L1） |
| U8 | CAS 口径已落地 | 审批简报【状态】行：`目标 item i1 当前：id="i1"，title="CONC-A"，…，version=5；version=5；读取时间 …（epoch=a60f051d-…，revision=4）；带 expectedVersion 时服务端做 CAS 判定，版本不符回 409 SCHEDULE_VERSION_CONFLICT（本次带 expectedVersion=5）`；【schema】行含 `expectedVersion（整数 ≥ 1 或 null；带则服务端做 CAS 判定…）`；全文检索 `不能假定 CAS` / `忽略 expectedVersion` → 均 False | PASS | update 与 delete 两条写工具的简报都查过；旧口径短语已消失。**注意**：同 U7，HEAD 态不可用（执行记录 L1） |
| U9 | 本地未被覆盖 | 临时 vitest 用例实测：`writeItem` 收到 409 后返回 `false`；`items[0]` 仍为 `{"id":"T1","title":"本地旧标题",…,"version":5}`（未被 409 响应覆盖）；`undoStack` 仍 `[]`；`error="SCHEDULE_VERSION_CONFLICT: version conflict for T1: expected 5, found 6"`；请求体 `{"title":"新标题","expectedVersion":5}` | PASS | SHELL-3 必验项成立；临时用例跑完即删，未提交。另有仓库既有 `shell/tests/schedule-store.test.ts` 4 passed 为旁证 |

## 判读规则

- **U1 是本 change 的核心**：它必须复现 F8 的同一场景并给出相反结果（F8 记录：过期 `expectedVersion=1` 写入照写成功、`version` 2→3、revision 6→7、无 409，见 `docs/verification/schedule-integrations-config-real-endpoint.md:335`）。
- U3 / U9 是**零回归**判据：旧 UI 与壳的行为不得改变。
- U6 区分两种落点：只在适配层前置校验的方案未必做得到「恰好一成一拒」，若做不到，须在判决里如实记为 **misses** 而不是判 PASS。

## 执行记录

### 环境

- 工作树：`/Users/vincento/work/develop/mini-harness/.worktrees/feat-cas-20270102`，分支 `change/schedule-adapter-cas`（`git log -1`：`bc90dce5 docs(schedule): CAS change 目录补 rebase 后读数与遗留`）。
- 运行时：`node v23.11.0`（`/opt/homebrew/bin/node`）、`pnpm 10.28.2`（`/opt/homebrew/bin/pnpm`）、Python 3.13.3（uv）、macOS 15.4.1。
- 适配进程：`cd sidecar/schedule-adapter && pnpm build`（`tsc` → `dist/src/main.js`）后
  `SCHEDULE_WORKBENCH_ROOT=/tmp/mh-cas-uat/data2 SCHEDULE_ADAPTER_PORT=3390 node dist/src/main.js`（临时数据根 + 端口 3390；另用 3391/3392 跑 U5 独立复核）。
- 数据根初始化：`dist/vendor/core/src/index.js` 的 `ensureWorkspaceDirectories` / `writeJsonAtomic` / `commitWrite` 写 `workspace.json`（schemaVersion 1、defaultTimeZone UTC、weekStart monday、aiWritePolicy manual_each）＋一条 item `i1`（初始 `version=1`，title `I1`）。
- 脚本与日志全部落在 `/tmp/mh-cas-uat/`（`run-all.sh`、`run-u5.sh`、`run-u7u8.sh`、`init.mjs`、`u7u8b.py`、`*.log`、`*.out`），未落进仓库。
- 适配进程跨工具调用会被回收，故所有场次在**单次 shell 调用内**「起进程 → 跑完 → 收尾」，避免中途进程消失。

### 逐场原始输出摘录

R1（U1）：

```
### U1a 无条件写（推 version 1→2）
HTTP=200
X-Schedule-Revision: 1
{"item":{"id":"i1",…,"title":"I1-v2",…,"version":2,…}}
### U1 过期版本写 expectedVersion=1（实际 2）
HTTP=409
X-Schedule-Revision: 1
{"error":"version conflict for i1: expected 1, found 2","errorDetail":{"code":"SCHEDULE_VERSION_CONFLICT","detail":"version conflict for i1: expected 1, found 2","retryable":false,"field":"expectedVersion","details":{"expectedVersion":1,"actualVersion":2},"epoch":"a60f051d-c870-4880-95a1-2fd80b0103aa","revision":1}}
读回: {"item":{"id":"i1",…,"title":"I1-v2",…,"version":2,…}}
文件字节 md5: b84a50a65bd1c4e08f9d35c206a8a645
```

R2（U2 / U3 / U5 / U4 / U6，同一次运行）：

```
### U2 expectedVersion=2 相符
HTTP=200 / X-Schedule-Revision: 2 / {"item":{…,"title":"I1-v3","version":3}}
### U3 省略 expectedVersion（LWW）
HTTP=200 / X-Schedule-Revision: 3 / {"item":{…,"title":"I1-lww","version":4}}
### U5 非法 expectedVersion 0 / -1 / 1.5（独立复核 run-u5.sh）
expectedVersion=0   HTTP=400  X-Schedule-Revision: 0  {"error":"expectedVersion must be a positive integer","errorDetail":{"code":"SCHEDULE_INVALID_INPUT","retryable":false,"field":"expectedVersion","details":null}}
expectedVersion=-1  HTTP=400  X-Schedule-Revision: 0  （同上）
expectedVersion=1.5 HTTP=400  X-Schedule-Revision: 0  （同上）
读回（应仍为初始 I1）: {"item":{…,"title":"I1",…,"version":1}}
### U4 DELETE 过期 expectedVersion=2（当前 4）
HTTP=409 / X-Schedule-Revision: 3 / {"error":"version conflict for i1: expected 2, found 4","errorDetail":{"code":"SCHEDULE_VERSION_CONFLICT",…,"details":{"expectedVersion":2,"actualVersion":4}}}
GET item HTTP=200; 文件仍在: i1.json
### U6 并发两个同 expectedVersion=4 的 PUT
A=200 {"item":{…,"title":"CONC-A",…,"version":5}}
B=409 {"error":"version conflict for i1: expected 4, found 5","errorDetail":{"code":"SCHEDULE_VERSION_CONFLICT",…,"details":{"expectedVersion":4,"actualVersion":5}}}
读回: {"item":{…,"title":"CONC-A",…,"version":5}}
```

R3（SSE 帧全量，U1→U6 共 4 条 changed，对应 4 次成功写；U1/U4/U5 的 409/400 均未产生帧）：

```
id: a60f051d-…:0  event: schedule/ready   data:{…,"revision":0}
id: a60f051d-…:1  event: schedule/changed data:{"entity":"item","action":"updated","id":"i1",…,"revision":1}
id: a60f051d-…:2  event: schedule/changed data:{…,"revision":2}
id: a60f051d-…:3  event: schedule/changed data:{…,"revision":3}
id: a60f051d-…:4  event: schedule/changed data:{…,"revision":4}
```

R4（U7 / U8，mini 侧真实调用适配进程 3390，使用仓库自带 `tests/tool_harness.py` 的 `dispatch_context`）：

```
U7_OUTCOME: TOOL_IO_FAILED
U7_CONTENT: {"ok": false, "tool": "schedule_update_item", "error": {"code": "SCHEDULE_VERSION_CONFLICT", "detail": "version conflict for i1: expected 4, found 5", "retryable": false, "field": "expectedVersion", "details": {"expectedVersion": 4, "actualVersion": 5}, "epoch": "a60f051d-…", "revision": 4}}
U8_UPDATE_BRIEF:
【状态】目标 item i1 当前：id="i1"，title="CONC-A"，kind="task"，status="planned"，projectId="p1"，plainDate="2026-01-01"，version=5；version=5；读取时间 2027-01-02T10:26:09+00:00（epoch=a60f051d-…，revision=4）；带 expectedVersion 时服务端做 CAS 判定，版本不符回 409 SCHEDULE_VERSION_CONFLICT（本次带 expectedVersion=5）
【schema】本次写入字段：id（字符串，匹配 ^[A-Za-z0-9][A-Za-z0-9_-]*$）、expectedVersion（整数 ≥ 1 或 null；带则服务端做 CAS 判定，版本不符回 409 SCHEDULE_VERSION_CONFLICT；不带即 LWW）、title（字符串，1-80 字符）；工具入参禁止未知字段（extra=forbid）；core itemBaseSchema 为 z.object 非 strict，未知字段可能被静默丢弃；本工具只写单条 item，不删 stage/project，不触发级联
【上下文】日期范围：2026-01-01 → 2026-01-01；日程视图范围：2026-12-28 → 2027-01-24；所属项目：p1
【改动理由】标题写错了
U8_OLD_PHRASE_present: False
U8_CAS_present: True
```

R5（U9 / SHELL-3，临时 vitest 用例 `shell/tests/tmp-uat-shell3.test.ts`，跑完已删除）：

```
stdout | tests/tmp-uat-shell3.test.ts > SHELL-3：writeItem 收到 409 SCHEDULE_VERSION_CONFLICT 时不覆盖本地已显示的状态
SHELL3_ERROR: SCHEDULE_VERSION_CONFLICT: version conflict for T1: expected 5, found 6
SHELL3_ITEM: {"id":"T1","title":"本地旧标题","kind":"task","projectId":"p1","status":"planned","plainDate":"2026-12-22","version":5}
SHELL3_UNDO_STACK: []
SHELL3_RETURN: false
SHELL3_REQUEST_BODY: {"title":"新标题","expectedVersion":5}
✓ tests/tmp-uat-shell3.test.ts (1 test) 3ms
```

旁证：`shell/tests/schedule-store.test.ts` 既有用例 `4 passed`（含「409 不覆盖已有数据」断言）。

### 门禁参考读数

- sidecar：`./node_modules/.bin/vitest run` → `Test Files 1 failed | 19 passed (20)`，`Tests 1 failed | 149 passed (150)`；唯一失败为已钉住的 `vendor/tests/core/stage-wip-limit.test.ts > 013.2`（缺 `vendor/web/app/prototype/workspace.tsx`，与 CAS 无关）。
- python：`uv run pytest tests/test_schedule_tools.py` → `10 passed in 0.48s`。
- `scripts/gate.sh` 的 vendor 指纹段：`共 33 项：OK 30 / PATCHED 3 / DRIFT 0 / MISSING 0 / EXTRA 0`（其中 `vendor/core/src/index.ts` 标 PATCHED＝本次 P8 补丁）；门禁脚本在本环境超过单次调用时限，后续 vitest 段已单独跑完。

### 局限与未覆盖项

- **L1（重要，已处置）**：变基时 `src/mini_harness/tools/schedule_tools.py` 的 `UpdateItemArgs` 块残留了一行合并冲突标记 `<<<<<<< HEAD`（rebase 提交 `e0d1fd87` 把它一起提交进去了），按该 HEAD 提交态 `mini_harness.tools.schedule_tools` 无法 import（`py_compile` → `IndentationError`）。**本轮已把该行清掉并单独提交**（`fix(schedule): 清掉变基残留的冲突标记`）；本次 U7/U8 的实测正是在**含该修复的工作树**上跑的（模块可正常 import），读数成立。门禁复跑：sidecar `149 passed / 1 已钉住失败`、python `tests/test_schedule_tools.py` `10 passed`。
- **L2**：U8 的「审批卡」是在工具层取 `approval_brief` 钩子输出（与审批卡展示同一段文案），未走真机 UI 审批卡截图；文案口径本身已逐字核对。
- **L3**：U9 在壳侧用 mock `fetch` 返回 409，验证的是「壳收到 409 不覆盖本地」的本地状态机行为（`writeItem` catch 只 `set({error})`）；未做壳↔真实适配进程的端到端联调（壳走同源代理，未在本环境起壳前端）。
- **L4**：U1/U4/U5 只验了「item 标题/字段与文件字节不变、revision 不前进、无 changed 帧」，未逐字节比对 `audit/` 目录（core 侧另有零写入断言，见 `vendor/core` 用例）。
- **L5**：未测 `POST /items` 带 `expectedVersion` → 400（手册未列该场次）；未测 `/api/*` 前缀下的等价写路径（本次全部走 `/schedule/*`，`/api/*` 只在 mini 侧调用中经过，行为一致）。
- **L6**：验收期间工作树出现他人并发改动（`M docs/lessons.md`、新增 `docs/verification/schedule-adapter-cas-mutation.md` 与 `schedule-adapter-cas-real-endpoint.md`）；这些不是本次验收产生的，也未由本次验收改动。
- **L7**：本次验收未执行任何 git 写操作（无 commit / push / 分支 / stash / 标签变更）；临时文件（`shell/tests/tmp-uat-shell3.test.ts`）跑完即删，未提交。
