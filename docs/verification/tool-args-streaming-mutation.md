# tool-args-streaming 变异测试

**日期**：2026-12-07。**基线**：`1262 passed, 6 skipped`。每轮：改坏一处实现 → 跑全量 `uv run pytest -q` → 记录变红的测试 → 从备份还原并校验文件一致。

**判据**：每个变异都必须被至少一条测试杀死；语义等价的 dud mutant 不算。首轮存活的两条（#7、#9）已补判据并复跑，见文末。

| # | 变异（改法） | 首轮结果 | 变红的测试 |
|---|---|---|---|
| 1 | 把 `arguments` 片段也交给 `on_delta` | **KILLED** | `test_provider_openai.py::test_openai_stream_tool_calls_are_assembled_by_index`、`::test_a_text_sink_does_not_emit_tool_argument_fragments`（2 failed / 1260 passed） |
| 2 | 工具片段到达时置 `streamed_any` / `first_delta_at` | **KILLED** | `test_turn_loop.py::test_tool_only_deltas_do_not_mark_the_step_as_streamed`（1 failed / 1261 passed） |
| 3 | `tool/call` 对已流式调用仍打印规范行（删掉认领后的 `return`） | **KILLED** | `test_cli_chat.py::test_chat_stream_shows_tool_arguments_before_the_call_line`、`::test_chat_stream_opens_on_the_first_non_empty_fragment`、`::test_chat_stream_keeps_the_raw_fragment_verbatim`、`::test_chat_stream_does_not_rename_a_row_after_the_name_arrives`（4 failed / 1258 passed） |
| 4 | `--no-stream` 也装渲染器（参数 sink 跟着装上） | **KILLED** | `test_cli_chat.py::test_stdout_carries_only_model_reply_text_and_the_prompt`、`::test_a_turns_summary_never_appears_on_stdout`、`::test_no_stream_keeps_the_old_projection`、`::test_no_stream_has_no_argument_fragments`（4 failed / 1258 passed） |
| 4b | `run --stream` 也透传工具参数 sink | **KILLED** | `test_cli_chat.py::test_run_stream_does_not_show_tool_argument_fragments`（1 failed / 1261 passed） |
| 5 | 同一步两个调用的片段写进同一行（去掉 index 相等判断） | **KILLED** | `test_cli_chat.py::test_chat_stream_puts_each_call_on_its_own_line`、`::test_chat_stream_degrades_when_call_fragments_interleave`（2 failed / 1260 passed） |
| 6 | 片段被重新 `json.dumps`（丢空白 / 单行化） | **KILLED** | `test_cli_chat.py::test_chat_stream_keeps_the_raw_fragment_verbatim`、`::test_chat_stream_keeps_newlines_inside_a_fragment`（2 failed / 1260 passed） |
| 7 | `tool/call` 命中流式行但不收行 | **首轮 SURVIVED**；补判据后复跑 **KILLED** | 补测后：`test_cli_chat.py::test_chat_stream_shows_tool_arguments_before_the_call_line`（参数块必须以换行接到 `[tool] bash ->`） |
| 8 | 参数片段交给 `on_reasoning` | **KILLED** | `test_provider_openai.py::test_tool_argument_fragments_never_masquerade_as_reasoning`（1 failed / 1261 passed） |
| 9 | `call_id` 为空或晚到也开行（删掉 no-id 降级） | **首轮 SURVIVED**；补判据后复跑 **KILLED** | 补测后：`test_cli_chat.py::test_chat_stream_never_opens_a_row_without_a_call_id`（半截行会把 `{"file_path"` 出现两次、并出现 `[tool] ?`） |
| 10 | 工具行与思考/正文交界处不换行（删掉 `reasoning` / `text` 里的收行） | **KILLED** | `test_cli_chat.py::test_renderer_closes_an_open_tool_row_before_body`（1 failed / 1261 passed） |
| 11 | 交错片段写进当前行（删掉交错降级） | **KILLED** | `test_cli_chat.py::test_chat_stream_degrades_when_call_fragments_interleave`（1 failed / 1261 passed） |
| 12 | 空参数也开行（删掉空片段判断） | **KILLED** | `test_cli_chat.py::test_chat_stream_keeps_empty_arguments_as_a_canonical_call_line`（1 failed / 1261 passed；落盘行丢了 `{}`，变成参数校验失败） |
| 13 | 压缩摘要请求传了 `on_delta` | **KILLED** | `test_turn_compaction.py::test_the_summary_request_gets_no_sinks`（1 failed / 1261 passed） |

## 首轮存活与补测

### #7 命中流式行但不收行

- 改法：`_ChatStreamRenderer.claim_tool` 删掉 `self._close_tool_row()`，调用方仍返回 `True`。
- 首轮为何存活：既有断言只钉「片段先于结果行」「头行恰一次」，没有钉「参数块以换行结束」；结果行会直接粘在参数后面。
- 补测：`test_chat_stream_shows_tool_arguments_before_the_call_line` 增加 `assert '{"command": "ls"}\n[tool] bash ->' in stderr`。
- 复跑：`1 failed, 1261 passed`；断言读到 `{"command": "ls"}[tool] bash ->`，确认缺的就是收行换行。变异 KILLED。

### #9 `call_id` 为空或晚到也开行

- 改法：`_ChatStreamRenderer.tool_delta` 删掉「第一段没有 id 就记入 `_tool_no_id_indices` 并返回」的分支。
- 首轮为何存活：既有断言 `'{"file_path"\n' not in stderr` 只挡「半截 JSON 后立刻换行」，而半截行以 `[tool] ?` 开头、后面还跟着完整 JSON，形状不等；完整规范行仍恰好一次。
- 补测：`test_chat_stream_never_opens_a_row_without_a_call_id` 增加 `stderr.count('{"file_path"') == 1` 与 `"[tool] ?" not in stderr`。
- 复跑：`1 failed, 1261 passed`；`stderr.count('{"file_path"')` 读到 2，确认半截行与完整规范行并存。变异 KILLED。

## 还原核对

每轮结束后从 `.tmp/mutation-backup/` 逐文件 `copyfile` 回源并 `filecmp.cmp` 校验；脚本在每轮开始前也先还原一次。最终 `git status` 只应包含本次 change 原有的改动与本轮补的两条断言，不应残留变异。
