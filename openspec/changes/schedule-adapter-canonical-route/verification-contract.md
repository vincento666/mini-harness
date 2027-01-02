# 验证契约

**日期**：2027-01-02。本 change 的人审页；不写实现代码。

## 目标

让适配进程在 canonical 上游路径 `/api/*` 与兼容路径 `/schedule/*` 下暴露**同一份实现**，使 mini 侧六个 schedule 工具在真实服务上不再 404；并从 mini 侧删掉打不通的 `includePending` 入参与 `/api/proposals` 请求。

## 可观察行为

1. 适配进程同时接受 `/api/*` 与 `/schedule/*`，两条前缀命中同一实现（seam ⑥ 侧：sidecar 契约测试）
2. mini 侧 `schedule_get_state` 不再有 `includePending` 入参，也不再请求 `/api/proposals`（seam ② 工具契约 / ⑥ CLI 黑盒）
3. 旧 `/schedule/*` 路径不回归；契约面外端点（proposals 等）在两条前缀下都 404
4. 工具侧的 canonical `/api/*` 请求路径、宿主转发目标、壳侧路径**一行未改**
5. F2：canonical `GET /api/items/{id}` 读出条目；缺 id 是结构化 404（不是 405/500）；适配进程在缺端点时启动失败

## 判据（seam 映射）

| 行为 | 判据 | 证据等级 |
| --- | --- | --- |
| 1 | `GET /api/state` 与 `GET /schedule/state` 响应体逐字段相等、epoch/revision 相同；经 `/api` 建的 item 经 `/schedule` 读得到，反向亦然 | 跑到 |
| 2 | `schedule_get_state` 入参模型 JSON Schema 无 `includePending`；以 `{"includePending": true}` 校验报非法；出站请求恰一条 `GET /api/state`；结果无 `pendingProposals` | 跑到 |
| 3 | sidecar vitest 全量：135 passed / 1 failed，失败只许是钉住的那 1 条（`stage-wip-limit.test.ts::013.2`，副本范围外读盘，2026-12-31 人审裁）；`/api/proposals`、`/schedule/proposals` 均 404 | 跑到 |
| 4 | `git diff origin/main -- src/mini_harness/cli/host.py src/mini_harness/cli/web.py shell/` 为空；`schedule_tools.py` 的请求路径仍为 `/api/*` | 读到 |
| 5 | F2：`GET /api/items/{id}` 读出条目 200（双前缀逐字同体）；缺 id 回 404 `SCHEDULE_ITEM_NOT_FOUND` 且非 405/500 | 跑到（sidecar vitest + 真实进程读数 `docs/verification/schedule-adapter-canonical-route-real-endpoint.md`） |
| 6 | F2：canonical 端点面逐条对账，缺一条即启动失败；两条前缀下 20 条端点都不落 404「no route for」／405 | 跑到（sidecar vitest：`canonical 端点面完整 …`、`端点面自检 …`） |

## 坏法清单（变异种子）

1. 只在入口加一条「把 `/api` 换成 `/schedule`」的字符串替换，但没把路由表去前缀——结果 `/api/state` 落到一个空表、旧路径反而坏掉
2. 两条前缀各写一份实现（canonical 一份、兼容一份）——两处漂移，改一处忘另一处
3. 前缀分派写成「只认 `/api`，`/schedule` 走 fallback」——旧路径 404，壳侧链路全断
4. 删 `includePending` 字段但留 `/api/proposals` 请求（半截分支）——工具仍打 404
5. 删 `/api/proposals` 请求但留着 `pendingProposals` 回填与工具描述里的 `includePending`——协议面减法只做一半

## 不验什么

- **真实端点复验**：用户 2027-01-02 07:32 明确不在本任务范围，另有人做；本轮只跑本地适配进程契约测试与 mini 侧门禁。
- 11 契约 §2 的端点集合本身（不变）、workbench 侧 proposals 列表 / approve / reject（11 §2 已裁不启用）。
- 壳侧路径与 `cli/host.py` 的转发目标（本轮明确不动）。

## Attention

- `scripts/check-change.sh` 会在本 change 上跑 `scripts/check-import-boundaries.py`；该检查在 `origin/main@6917a46f` 上**已经是红的**（`provider -> attachments`，来自基线提交 `f934df42`，与本 change 无关）。本轮实测：改动前后同一红项、同一条消息，不是本轮引入。
- 本 change 不新增运行时依赖、不改内核行为、不触碰密钥与网络暴露面。

## 待裁决

- 无。F1 / F7 两项均已由用户 2027-01-02 07:32 裁，本 change 只做实现落地。
