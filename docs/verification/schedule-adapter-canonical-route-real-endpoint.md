# schedule-adapter-canonical-route：F2 真实端点复验

**日期**：2027-01-02 · **分支**：`change/schedule-adapter-canonical-route`（工作树 `feat-auto-20270102-eb8ec0cb`）· **执行者**：实现者本人（未做独立 UAT 判决；UAT/变异记录另见同前缀文档）
**范围**：F2 —— canonical `GET /api/items/{id}`。**只做本分支的事**：适配进程侧补 canonical 面，mini 侧一行不改。

## 1 · 根因判定（405 从哪来，为什么现在能补）

| 问题 | 判定 | 依据 |
| --- | --- | --- |
| 405 谁产的？ | **冻结源 workbench（Next.js 应用）产的，不是适配进程** | 冻结源 `web/app/api/items/[id]/route.ts` 只导出 `PUT`（:20）与 `DELETE`（:231），**没有 `GET`**；Next.js 对该路由未实现的方法回 **405**。J7 实测：`GET http://127.0.0.1:3222/api/items/nonexistent-probe` → `HTTP 405`（`docs/verification/schedule-integrations-config-real-endpoint.md`） |
| workbench 侧有无可代理的单条目读端点？ | **没有** | 同上目录只有 PUT/DELETE；`web/app/api/state/route.ts:15` 有 `GET`，但那是**全量 state**，不是单条目读 |
| 适配进程那一支本来有没有这条路由？ | **有**（F1 之前就有 `/schedule/items/{id}`，F1 去前缀后 canonical 前缀同表命中） | 11 契约 §2 端点表：「`GET /schedule/items/{id}` ｜workbench 现状＝**无**（`items/[id]/route.ts` 只有 PUT/DELETE）｜适配层动作＝从 state 筛出该 item」 |
| 那为什么还要动？ | **因为「路由表少一条端点」这件事没有任何门禁**：漏一条不会立刻暴露，请求落进「无路由」的 404／405 才被看见（F2 就是这么被看见的） | 本轮实现：canonical 端点面显式化 + 启动即对账 |
| 补法（代理 vs 自读）？ | **core 副本自读**（`getItem`），**不代理 workbench** | 仓库既有事实：workbench 是**只读冻结源**（09 §8 / ADR-0082 §4），回改不在范围；且它没有单条目读端点可代理；ADR-0082 P3 定的就是适配层自补 |
| mini 侧要不要改？ | **一行不改** | 用户 2027-01-02 11:03 裁定沿用 F1 的路；mini 工具本来就打 canonical `/api/items/{id}`，适配进程补齐即生效 |
| 冻结源 workbench 直连那一支怎么办？ | **不是受支持的日程上游**：日程上游统一走适配进程，`SCHEDULE_WORKBENCH_ROOT` 指向 workbench 数据根即读同一份数据（本节 §3 已实测读出 workbench 自己写的条目） | 09 §8 / ADR-0082 §4；F2 的最小修法「统一走适配进程」 |

## 2 · 环境

- Node **v23.11.0**（`/opt/homebrew/bin`，不在默认 PATH）、npm 10.9.2
- 适配进程：`sidecar/schedule-adapter`（`npx tsc` 产物 `dist/src/main.js`），`SCHEDULE_WORKBENCH_ROOT`＝**workbench 自己的数据根副本**（`schedule-workbench/.local-data/default-workspace` 拷到 `/tmp/f2-wb-root.*`，**源仓只读未动**），`SCHEDULE_ADAPTER_PORT=3321`
- 被读条目：`31043d7e-8460-41c9-9bc3-ca53fc77531d`（workbench 原数据，`version: 44`）

## 3 · 逐条实测读数（原样照录）

### 3.1 canonical 单条目读：读出该条目 200

```
$ curl -s -m 5 -D - "http://127.0.0.1:3321/api/items/31043d7e-8460-41c9-9bc3-ca53fc77531d"
HTTP/1.1 200 OK
X-Schedule-Epoch: bd355159-c21c-442b-a578-ae17b8fb535d
X-Schedule-Revision: 0
Content-Type: application/json
{"item":{"id":"31043d7e-8460-41c9-9bc3-ca53fc77531d","projectId":"p-b626519e","title":"1234","kind":"task","plainDate":"2026-10-24","status":"planned","endsDate":"2026-10-26","schemaVersion":1,"version":44,"createdAt":"2026-08-26T11:17:58.912Z","updatedAt":"2026-10-24T05:36:58.822Z"}}
```

读出的就是 **workbench 自己写的那条 item**（`version: 44`）——适配进程用 core 副本读同一份数据，canonical 单条目读成立。

### 3.2 兼容前缀同一条实现（逐字同体）

```
$ curl -s -m 5 -w "\nHTTP %{http_code}\n" "http://127.0.0.1:3321/schedule/items/31043d7e-8460-41c9-9bc3-ca53fc77531d"
{"item":{"id":"31043d7e-8460-41c9-9bc3-ca53fc77531d", … ,"version":44, …}}
HTTP 200
```

### 3.3 缺 id：结构化 404，**不是 405、不是 500**

```
$ curl -s -m 5 -w "\nHTTP %{http_code}\n" "http://127.0.0.1:3321/api/items/nonexistent-probe"
{"error":"item not found","errorDetail":{"code":"SCHEDULE_ITEM_NOT_FOUND","detail":"item not found","retryable":false,"field":null,"details":null,"epoch":"bd355159-c21c-442b-a578-ae17b8fb535d","revision":0}}
HTTP 404
```

### 3.4 未回归项

| 检查 | 读数 |
| --- | --- |
| `GET /api/proposals`（契约面外） | `HTTP 404` |
| `GET /items/{id}`（**前缀之外**） | `HTTP 404` |
| `GET /api/events`（SSE） | 首帧 `event: schedule/ready`，`data: {"requiresResync":false,"epoch":"bd355159-…","revision":0}` |
| `GET /schedule/events`（SSE） | 同上（同 epoch 同 revision，两前缀都开） |

## 4 · 门禁读数（本轮）

| 门禁 | 命令 | 读数 |
| --- | --- | --- |
| sidecar 门禁 | `sidecar/schedule-adapter/scripts/gate.sh` | `vitest：138 passed / 1 failed（钉住的已知失败 1 条）`；漂移 `共 32 项：OK 29 / PATCHED 3 / DRIFT 0 / MISSING 0 / EXTRA 0`；**退出码 0**（下限由 134 抬到 138） |
| sidecar 类型 | `npx tsc --noEmit` | 退出码 0 |
| mini 侧 | `uv run pytest tests/test_schedule_tools.py -q` | `4 passed`（mini 侧一行未改） |

本轮新增 3 条用例（`sidecar/schedule-adapter/tests/adapter.test.ts`）：

1. `canonical 单条目读：GET /api/items/{id} 读出条目；缺项回 404 SCHEDULE_ITEM_NOT_FOUND（非 405/500）`
2. `canonical 端点面完整：11 契约 §2 的每条端点在两条前缀下都命中路由（不落 404「no route」/405）`
3. `端点面自检：路由表漏一条 canonical 端点即被点出来（缺端点不等到线上 404/405）`

## 5 · 判定

- **F2 在本分支口径下已解决**：适配进程对外提供 canonical `GET /api/items/{id}`，实测读出该条目；缺 id 回结构化 404（非 405/500）；既有行为（两前缀都通、前缀之外 404、SSE 两前缀都开、契约面外 404）未回归；sidecar 门禁与 mini 侧测试全绿。
- **未做（明确不在本轮）**：F8／CAS（单开 change）、`includePending`（F1 已落地）、冻结源 workbench 回改（只读冻结源）、§3.5 归档 sync、mini 侧与壳侧任何改动。
