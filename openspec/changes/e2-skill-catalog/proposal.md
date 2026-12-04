# E2 组件接缝：SkillCatalog（技能发现与正文）

## Why

M14 已把技能做成四级根发现、清单注入、按需读正文与命令面，但事实源仍挂在 `SessionEnv.skills_registry`：`turn_loop._maybe_emit_catalog`、`tools/skill.py`、`cli/main.py`、`session/host.py` 与 `tools/subagent.py` 各自持有或传递 `SkillRegistry`，装配期还用 `settings.skills` 做兜底快照。E2 的验收要求「换一个 fake 组件不改 `turn_loop.py` 就能改变行为」；技能面目前没有闭合的接缝，R2（技能库）换发现/正文策略必须改核心代码。

本 change 把技能发现、快照与正文读取收进 `SessionComponents.skill`；模型目录、`skill` 工具与命令面都只经组件，默认行为、事件与 replay 语义逐点不变。

## 一手调研（DSH）

- DSH 的 `skills` 子系统（官方文档，`https://deepseek-harness.github.io/deepseek-harness/en/reference/subsystems/skills.md`，核对记录见 `docs/verification/m14-skills-and-commands-dsh-review.md`）：六级发现根、`SKILL.md` 或扁平 `.md`、清单注入 + 正文按需加载、`dsh-tool-skill` 调用时重读正文并返回 `<skill_content>` / `<skill_resources>` / `<skill_instructions>`。
- DSH 的 `commands` 子系统（`.../subsystems/commands.md`）：命令注册表按 agent 作用域，handler 直接执行、不创建模型消息。
- DSH 的服务键里有 `sessionSkillCatalog`：面向远程前端返回**用户可调技能的元数据、不加载正文**（`docs/dsh-reference/DSH运行时架构剖析.html` 的服务键表，属二手汇编，只作索引）。本仓库没有 DSH 源码检出，无法进一步核到赋值点。
- 组件组合语言沿用 E2 已定的会话级 `SessionComponents`（ADR-0051）；本 change **不新增** DSH 机制，只把 M14 已有事实源换成组件。

**对齐结论**：技能发现/清单/正文/命令面的形状与机制 `aligned` 于 M14 已实现行为（来源同上）；`simplified` 项（四级根、无 watcher、命令按行首而非句中 token）是 M14 已记账的简化（ADR-0038），本 change 不改变。`SkillCatalog` 作为组件是 mini 的 E2 抽象，DSH 无同名可复用实现，标 `deferred`（不复刻 DSH 的 service key）。

| # | 项 | 结论 | 触发条件 |
|---|---|---|---|
| 1 | 形状 | aligned | 同 M14；组件只是同一快照/正文接口的会话级包装 |
| 2 | 机制 | simplified | 无 watcher，会话中途增删最迟下一轮可见（ADR-0038） |
| 3 | 语义 | aligned | 策略位、未知技能结果词、空目录语义不变 |
| 4 | 不变量 | aligned | 目录与正文仍进日志，回放只认日志 |
| 5 | 面 | deferred | 不复刻 `sessionSkillCatalog` 远程元数据面；接入远程前端时再做 |
| 6 | 失败与降级 | simplified | 不保留 DSH 严格 last-good；按 mini 的完整性重试（ADR-0038） |
| 7 | 组合与扩展 | deferred | `CommandRegistry`、组件目录、overrides 不做；R2/R3 需要时再做 |
| 8 | 资源与约束 | simplified | 正文 32 KiB 是 mini 取舍，未逐点对 DSH |
| 9 | 信任与授权 | aligned | 技能仍是本地可信文件，不新增审批边界 |
| 10 | 回放与确定性 | aligned | 组件清单多一条；跨版本 replay 按 E2 规划 deferred |

## What Changes

- `src/mini_harness/components.py`：
  - 新增 `SkillCatalog` Protocol：`info`、`snapshot() -> SkillDiscovery`、`get(name) -> str | None`、`scoped(directories, source) -> SkillCatalog`。
  - 新增 `NullSkillCatalog`（`skill/none`）：空快照（`complete=True`）、`get` 恒 `None`、`scoped` 返回自身。
  - `SessionComponents` 增加 `skill: SkillCatalog`，`payload()` 变 8 条（`provider` / `approval` / `tool` / `context` / `compaction` / `failure` / `memory` / `skill`）。
  - `compose_components(settings, *, registry, approval_id=None, memory=None, skill=None)`；`skill` 为空时用 `NullSkillCatalog`。
- `src/mini_harness/skill_providers.py`：新增 `FilesystemSkillCatalog`，包装现有 `SkillRegistry`；`info` 为 `skill/filesystem`，config hash 覆盖 `DESCRIPTION_MAX` / `CATALOG_BUDGET` / `BODY_LIMIT` 三个常量；`scoped(directories, source)` 复用 `SkillRegistry.scoped(FilesystemProvider.from_dirs(...))`。
- `src/mini_harness/session/assembly.py`：构造 `FilesystemSkillCatalog`，其快照供 `settings.skills`、`build_registry` 与 `compose_components(skill=...)` 使用；`Prepared.skills_registry` 删除。
- `src/mini_harness/loop/turn_loop.py`：删除 `SessionEnv.skills_registry` 与 `run_session` 的同名参数；`_maybe_emit_catalog` 改读 `env.components.skill.snapshot()`；`SkillCatalogState` 保留（会话观察状态）。
- `src/mini_harness/tools/skill.py`：注册表分支改读 `context.session.components.skill`，用 `snapshot()` / `get()`。
- `src/mini_harness/commands.py`、`src/mini_harness/skill_providers.py`：`skills_view` 改收 `SkillCatalog`；`execute_command` 与 host 的 `expand_skill_command` 改收 `SkillCatalog`，`/skill` 与 `/<技能名>` 的正文走 `catalog.get()`。
- `src/mini_harness/cli/main.py`、`src/mini_harness/session/host.py`：命令面与 REPL 改用 `prepared.components.skill` / `env.components.skill`。
- `src/mini_harness/tools/subagent.py`：子会话目录由父 `components.skill.scoped(preset_dirs, f"preset:{preset}")` 派生，写入子 `SessionComponents`；子 `settings.skills` 与 `skills_complete` 同取一次快照；`SessionEnv(skills_registry=...)` 删除。
- 测试：默认清单 8 条；fake catalog 改变目录消息/正文/命令面；子会话 scoped 覆盖；同一进程两套组合互不影响。

## Impact

- 代码：`components.py`、`skill_providers.py`、`session/assembly.py`、`loop/turn_loop.py`、`tools/skill.py`、`tools/subagent.py`、`commands.py`、`cli/main.py`、`session/host.py`。
- 规格：`session` delta（组件清单增加 `skill`，新增替换/子会话 scoped 场景）。
- 测试：seam ①（装配与清单）、seam ②（`skill` 工具）、seam ⑥（CLI 命令面）、seam ⑦（子会话）；默认路径逐点不变。
- 文档：`docs/reference/e2-component-seams.md` 的「本轮范围」补一条 SkillCatalog；`docs/verification/e2-skill-catalog-uat.md`。

## Non-goals（本轮明确不做）

- 不抽 `CommandRegistry`：命令仍是无状态纯函数，清单与正文都只经 `SkillCatalog`；本轮标 deferred。
- 不做 HMR / watcher、组件目录发现、CLI overrides、运行中会话内替换。
- 不改四级根、rank 裁决、frontmatter 策略位、完整性语义、描述/正文截断、XML 三段、目录指纹与压缩重建。
- 不改命令语义与 `command/run` / `command/done`、`/<技能名>` 的开轮时序；命令面的技能正文改经 `catalog.get()`。
- 不新增事件类型、结果词、停止理由；不改 A–F 不变量。

## 人裁决（阶段六问，2026-12-04）

1. **非目标**：只抽技能发现/快照/正文；发现规则、截断与目录语义不动；命令面只改技能正文来源（改经 `get()`），命令语义与开轮时序不动。
2. **最易「做完但不对」的判据**：**伪完成**——只在 `payload()` 里加一条 `skill`，而 `turn_loop`、`skill` 工具、命令面仍读 `SessionEnv.skills_registry` 或 `settings.skills`。对策：判据要求 fake catalog 同时改变目录消息、正文、`/skills`、`/skill` 与 `/<技能名>`，并检查 `turn_loop.py` diff 不含 fake 分支。
3. **一手调研**：已核对 DSH `skills` / `commands` 官方子系统文档（链接见上）与 M14 对齐记录；本机无 DSH 源码检出。
4. **不变量**：A–F 不动；目录消息、正文与命令事件仍全部经日志；只新增一个组件清单项。
5. **预授权简化**：`CommandRegistry` 不抽；无 watcher；组件只暴露快照/正文/派生，不暴露注册/热更新。
6. **范围上限**：3 个实现切片；遇到「命令面也要可换组件」或「需要新技能语义」的设计分叉就停。
