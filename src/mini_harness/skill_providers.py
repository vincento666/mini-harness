"""技能 provider 与分层注册表（skill-providers）。

DSH 的形状：provider 注册进 host 层或某个 scope 层，读时合并 scope 链，近层同名直接胜出。
mini 只做窄接口（list/get），唯一实现是 filesystem；没有生命周期、没有热更新（ADR-0040）。
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from pathlib import Path
from typing import Protocol

from mini_harness.components import COMPONENT_VERSION, ComponentInfo, SkillCatalog, config_hash
from mini_harness.skills import (
    BODY_LIMIT,
    CATALOG_BUDGET,
    DESCRIPTION_MAX,
    Skill,
    SkillDiscovery,
    discover_skill_layer,
    discover_skills,
    read_skill_body,
)


class SkillProvider(Protocol):
    """一个技能来源：列出候选（带完整性）与读正文。"""

    name: str

    def list(self) -> SkillDiscovery: ...

    def get(self, skill: Skill) -> str: ...


class FilesystemProvider:
    """本地目录 provider：包装一个扫描闭包。"""

    def __init__(self, name: str, load: Callable[[], SkillDiscovery]) -> None:
        self.name = name
        self._load = load

    @classmethod
    def global_roots(cls, workspace: Path, environ: Mapping[str, str]) -> FilesystemProvider:
        return cls("filesystem", lambda: discover_skills(workspace, environ))

    @classmethod
    def from_dirs(cls, name: str, directories: Sequence[Path]) -> FilesystemProvider:
        return cls(name, lambda: discover_skill_layer(directories, name))

    def list(self) -> SkillDiscovery:
        return self._load()

    def get(self, skill: Skill) -> str:
        return read_skill_body(skill)


class SkillRegistry:
    """分层注册表：近层在前，全局层在后；同名只由最近的层回答。"""

    def __init__(self, global_provider: SkillProvider) -> None:
        self._global = global_provider
        self._scopes: tuple[SkillProvider, ...] = ()

    def scoped(self, provider: SkillProvider) -> SkillRegistry:
        """挂一层更近的 provider；链上仍只有一份全局层。"""
        registry = SkillRegistry(self._global)
        registry._scopes = (provider, *self._scopes)
        return registry

    def _providers(self) -> tuple[SkillProvider, ...]:
        return (*self._scopes, self._global)

    def snapshot(self) -> SkillDiscovery:
        """近层先占名字，全局层只补没被覆盖的；按名字排序。"""
        by_name: dict[str, Skill] = {}
        complete = True
        for provider in self._providers():
            view = provider.list()
            complete = complete and view.complete
            for skill in view.skills:
                by_name.setdefault(skill.name, skill)
        return SkillDiscovery(
            skills=tuple(sorted(by_name.values(), key=lambda skill: skill.name)),
            complete=complete,
        )

    def get(self, name: str) -> str | None:
        """正文由拥有这个名字的那一层提供——不是就地读文件。"""
        for provider in self._providers():
            for skill in provider.list().skills:
                if skill.name == name:
                    return provider.get(skill)
        return None


class FilesystemSkillCatalog:
    """`SkillCatalog` 的文件系统实现：逐点委托 `SkillRegistry`，不改变发现语义。

    `disabled` 是启用开关的禁用名单：过滤发生在同名裁决之后（快照已合并），
    所以禁用一个名字不会让被它遮蔽的其它层同名技能顶上来。
    """

    def __init__(self, registry: SkillRegistry, disabled: Collection[str] = ()) -> None:
        self._registry = registry
        self._disabled = frozenset(disabled)

    @property
    def info(self) -> ComponentInfo:
        return ComponentInfo(
            "skill/filesystem",
            COMPONENT_VERSION,
            config_hash(
                {
                    "description_max": DESCRIPTION_MAX,
                    "catalog_budget": CATALOG_BUDGET,
                    "body_limit": BODY_LIMIT,
                }
            ),
        )

    def snapshot(self) -> SkillDiscovery:
        view = self._registry.snapshot()
        if not self._disabled:
            return view
        return SkillDiscovery(
            tuple(skill for skill in view.skills if skill.name not in self._disabled),
            view.complete,
        )

    def get(self, name: str) -> str | None:
        if name in self._disabled:
            return None
        return self._registry.get(name)

    def scoped(self, directories: Sequence[Path], source: str) -> FilesystemSkillCatalog:
        return FilesystemSkillCatalog(
            self._registry.scoped(FilesystemProvider.from_dirs(source, directories)),
            self._disabled,
        )


def skills_view(catalog: SkillCatalog) -> tuple[Skill, ...]:
    """命令面与目录共用的视图：直接读会话组件目录的快照。"""
    return catalog.snapshot().skills
