# e2-component-seams — UAT 场次手册

**状态**：已完成（2026-12-03，独立 UAT 子代理执行与判决）。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 默认组合跑一次 mock 会话 | `session/start.payload.components` 有 5 条清单 | 默认行为是否与改动前一致 |
| 2 | 注入 fake `ContextPolicy` 跑一次 | `context/assembled` 与 fixture provider 收到的 messages 都含哨兵 | 是否真走接口而非猴子补丁 |
| 3 | 同一进程先 fake 后默认各开一次会话 | 两份清单不同；A 第二轮仍带哨兵、B 不带 | 会话间是否串味 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 原始证据 | 判定 |
|---|---|---|---|---|---|---|
| 1 | 2026-12-03 | 独立 UAT 子代理 | `uv run minihns run --provider mock --fixture /tmp/e2-uat/fixture.json --workspace /tmp/e2-uat --session-dir /tmp/e2-uat/sessions --max-steps 1 --yes -p "hi"` | exit 0。`session/start.payload.components` 5 条：`provider/mock`、`approval/auto`、`context/default`、`compaction/default`、`failure/default`；均 `version=1.0.0`、`config_hash=44136fa355b3`，键集恰为 `{id,version,config_hash}`；无 `/tmp`、`/Users` 或 `api_key`。`turn/end.payload.stop_reason=MODEL_COMPLETED` | `/tmp/e2-uat/sessions/41358fdbdcdf42028769bcdebe7987fa.jsonl`；事件序列 `session/start→turn/start→step/start→context/assembled→model/request→model/response→step/end→turn/end→session/end` | PASS |
| 2 | 2026-12-03 | 独立 UAT 子代理 | `uv run pytest tests/test_components.py -q`；`git diff main...HEAD -- src/mini_harness/loop/turn_loop.py` | `9 passed in 0.18s`，exit 0。`test_fake_context_policy_changes_assembly_without_turn_loop_branch` 断言：组件清单第 3 项为 `context/sentinel`，`context/assembled.payload.messages` 含 `SENTINEL-组件接缝`，recording provider 的 `calls[0]` 含同一哨兵。turn_loop diff 中 grep `fake\|sentinel` 无命中（grep exit 1） | pytest 输出 `/tmp/e2-uat/pytest_all.txt`；diff grep 无输出 | PASS |
| 3 | 2026-12-03 | 独立 UAT 子代理 | `uv run pytest tests/test_components.py::test_two_sessions_keep_their_own_components -q`；独立分轮探针 `uv run python /tmp/e2-uat/probe3.py` | 目标测试通过。探针：A 清单 `context/sentinel`、B 清单 `context/default`，两份不同；A 分轮 `a-1: [True]`、`a-2: [True]`（第二轮仍带哨兵）；B 轮 `[False]`（不带） | 探针 stdout；注：仓库测试把 A 的全部 `context/assembled` 合并断言、未按轮拆开，故另跑探针补分轮读数；另本次 UAT 跑在工作区，`tests/test_components.py` 有未提交改动（HEAD 6 个测试、工作区 9 个） | PASS |
