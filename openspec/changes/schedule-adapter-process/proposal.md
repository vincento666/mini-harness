# schedule-adapter-process：proposal

> 基线 `origin/main@17a81158`；分支 `change/schedule-vendored-core`（工作树 `feat-auto-20261230-9efc998a`；**未 push、未开 PR、未合入**）。本轮在已落地的 vendored core 副本上打补丁 P1–P7 并实现独立 Node 适配进程。依据 ADR-0082（A-1 形态、A-5 同步策略、§4 补丁清单、§5 门禁分裂）与 11 契约（`docs/agent-team/11-schedule-adapter-contract-2026-12-30.md`）。体积口径：2026-12-31 人审裁 6 个 PR 顺序推进、每个 PR 独立本地提交并受 ≤400 行 / ≤20 文件约束（PR-6 的 `tests/core` 逐字节基线比照副本整包豁免）。

## 术语

- **副本**：`sidecar/schedule-adapter/vendor/core/`（冻结基线 `690eed0` 的 `packages/core` 可改副本）。
- **适配进程**：`sidecar/schedule-adapter/src/adapter.ts`（Node，`node:http` 单文件路由表），只暴露 11 契约面。
- **写操作**：经适配进程落到 core 的 21 个契约面内写函数，一律走 `commitWrite`（core 新增的表驱动写入口）。

## Why

1. **形态已裁**：A-1 ＝独立 Node 适配进程 + core 可改副本；Python 自持与纯 HTTP 转发已否决（ADR-0082 §6）。
2. **契约面缺口在副本外**：冻结源 `web/app/api/**` 16 route 不进副本，`GET /items/{id}`、SSE、`errorDetail`、epoch/revision、undo/redo、`refTaskId` 全部缺失（11 §2/§3），只能由适配进程 + core 补丁补齐。
3. **补丁必须可对账**：ADR-0082 §5.4 要求未修改文件 sha256 不变、修改文件差异只等于 P1–P7；补丁逐条登记进 `SOURCE.md` 的「已声明补丁」表，漂移检查把登记文件判 PATCHED。

## What Changes（6 个 PR / 8 个提交）

1. **PR-1**：P1 —— `itemBaseSchema` 增加可选 `refTaskId`；登记补丁表；建本 change。
2. **PR-2a / 2b**：P2 —— core 新增服务端权威 undo/redo（统一记录形状 + 表驱动覆盖 21 个写函数），2a 覆盖 item/project，2b 覆盖 stage/workspace/timer/import；中间态「部分写操作暂时不可撤销」已由人审接受。
3. **PR-3**：适配进程骨架 + 只读面（`GET state` / `GET items/{id}` / `GET export`）+ 错误信封 + epoch/revision 头 + sidecar 依赖与门禁脚本。
4. **PR-4a / 4b**：写面 —— 4a items（POST/PUT/DELETE + A-8 收件箱映射 + LWW），4b projects/stages/workspace/timer/import。
5. **PR-5**：`GET /schedule/events`（SSE）+ `POST /schedule/undo` / `POST /schedule/redo`。
6. **PR-6**：冻结源 `tests/core`（17 文件 / 2,168 行）逐字节纳入副本与漂移对账（体积豁免）。

## 体积与精简口径

- 每个 PR ≤400 行 / ≤20 文件；超限停下回报，不自行放宽。
- 精简手段（2026-12-31 人审要求自写代码至少减 50%）：表驱动替代逐函数埋点；单文件路由表、不引框架；复用 core 既有写入口与 zod 校验，不另写一套；契约测试参数化覆盖 21 个写函数；不为单次逻辑建抽象；不写未要求的注释与防御性分支。
- 实现自定项（已裁默认值）：A-2 栈深度 50；A-4 SSE 缓冲 64 条；undo 记录落 `<root>/undo/journal.json`（与 `proposals/`、`audit/` 分开，单文件原子写）；epoch 进程内自维护、revision 每次已提交写 +1。

## 明确不做

- 不实现 workbench 侧 proposals 列表 / approve / reject / `X-Schedule-Actor: ai` / AI delete 409 / `aiWritePolicy` 改写（P6）；不暴露 `clear-workspace`（已裁排除）与 `seed-fixtures`（不在契约面）。
- 不改 mini 内核（`src/mini_harness/**`）、不改壳（`shell/**`）、不改 `scripts/gates.sh` 与 Python 四道门；不改源仓 `schedule-workbench`。
- 不做生命周期 / 热更新、插件容器、第三方代码进内核或壳上下文（11 §1）。
- 不实现冻结源 web 路由的 UI 级守卫（标题 80/40 字符上限、项目重名 409、显式 id 撞已存在项目 409）与 state 路由的「首次访问自动建默认工作区」——均不在 11 契约面内；core 的 zod 校验仍全覆盖字段类型与约束。
- 不 push、不建 PR、不合 main。

## DSH 对齐

- 无 DSH 对应物（排班服务无 DSH 对应物，11 §7 引用纪律）。六条不变量不受影响：排班数据不进会话事件日志、不进工具管线、不参与围栏与上下文预算。

## 可执行验收

| # | 判据 | 怎么跑 |
| --- | --- | --- |
| A1 | 补丁文件判 PATCHED、未改文件 sha256 不变 | `python3 scripts/check-vendored-core-drift.py` 退出码 0 |
| A2 | TS 类型门 | `sidecar/schedule-adapter/scripts/gate.sh` 的 `tsc --noEmit` 退出码 0 |
| A3 | 契约测试 + 冻结源基线测试 | 同一脚本的 vitest 步骤：128 passed / 1 failed，失败只许是钉住的那 1 条（副本范围外读盘，2026-12-31 人审裁，见 `tasks.md` 6.3），其余失败即红 |
| A4 | undo/redo 覆盖 21 个写函数、逆序回放、中途失败不自动回滚、栈深度 50、新写清 redo | 参数化用例（每 op：写 → undo 复原 → redo 复现） |
| A5 | `GET /items/{id}` 404 `SCHEDULE_ITEM_NOT_FOUND`；错误信封同时带 `error` 与 `errorDetail` | 契约测试 |
| A6 | epoch/revision：已提交写恰好 +1，校验失败 / 无写入不推进；SSE `ready`/`changed`/`resync` 与 `Last-Event-ID` 重放、跳号 `requiresResync` | 契约测试 |
| A7 | LWW 忽略 `expectedVersion` 仍 200；proposals / approve / reject / actor=ai / aiWritePolicy 端点 404；转发来的 `x-schedule-actor` 不影响写入语义 | 契约测试 |
| A8 | A-8：落收件箱＝省略/清除 `plainDate`，不落＝带 `plainDate` 直写 | 契约测试 |
| A9 | 规格校验通过 | `openspec validate schedule-adapter-process --strict` |
