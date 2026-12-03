# 验证契约

**日期**：2026-12-03。这是人审的那一页；通过后进入 apply。

## 目标

把上下文装配、压缩、provider 失败判定三处策略从 `turn_loop.py` 抽成可在会话开始时替换的组件，并把本次会话用了哪些组件记进日志；默认行为与现在完全一致。

## 可观察行为

1. 默认组合的会话在 `session/start.payload.components` 里有 5 条清单（provider / approval / context / compaction / failure），每条含 `id`、`version`、`config_hash`，且没有路径或密钥（seam ④）。
2. 注入一个 fake `ContextPolicy` 后，`context/assembled` 里多出一条哨兵消息，测试侧 recording provider 实际收到的 messages 也含该哨兵；`turn_loop.py` 没有任何 fake 分支（seam ①）。
3. 注入一个 `shadowed_range` 恒为 `None` 的 fake `CompactionPolicy`，越线时不再写 `compaction/summary`，按现有语义走 `CONTEXT_WINDOW_EXCEEDED`（seam ①）。
4. 注入一个把 provider 超限判为非超限的 fake `FailurePolicy`，不再触发请求级压缩重试，直接按 provider 失败收尾（seam ①）。
5. 同一进程先后用默认与 fake 两套组件开会话，两份 `session/start` 清单不同，先开的会话日志不被改写（seam ①/④）。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ④：读 `session/start` payload，断言 `components` 长度 5、id 集合精确相等、无 `/` 绝对路径、无 `api_key` 字样 |
| 2 | seam ①：fake 追加 `SENTINEL`；断言 `context/assembled.messages` 含 `SENTINEL`，测试侧 `RecordingProvider`（实现 Provider Protocol、记录入参、返回固定 `AssistantTurn`）收到的 messages 也含；默认组合下都不含 |
| 3 | seam ①：fake 的 `shadowed_range` 返回 `None`；断言日志无 `compaction/summary` 且 `step/end.stop_reason == CONTEXT_WINDOW_EXCEEDED` |
| 4 | seam ①：fake 的 `is_overflow` 返回 `False`；断言只发生一次 `model/request` 且 `step/end.stop_reason == PROVIDER_ERROR`（原因仍映射 provider 失败） |
| 5 | seam ①/④：两个会话的清单不同；A 在 B 结束后再跑一轮，`context/assembled` 仍含 fake 哨兵，B 的所有轮都不含 |

## 坏法清单（变异种子）

1. fake 通过改 `SessionEnv` 默认构造或测试猴子补丁生效，`turn_loop` 根本没走接口（伪替换）。
2. 组件清单只记 `id`，忘 `version` / `config_hash`，或把 `workspace` 绝对路径写进 payload。
3. 默认策略不是纯委托：默认路径多写一条事件或改变 stop_reason。
4. 子会话重新组合成默认组件，父会话的 fake 在子会话里失效。
5. 两个会话共用模块级可变状态（例如默认策略持有缓存），后开的会话污染先开的。
6. 只改首装配那一处 `fold`，漏掉压缩后重折与溢出重试重折；单步用例仍绿（伪替换的变体）。

## 不验什么

- 不做 HMR、运行中替换、文件 watch、插件市场、远程加载、多租户。
- 不做组件目录发现与 CLI overrides；不做依赖求解与版本兼容模式。
- 不抽 `MemoryStore` / `SkillCatalog` / `SubagentPolicy` / `Verifier` / `ToolPolicy` / `CommandRunner`。
- 跨版本 replay 的重跑比较 deferred 到 R3；replay 本身只读日志，不实例化组件。

## 待裁决

无（若 apply 中出现接口形状分叉，按 §0.1 停下问人）。
