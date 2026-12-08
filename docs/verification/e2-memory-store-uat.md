# e2-memory-store — UAT 场次手册

**状态**：已完成（独立 UAT 子代理执行与判决，2026-12-03）。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 默认组合跑一次 mock 会话 | `session/start.payload.components` 有 7 条且末项 `memory/file` | 默认记忆注入与事件序列是否与改动前一致 |
| 2 | 注入返回哨兵正文的 fake `MemoryStore` 跑一次 | `memory/loaded.content` 是该哨兵文档的渲染结果 | 是否真走 `components.memory` 而非只改清单 |
| 3 | 注入内存字典 fake，经 `memory` 工具 `add` 一次 | fake 字典变化，默认磁盘路径字节不变 | 工具写入是否真走组件 |
| 4 | 子会话场景 | 子会话读写与父同一 store | 子会话是否重新构造默认 store |
| 5 | 同一进程先 fake 后默认各开一次会话 | 两份清单不同；A 后续轮仍用 fake | 会话间是否串味 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 原始证据 | 判定 |
|---|---|---|---|---|---|---|
| 1 | 2026-12-03 | 独立 UAT 子代理 | `uv run pytest tests/test_uat_e2_memory_store.py::test_uat1_default_assembly_manifest_is_seven_items_with_file_memory -q` → 1 passed | 默认装配跑 mock 会话后 `components` 恰 7 条，末项 `memory/file` | `session/start.components` ids = `provider/mock, approval/ask, tool/default, context/default, compaction/default, failure/default, memory/file` | PASS |
| 2 | 2026-12-03 | 独立 UAT 子代理 | `uv run pytest tests/test_uat_e2_memory_store.py::test_uat2_injected_store_drives_memory_loaded_and_provider_context -q` → 1 passed | `memory/loaded` 仅 project 一条，内容等于 `render_memory(doc)`；provider 首次调用含哨兵正文 | `memory/loaded.scope=project, path=MEMORY.md`，content 以 `<system-reminder>` 开头；provider messages 末条含 `SENTINEL-UAT-e2-记忆正文` | PASS |
| 3 | 2026-12-03 | 独立 UAT 子代理 | `uv run pytest tests/test_uat_e2_memory_store.py::test_uat3_memory_tool_writes_through_injected_dict_store -q` → 1 passed | fake 字典被写入；默认项目/用户磁盘路径均未生成；工具结果为 OK | `store.data={'project': '- UAT 走组件字典\n'}`；`tool/result.outcome='OK'`；`tmp/MEMORY.md` 与 `tmp/home/MEMORY.md` 均不存在 | PASS |
| 4 | 2026-12-03 | 独立 UAT 子代理 | `uv run pytest tests/test_uat_e2_memory_store.py::test_uat4_child_session_inherits_parent_memory_store -q` → 1 passed | 子会话 `memory/loaded` 仅 project 一条且含父哨兵；子清单末项 `memory/sentinel` | 子日志 `<uuid>.jsonl` 中 `memory/loaded.scope=project, path=MEMORY.md`，content 含哨兵；`session/start.components` 末项 `memory/sentinel` | PASS |
| 5 | 2026-12-03 | 独立 UAT 子代理 | `uv run pytest tests/test_uat_e2_memory_store.py::test_uat5_fake_then_default_sessions_do_not_bleed -q` → 1 passed | 同进程两份清单不同；A 后续轮仍按 fake 注入 | `manifest_a` 末项 `memory/sentinel`，`manifest_b` 末项 `memory/none`；A 的 `context/assembled` 共 2 次，末次 messages 仍含 `SENTINEL-UAT-e2-记忆正文` | PASS |

**总判定**：PASS —— 5 场全部通过（每场 1 passed），且临时用例已删除、`git status --short` 仅剩改动前已有的未跟踪文件。
