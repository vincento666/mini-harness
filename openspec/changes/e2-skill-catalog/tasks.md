# Tasks: E2 组件接缝 — SkillCatalog

## 1. 组件契约与清单（切片 1）

- [x] 1.1 `components.py`：`SkillCatalog` 协议、`NullSkillCatalog`、`SessionComponents.skill` 与 payload 8 条
- [x] 1.2 `skill_providers.py`：`FilesystemSkillCatalog`（委托 `SkillRegistry`，`info` 覆盖三个常量）
- [x] 1.3 `compose_components(..., skill=...)`；`DEFAULT_COMPONENTS.skill = NullSkillCatalog()`
- [x] 1.4 判据：默认装配 `session/start.payload.components` 恰 8 条且末项 `skill/filesystem`；同一装配两次读取的 `config_hash` 相同；`DEFAULT_COMPONENTS` 为 `skill/none`；fake `info` 进清单

## 2. 装配、目录与工具（切片 2）

- [x] 2.1 `session/assembly.py` 构造 `FilesystemSkillCatalog`，快照供 `settings.skills` 与 `build_registry`；删除 `Prepared.skills_registry`
- [x] 2.2 删除 `SessionEnv.skills_registry` 与 `run_session(..., skills_registry=...)`；`_maybe_emit_catalog` 改读 `env.components.skill.snapshot()`
- [x] 2.3 `tools/skill.py` 会话路径改读 `context.session.components.skill`；无会话回落保留并在规格记为测试例外
- [x] 2.4 判据：fake 目录同时改变目录消息与 `skill` 正文；默认文件系统目录输出与改动前逐点一致；`turn_loop.py` 不含 fake 名称

## 3. 命令面与子会话（切片 3）

- [x] 3.1 `execute_command` / `expand_skill_command` / CLI `_run_chat_command` 改读 `SkillCatalog`，`/skill` 与 `/<技能名>` 正文走 `get()`（`None` 时按未知/读不出处理且不开轮）；`skills_view` 与 CLI/host 调用点改用 `components.skill`
- [x] 3.2 `tools/subagent.py` 用父 `skill.scoped(...)` 派生 preset 层并写入子组件；`skills` 与 `skills_complete` 同取一次快照；删除裸注册表回落
- [x] 3.3 判据：`/skills`、host `GET`/`POST` 命令、`/skill` 正文与 `/<技能名>` 展开都用 fake 内容（`get()` 返回 `None` 时命令失败且不开轮）；子会话 preset 同名覆盖、`skills_incomplete` 与派生快照一致、父会话不变；同一进程两套组合互不影响

## 4. 收尾

- [ ] 4.1 真实端点验收
- [ ] 4.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/e2-skill-catalog-uat.md`）
- [ ] 4.3 变异测试一轮（记录 `docs/verification/e2-skill-catalog-mutation.md`）
- [ ] 4.4 Learning Gate
