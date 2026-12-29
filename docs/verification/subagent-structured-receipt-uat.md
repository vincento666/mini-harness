# subagent-structured-receipt：UAT 场次（已实测，2026-12-20）

> 执行者与判决者都**不是实现者**。证据栏写「命令 + 退出码 + 产物路径」，判决栏只写 `PASS` / `FAIL` / `PWF`（platform-worked-fine 之外无法观察）。
> 身份与口令：宿主进程用环境变量 `MINIHNS_HOST_TOKEN`（**≥32 字符**）注入，不是从启动输出里抄。

**结论（先行）**：U1–U6 六场 **全部 PASS**；改动白名单 **PASS**（产品代码只动 `tools/subagent.py`，`tools/dispatch.py` 与回合主循环零改动）。本表按 mock 端点判，不能替代 4.1。真实端点 4.1 的实际时序：**首轮 BLOCKED（跑本表时本沙箱无 provider 密钥）→ 2026-12-20 第二轮拿到真实密钥后补跑，`invalid_args` / `MAX_STEPS` / `APPROVAL_UNAVAILABLE` 三条 PASS，`PROVIDER_ERROR` 仍未验证**（见 `subagent-structured-receipt-real-endpoint.md`）；因此本 change 目前不具备归档 / 合入 `main` 的完整条件。

> **补记（2026-12-20，第二轮真实端点；只补记录，不改本场实测）**：U3 的 `PROVIDER_ERROR` 走的是 mock fixture 耗尽路径，**真实端点的 `PROVIDER_ERROR` 未验证**——`subagent` 入参没有 model / base_url / proxy 覆盖，父级 `--proxy` 无法只作用于子会话，需要子会话级端点 / 代理注入或可控断网窗口才能稳定触达。`PROVIDER_ERROR` 不得在 1.3 验收里记成通过。

## 0. 环境

| 项 | 值 |
| --- | --- |
| 分支 / commit | `change/subagent-structured-receipt` @ `b36a4655`（基线 `exp/agent-team-0.1.5` @ `24040a3d`，`git merge-base` 等于基线，无偏离） |
| 宿主启动命令 | 由 `subagent-structured-receipt-uat-evidence/uat_driver.py` 起停：`MINIHNS_HOST_TOKEN=uat-independent-<40 字符> uv run --frozen python -m mini_harness.cli.main host --http --port <空闲端口> --session-dir <tmp>/sessions --allow-auto-approval` |
| 壳 | 不需要（本 change 的观察面在日志与 HTTP） |
| 真实端点 | **BLOCKED**：无 `DEEPSEEK_API_KEY` 等 provider 密钥；六场全走 `provider=mock`（fixture 序列） |
| 运行时 | Linux x86_64 / uv 0.12.5 / CPython 3.13.5；证据生成于 2026-12-20 01:53（GMT+8），日志时间戳为 UTC |

密钥缺失的实测：`DEEPSEEK_API_KEY` / `OPENROUTER_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `MOONSHOT_API_KEY` 全部为 `<unset>`，`~/.config/minihns/` 下没有 provider env 文件（只有 `attachments/`）。因此真实端点场次一条都没跑，记为未验证。

## 0.1 改动白名单

```bash
git diff --name-only 24040a3d b36a4655
git diff --name-only 24040a3d b36a4655 -- src/
git diff --stat 24040a3d b36a4655 -- src/mini_harness/tools/dispatch.py src/mini_harness/loop/
```

- 结果：13 个文件；`src/` 只有 `mini_harness/tools/subagent.py`（+65/−14 行），`tools/dispatch.py` 与 `src/mini_harness/loop/` 的 diff 为空（命令退出码 0、无输出）。测试 2 个（`test_subagent.py`、`test_cli_subagent.py`），openspec change 4 个文件，验证文档 4 份。
- **判决：PASS**（A 裁决「取消不带回执、不为回执改 `dispatch.py` 或回合主循环」在改动面上成立）。
- 登记（不判 ISSUES）：`docs/adr/0074-subagent-receipt-in-tool-result-meta.md` 与 `docs/lessons.md` 在本次任务字面白名单（`tools/subagent.py` + 测试 + openspec/验证文档）之外，但分别是 design F4 人裁要求的 ADR 与 Learning Gate 强制产物，均非产品代码，未越出「只动工具面」的边界。

## 0.2 门禁（mock 侧，独立复跑）

| 命令 | 结果 |
| --- | --- |
| `uv run --frozen pytest -q tests/test_subagent.py tests/test_cli_subagent.py` | `57 passed in 22.26s`，退出码 0 |
| `uv run --frozen ruff format --diff src tests` | `165 files already formatted`，退出码 0 |
| `uv run --frozen ruff check src tests` | `All checks passed!`，退出码 0 |
| `uv run --frozen mypy --strict src` | `Success: no issues found in 61 source files`，退出码 0 |
| `uv run --frozen coverage erase && uv run --frozen coverage run -m pytest -q && uv run --frozen coverage combine && uv run --frozen coverage report --fail-under=94 --show-missing` | 全量 `1559 passed, 29 skipped in 757.51s`；`TOTAL 94.23%`，退出码 0 |

## 1. 场次

每场都是独立 host 子进程 + 真 HTTP 读面 + 真子日志文件；操作与断言由
`subagent-structured-receipt-uat-evidence/uat_driver.py` 固化，现场证据在
`docs/verification/subagent-structured-receipt-uat-evidence/`。

| # | 场次 | 操作 | 观察点 | 证据（命令 + 退出码 + 产物） | 判决 |
| --- | --- | --- | --- | --- | --- |
| U1 | 成功委派 | fixture 让根会话派一个会 `write` 的子会话 | `tool/result.subagent` 八键、`receipt == 1`、`child_session_id` 与 `/sessions` 里子会话 id 相同 | `uv run --frozen python <evidence>/uat_driver.py U1`，退出码 0；`U1.json` / `U1-history.json`。回执 `{"receipt":1,"child_session_id":"49af164f8b2245f09cfd016704c2384a","status":"ok","stop_reason":"MODEL_COMPLETED","turns":1,"steps":2,"duration_ms":46,"failure_code":null}`，键集合恰八键；`child_session_id` 同时等于 `/sessions` 子条目 id 与子日志首条 `session/start` 的 `session_id`；子会话 `status=ended`、`depth=1`；工作区出现 `child.md`；父历史里 `session_id` 只有根 `1bdafbbced174a00b31890652cc84a10`，`session/start` 的 `entry` 只有 `host` | PASS |
| U2 | 轮数与步数 | 同 U1，直接数子日志 | `turns` = `turn/start` 条数、`steps` = `step/start` 条数（两者**不相等**的场景才有区分力） | `uat_driver.py U2`，退出码 0；`U2.json`。回执 `turns=1`、`steps=2`；子日志 `63a37204266c4645b3832e659a219d51.jsonl` 实测 `turn/start` 1 条、`step/start` 2 条，回执与日志逐项相等；两值不相等，互换即可观察 | PASS |
| U3 | 失败收尾 | 子会话只有派发条目可用，下一次 `generate` 撞 provider 失败 | `stop_reason` 非空、`failure_code` 是那条错误码、`content` 里诊断段单独一行 | `uat_driver.py U3`，退出码 0；`U3.json` / `U3-history.json`。`outcome=TOOL_IO_FAILED`；回执 `status=io_failed`、`stop_reason=PROVIDER_ERROR`（等于子日志最后一条 `turn/end`）、`failure_code=PROVIDER_EXHAUSTED`；`content` 恰好三行：`子会话 <id> 失败（PROVIDER_EXHAUSTED）` / `它没有留下收尾文本。` / `子会话 <id> 的模型调用失败（PROVIDER_EXHAUSTED）：fixture 只有 1 条条目…`，诊断段独占一行 | PASS |
| U4 | 派发前失败 | 子会话在 `spawn` 之前被拒（子请求档位比父宽：`danger-full-access` > `workspace-write`） | 回执仍在、`child_session_id` 空串、`stop_reason` 为 `null`、计数 `-1` | `uat_driver.py U4`，退出码 0；`U4.json`。`outcome=TOOL_ARGS_INVALID`；回执 `{"child_session_id":"","status":"invalid_args","stop_reason":null,"turns":-1,"steps":-1,"failure_code":null}`；`/sessions` 只有根会话、没有子条目，`sessions/` 下没有第二份日志；`content` 首行 `子会话没有派出（invalid_args）` | PASS |
| U5 | 空收尾文本 | 子会话只调一次 `write`，最后一次模型回复 `content` 为空 | `content` 里是固定句「它没有留下收尾文本。」、`turns` 仍 ≥ 1 | `uat_driver.py U5`，退出码 0；`U5.json`。`content` 两行：`子会话 <id> 结束（MODEL_COMPLETED）` / `它没有留下收尾文本。`；回执 `turns=1`（子日志 `turn/start` 1 条），`steps=2`；工作区只有 `only-tool.md` | PASS |
| U6 | 回放一致 | 同一次运行里用 `/history/events?from=0` 连读两遍整份父日志 | 回执字段与第一次读到的一致（无二次计算漂移） | `uat_driver.py U6`，退出码 0；`U6.json`。两次读面的 SHA256 均为 `1978c307a0bfcd4aebc9f8c31f37481313a5b2aac6a8afc2bb2c8e779ccee23d`（含 `duration_ms`，说明回执是日志里读回的，不是重算的） | PASS |

## 2. 判决

- **U1–U6 全部 `PASS`**。按本表口径，本 change 的 UAT 通过；mock 侧门禁四道（测试 / 覆盖率地板 / `mypy --strict` / ruff）独立复跑全绿。
- `duration_ms` 只判「整数且 ≥ 0」，不判具体值（机器相关）；U1/U2/U3/U5/U6 实测均为非负整数。
- **不能据此放行归档**：真实端点 4.1 首轮 **BLOCKED（缺 provider 密钥）**、第二轮补跑到三条 PASS，**真实端点 `PROVIDER_ERROR` 仍未验证**（无子会话级端点 / 代理注入；U3 的 PASS 只覆盖 mock 的 fixture 耗尽路径），按 AGENTS.md 不得推定通过，本表不能替代它。

## 3. 偏离与限制（如实记录，不判 ISSUES）

1. **U3 的「mock 返回 500」用 fixture 耗尽替代**：`provider=mock` 在进程内按 JSON 序列驱动，不产生 HTTP 状态码；本场让子会话的下一次调用耗尽 fixture，得到 `PROVIDER_EXHAUSTED`。回执的失败语义（`stop_reason` 非空、`failure_code`、诊断独占一行）已验证，但 OpenAI 兼容适配器的真实 5xx 重试路径未在本场覆盖——那属于 4.1 真实端点。
2. **U4 的 `max_depth=0` 用等价的派发前拒绝替代**：宿主 `/sessions` 不暴露 `max_depth`（`_SESSION_FIELDS` 无该键），无法黑盒设 0；本场用同一 `spawn` 前置分支的「子请求档位比父宽」拒绝，观察面（空子 id / `null` 停止原因 / `-1` 计数 / 无子会话与子日志）与 U4 判据逐项一致。
3. **本表是 mock 端点 UAT**：不覆盖真实 provider 的模型输出、网络失败词映射与真实时延；这几项留给 4.1。

## 4. 证据目录

- 驱动：`docs/verification/subagent-structured-receipt-uat-evidence/uat_driver.py`（独立脚本，不属 `src` / `tests`；`uv run --frozen python … U1` 可重跑单场）。
- 断言：`docs/verification/subagent-structured-receipt-uat-evidence/uat_assertions.py`，对六场证据逐条复核，输出 `assertions.txt`（本轮末行 `ALL PASS`，27 条断言）。
- 每场摘要：`U1.json` … `U6.json`（含回执、`content` 分行、子日志计数、`/sessions` 条目、两次读面哈希）。
- 每场父日志：`U1-history.json` … `U6-history.json`（`/history/events?from=0` 的完整耐久记录）。
- 宿主启动输出：`U1-host.log` … `U6-host.log`（只有监听地址与工作区；被全局 gitignore 的 `*.log` 排除，不入库，判据不依赖它）。
- 本轮原始运行目录：`/tmp/uat-runs/<场次>/`（`sessions/*.jsonl` 为真实子日志，临时目录，不随仓库保留）。

## 5. 归档 sync 记录（2026-12-21，只补记录，不改本场实测）

- **主规格 sync（tasks 4.6）已完成**：`openspec/specs/subagent-delegation/spec.md` 的「父子日志只通过 tool 结果相连」已按 delta 落地（八键回执、`receipt=1`、派发前失败的空 id / `null` / `-1`、坏日志 `-1`、`content` 三段、取消不带回执 + 五个新 Scenario）。`npx -y @fission-ai/openspec@2.4.1 validate --all --strict` 由 18 passed / 31 failed（49 items）变 **19 passed / 30 failed（49 items）**，失败集合只少本 change 一行。
- **归档模拟（临时副本）**：单独 `archive subagent-structured-receipt --yes`、以及「1.1 → 1.2 → 1.3」连做三次，均报「Specs already in sync; no files changed」，`host-api` 与 `subagent-delegation` 两份主规格逐字节不动。
- **仍未验证（不得写成 PASS）**：真实端点 `PROVIDER_ERROR` 一条（见 `subagent-structured-receipt-real-endpoint.md` §未验证）。本 change 因此**不具备归档 / 合入 `main` 的完整条件**，4.6 的完成不等于验收通过。
- **观察项 O1（跨 Requirement 措辞冲突，本轮不改）**：主规格「spawn 生命周期由 SubagentPolicy 拥有」里仍写着 `ok` 无最终文本时文案「…结束（{stop_reason}），没有最终文本」，而本 change 同步进来的句子是固定句「它没有留下收尾文本。」（实现与 `tests/test_subagent.py` 也都是后者）。两句都带 MUST、分属两条 Requirement，改任一句等于改判据，故本轮只记录、不动手；需要人裁后另开 change 收敛，否则归档复核时「规格 ↔ 实现」这一轴会看到自相矛盾。
