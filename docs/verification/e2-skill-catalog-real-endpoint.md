# e2-skill-catalog 真实端点

**日期**：2026-12-04。`--provider openrouter`（预设模型 `qwen/qwen3.8-27b`）。工作区 `/tmp/e2sc-real/ws`，会话 `2fd099c3f4af4a24b826b654124748de`。

## 场次

工作区放一个项目根技能 `.minihns/skills/tdd/SKILL.md`（描述「先写红判据再实现」）。任务：让模型用 `skill` 工具加载 `tdd`，然后只回复 READY。

| 面 | 观察 | 结论 |
|---|---|---|
| `session/start.payload.components` | 8 条，末项 `skill/filesystem`；顺序 `provider` / `approval` / `tool` / `context` / `compaction` / `failure` / `memory` / `skill` | 与规格一致 |
| `session/start.payload.skills` | 只含 `tdd`（描述「先写红判据再实现」），与装配快照一致 | 无漂移 |
| `tool/call` | `skill {"name": "tdd"}` | 模型面仍拿到该工具 |
| `tool/result` | `OK`，`<skill_content>` 的 `<skill_instructions>` 是技能正文 | 正文由 `FilesystemSkillCatalog.get()` 提供 |
| 末条 `model/response` | `READY` | 真实端点往返正常 |

## 结论

**通过**：真实端点下默认装配记录 8 条组件清单、技能发现与正文读取仍走会话组件目录，`skill` 工具结果与改动前同形。

UAT（`docs/verification/e2-skill-catalog-uat.md`）另跑，不由本场替代。
