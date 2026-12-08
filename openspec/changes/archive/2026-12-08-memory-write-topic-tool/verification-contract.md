# 验证契约：memory-write-topic-tool

**一句话目标**：把 `write_topic` 从共享 `MemoryArgs` 拆成五字段必填的独立工具，使弱模型索引模式写入从
4/10 回到 10/10，同时不改变任何写入语义与 flat 行为。

## 必须验证

1. **schema 必填**：`memory_write_topic` 的 `parameters.required` 恰为五个字段；`memory` 的 action
   枚举里没有 `write_topic`。
2. **弱模型实测**：真实端点 OpenRouter `qwen/qwen3.8-27b`，索引模式 10 条自然提示（不点名参数）
   成功写入 **10/10**；flat 模式同 10 条 **10/10**（回归，不自采改动后基线而用本次同批样本对比）。
3. **语义零漂移**：flat 返回 `MEMORY_INDEX_MODE` 的文案、16 KiB 与索引上限的 `MEMORY_FULL`、同 slug
   原位替换与多行合并、两笔写入之间失败文案、`OK` 结果正文与改动前逐字节相同（用既有断言守住）。
4. **围栏三态**：`read-only` → `DENIED_BY_FENCE`；`ask` → 先 `approval/request`；计划模式 →
   `DENIED_BY_PLAN`，且 `PLAN_BLOCKED_TOOLS` 含新工具。
5. **工具面**：注册表与 `session/start.payload.tools` 出现 `memory` 与 `memory_write_topic` 两个名字；
   子会话 preset 白名单未因新名字变成「未注册工具」。
6. **删除动作不受影响**：`delete_topic` 仍在 `memory` 上，行为与改动前相同。

## 坏法清单（做完但不对的样子）

- 新工具字段带默认值，schema `required` 为空——演练读数不会改善；
- `memory` 仍保留 `write_topic`，模型继续走旧路；
- 抽公共函数时把「先写 topic 再写索引」的顺序或失败文案改了；
- 漏 `PLAN_BLOCKED_TOOLS`，计划模式能写；
- 新工具绕过 `scope` 固定路径，接受任意路径。

## 不验证

- 不验证模型是否「选对了 topic 划分」、摘要写得好不好（模型行为，UAT 观察）。
- 不验证 schema 延迟加载 / 宿主能力裁剪（属于 `host-tool-gating`，待 人裁）。
- 不验证 `qwen3.8-27b` 以外的模型；跨模型行为不在本件判据内。

## 真实端点与 UAT

- 真实端点：见 tasks 4.1；样本与判定口径写进 `docs/verification/memory-write-topic-tool-real-endpoint.md`。
- UAT：手册 `docs/verification/memory-write-topic-tool-uat.md`，执行与判决都由独立代理完成；涉及
  文件删除（`delete_topic`）的场次按 ADR-0050 先问人（本件为工具面拆分，用户已授权代跑）。
