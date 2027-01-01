# schedule-adapter-canonical-route：tasks

> 判据编号对齐 `proposal.md` 的可执行验收 A1–A4。分支 `change/schedule-adapter-canonical-route`（自 `origin/main@6917a46f` 切出；**未 push、未开 PR、未合入**）。
> 写域＝`sidecar/schedule-adapter/src/adapter.ts`、`sidecar/schedule-adapter/tests/adapter.test.ts`、`src/mini_harness/tools/schedule_tools.py`、`tests/test_schedule_tools.py`、`openspec/changes/schedule-adapter-canonical-route/**`、`docs/verification/schedule-adapter-canonical-route-*`、`docs/agent-team/08-schedule-fusion-contract.md`、`docs/agent-team/11-schedule-adapter-contract-2026-12-30.md`；不触碰 `shell/**`、`cli/host.py`、`cli/web.py`。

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
