# schedule-adapter-canonical-route 变异记录

**日期**：2027-01-02。基线：分支 `change/schedule-adapter-canonical-route`（`origin/main@6917a46f`）。
**判据**：每个变异都被至少一条测试杀死；存活的算覆盖缺口。变异必须改变**可观察行为**，语义等价的改法是 dud mutant，不算。

## 变异 M1：前缀分派只认 `/api`（`/schedule` 走 404）

- **改法**：`sidecar/schedule-adapter/src/adapter.ts` 的前缀判定从 `prefix !== "api" && prefix !== "schedule"` 改为 `prefix !== "api"`（兼容路径被拒绝）。
- **哪些测试变红**（实测）：`tests/adapter.test.ts` **13 条全红**（既有 13 条端点用例都走 `/schedule/*`，一并断掉），其中含新增用例「canonical /api/* 与兼容 /schedule/* 命中同一实现」；`Tests 14 failed | 122 passed (136)`。→ **杀死**。
- **杀法**：跨前缀读写同源断言直接失败。

## 变异 M2：两条前缀各写一份实现（兼容路径分叉）

- **改法**：路由表复制一份 `compat`，兼容前缀命中副本，并让副本的 `state()` 返回额外字段 `diverged: true`（模拟两份实现漂移）。
- **哪些测试变红**（实测）：**只有新增用例**红——`× canonical /api/* 与兼容 /schedule/* 命中同一实现…`；既有 13 条端点用例仍绿（它们走 `/schedule/*`，但漂移字段不在其断言面内）。`Tests 2 failed | 134 passed (136)`（另一条是钉住的已知失败）。→ **杀死**。
- **杀法**：两前缀响应体逐字段相等断言。

## 变异 M3：兼容前缀漏剥（`/schedule/*` 命中空表）

- **改法**：前缀判定改为「只剥 `/api`，`/schedule` 原样进路由表」——而路由表键已去前缀，于是 `/schedule/state` 查不到任何路由。
- **哪些测试变红**（实测）：同 M1——`tests/adapter.test.ts` **13 条全红**，含新增用例；`Tests 14 failed | 122 passed (136)`。→ **杀死**。

## 变异 M4：契约面外端点被放出来（`/api/proposals` 命中）

- **改法**：路由表加一条 `"GET /proposals": async () => ({ status: 200, body: { proposals: [] } })`。
- **哪些测试变红**（实测）：**2 条红**——新增用例「canonical /api/* 与兼容 /schedule/* 命中同一实现」与既有「契约面外端点 404」；`Tests 3 failed | 133 passed (136)`。→ **杀死**。
- **杀法**：`/api/proposals` 与 `/schedule/proposals` 的 404 断言。

## 变异 M5：删 `includePending` 字段但留 `/api/proposals` 请求（半截分支）

- **改法**：`src/mini_harness/tools/schedule_tools.py` 恢复 `call()` 里的 `GET /api/proposals` 请求与 `pendingProposals` 回填（字段仍删）。
- **哪些测试变红**（实测）：`tests/test_schedule_tools.py` `1 failed, 3 passed`——「schedule_get_state_has_no_include_pending_and_never_calls_proposals」红（出站请求路径不再恰为 `["/api/state"]`）。→ **杀死**。
- **杀法**：出站请求路径断言。

## 变异 M6：删 `/api/proposals` 请求但留 `pendingProposals` 回填与描述里的 `includePending`

- **改法**：恢复 `pendingProposals=[]` 回填与工具描述里的「includePending 附带待确认 proposal。」。
- **哪些测试变红**（实测）：`tests/test_schedule_tools.py` `1 failed, 3 passed`——同一条用例（描述断言先红）。→ **杀死**。
- **杀法**：描述断言 + 结果体断言。

## 变异 M7：`includePending` 字段留着（只删请求分支）

- **改法**：`GetStateArgs` 恢复 `includePending: bool = Field(default=False, ...)`。
- **哪些测试变红**（实测）：`tests/test_schedule_tools.py` `1 failed, 3 passed`——同一条用例（入参模型断言红）。→ **杀死**。
- **杀法**：入参模型断言。

## 汇总（实测）

| 变异 | 改法 | 杀死它的测试 | 实测红数 | 存活 |
| --- | --- | --- | --- | --- |
| M1 | 只认 `/api` | sidecar 双前缀用例（连带既有 13 条） | 14 failed / 122 passed | 否 |
| M2 | 两份实现漂移 | sidecar 双前缀用例（响应体相等） | 2 failed / 134 passed | 否 |
| M3 | 兼容前缀漏剥 | sidecar 双前缀用例（连带既有 13 条） | 14 failed / 122 passed | 否 |
| M4 | 放行 `/api/proposals` | sidecar 双前缀用例 + 既有「契约面外端点 404」 | 3 failed / 133 passed | 否 |
| M5 | 留 `/api/proposals` 请求 | mini 侧 includePending 用例 | 1 failed / 3 passed | 否 |
| M6 | 留 `pendingProposals` 与描述 | mini 侧 includePending 用例 | 1 failed / 3 passed | 否 |
| M7 | 留 `includePending` 字段 | mini 侧 includePending 用例 | 1 failed / 3 passed | 否 |

**7 变异 / 7 杀 / 0 存活 / 0 跳过。** 每次变异后按备份逐字还原；还原后 `git diff --stat` 只剩本 change 的预期改动，sidecar 与 mini 侧测试全绿。

## 未覆盖 / 后续

- 真实端点复验不在本轮范围（用户 2027-01-02 07:32 明确），故上述变异只在本地契约层验证，未在真实服务上复跑。
- 宿主代理（`cli/host.py`）到适配进程的转发不在本轮改动面（转发目标一行未改），其端到端行为留待真实端点复验覆盖。
- **壳侧 `pendingProposals`**（`shell/src/stores/schedule.ts` 等）仍存在——那是 11 契约 §1 的「壳连带改动」（删壳的待确认子区），归另一条壳 change 线，本任务明确不动壳，故未动。
