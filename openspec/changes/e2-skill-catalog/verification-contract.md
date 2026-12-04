# 验证契约

**日期**：2026-12-04。这是人审的那一页；通过后进入 propose。

## 目标

把「本会话有哪些技能、正文从哪读」从 `SessionEnv.skills_registry` 与装配期 `settings.skills` 收进会话级组件 `SessionComponents.skill`；换一个 fake 技能目录不改 `turn_loop.py` 就能改变模型目录消息、`skill` 工具与命令面，默认行为逐点不变。

## 可观察行为

1. 默认装配的组件清单多一条 `skill/filesystem`，共 8 条；目录消息、`skill` 正文、`/skills` 与 `session/start.payload.skills` 与改动前逐点一致（seam ① / ⑥）
2. 组合期替换 `SkillCatalog` 后，模型目录消息、`skill` 工具结果、`/skills` 清单与 `/skill` / `/<技能名>` 的正文跟着变（seam ① / ② / ⑥）
3. 子会话的 preset 技能层由父组件 `scoped` 派生：同名近层胜出，`skills_incomplete` 与派生快照一致，父会话不受影响（seam ⑦）
4. 同一进程两套组件互不影响；运行中的会话不受后续替换影响（seam ① / ⑦）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ①：`session/start.payload.components` 8 条且顺序固定、末项 `skill/filesystem`；同一装配两次读取的 `config_hash` 相同；既有 catalog / skill-tool / commands 测试全绿 |
| 2 | seam ①/②/⑥：fake `snapshot()` 返回哨兵技能、`get()` 返回哨兵正文，目录消息含它、`skill` 工具返回该正文、`/skills` 与 host `GET /commands` 列出它、`/skill <名>`、`/<技能名>` 与 host `POST /commands` 用该正文；`get()` 返回 `None` 时命令失败且不开轮；`turn_loop.py` diff 不含 fake 名称 |
| 3 | seam ⑦：子会话 `skill/filesystem` 的 scoped 快照含 preset 覆盖，父快照不变；子 `session/start.payload.skills` 与 `skills_incomplete` 反映同一份子快照 |
| 4 | seam ①/⑦：同一进程先 fake 后默认各开一次会话，两份清单不同；A 后续轮仍用 fake |

## 坏法清单（变异种子）

1. 只改 `payload()` 加清单，`_maybe_emit_catalog` 仍读 `env.skills_registry` 或 `settings.skills`
2. `skill` 工具仍直接读 `session.skills_registry`；命令面仍用装配期 `settings.skills`，`/skill` 与 `/<技能名>` 正文仍走 `read_skill_body(skill)` 而不是 `catalog.get()`
3. 子会话重新从装配快照构造目录，不用父组件 `scoped`，preset 覆盖丢失
4. `DEFAULT_COMPONENTS.skill` 误用文件系统目录（测试会读真实根）
5. fake 目录只改清单不走目录消息/正文，`skill` 工具与 `/skills` 仍返回旧内容
6. 默认 `FilesystemSkillCatalog` 的 `info` 不稳定或 config hash 随每次扫描变化

## 不验什么

- 技能发现四级根、rank 裁决、kebab-case、frontmatter 策略位、完整性语义本身
- 正文 32 KiB 截断、XML 三段形状、目录指纹与压缩重建语义
- 命令语义、`command/run` / `command/done`、`/<技能名>` 的开轮时序（技能正文经组件读取本身在验证范围内）
- watcher / HMR、组件目录发现、CLI overrides、远程组件、多租户
- A–F 不变量与事件词表本身

## 待裁决

无。人已在 2026-12-04 选定「只抽 `SkillCatalog`，`CommandRegistry` deferred」「子会话 `scoped` 派生」「本轮简化范围」。
