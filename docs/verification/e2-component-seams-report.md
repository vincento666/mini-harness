# e2-component-seams — Gate Report

**日期**：2026-12-03　**分支**：`change/e2-component-seams`

## 四道门禁（退出码 0）

| 门禁 | 命令 | 实测 |
|---|---|---|
| 格式 | `uv run ruff format --diff src tests` | 133 files already formatted |
| 静态检查 | `uv run ruff check src tests` | All checks passed |
| 类型 | `uv run mypy --strict src` | no issues in 53 source files |
| 测试 + 覆盖率 | `coverage run -m pytest` → `combine` → `report --fail-under=94` | 1054 passed / 6 skipped；TOTAL 94.68% |

## 三半验收

- **mock / 门禁**：上表四道全绿；组件接缝专项 9 条判据。
- **真实端点**：OpenRouter `qwen/qwen3.8-27b` 开了一次会话，`session/start.payload.components` 5 条、`MODEL_COMPLETED`、1 次模型请求。见 [e2-component-seams-real-endpoint.md](e2-component-seams-real-endpoint.md)。
- **UAT**：独立代理跑与判决 3/3 PASS（默认清单、fake ContextPolicy 走注入点、同进程两套组件不串味）。见 [e2-component-seams-uat.md](e2-component-seams-uat.md)。

## 复核与变异

- 契约与对齐复核：两轮；1 blocker（判据观察不到）与 5 个 major（装配点漏列、构造点错名、场景同义反复、停止理由冲突、对齐过强）全部处置。见 [e2-component-seams-dsh-review.md](e2-component-seams-dsh-review.md)。
- 变异：7 个变异全部被杀死；1 个语义等价改法记为 dud。见 [e2-component-seams-mutation.md](e2-component-seams-mutation.md)。
- Learning Gate：L-134（接缝判据钉注入点、先列全调用点）。

## 记账清单

- **blocker**：无。
- **debt**：
  - 组件目录发现、CLI `--component` / overrides deferred；原因：本轮只验证会话级组合，不做配置面。触发条件：第二批组件或 R3 A/B 需要按名选择时。
  - 跨版本 replay 重跑比较 deferred；原因：replay 只读日志不实例化组件。触发条件：R3 需要比较不同组件版本的同一任务输出时。
  - `resume` 不校验历史清单；原因：日志只追加、同一会话沿用组合。触发条件：允许 resume 时换组件再补。
  - 覆盖率：`turn_loop.py` 89.16%（既有分支未覆盖），本 change 新增行在 `components.py` 98.75%。
- **nit**：无。

## 未决项

无。
