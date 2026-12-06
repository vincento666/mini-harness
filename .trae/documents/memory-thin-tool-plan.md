# 记忆薄化与宿主工具裁剪：实施计划

## Context

- 调研结论：Hermes Agent 有独立的记忆工具（`add` / `replace` / `remove`，无 `read`）；两份固定文件 `MEMORY.md`（2200 字符）与 `USER.md`（1375 字符），会话开始冻结注入。主流其它系统（Claude Code / Codex）多为「注入 + 文件工具/后台整理」，并非「没有工具」。因此不应删掉记忆工具，而应把 mini 的记忆工具改成同形的薄工具。
- 人已裁决：采用「薄记忆工具」；上限取 Hermes 同形 **project 2200 字符 / user 1375 字符**；只做项目级与用户级，不做会话级。
- 事实修正：默认会话模式下发现根（cwd）在围栏工作区 `$MINIHNS_HOME/workspaces/<session_id>` 之外，所以「项目记忆用文件工具随便写」只在显式 `--workspace` 覆盖项目时成立；默认模式写仍走 `memory` 工具。用户记忆恒在工作区外，写走 `memory` 工具 + 审批（`ask` 档位）。
- 当前分支已从 `main` 新建 `change/memory-thin-tool`；工作树干净（未跟踪 `docs/prd-web-shell.md` 勿动）。

## 交付物

1. **change `memory-thin-tool`**（在当前分支）：`proposal.md` / `design.md` / `tasks.md` / `specs/memory/spec.md` 增量、UAT 骨架 `docs/verification/memory-thin-tool-uat.md`、ADR-0048（并把 ADR-0047 标 `superseded`）。
2. **change `host-tool-gating`**（另建分支 `change/host-tool-gating`，从 `main`）：只落 proposal / tasks 骨架，不实现。

## memory-thin-tool 实施顺序（红 → 绿，一次一个切片）

### 1. store 与渲染（seam ③ 工具契约）

- `src/mini_harness/memory.py`：
  - 新常量 `PROJECT_CHAR_LIMIT = 2200`、`USER_CHAR_LIMIT = 1375`；按 Unicode 码点计数，`bytes` 仍记 UTF-8 字节。
  - `MemoryDocument` 删 `kind / topics / memory_dir`；`FileMemoryStore.load` 按字符截断；`write` 按 scope 校验字符上限。
  - `render_memory` 收敛为单一扁平模板：删 `Memory dir`、search/read 提示；截断提示改为「已截断到 N 字符，先 remove 旧条目」。
  - 删除索引 / topic / lint / split / 相关异常与常量（清单见 §删除面）。
- 先红判据（`tests/test_memory.py`）：`test_project_budget_is_2200_characters`、`test_user_budget_is_1375_characters`、`test_write_over_limit_is_memory_full`、`test_render_has_no_memory_dir_or_read_hints`。

### 2. `memory` 工具（seam ② 工具注册与管线）

- `src/mini_harness/tools/memory.py`：
  - `MemoryArgs.action: Literal["add", "replace", "remove"]`；字段仅 `scope / content / old_string / new_string`。
  - 校验：`add` 要 `content`；`replace` 要 `old_string` 与 `new_string`；`remove` 要 `old_string`。
  - 统一流程：读当前文件 → 算新文 → 预算预检 → 原子写；`mutates()` 恒真。
  - `add` 完全重复 → `MEMORY_DUPLICATE`；`replace/remove` 唯一子串，0 次 → `EDIT_TARGET_NOT_FOUND`，>1 次 → `EDIT_TARGET_AMBIGUOUS`；超限 → `MEMORY_FULL`。
  - 结果给 `N/<上限> 字符（P%）`，`P >= 80` 提示先 remove 合并。
  - 重写工具描述为薄版（目标 < 400 字节）。
- 先红判据（`tests/test_memory_tool.py`）：`test_add_appends`、`test_add_exact_duplicate_rejected`、`test_replace_unique_target`、`test_replace_zero_not_found`、`test_replace_multiple_ambiguous`、`test_remove_unique_substring`、`test_over_budget_write_memory_full`、`test_all_actions_respect_sandbox_and_approval`。

### 3. turn_loop 冻结注入（seam ① 回合循环）

- `src/mini_harness/loop/turn_loop.py`：
  - `MemoryState` 只留 `last_seq`；删 `last_digest / removed / last_read`。
  - `_maybe_emit_memory`：每 scope 无可见 `memory/loaded` 且文件存在 → 写一条；会话中内容变化或删除不再重发；被压缩遮蔽 → 重读当前文件重发一次；文件缺失则不写。
  - `_adopt_memory`：只认可见的 `memory/loaded`，旧 payload 的 `kind/topics` 容错忽略；旧 `removed:true` 视为未注入。
  - payload 保留 `scope / path / digest / bytes / truncated / content`；删除 `kind / topics`。
- 先红判据（`tests/test_memory.py` 或 turn-loop 测试）：`test_first_assembly_freezes_memory`、`test_mid_session_edit_does_not_reemit`、`test_compaction_shadow_reemits_once`、`test_resume_visible_loaded_does_not_reinject`、`test_resume_shadowed_reloads_current_file`、`test_replay_uses_logged_content_only`。

### 4. CLI 删除（seam ⑥ CLI 黑盒）

- `src/mini_harness/cli/main.py`：删 `memory` 子命令、`_memory_lint / _memory_split` 及 import。
- 先红判据：`test_memory_subcommand_is_gone`（`minihns memory lint` 退出 2，`--help` 不列 memory）。

### 5. 规格 / 文档 / ADR

- `openspec/specs/memory/spec.md`：Purpose 重写；**MODIFIED 5 条**（启动冻结注入、replay、薄工具、审批、重复/预算）；**REMOVED 7 条**（按行检索、索引+topic 结构、索引注入、topic 读写、lint、split、索引预算）。
- `docs/reference/memory.md`：§3–§4 重写为双文件 + add/replace/remove + 字符上限。
- `docs/roadmap.md` MEM 表与 `docs/CURRENT.md` 的 MEM2 现状段落更新。
- 新增 `docs/adr/0048-memory-thin-tool-no-cas.md`：唯一子串匹配替代 CAS、双 scope 字符上限、放弃索引；`0047` 标 `superseded`。

### 6. 测试清理

- 删除 `tests/test_memory_wiki.py`。
- 重写 `tests/test_memory_tool.py`（约 12 条）。
- 改 `tests/test_vocabulary_reachability.py`：移除 `MEMORY_NOT_FOUND / MEMORY_NOT_INDEXED` 可达性；保留 `MEMORY_DUPLICATE`。
- 覆盖「项目记忆是普通文件」：`test_project_memory_readable_as_plain_file`、`test_project_memory_writable_when_workspace_covers_discovery_root`、`test_user_memory_not_file_writable`。

### 7. 收尾四项

- 真实端点验收（用真实 provider 跑一遍 add/replace/remove 与下次会话注入）。
- UAT（人坐在终端前办一件真事，场次写在 `docs/verification/memory-thin-tool-uat.md`，agent 不代跑）。
- 变异测试一轮，记录 `docs/verification/memory-thin-tool-mutation.md`。
- Learning Gate（写 `docs/lessons.md` 收件箱或 `NO-PROMOTION`）。

## 删除面清单（防止遗漏）

- `memory.py`：`INDEX_MARKER / INDEX_BUDGET / INDEX_MAX_ENTRIES / TOPIC_BUDGET / MEMORY_SEARCH_LIMIT / MEMORY_READ_LIMIT / MEMORY_BUDGET`、`is_valid_slug`、`TopicInfo / IndexEntry / IndexDocument / TopicWrite / SplitEntry / SplitPlan`、`parse_index`、`_is_index / _index_digest / _updated / _topic_line / _topics_line / _render_index`、`lint_memory / MemoryFinding`、`split_memory` 及辅助、`FileMemoryStore` 的 topic/index 方法、`MemoryNotIndexed / MemoryIndexWriteFailed / MemoryTopicDeleteFailed / MemoryAlreadyIndexed / MemorySplitRejected`、`render_removed`（若不再发退休事件）。
- `tools/memory.py`：`topic / query / title / summary` 参数、搜索/topic/索引辅助、`EMPTY_DIGEST`。
- `registry.py`：删 `MEMORY_NOT_FOUND / MEMORY_NOT_INDEXED`；`WRITE_WITHOUT_READ / STALE_EDIT` 仍被文件工具使用，勿删。
- `cli/main.py`：`EXIT_MEMORY_FINDINGS`、`SCOPES` 与 memory 相关 import / parser / 处理函数。
- 检查 `turn_loop.py` L48–61 导入、L1317–1399、L1482；`session/host.py` 与其它 `SessionEnv` 构造点是否传入 memory。

## 验证

```bash
uv run ruff format --diff src tests
uv run ruff check src tests
uv run mypy --strict src
uv run coverage erase
uv run coverage run -m pytest -q
uv run coverage combine
uv run coverage report --fail-under=95 --show-missing
```

- 规格结构：`openspec validate --all --strict`。
- 真实端点验收与 UAT 不进 CI；UAT 未填完不得归档/合入 main。
- 合入 `main` 前需人批准。

## host-tool-gating（只落骨架）

- **Why**：`present` / `ask_user` 在无宿主能力时仍注册；全量工具 schema 前置占上下文。
- **What**：会话启动传入宿主能力；装配时按能力裁剪注册表；工具 schema 改为目录 + 按需加载（形状待调研 DSH 一手资料后写进 design）。
- **Impact**：`session/assembly`、`tools/registry`、`turn_loop` 工具面、host 入口、assistant-tools 规格与测试。
- **Non-goals**：不改文件工具语义、不做 MCP/插件、不做多模型路由、不引入权限系统。
- **人裁项**：能力来源（`session/start` / CLI flag）、缺失工具是省略还是占位拒绝、schema 延迟加载协议、未知工具结果词。

## 待确认

1. 用户第 4 点只发了「4」，内容缺失；若还有要求请补充。
2. `remove` 只删 `old_string` 本身、不整理空白（建议）；若要吞掉整行与换行需另定。
3. 冻结边界：会话开始不存在的记忆文件，会话中新建也不注入（建议）；若要注入需改规格。
