# 实施计划：E2 组件接缝 — SkillCatalog（apply）

## Context

`e2-skill-catalog` 的 proposal / design / spec delta / tasks 已完成并两轮独立复核，分支 `change/e2-skill-catalog`（main 11148ed）上尚未写实现。本次按 `tasks.md` 进入 apply：TDD 红→绿单切片推进，三切片完成后跑 mock 四道门禁，再做收尾四项（真实端点、独立 UAT、变异、Learning Gate），归档条件全过后合入 main。

目标形状：只抽 `SkillCatalog`（`CommandRegistry` 保持 deferred），让模型目录、命令面、子会话与运行期 `skill` 工具都只经 `SessionComponents.skill`，删除散落的 `skills_registry` 传递链。

## 切片 1：组件契约与清单

**文件**
- `src/mini_harness/components.py`
  - 新增 `SkillCatalog` Protocol：`info` / `snapshot() -> SkillDiscovery` / `get(name) -> str | None` / `scoped(directories, source) -> SkillCatalog`。
  - 新增 `NullSkillCatalog`（`skill/none`）：空清单、`complete=True`、`get` 恒 `None`、`scoped` 返回自身。
  - `SessionComponents` 增 `skill: SkillCatalog`，`payload()` 由 7 条变 8 条，末项 skill。
  - `DEFAULT_COMPONENTS.skill = NullSkillCatalog()`；`compose_components(..., skill=None)`，为空时用 Null。
  - 运行期导入 `mini_harness.skills.SkillDiscovery`（`skills.py` 不反向依赖，避免循环）。
- `src/mini_harness/skill_providers.py`
  - 新增 `FilesystemSkillCatalog`：包装 `SkillRegistry`，`info` 的 `config_hash` 只覆盖 `DESCRIPTION_MAX` / `CATALOG_BUDGET` / `BODY_LIMIT`；`snapshot`/`get`/`scoped` 逐点委托。
  - `skills_view` 收窄为 `skills_view(catalog: SkillCatalog)`，返回 `catalog.snapshot().skills`（删除裸注册表回落）。

**先写会红的判据**（`tests/test_components.py` / `tests/test_session_assembly.py` / `tests/test_skill_providers.py`）
- 默认装配 `session/start.payload.components` 恰 8 条且末项 `skill/filesystem`。
- 同一装配两次读取 `config_hash` 相同；`DEFAULT_COMPONENTS` 为 `skill/none`。
- fake `info` 进清单；`FilesystemSkillCatalog` 的目录/正文与 `SkillRegistry` 一致。

## 切片 2：装配、目录与工具

**文件**
- `src/mini_harness/session/assembly.py`
  - 构造 `FilesystemSkillCatalog(SkillRegistry(FilesystemProvider.global_roots(...)))`，同一对象供 `snapshot()` 填 `settings.skills` 与 `build_registry`，并作为 `compose_components(skill=...)` 输入；删除 `Prepared.skills_registry`。
- `src/mini_harness/loop/turn_loop.py`
  - 删除 `SessionEnv.skills_registry` 与 `run_session(..., skills_registry=...)` 参数。
  - `_maybe_emit_catalog` 改读 `env.components.skill.snapshot()`；删除 `settings.skills` 回落分支。指纹、渲染、压缩后重建逐点不变。
- `src/mini_harness/tools/skill.py`
  - 会话路径只读 `context.session.components.skill`：先 `snapshot()` 查可见性/策略，再 `get(name)`。
  - 无会话上下文的直接派发保留装配期快照回落（规格写明的测试例外）。
- `src/mini_harness/cli/main.py`、`src/mini_harness/session/host.py`
  - 删除 `skills_registry=` 传参；`SessionEnv(...)` 不再传该字段。

**先写会红的判据**
- fake 目录同时改变目录消息与 `skill` 正文；默认文件系统目录输出与改动前逐点一致。
- `turn_loop.py` 不含 fake 名称。
- 裸 `SessionEnv` 测试改为注入 `FilesystemSkillCatalog` 或测试内 fake。

## 切片 3：命令面与子会话

**文件**
- `src/mini_harness/commands.py`
  - `execute_command` 改为收 `SkillCatalog`：`/skills` 取 `snapshot().skills`；`/skill <名>` 先快照查策略，再 `catalog.get()`；`get()` 为 `None` 时 `ok=false`「未知技能」。
  - 删除 `read_skill_body` 依赖；`command_catalog` / `direct_skill` / `find_skill` 仍收 `Sequence[Skill]`。
- `src/mini_harness/cli/main.py` `_run_chat_command`
  - 用 `prepared.components.skill` 取清单与正文；`/<技能名>` 的正文走 `get()`，为 `None` 时打印「读不出技能正文」且不写两件套、不开轮。
- `src/mini_harness/session/host.py`
  - `visible_skills` 改读 `handle.env.components.skill`；`expand_skill_command` 的正文改由调用方经 `get()` 取（`None` 时按未知/读不出处理）；`run_command` 传 catalog。
- `src/mini_harness/cli/host.py`
  - `_list_commands` / `_post_command` 改用 `visible_skills` 与 `components.skill`，`direct_skill` 命中后取正文。
- `src/mini_harness/tools/subagent.py`
  - `child_catalog = session.components.skill`；有 preset 目录时 `child_catalog.scoped(dirs, f"preset:{preset}")`；`snapshot()` 只取一次填 `skills` 与 `skills_complete`；`child_components = replace(with_approval(...), skill=child_catalog)`；删除 `merge_skill_layer` 回落与 `SessionEnv(skills_registry=...)`。

**先写会红的判据**
- `/skills`、host `GET`/`POST` 命令、`/skill` 正文与 `/<技能名>` 展开都用 fake 内容；`get()` 为 `None` 时命令失败且不开轮。
- 子会话 preset 同名覆盖、`skills_incomplete` 与派生快照一致、父会话不变。
- 同一进程两套组合互不影响。

## 现有测试需要同步调整

- `tests/test_skill_catalog.py:51,212`：`replace(env, skills_registry=...)` → `replace(env, components=replace(env.components, skill=FilesystemSkillCatalog(...)))`。
- `tests/test_skills.py:156`：同上替换为组件注入；`:625` 保持不变（只改 settings）。
- `tests/test_session_assembly.py:89-90`：改断言 `prepared.components.skill.snapshot().skills == prepared.settings.skills`。
- `tests/test_plan_mode.py:466`：`SimpleNamespace` 补 `components=DEFAULT_COMPONENTS`。
- `tests/test_components.py:228-236`：期望清单补 `skill/none`（fake 存储场景为末项）。
- `tests/test_skill_providers.py:139-144`：`skills_view` 用例改为断言 catalog 快照。
- `tests/tool_harness.py:264,317`：签名含 `components` 已够，若测试要技能需显式注入组件。

## 验证

1. 每切片先红后绿，按 AGENTS.md 跑四道门禁：
   ```
   uv run ruff format --diff src tests
   uv run ruff check src tests
   uv run mypy --strict src
   bash scripts/gates.sh   # 或 coverage erase/run/combine/report --fail-under=94
   ```
   沙箱内全量测试会失败，需 `dangerouslyDisableSandbox: true`。
2. `openspec validate e2-skill-catalog --strict`。
3. 收尾四项（`tasks.md` 4.1–4.4）：真实端点验收、独立代理 UAT（场次表 `docs/verification/e2-skill-catalog-uat.md`）、变异测试（`docs/verification/e2-skill-catalog-mutation.md`）、Learning Gate。
4. 全过后在分支上 sync delta 进主规格、归档、`openspec validate --all --strict`，再合入 main 并推远端；遇到冲突、门禁失败、需改判据或放宽 A–F 时停下问人。

## 提交策略

- 每个红绿循环一次提交，提交信息带 task 编号（1.1–1.4 / 2.1–2.4 / 3.1–3.3），单次最多覆盖同一 seam 相邻 3 个 task。
