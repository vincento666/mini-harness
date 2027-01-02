# schedule-adapter-canonical-route：tasks

> 判据编号对齐 `proposal.md` 的可执行验收 A1–A4。分支 `change/schedule-adapter-canonical-route`（自 `origin/main@6917a46f` 切出；**未 push、未开 PR、未合入**）。
> 写域＝`sidecar/schedule-adapter/src/adapter.ts`、`sidecar/schedule-adapter/tests/adapter.test.ts`、`sidecar/schedule-adapter/scripts/gate.sh`、`src/mini_harness/tools/schedule_tools.py`、`tests/test_schedule_tools.py`、`openspec/changes/schedule-adapter-canonical-route/**`、`docs/verification/schedule-adapter-canonical-route-*`、`docs/agent-team/08-schedule-fusion-contract.md`、`docs/agent-team/11-schedule-adapter-contract-2026-12-30.md`；不触碰 `shell/**`、`cli/host.py`、`cli/web.py`。

## 1 · 适配进程双前缀（判据 A1、A3）

- [x] 1.1 路由表去前缀：表内键由 `/schedule/xxx` 改为 `/xxx`，入口按前缀分派
- [x] 1.2 前缀分派：`/api/*` 与 `/schedule/*` 剥前缀后落同一张路由表；前缀之外 404
- [x] 1.3 SSE：两条前缀下 `events` 都可连接
- [x] 1.4 判据用例：两前缀同 epoch/revision/响应体、跨前缀读写同源、两前缀的契约面外端点都 404（`adapter.test.ts`）

## 2 · mini 侧删 includePending（判据 A2）

- [x] 2.1 定位：`includePending` 出现在入参模型（`GetStateArgs`）、调用链（`call()` 的 `GET /api/proposals` 分支）、工具契约描述三处——三处同删，不留悬空入参或半截分支
- [x] 2.2 删 `GetStateArgs.includePending` 字段
- [x] 2.3 删 `call()` 里的 `/api/proposals` 请求与 `pendingProposals` 回填；`schedule_get_state` 只打 `GET /api/state`
- [x] 2.4 工具契约描述同步改写（不再提 `includePending`）
- [x] 2.5 判据用例：入参模型无 `includePending`、再传即非法、只打 `/api/state`、结果无 `pendingProposals`（`tests/test_schedule_tools.py`）

## 3 · 文档口径

- [x] 3.1 08 契约：写清 canonical 上游路径＝`/api/*`，适配进程同时暴露 `/api/*` 与 `/schedule/*` 兼容，`includePending` 已移除
- [x] 3.2 11 契约：同步 §2 契约面表的前缀口径与 `includePending` 移除说明；端点集合不变
- [x] 3.3 不推翻已裁结论：workbench 侧 proposals 列表 / approve / reject 仍不启用（11 §2）

## 4 · 收尾

- [x] 4.1 真实端点验收 —— **不在本任务范围**（用户 2027-01-02 07:32 明确「真实端点复验不在本任务范围，另有人做」）；本轮只跑本地适配进程契约测试与 mini 侧 mock 门禁
- [x] 4.2 UAT 验收 —— 场次骨架见 `docs/verification/schedule-adapter-canonical-route-uat.md`，由独立代理执行与判决（执行者与判决者均非实现者）
- [x] 4.3 变异测试一轮 —— 见 `docs/verification/schedule-adapter-canonical-route-mutation.md`
- [x] 4.4 Learning Gate —— 见 `docs/verification/schedule-adapter-canonical-route-uat.md` 末节（无可执行新教训，记 NO-PROMOTION）

## 5 · F2：canonical `GET /api/items/{id}`（2027-01-02 用户 11:03 裁归本分支）

- [x] 5.1 根因判定：405 **不是适配进程产的**——冻结源 workbench 的 `web/app/api/items/[id]/route.ts` 只导出 `PUT`（:20）与 `DELETE`（:231），没有 `GET`；Next.js 对该路由未实现的方法回 **405**（J7 实测 `HTTP 405`，见 `docs/verification/schedule-integrations-config-real-endpoint.md`）。workbench 侧**没有可代理的单条目读端点**（`web/app/api/state/route.ts` 只有 `GET /api/state`，是全量 state 不是单条目）。适配进程这一支本来就有该路由（11 契约 §2「`GET /schedule/items/{id}`：workbench 现状＝无；适配层动作＝从 state 筛出该 item」），F1 去前缀后 canonical 前缀自然同表命中。
- [x] 5.2 补法（按仓库既有事实）：**适配进程用 core 副本自读**（vendored core 的 `getItem`），**不代理 workbench**——workbench 是只读冻结源（09 §8 / ADR-0082 §4）不得回改，且它没有单条目读端点可代理。mini 侧一行未改（工具仍打 canonical `/api/items/{id}`）。
- [x] 5.3 实现：路由表键去前缀后本就有 `GET /items/:id`；本轮把 **canonical 端点面显式化**——`adapter.ts` 导出 `CANONICAL_ENDPOINTS`（11 契约 §2 的 20 条去前缀键）与 `missingCanonicalEndpoints()`，路由表建好后**逐条对账，缺一条即启动失败**（漏端点不再退化成线上 404／405）；`GET /items/:id` 的实现口径（core 副本自读 + 缺项 404 `SCHEDULE_ITEM_NOT_FOUND`）就地注释。
- [x] 5.4 测试：`adapter.test.ts` 新增 3 条——① canonical 单条目读 200 读出条目 + 双前缀逐字同体 + 缺项 404 `SCHEDULE_ITEM_NOT_FOUND`（**非 405/500**）；② canonical 端点面完整：20 条端点在 `/api/*` 与 `/schedule/*` 下逐条实请求，都不落 404「no route for」／405；③ 端点面自检：`missingCanonicalEndpoints()` 能点出漏掉的端点。
- [x] 5.5 门禁：`scripts/gate.sh` 通过数下限 134 → 138（基线 135 + 本轮 3 条），防用例被删；实测 **138 passed / 1 failed（钉住的已知失败 1 条）**，漂移 OK 29 / PATCHED 3，退出码 0。
- [x] 5.6 真实端点实测：适配进程（`dist/src/main.js`，Node v23.11.0）对 **workbench 自己的数据根**（`.local-data/default-workspace` 拷贝，只读源仓）起进程，`GET /api/items/{真实 id}` 读出该条目 200；缺 id 404 结构化；两前缀同体；SSE 两前缀都开；`/api/proposals` 与前缀之外都 404 —— 逐条读数见 `docs/verification/schedule-adapter-canonical-route-real-endpoint.md`。
- [x] 5.7 未做（不在本轮）：F8（适配进程忽略 `expectedVersion`、无 CAS）单开 CAS change；`includePending` 已在 F1 落地，不在本轮；冻结源 workbench **不改**（只读冻结源），workbench 直连那一支的处置见下条。
- [x] 5.8 口径落地：**日程上游统一走适配进程**（`SCHEDULE_WORKBENCH_ROOT` 指向 workbench 数据根即读同一份数据，实测 5.6 已证）；直连冻结源 workbench 的 Next 应用**不是受支持的日程上游**（该仓只读且缺 `GET /api/items/{id}`）。本轮未改 mini 侧、未改壳侧、未改 `cli/host.py`。
