# Tasks

## 1. MemoryStore 与两个 scope（seam ②：组件单测）

- [x] 1.1 红：`FileMemoryStore.load("project")` 读发现根的 `MEMORY.md`，返回正文、`sha256` digest、
  字节数与 `truncated`；文件不存在返回 `None`；超过 8192 字节截断且带 marker
- [x] 1.2 实现 `src/mini_harness/memory.py`（`MemoryDocument` / `MemoryStore` / `FileMemoryStore` /
  `render_memory`），判据转绿
- [x] 1.3 红：默认工作区模式下项目记忆仍读**启动目录**的 `MEMORY.md`，不是 `workspaces/<sid>/`；
  用户记忆读 `$MINIHNS_HOME/MEMORY.md`（沿用 `tests/test_default_workspace.py` 的黑盒手法）
- [x] 1.4 把 `memory` 接到 `SessionEnv`（默认 `None`）与三个构造点（`cli/main.py`、`session/host.py`、
  `tools/subagent.py` 共享父 store）

## 2. 加载事件、折叠与 replay（seam ⑥：CLI 黑盒 + 日志）

- [x] 2.1 红：首轮装配前写出两条 `memory/loaded`（项目在前、用户在后），两条都进上下文；
  `memory/loaded` 进 `vocabulary`
- [x] 2.2 实现 `_maybe_emit_memory` 与 `fold` 分支，判据转绿
- [x] 2.3 红：连续两轮 digest 不变 → 不重发；外部改文件 → 下一轮重发；删除文件 → `removed: true`
- [x] 2.4 实现 `MemoryState` 的 adopt / digest 比较 / 退休记录 / `_catalog_shadowed` 重发
- [x] 2.5 红：改文件后对旧会话 `replay`，`context/assembled` 逐点相等（不读当前文件）
- [x] 2.6 红：`--resume` 已有记录且文件未变时首轮不重复注入

## 3. `memory` 工具（seam ②：工具管线 + 围栏）

- [x] 3.1 红：`append` 未读 → `WRITE_WITHOUT_READ`；读后文件被改 → `STALE_EDIT`；
  `replace` 目标不存在 / 出现两次 → `EDIT_TARGET_NOT_FOUND` / `EDIT_TARGET_AMBIGUOUS`
- [x] 3.2 实现 `tools/memory.py` 的 `read` / `append` / `replace`、原子写与 session 内 CAS；
  接进 `build_registry` 的 known + definitions
- [x] 3.3 红：写入超过 8192 字节 → `MEMORY_FULL` 且文件不变；`read` 超过 64 KiB → `MEMORY_FULL`
- [x] 3.4 红：`read-only` → `SANDBOX_DENIES_WRITE`；`approval=ask` → `approval/request` 后拒绝
  → `DENIED_BY_APPROVAL`；计划模式 → `DENIED_BY_PLAN`（把 `memory` 加进 `PLAN_BLOCKED_TOOLS`）
- [x] 3.5 红：跨会话召回——会话 A 通过工具写入，会话 B（新 session）首轮 `memory/loaded` 含该条

## 4. 文档与边界

- [x] 4.1 `docs/reference/memory.md` 从「规划底稿」升级：MEM1 已实现的行为、路径、预算、工具语义；
  MEM2 仍待做
- [x] 4.2 `docs/reference/host-security-threat-model.md` 补「记忆写入的边界例外」（用户级在工作区外）
- [x] 4.3 `docs/CURRENT.md` 活动 change 条目；`openspec validate --all --strict` 绿

## 5. 收尾

- [x] 5.1 真实端点验收（OpenRouter `qwen/qwen3.8-27b`：A `60d8f321…` 写入 68 字节，B `f6123e3a…` 回答 `pnpm。`；`docs/verification/mem1-basic-memory-real-endpoint.md`）
- [x] 5.2 UAT 验收（2026-11-29 agent 代跑，**非手感**：场 1/2 由真端点覆盖，场 3–6 mock 代跑；见手册「代跑记录」）
- [x] 5.3 变异测试一轮（8 种子全杀；M2 的注入形态与契约种子不完全等价，边界记进 `docs/verification/mem1-basic-memory-mutation.md`）
- [x] 5.4 Learning Gate：**部分晋升**——L-107（拦截顺序）已记；M2 的「共享 fold 无法注入 replay-only 变异」写进变异记录的教训节
