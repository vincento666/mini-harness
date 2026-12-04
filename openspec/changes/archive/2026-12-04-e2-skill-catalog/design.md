# Design: E2 组件接缝 — SkillCatalog

## 1. 形状（数据与接口）

```python
# src/mini_harness/components.py
class SkillCatalog(Protocol):
    @property
    def info(self) -> ComponentInfo: ...
    def snapshot(self) -> SkillDiscovery: ...
    def get(self, name: str) -> str | None: ...
    def scoped(self, directories: Sequence[Path], source: str) -> SkillCatalog: ...

@dataclass(frozen=True)
class NullSkillCatalog:
    """空技能目录：没有技能；派生层仍是空目录。"""
    info: ComponentInfo = ComponentInfo("skill/none", COMPONENT_VERSION, config_hash({}))

@dataclass(frozen=True)
class SessionComponents:
    provider: ComponentInfo
    approval: ComponentInfo
    tool: ToolPolicy
    context: ContextPolicy
    compaction: CompactionPolicy
    failure: FailurePolicy
    memory: MemoryStore
    skill: SkillCatalog
    def payload(self) -> list[dict[str, str]]: ...  # 8 条，末项 skill
```

`SkillDiscovery` / `Skill` 留在 `skills.py`；`components.py` 运行期导入 `skills.py`（单向，`skills.py` 不反向依赖）。`FilesystemSkillCatalog` 在 `skill_providers.py` 实现：

```python
class FilesystemSkillCatalog:
    def __init__(self, registry: SkillRegistry) -> None: ...
    @property
    def info(self) -> ComponentInfo:
        return ComponentInfo(
            "skill/filesystem", COMPONENT_VERSION,
            config_hash({
                "description_max": DESCRIPTION_MAX,
                "catalog_budget": CATALOG_BUDGET,
                "body_limit": BODY_LIMIT,
            }),
        )
    def snapshot(self) -> SkillDiscovery: return self._registry.snapshot()
    def get(self, name: str) -> str | None: return self._registry.get(name)
    def scoped(self, directories: Sequence[Path], source: str) -> SkillCatalog:
        return FilesystemSkillCatalog(
            self._registry.scoped(FilesystemProvider.from_dirs(source, directories))
        )
```

`compose_components(settings, *, registry, approval_id=None, memory=None, skill=None)`；`skill` 为空时用 `NullSkillCatalog`。`DEFAULT_COMPONENTS.skill = NullSkillCatalog()`。

## 2. 机制（谁在何时做什么）

- **组合**：`session/assembly.py::assemble` 构造 `FilesystemSkillCatalog(SkillRegistry(FilesystemProvider.global_roots(...)))`，同一对象既用于 `snapshot()`（填 `settings.skills`、`build_registry`），也作为 `compose_components(skill=...)` 的输入；`Prepared.skills_registry` 字段删除。
- **模型目录**：`turn_loop._maybe_emit_catalog` 改读 `env.components.skill.snapshot()`；指纹、渲染、`SkillCatalogState`、压缩后重建逻辑逐点不变。删除「注册表为 `None` 时回落到 `settings.skills`」的分支——该分支只服务裸测试环境，生产从未走到；裸测试改为注入 `FilesystemSkillCatalog` 或测试内自定义的 fake（不新增生产类）。
- **`skill` 工具**：会话存在时只读 `context.session.components.skill`，先 `snapshot()` 查可见性与策略位，再 `get(name)` 取正文。无会话上下文的直接派发（仅测试辅助，不是会话路径）保留装配期快照回落；这是显式例外，规格里写明。
- **命令面**：`execute_command`、host 的 `expand_skill_command` 与 CLI 的 `_run_chat_command` 改收/改读 `SkillCatalog`：清单取 `snapshot().skills`，`/skill <名>` 与 `/<技能名>` 的正文都走 `get()`。CLI 用 `prepared.components.skill`，host 用 `handle.env.components.skill`；`skills_view` 签名收窄为 `skills_view(catalog: SkillCatalog)`。`get()` 返回 `None` 时：`/skill` 返回 `ok=false`「未知技能」，`/<技能名>` 打印「读不出技能正文」且不开轮（与未知命令一样不带副作用）。命令语义与事件两件套不动。
- **子会话**：`tools/subagent.py` 的 `child_skill_registry` 换成 `child_catalog = session.components.skill.scoped(directories, f"preset:{preset}")`；`child_components = replace(with_approval(...), skill=child_catalog)`。子会话 `settings.skills` 与 `settings.skills_complete` 都取同一次 `child_catalog.snapshot()`，保证 `skills_incomplete` 与目录同源。`SessionEnv(skills_registry=...)` 与 `run_session(..., skills_registry=...)` 参数删除。
- **记录**：`session/start.payload.components` 变 8 条，末项 `skill/filesystem`（默认装配）或 `skill/none`（`DEFAULT_COMPONENTS`）。根会话的 `session/start.payload.skills` 仍是装配快照，内容与改动前一致；子会话该字段反映 `scoped` 派生后的快照（与改动前子会话由 `child_skill_registry.snapshot()` 填写一致）。

## 3. 语义（默认值、边界、错误）

- `FilesystemSkillCatalog` 逐点委托现有 `SkillRegistry`：四级根、rank 裁决、preset 近层胜出、`complete` 传播、正文由拥有该名字的层提供，全部不变。
- `snapshot()` 每次调用重新扫描（与 `SkillRegistry.snapshot()` 相同）；发现发生在观察点，不在组合期冻结内容——组件冻结的是**绑定**，不是目录内容（ADR-0051）。
- `NullSkillCatalog`：`snapshot()` 返回空且 `complete=True`；`get` 恒 `None`；`scoped` 返回自身（空的派生层仍是空目录，不违反「子会话由父 `scoped` 派生」）。`skill` 工具得到未知技能（`TOOL_ARGS_INVALID`），`/skills` 得到「（没有发现技能）」——与改动前「空目录」一致。
- `info` 的 config hash 只覆盖三个展示/截断常量，不覆盖工作区或根路径（路径不进 payload）；同一版本同一 config 的 hash 稳定。
- 不新增事件类型、结果词或停止理由；目录消息仍是 `user/message source=skill-catalog`，正文仍作为 `tool/result` 落日志（不变量 A）。
- `SessionComponents` 冻结在会话开始；运行中替换组件不影响已开始的会话。

## 4. 与 DSH 的对应

DSH `skills` 子系统的形状（六级根、清单注入、正文按需、`<skill_content>` 三段）与 `commands` 子系统的按作用域命令表在 M14 已对齐，本 change 不改这些行为。DSH 的 `sessionSkillCatalog` 服务键只证明「目录元数据与正文分离」这一形状；mini 没有对应的远程前端，**不复刻**该服务键。`SkillCatalog` 组件本身是 E2 的会话级组合抽象（ADR-0051），DSH 无同名可复用实现——独立复核子代理应确认本条没有被写成「DSH 复刻」。

## 5. 风险与对策

- **循环导入**：`components.py → skills.py` 单向；`skill_providers.py → components.py + skills.py`；`skills.py` 不导入组件。
- **默认路径漂移**：`FilesystemSkillCatalog` 纯委托；既有 catalog / skill-tool / commands / subagent 测试全绿是硬判据。
- **伪完成**：只改 `payload()` 不算完成；判据要求 fake 目录同时改变目录消息、正文与 `/skills`，且 `turn_loop.py` diff 不含 fake 名称。
- **测试回落分支消失**：裸 `SessionEnv` 不再从 `settings.skills` 折目录；受影响测试改用 fake/文件系统组件，生产路径无变化。
- **范围蔓延**：不抽 `CommandRegistry`、不做 watcher/overrides；出现这些需求就停。
