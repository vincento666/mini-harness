# Tasks

## 0. apply 前门（propose 阶段）

- [x] 0.1 契约与对齐复核落盘：`docs/verification/memory-thin-tool-dsh-review.md`（六项 + DSH 十项，结论只用 aligned / simplified / deferred）
- [x] 0.2 UAT 场次骨架落盘：`docs/verification/memory-thin-tool-uat.md`（场次标题与观察表头）

## 1. store 与渲染（seam ③）

- [x] 1.1 判据：project 2200 / user 1375 字符上限；按字符截断；`bytes` 记 UTF-8 字节；超限写 `MemoryTooLarge`；缩短写入允许
- [x] 1.2 改 `memory.py` 的常量、`MemoryDocument`、`FileMemoryStore.load/read/write`，跑到 1.1 绿
- [x] 1.3 判据：`render_memory` 无 `Memory dir` / search / read 提示，截断提示指向 remove
- [x] 1.4 改 `render_memory`，跑到 1.3 绿；删索引/topic/lint/split 实现与常量（不留死代码）

## 2. `memory` 工具（seam ②）

- [x] 2.1 判据：`add` 追加且不需要先读；完全重复 `MEMORY_DUPLICATE`；`replace` 唯一子串、0 次 `EDIT_TARGET_NOT_FOUND`、多次 `EDIT_TARGET_AMBIGUOUS`；`remove` 原样删除；超限 `MEMORY_FULL`
- [x] 2.2 改 `MemoryArgs` 与 `_memory` 统一读写流程，跑到 2.1 绿
- [x] 2.3 判据：三个动作都受 `read-only` / `ask` / 计划模式约束；参数校验拒绝缺字段与未知 action
- [x] 2.4 补档位/审批判据并跑到绿；重写工具描述到 < 400 字节

## 3. turn_loop 冻结注入（seam ①）

- [x] 3.1 判据：首轮两 scope 各一条；中途改文件 / 删文件不重发；压缩遮蔽后重发当前文件一次；resume 可见记录不重复注入；旧 `removed:true` 视为未注入
- [x] 3.2 简化 `MemoryState` 为 `last_seq`，重写 `_adopt_memory` / `_maybe_emit_memory`，跑到 3.1 绿
- [x] 3.3 判据：payload 无 `kind` / `topics`；`replay` 只读日志 content
- [x] 3.4 跑 replay 与旧 payload 用例，跑到绿

## 4. CLI 删除（seam ⑥）

- [x] 4.1 判据：`minihns memory lint` / `minihns memory split` 退出 2，`minihns --help` 不列 memory
- [x] 4.2 删 `cli/main.py` 的 memory 子命令、处理函数与 import，跑到 4.1 绿

## 5. 规格 / 文档 / ADR

- [x] 5.1 `openspec/changes/memory-thin-tool/specs/memory/spec.md`：Purpose 重写；6 条 MODIFIED、8 条 REMOVED（归档时 sync 进主规格）
- [x] 5.2 `docs/reference/memory.md` 重写；`docs/roadmap.md` MEM 表与 `docs/CURRENT.md` 现状更新
- [x] 5.3 新增 `docs/adr/0048-memory-thin-tool-no-cas.md`；`0047` 标 `superseded`

## 6. 测试与文档清理

- [x] 6.1 删 `tests/test_memory_wiki.py`；重写 `tests/test_memory.py` / `tests/test_memory_tool.py`
- [x] 6.2 `tests/test_vocabulary_reachability.py` 删 `MEMORY_NOT_FOUND` / `MEMORY_NOT_INDEXED` 的可达性；结果词总数 34 → 32
- [x] 6.3 项目记忆普通文件判据：文件工具可读、显式 workspace 可写；用户 scope 由 `memory` 工具 + 审批承担

## 7. 收尾四项

- [x] 7.1 真实端点验收：OpenRouter + qwen/qwen3.8-27b 跑通两 scope 注入、add/replace/remove、跨会话召回与冻结注入（见 UAT 记录）
- [x] 7.2 UAT 验收：9/9 场有观察（用户 2026-12-01 指示 agent 代跑）；第 7 场交互式 `y` 未跑（需 tty），审批拒绝与 `--yes` 写入两条路径均已验证
- [x] 7.3 变异测试一轮，记录 `docs/verification/memory-thin-tool-mutation.md`（M1 首轮存活 → 补字面量判据后杀死；M2–M5 全杀）
- [x] 7.4 Learning Gate：`NO-PROMOTION`（收件箱 18 条 > 15，先消化；M1 教训留在变异记录）
- [x] 7.5 覆盖率复测：Windows 专属块标 `# pragma: no cover` 后 **94.57%**（5746 语句 / 312 未覆盖，2026-12-01）；剩余缺口是各模块可达但未测的错误分支。**人裁（2026-12-01，用户授权）：过渡地板降为 94%**，欠账——补约 24 条分支判据（turn_loop / cli / host / file_tools / process_containment 各若干）后回 95%
