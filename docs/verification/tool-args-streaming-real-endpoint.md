# tool-args-streaming 真实端点验收

**日期**：2026-12-07。**端点** `https://openrouter.ai/api/v1`、模型 `qwen/qwen3.8-27b`、密钥变量 `OPENROUTER_API_KEY`（本机 `~/.config/minihns/openrouter.env`，跑前 source；不进日志）。

**口径**（ADR-0024）：不进 CI、不替代门禁，只回答「`chat --stream` 的工具参数增量接上真端点看不看得见、日志与 replay 是否仍然不变」。

## 场次

| # | 命令 | 要观察的值 | 结果 |
|---|---|---|---|
| 1 | 仓库根：`printf '…必须调用 bash…echo TAS_STREAM_CHECK_…' \| uv run minihns chat --stream --provider openrouter --sandbox workspace-write --yes --workspace .tmp/verify/tas-real/ws --session-dir .tmp/verify/tas-real/sessions` | stderr 顺序：参数行是否在 `[tool] bash ->` 之前；`[tool] bash {` 出现次数；stdout 是否出现参数 JSON | **通过**：会话 `872afd7bdd624942a022bae1e03c87bb`，退出码 0；stderr 依次为 `[thinking]` → `[tool] bash {"command": "echo TAS_STREAM_CHECK_…"}` → `[tool] bash -> OK: …`；`[tool] bash {` 恰 1 次；stdout 只有最终正文，无参数 JSON |
| 2 | 同上但工作区目录不存在（首次试跑） | 工具失败时片段是否仍先出现、是否仍不重打 | **通过**：`TOOL_IO_FAILED: … No such file or directory`；片段行仍在结果行之前，`[tool] bash {` 仍恰 1 次 |
| 3 | 探针脚本（`.tmp/verify/tas-real/probe.py`，不落仓库）：只装 `on_tool_delta` 直接调 `OpenAICompatProvider.generate`，让模型为一条长 `echo` 生成 `bash.arguments` | 回调次数、空片段、每个回调的 `(index, call_id, name, fragment)` | **通过**：176 次回调，前两次 `fragment=''`；`index=0`、`call_id` 恒定、`name='bash'`；把 176 段原样拼回是合法 JSON（`{"command": "echo PROBE_…"}`，194 字节），证明回调在 wire 条目上逐条发生、片段未被拼接或改写 |
| 4 | 检查会话日志 `.tmp/verify/tas-real/sessions/872afd….jsonl` | 事件类型集合与 payload 键；是否有参数片段记录 | **通过**：17 条事件的类型序列与加本能力前相同（`session/start` … `tool/call` → `tool/result` … `session/end`），无新增事件类型、无片段字段；`tool/call` 只带完整 `arguments` |
| 5 | `uv run minihns replay 872afd7bdd624942a022bae1e03c87bb --session-dir .tmp/verify/tas-real/sessions` | 退出码、是否出现参数片段 | **通过**：退出码 0；输出只有既有折叠与 `final_context`，完整参数只出现在 `tool/call` 与折叠后的 tool-call 块里，没有片段 |

## 结论

真实端点上，`chat --stream` 在 `tool/call` 落盘之前已把模型正在写的参数片段写到 stderr；完整规范行只出现一次；日志事件形状与 replay 与加本能力之前一致。场次 3 的探针另外证明：真端点按 wire 条目逐条回调（含空片段），片段原样、可拼回合法 JSON。

## 排除项

- 不测 `run --stream` 与 `--no-stream` 的回归：由 UAT 场次 5、6 用 fixture 覆盖。
- 不测 Ctrl-C 与 tty 观感：由 UAT 场次 4 覆盖。
- 不测「失败时参数不是合法 JSON」：由 seam ①/⑤ 的单测钉住；真实端点无法稳定制造该形状。
- 本轮没有新增运行时依赖、事件类型或 payload 字段。
