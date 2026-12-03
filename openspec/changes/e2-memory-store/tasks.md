# Tasks: E2 组件接缝 — MemoryStore

## 1. 组合与清单（切片 1）

- [x] 1.1 `components.py`：`MemoryStore` 协议迁入、`NullMemoryStore`、`SessionComponents.memory` 与 payload 7 条；`_config_hash` 提为 `config_hash`
- [x] 1.2 `memory.py`：`FileMemoryStore.info`（`memory/file`，config hash 覆盖两个上限）
- [x] 1.3 `compose_components(..., memory=...)`；`DEFAULT_COMPONENTS.memory = NullMemoryStore()`
- [x] 1.4 判据：默认装配 `session/start.payload.components` 恰 7 条且末项 `memory/file`；`DEFAULT_COMPONENTS` 为 `memory/none`

## 2. 装配与注入（切片 2）

- [x] 2.1 `session/assembly.py` 构造 `default_memory_store` 并传入 `compose_components`
- [x] 2.2 删除 `SessionEnv.memory` 字段与 `run_session` 的构造；`_maybe_emit_memory` 改读 `env.components.memory`
- [x] 2.3 `cli/main.py`、`session/host.py` 删除各自的 `default_memory_store`，改用 `prepared.components.memory`
- [x] 2.4 判据：fake store 的哨兵正文出现在 `memory/loaded`；默认 `FileMemoryStore` 的注入结果与改动前逐点一致；`turn_loop.py` 不含 fake 名称

## 3. 工具与子会话（切片 3）

- [x] 3.1 `tools/memory.py` 读写改走 `context.session.components.memory`，删除 `None` 分支
- [x] 3.2 `tools/subagent.py` 删除 `memory=session.memory`，子会话继承父组件
- [x] 3.3 判据：`memory` 工具写入落到 fake 字典且默认路径不变；子会话读写同一 store；同一进程两套组合互不影响

## 4. 收尾

- [x] 4.1 真实端点验收
- [ ] 4.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/e2-memory-store-uat.md`）
- [ ] 4.3 变异测试一轮（记录 `docs/verification/e2-memory-store-mutation.md`）
- [ ] 4.4 Learning Gate
