# 验证契约

**日期**：2026-12-03。这是人审的那一页；通过后进入 propose。

## 目标

把「本次会话从哪读记忆、往哪写记忆」从轮循环直接持有的 `SessionEnv.memory` 变成可替换的 `SessionComponents.memory`，且换一个 in-memory fake store 不改 `turn_loop.py` 就能改变会话行为。

## 可观察行为

1. 默认装配的组件清单多一条 `memory/file`，共 7 条；记忆注入、预算、冻结与 replay 与改动前逐点一致（seam ①）
2. 组合期替换 `MemoryStore` 后，`memory/loaded` 的正文与清单项跟着变（seam ①）
3. `memory` 工具与子会话只经 `components.memory` 读写；fake store 收到写入，默认磁盘路径不变（seam ② / ⑦）
4. 同一进程两套组件互不影响；运行中的会话不受后续替换影响（seam ① / ⑦）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ①：`session/start.payload.components` 7 条且顺序固定、末项 `memory/file`；既有默认会话与 memory 测试全绿 |
| 2 | seam ①：fake `load()` 返回哨兵正文，`memory/loaded.content` 等于 `render_memory` 对该文档的渲染；`turn_loop.py` diff 不含 fake 名称 |
| 3 | seam ②/⑦：`memory(action="add")` 后 fake 字典变化、默认文件字节不变；子会话 `memory/loaded` 与写入都命中同一 store |
| 4 | seam ①/⑦：同一进程先 fake 后默认各开一次会话，两份清单不同；A 后续轮仍用 fake |

## 坏法清单（变异种子）

1. 只改 `payload()` 加清单，`_maybe_emit_memory` 仍读 `env.memory`
2. `SessionEnv.memory` 删除后仍由 `run_session` 构造并覆盖组件 store
3. `tools/memory.py` 仍直接用 `session.memory`（或绕过组件写默认路径）
4. 子会话重新构造默认 `FileMemoryStore`，不继承父组件
5. `FileMemoryStore.info` 的 config hash 不含预算常量
6. `DEFAULT_COMPONENTS.memory` 误用 `FileMemoryStore`（测试会写真实路径）
7. `turn_loop.py` 出现 fake 名称或分支

## 不验什么

- `add/replace/remove` 语义、围栏/审批/计划模式、原子写、字符预算本身
- `memory/loaded` payload 字段、`MemoryState`、折叠与 replay 实现
- `search`、向量检索、自动抽取、离线巩固
- 组件目录发现、CLI overrides、HMR、远程组件、多租户
- A–F 不变量与事件词表本身

## 待裁决

无。人已在 2026-12-03 选定「`SessionComponents.memory` 非可选 + `NullMemoryStore` 默认」与「本轮不加 `search`」。
