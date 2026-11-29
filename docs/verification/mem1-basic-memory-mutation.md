# mem1-basic-memory — 变异记录

**状态**：**8 个种子全部被杀**（2026-11-29）。注入点分布在 `memory.py`、`loop/turn_loop.py`、
`events/fold.py`、`tools/memory.py`、`tools/dispatch.py`；每个变异只跑
`tests/test_memory.py` 与 `tests/test_memory_tool.py`，注入脚本先 `assert` 目标文本存在，回滚用
`git checkout --`（实现已先提交 `63c819f`）。

| 变异 | 注入点 | 结果 | 杀死它的判据 / 观察 |
|---|---|---|---|
| M1 只在会话启动加载一次 | `_maybe_emit_memory`：只要该 scope 有 `last_seq` 就跳过 | 杀死 | `test_a_change_mid_session_is_reemitted`：会话中追加后第二轮不再注入 |
| M2 replay 丢弃记忆 | `fold` 的 `memory/loaded` 分支返回 `None` | 杀死 | `test_first_turn_loads_both_scopes_into_context`：上下文里两条记忆消息消失 |
| M3 digest 不变仍重发 | `_maybe_emit_memory` 的相等短路改成 `if False and …` | 杀死 | `test_unchanged_memory_is_not_reemitted`、`test_a_change_mid_session_is_reemitted`、`test_resume_does_not_reload_unchanged_memory` |
| M4 写工具不校验先读 | `tools/memory.py` 删 `WRITE_WITHOUT_READ` 分支 | 杀死 | `test_append_without_read_is_rejected` |
| M5 写入不拒预算 | `FileMemoryStore.write` 删超预算 `raise` | 杀死 | `test_write_rejects_over_budget_without_touching_the_file`、`test_append_over_budget_is_memory_full` |
| M6 项目锚会话工作区 | `default_memory_store` 的 `root = discovery_workspace or workspace` 改成 `workspace` | 杀死 | `test_project_memory_anchors_the_discovery_root_in_default_mode` |
| M7 渲染不转义 | `_escape` 直接返回原文 | 杀死 | `test_render_frames_the_body_and_escapes_the_closing_tag` |
| M8 计划模式不拦 memory | `PLAN_BLOCKED_TOOLS` 去掉 `"memory"` | 杀死 | `test_plan_mode_blocks_memory_writes` |

## 教训

- **M2 的注入形态与契约种子不完全等价**：契约写的是「replay 用当前文件重算」，但本仓库的
  `replay` 与运行期共用同一个 `fold`，`fold` 手里没有 store/路径，无法凭空读文件；改 `fold` 会同时
  改运行期，所以 M2 被**运行期**判据杀死，而不是 replay 判据。replay 侧的不变量由
  `test_replay_does_not_read_the_current_file` 保证：加载后改写文件再 replay，必须 rc=0（若 replay 真
  读了文件，重算会与 `context/assembled` 失配）。要直接注入「replay 读文件」得改 `cli/main.py::_replay`，
  那是测试专用改造，不进入变异轮，记为已知边界。
- **计划拦截的顺序是契约的一部分**：把 `PLAN_BLOCKED_TOOLS` 的判定从「名字、校验前」挪到「校验后、
  按调用判」时，`test_plan_mode_blocks_writes_before_side_effects` 立刻红——它故意用不完整的参数
  验证「拦截先于校验」。最终实现保留旧顺序，只让 `per_call_mutates=True` 的工具（memory）走
  校验后分支；这条已晋升为 L-107。
- 变异前先提交（`63c819f`），回滚用 `git checkout --`；本次没有丢改动。

## 覆盖

八个种子对应 `verification-contract.md`「坏法清单」的八条。未覆盖：Windows/多宿主并发写
（契约「不验什么」已列）、`search`（未实现）。
