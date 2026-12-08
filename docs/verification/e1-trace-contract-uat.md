# e1-trace-contract — UAT 场次手册

**状态**：2026-12-02 立骨架；未开始实现。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 真实会话导出 OTel | tool/call 与 span id 一一对应 | 是否够跨工具分析 |
| 2 | 缺 model_snapshot 的 fixture | `reproducibility: partial` | 是否说明原因 |
| 3 | 改 prompt 后重跑 | prompt_hash 变化 | 是否可回溯漂移 |
| 4 | 真实会话看 `<out>/steps.json` | 每步有 `step_id`、工具配对、压缩归因；源 JSONL 未变 | 是否够细粒度归因（哪步、哪个工具、是否压缩） |

## 观察记录

| # | 日期 | 执行人 | 命令 | 原始证据 | 判决 |
|---|---|---|---|---|---|
| 1 | 2026-12-03 | 独立代理 | 只读核对 `docs/verification/e1-trace-contract-real-endpoint/otel-spans.json`、`report.json`、`report.md`，并对 `report.md` 记录的 session log（`/var/folders/.../mini-eval-fix-tests-w503zag8/sessions/9ea20018255743e199d465cd40d0d2fa.jsonl`，仍存在）解析 `tool/call` 事件 | session log 中 `tool/call` 9 条、`tool/result` 9 条；OTel 共 18 span（1 `invoke_agent` + 8 `chat` + 9 `execute_tool`）。9 个 `execute_tool` 的 `gen_ai.tool.call.id` 与日志 9 个 `tool_call_id` 多重集完全相等、无重复、无缺失，工具名逐条一致；`report.tool_calls=9` 与 `execute_tool` span 数一致，`report.steps=8` 与 `chat` span 数一致；span_id 全唯一、parent_span_id 均有效。session log 实测 sha256 `2984430d...a6a97` 与 `steps.json.source_sha256` 一致 | PASS |
| 2 | 2026-12-03 | 独立代理 | 读 `docs/verification/e1-trace-contract-real-endpoint/report.json`；再跑 `uv run python scripts/eval/run.py --task fix-tests --mode mock --out /tmp/uat-trace-mock` | 真实端点报告：`model_snapshot=null`、`reproducibility="partial"`、`sampling={temperature:null,top_p:null,seed:null}`；mock 报告同样 `model_snapshot=null`、`reproducibility="partial"`（`report.md` 第 6–7 行同值）。退出码 0，steps=3、tool_calls=2 | PASS |
| 3 | 2026-12-03 | 独立代理 | 复制 `scripts/eval/tasks/fix-tests` 到 `/tmp/uat-prompt-a/fix-tests` 与 `/tmp/uat-prompt-b/fix-tests`，仅在 B 的 `prompt.md` 末尾加一行；分别执行 `uv run python scripts/eval/run.py --task fix-tests --tasks-root /tmp/uat-prompt-a --mode mock --out /tmp/uat-run-a` 与同参数 B → `/tmp/uat-run-b` | A `prompt_hash=141e0258...c4c7c156`（与真实端点报告一致），B `prompt_hash=030a939a...a5ba8297`，两者不同；两者 `tools_hash=6ddced7a...0393b672` 相同，说明变化由 prompt 单独引起；两次 `reproducibility` 均 `partial`、均退出码 0 | PASS |
| 4 | 2026-12-03 | 独立代理 | 读 `/tmp/uat-trace-mock/steps.json` 与真实端点 `steps.json`，校验字段与源日志哈希 | 两份均 `schema_version=1`、`entry=run`、`window=128000`；`step_id` 为 `t1..tN` 且与 `index` 顺序一致（mock 3 步 / real 8 步）；每步 `stop_reason` 与 `complete` 齐全（末步 `MODEL_COMPLETED`/`true`，其余 `TOOL_CALLS`/`true`）；`tools[].tool_call_id` 均非空且唯一，与对应 session log 的 `tool/call` id 多重集相等（mock 2/2、real 9/9）；每步均有 `compactions`、`compacted`、`errors`、`fenced`、`aborted`、`provider_error`；`source_sha256` 均为 64 位十六进制且与源 JSONL 实测 sha256 一致（mock `bb3492...ef4ef19`、real `2984430d...a6a97`） | PASS |

## 独立判决

**总体判定：PASS（4/4 场通过）。** 执行者与判决者均为独立代理，未修改 `src/`、`scripts/` 或任何实现代码，未执行 git commit。

**证据指针**

- 场次 1：`docs/verification/e1-trace-contract-real-endpoint/otel-spans.json`（18 span）、`report.json`（`steps=8`、`tool_calls=9`）、`report.md` 记录的 session log（本次仍存在，`/var/folders/.../mini-eval-fix-tests-w503zag8/sessions/9ea20018255743e199d465cd40d0d2fa.jsonl`）；`report.json` 与 `steps.json` 中的 `source_sha256` 实测一致。
- 场次 2：`docs/verification/e1-trace-contract-real-endpoint/report.json` / `report.md`；本次 mock 产物 `/tmp/uat-trace-mock/report.json` / `report.md`。
- 场次 3：基线 `/tmp/uat-run-a/report.json`（`prompt_hash=141e0258...c4c7c156`，与真实端点报告一致）与改 prompt 后 `/tmp/uat-run-b/report.json`（`prompt_hash=030a939a...a5ba8297`），`tools_hash` 两者不变。
- 场次 4：`/tmp/uat-trace-mock/steps.json` 与 `docs/verification/e1-trace-contract-real-endpoint/steps.json`，并与各自 session log 的 `tool/call` 事件比对。

**未覆盖点 / 限制**

1. 场次 1 的 session log 位于 `/var/folders` 临时目录，未来可能被清理；可复核的持久证据是 `otel-spans.json`、`report.md` 中记录的原路径与 `steps.json` 的 `source_sha256`。
2. 场次 2 与场次 3 仅覆盖「provider 不返回模型快照」分支，未触发 `reproducibility="full"`（本仓库现有真实端点均不返回 `model_snapshot`，该分支未实测）。
3. 场次 3 的漂移验证在 mock 下完成；未重跑真实端点（成本与稳定性考虑），但基线 mock 的 `prompt_hash` 与真实端点报告逐字相同，哈希输入路径一致。
4. 场次 4 两次运行的 `compactions` 均为空、`compacted` 均为 `false`，非空压缩记录的归因未实测；`steps.json` 的工具字段只含 id/name/hash/outcome，不含工具参数与结果正文，因此足够回答「哪一步、哪个工具、是否压缩」，但不足以还原工具内容。
5. `report.json` 的 `valid=false` 来自 judge 未校准（`judge_reason` 明示），不属于本 change 的 trace 契约判据，未计入本判决。

