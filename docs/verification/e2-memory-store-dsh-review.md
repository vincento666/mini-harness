# e2-memory-store — 契约与对齐复核

**日期**：2026-12-03。复核人：独立子代理（只读，与撰写者不共享上下文）。输入为 change 文件路径与现有实现，不含实现叙事。

## 判定

**PASS**（首轮）。复核子代理报的 8 条「GAPS」全部是「change 尚未 apply」的预期差异，不是契约缺陷；六项检查均 PASS，无契约级缺口。

## 六项检查

| 项 | 结论 | 说明 |
|---|---|---|
| ① 可追溯 | PASS | 每条目标有可观察行为，行为映射到 seam ①/②/⑦ 判据 |
| ② 可证伪 | PASS | `memory/loaded.content`、清单 7 条、fake 字典写入都可失败 |
| ③ 坏法覆盖 | PASS | 契约列 7 个「做完但不对」，含只改 payload、仍读 `env.memory`、工具绕过组件、子会话重建 store |
| ④ 范围 | PASS | non-goals 明确排除 search、预算语义、折叠、事件词表 |
| ⑤ 可读 | PASS | 目标用非实现者能懂的「换 fake store 不改 turn_loop」表述 |
| ⑥ 对齐 | PASS | DSH 无 memory 模块写清楚，未冒充复刻 |

## DSH 十项

- **形状 / 机制 / 语义 / 面 / 资源 / 回放**：`deferred`——DSH 服务键无 `memory`，其跨会话保留由 session/resume、`AGENTS.md` 类文件与 `compaction` 承担；本 change 是 mini/OpenClaw 方向扩展，只借 E2 组合根语言。依据：`docs/reference/e2-component-seams.md` §3.5、`docs/reference/memory.md` §6。
- **不变量 / 信任与授权**：`aligned`——工具失败仍是结果（B）、围栏/审批/计划模式与原子写不动（E）、日志唯一真源与 replay 只读日志不动（A/F）。
- **组合与扩展**：`simplified`（有意）——单进程、本地可信组件；不做组件目录、远程加载、HMR、多租户。代价已在 E2 边界中记录。

## 复核后调整

- `NullMemoryStore` 不保存正文、`write` 抛 `OSError`：避免模块级默认实例跨测试串数据，并保持改动前 `memory is None` → `TOOL_IO_FAILED` 的可观察结果。

## 遗留（不阻塞 apply）

- 默认清单 6 → 7 条会改 `tests/test_components.py` 的清单断言，属预期改动。
- `MemoryStore` 协议迁入 `components.py` 后，`memory.py` 单向依赖 `components.py`；`components.py` 只在 `TYPE_CHECKING` 下导入 `MemoryDocument`，无运行期循环。
