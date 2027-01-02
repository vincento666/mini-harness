# schedule-adapter-canonical-route：proposal

> 基线 `origin/main@6917a46f`；分支 `change/schedule-adapter-canonical-route`（工作树 `feat-auto-20270102-eb8ec0cb`；**未 push、未开 PR、未合入**）。依据用户 2027-01-02 07:32 裁决：① F1 路径口径——在适配进程侧补 canonical `/api/*`，mini 侧一行不改；② F7——删掉 `includePending` 入参。
> 追加（2027-01-02 11:03 用户裁定）：③ F2 归本分支，沿用 F1 的路——适配进程侧补 canonical `/api/*`，mini 侧一行不改。

## 术语

- **适配进程**：`sidecar/schedule-adapter/src/adapter.ts`（Node，`node:http` 单文件路由表）。
- **canonical 上游路径**：08 契约 §4 定的 `/api/*`（`GET /api/state`、`GET /api/items/{id}`、`POST /api/items` …）。
- **兼容路径**：适配进程原有的 `/schedule/*`（壳→web→宿主链路用的那一层）。

## Why

1. **真实端点验收 0/6**：上一轮记录在 `docs/verification/schedule-integrations-config-real-endpoint.md`——适配进程只暴露 `/schedule/*`，而 mini 侧六个 schedule 工具与 `cli/host.py` 的宿主代理都按 canonical `/api/*` 打过去，六个工具在真实服务上全部 404；经前缀改写后 6/6。能力面够，差的只是路径口径。
2. **口径分歧要收敛在适配层**：08 契约 §4 的 canonical 上游路径就是 `/api/*`；改 mini 侧的 `/api/*` 或改壳侧路径都与 08 契约相悖，且 `schedule_tools.py` 六处写死的 `/api/*` 与 `cli/host.py` 的 `{url}/api/{tail}` 是同一份约定。
3. **F7 是协议面减法**：`/api/proposals` 这条路由在 workbench 与适配进程上都不存在，工具再打它必然 404；`includePending` 只能删。
4. **F2（2027-01-02 11:03 用户裁定归本分支）**：`GET /api/items/{id}` 的 405 来自**冻结源 workbench**——`web/app/api/items/[id]/route.ts` 只导出 `PUT`／`DELETE`，没有 `GET`，Next.js 对未实现方法回 405；workbench 侧**没有可代理的单条目读端点**。适配进程这一支按 11 契约 §2 本就该由适配层自补（core 副本自读），但路由表少一条端点这件事没有任何门禁——补一条「canonical 端点面逐条对账，缺一条即启动失败」的自检，把「漏端点 → 线上 404/405」这类症状挡在启动前。

## What Changes

1. **适配进程**：路由表去前缀（表内键改成 `/state`、`/items/:id` …），入口按前缀分派——`/api/*`（canonical）与 `/schedule/*`（兼容）剥掉前缀后落到**同一张路由表**，同一份实现；SSE（`events`）两条前缀都开；前缀之外一律 404。
2. **mini 侧**：`src/mini_harness/tools/schedule_tools.py` 删掉 `GetStateArgs.includePending` 字段、`call()` 里的 `GET /api/proposals` 分支与 `pendingProposals` 回填，工具契约描述同步改写。工具的 `/api/*` 请求路径**一行不改**。
3. **判据**：sidecar 侧一条用例钉住两条前缀命中同一实现（同 epoch/revision、同响应体、跨前缀读写同源、`/api/proposals` 与 `/schedule/proposals` 都 404）；mini 侧一条用例钉住 `includePending` 不在入参模型里、再传即非法、且只打 `/api/state`、不再请求 `/api/proposals`。
4. **本 change 目录** + 验证契约 / UAT 手册 / 变异记录。
5. **F2 收口（2027-01-02 11:03 追加）**：适配进程把 canonical 端点面**显式化**——导出 `CANONICAL_ENDPOINTS`（11 契约 §2 的 20 条去前缀键）与 `missingCanonicalEndpoints()`，路由表建好后逐条对账，**缺一条即启动失败**；`GET /items/:id`（＝ canonical `GET /api/items/{id}`）的读源口径写明为 **core 副本自读**（不代理 workbench），缺项回 404 `SCHEDULE_ITEM_NOT_FOUND`。端点集合不变、不新增端点。

## 明确不做

- 不改 mini 侧工具的 `/api/*` 请求路径，不改 `cli/host.py` 的转发目标，不动壳侧路径（与 08 契约相悖）。
- 不新增端点、不新增提案面：workbench 侧 proposals 列表 / approve / reject 仍不启用（11 契约 §2 已裁）。
- 不改 11 契约 §2 的契约面清单（端点集合不变，只变前缀口径）。
- 不做真实端点复验（另有人做）、不 push、不建 PR、不合 main。
- **F2 追加的不做**：不改冻结源 workbench（只读冻结源，09 §8 / ADR-0082 §4）；不改 mini 侧（仍一行未改）；不做 F8／CAS（单开 change）；不动 `includePending`（F1 已落地）；不碰 §3.5 归档 sync。

## DSH 对齐

- 无 DSH 对应物（DSH 无排班适配层）。六条不变量不受影响：排班数据不进会话事件日志、不进工具管线、不参与围栏与上下文预算。

## 可执行验收

| # | 判据 | 怎么跑 |
| --- | --- | --- |
| A1 | 两条前缀命中同一实现 | sidecar vitest：`canonical /api/* 与兼容 /schedule/* 命中同一实现` 用例通过 |
| A2 | `includePending` 不存在且不再请求 `/api/proposals` | `uv run pytest tests/test_schedule_tools.py -q` |
| A3 | 旧路径不回归 | sidecar vitest 全量：既有 135 条 + 本轮 1 条通过，钉住的 1 条已知失败不变 |
| A4 | 规格与归档结构 | `openspec validate schedule-adapter-canonical-route --strict` 退出码 0；`scripts/check-change.sh schedule-adapter-canonical-route` |
| A5 | F2：canonical `GET /api/items/{id}` 读出条目、缺项结构化 404 | sidecar vitest：`canonical 单条目读 …` 与 `canonical 端点面完整 …` 两条用例通过；真实进程读数见 `docs/verification/schedule-adapter-canonical-route-real-endpoint.md` |
| A6 | F2：端点面缺一条即启动失败 | sidecar vitest：`端点面自检 …` 用例通过（`missingCanonicalEndpoints()` 点出漏项） |
