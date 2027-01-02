# 真实端点验收（`schedule-adapter-cas` §5.1）

**状态：CAS 三态在真实端点上全部成立（3/3 PASS）；修前对照 0/3（F8 症状原样复现）。**

跑法：**真进程、真 HTTP、真数据文件**。被测对象是适配进程 `sidecar/schedule-adapter`
（真 `node dist/src/main.js` 子进程，绑定 `127.0.0.1:3321`，数据根 `/tmp/mh-cas-re/ws`，
落盘的 `items/*.json` / `workspace.json` 就是 core 副本写的真文件）。
**没有 mock 服务、没有 loopback 桩、没有把 core 塞进测试进程里跑。**
修前对照用 `origin/main@abe7cd55` 的适配进程另起一进程、另起一个数据根。

> 说明（口径）：本 change 的写入路径是「适配进程 → 内嵌 core 副本 → 数据根」，
> 上游 Next 版 workbench（`/Users/vincento/work/develop/schedule-workbench`）**不在本链路里**
> ——适配进程自己持有 core 副本并直接读写数据根。所以本文件的「真实端点」= 真实适配进程 + 真实数据根，
> 与 F8 当初发现问题的那个端点（同一个适配进程面）是同一个面。

## 1. 版本与环境

| 角色 | 位置 | 版本 |
| --- | --- | --- |
| 被测（修后） | `/Users/vincento/work/develop/mini-harness/.worktrees/feat-cas-20270102` | `change/schedule-adapter-cas`，变基后 `bc90dce5`（= origin/main `abe7cd55` + 6 个 CAS 提交） |
| 修前对照 | 临时 detached 工作树 `/tmp/mh-cas-re/wt-main`（跑完 `git worktree remove --force` 清理） | `abe7cd55`（origin/main，无 CAS） |
| Node / pnpm | `/opt/homebrew/bin/{node,pnpm}` | 真进程 |
| 端口 | 修后 `3321`；修前对照 `3399` | — |
| 数据根 | 修后 `/tmp/mh-cas-re/ws`；修前对照 `/tmp/mh-cas-re/ws-main` | 真文件 |

数据根初始化（真 core 写入，非手工造文件）：

```js
// /tmp/mh-cas-re/seed.mjs —— 用 dist 里的真 core 建根并写一条 item
await ensureWorkspaceDirectories(root);
await writeJsonAtomic(root + "/workspace.json", { schemaVersion: 1, id: "default", name: "cas-re",
  defaultTimeZone: "UTC", weekStart: "monday", aiWritePolicy: "manual_each", version: 1,
  createdAt: ts, updatedAt: ts });
await commitWrite(root, "put_item", [{ id: "cas-i1", projectId: null, title: "CAS base",
  kind: "task", plainDate: "2026-01-01" }]);
```

seed 输出：`{"status":"applied","record":{... "id":"cas-i1", "version":1 ...}}` —— 起始 `version=1`。

## 2. 跑场命令

```bash
cd .worktrees/feat-cas-20270102/sidecar/schedule-adapter
pnpm build                                  # tsc → dist/
SCHEDULE_WORKBENCH_ROOT=/tmp/mh-cas-re/ws SCHEDULE_ADAPTER_PORT=3321 \
  nohup node dist/src/main.js > /tmp/mh-cas-re/logs/adapter.log 2>&1 &
node /tmp/mh-cas-re/drive.mjs               # 场景驱动 + SSE 订阅
```

## 3. 读数（真端点原始输出）

### 3.1 基线

```
GET /schedule/items/cas-i1 → 200
X-Schedule-Revision: 0
{"item":{"id":"cas-i1",...,"version":1,...}}
```

### 3.2 带**正确** expectedVersion 的写 → 成功（CAS 三态之一：成功态）

```
PUT /schedule/items/cas-i1   {"title":"CAS write matching","expectedVersion":1}
→ status 200, X-Schedule-Revision: 1
→ item.version: 1 → 2, title = "CAS write matching"
→ SSE: event: schedule/changed, revision 1（一条）
```

### 3.3 带**过期** expectedVersion 的写 → 409（CAS 三态之一：冲突态）

```
PUT /schedule/items/cas-i1   {"title":"CAS write stale","expectedVersion":1}
→ status 409, X-Schedule-Revision: 1（未前进）
→ body:
{"error":"version conflict for cas-i1: expected 1, found 2",
 "errorDetail":{"code":"SCHEDULE_VERSION_CONFLICT",
   "detail":"version conflict for cas-i1: expected 1, found 2",
   "retryable":false,"field":"expectedVersion",
   "details":{"expectedVersion":1,"actualVersion":2},
   "epoch":"1d5e7921-…","revision":1}}
→ item 复核：version 仍为 2，title 仍为 "CAS write matching"（未被覆盖）
→ 数据文件逐字节复核：items/*.json 长度与内容在写前写后完全一致（filesUnchanged: true）
→ SSE：本场无 changed 帧（全程只收到 3 条 changed，对应 3 次成功写）
```

### 3.4 **不带** expectedVersion 的写 → 仍是 LWW（CAS 三态之一：LWW 态，零回归）

```
PUT /schedule/items/cas-i1   {"title":"CAS write lww"}      # 无 expectedVersion
→ status 200, X-Schedule-Revision: 2
→ item.version: 2 → 3, title = "CAS write lww"（写生效）
→ 无 409、无冲突错误体
```

### 3.5 附带读数（同场跑，U4／U5／U6 覆盖）

| 场景 | 请求 | 读数 |
| --- | --- | --- |
| 删除带过期版本 | `DELETE /schedule/items/cas-i1?expectedVersion=1`（当前 version=3） | 409；`errorDetail.code=SCHEDULE_VERSION_CONFLICT`；`details={expectedVersion:1,actualVersion:3}`；`revision` 未前进（仍 2）；`GET /schedule/items/cas-i1` 仍 200，item 仍在 |
| 非法值 `0` | `PUT … {"title":"x","expectedVersion":0}` | 400；`errorDetail.code=SCHEDULE_INVALID_INPUT`；`field="expectedVersion"`；`details=null`；`revision` 未前进 |
| 非法值 `1.5` | `PUT … {"title":"x","expectedVersion":1.5}` | 400 同上 |
| 并发同版本 | 两个同 `expectedVersion=3` 的 PUT 并发发出 | **恰好一个 200、一个 409**（409 者 `code=SCHEDULE_VERSION_CONFLICT`）；`version` 只 +1（3 → 4） |

### 3.6 修前对照（origin/main@abe7cd55，无 CAS）

```
PUT /schedule/items/cas-i1   {"title":"pre-fix stale write","expectedVersion":1}   # 当前 version=1
→ status 200                       ← F8 症状原样复现：过期 expectedVersion 被照写成功
→ item.version: 1 → 2，title 变成 "pre-fix stale write"
```

修前对照把「带过期 expectedVersion」也判成 PASS 的话就是瞎判：修前它返回 200 且真的写了。
修后同一请求返回 409、零写入 ⇒ **修前对照 0/3、修后 3/3**。

## 4. 判读

- **CAS 三态**：带正确 `expectedVersion` 成功（200、version+1、revision+1、一条 `changed` 帧）；
  带过期 `expectedVersion` 返回 **409** 且错误体 `errorDetail.code=SCHEDULE_VERSION_CONFLICT`、
  `field="expectedVersion"`、`details={expectedVersion,actualVersion}`，**零写入**、**revision 不前进**、**无 `changed` 帧**；
  不带 `expectedVersion` 仍是 **LWW**（200、写生效、无冲突）——三条全部 **PASS**。
- **零回归**：不带 `expectedVersion` 的写与旧行为一致（LWW），旧 UI 侧不需要改。
- 本文件覆盖 §5.1；§5.2（独立代理 UAT，含 SHELL-3）见 `schedule-adapter-cas-uat.md`；
  §5.3（变异）见 `schedule-adapter-cas-mutation.md`。
- 局限：本次只跑了适配层这一个真实面；mini 侧工具的 409 透传与壳侧 409 不覆盖本地状态
  分别由 `tests/test_schedule_tools.py` 与 U9（SHELL-3）覆盖，不在本文件的读数范围内。
