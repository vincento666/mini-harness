"""技能包准入校验：导入端点与内置 `skill-creator` 共用同一套规则。

规则只认 `key: value` 的 frontmatter 子集（不引入 PyYAML），返回问题列表而不是抛异常：
调用方拿 `PackageIssue.message` 当面向用户的提示，`code` 只用于测试与分支。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from mini_harness.skills import KEBAB_CASE

MAX_SKILL_NAME_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 1024
# 发现只认两个策略键；创作器的质量门槛额外允许这六个通用键。
ALLOWED_FRONTMATTER_KEYS = frozenset(
    {
        "name",
        "description",
        "license",
        "allowed-tools",
        "metadata",
        "compatibility",
        "user-invocable",
        "disable-model-invocation",
    }
)
POLICY_KEYS = ("user-invocable", "disable-model-invocation")
SEMVER_PATTERN = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:[-+][0-9A-Za-z.-]+)?$")
_TRUE_WORDS = frozenset({"true", "yes", "on", "1"})
_FALSE_WORDS = frozenset({"false", "no", "off", "0"})
_ALLOWED_KEYS_TEXT = "、".join(sorted(ALLOWED_FRONTMATTER_KEYS))


@dataclass(frozen=True)
class PackageIssue:
    """一条准入问题：`code` 给测试与分支，`message` 给用户。"""

    code: str
    message: str


def _extract_frontmatter(text: str) -> str | None:
    """取出第一行 `---` 到闭合 `---` 之间的文本；不成立返回 None。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return "\n".join(lines[1:index])
    return None


def _parse_simple_frontmatter(frontmatter_text: str) -> dict[str, str] | None:
    """`key: value` 子集；缩进行并入上一个键，行里没有冒号即判非法。"""
    data: dict[str, str] = {}
    current_key: str | None = None
    for raw_line in frontmatter_text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if raw_line[:1].isspace():
            if current_key is None:
                return None
            current = data[current_key]
            data[current_key] = f"{current}\n{stripped}" if current else stripped
            continue
        if ":" not in stripped:
            return None
        key, value = stripped.split(":", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            return None
        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]
        data[key] = value
        current_key = key
    return data


def _bad_frontmatter() -> PackageIssue:
    return PackageIssue(
        "BAD_FRONTMATTER",
        "SKILL.md 的 frontmatter 无法解析：请在文件第一行写 `---`，"
        "补全 name 与 description 后再用 `---` 闭合。",
    )


def missing_skill_md_issue() -> PackageIssue:
    """结构校验的「缺 SKILL.md」：导入端点与目录校验共用同一句提示。"""
    return PackageIssue(
        "MISSING_SKILL_MD",
        "技能包里缺少 SKILL.md；请把 SKILL.md 放在技能目录的第一层后重新打包。",
    )


def read_skill_name(text: str) -> str | None:
    """取 frontmatter 里的 `name`（根级形态用它补目录名）；读不出返回 None。"""
    frontmatter_text = _extract_frontmatter(text)
    if frontmatter_text is None:
        return None
    fields = _parse_simple_frontmatter(frontmatter_text)
    if fields is None:
        return None
    name = (fields.get("name") or "").strip()
    return name or None


def check_skill_text(text: str, directory_name: str | None) -> list[PackageIssue]:
    """校验一份 `SKILL.md` 文本；`directory_name` 非空时还要求与 `name` 一致。"""
    frontmatter_text = _extract_frontmatter(text)
    if frontmatter_text is None:
        return [_bad_frontmatter()]
    fields = _parse_simple_frontmatter(frontmatter_text)
    if fields is None:
        return [_bad_frontmatter()]

    issues: list[PackageIssue] = []
    unexpected = sorted(set(fields) - ALLOWED_FRONTMATTER_KEYS)
    if unexpected:
        issues.append(
            PackageIssue(
                "UNKNOWN_KEY",
                f"frontmatter 含有不支持的键：{'、'.join(unexpected)}；"
                f"允许的键是 {_ALLOWED_KEYS_TEXT}。",
            )
        )

    name = (fields.get("name") or "").strip()
    if not name:
        issues.append(
            PackageIssue(
                "BAD_NAME", "frontmatter 缺 name；请补一个 kebab-case 的技能名，例如 `my-skill`。"
            )
        )
    elif KEBAB_CASE.fullmatch(name) is None or len(name) > MAX_SKILL_NAME_LENGTH:
        issues.append(
            PackageIssue(
                "BAD_NAME",
                "技能名必须是小写字母、数字与单个连字符组成，且不超过 64 个字符；"
                "请把 name 改成 `my-skill` 这种形式后重新打包。",
            )
        )
    elif directory_name is not None and directory_name != name:
        issues.append(
            PackageIssue(
                "NAME_MISMATCH",
                f"包内目录名是「{directory_name}」，与 frontmatter 的 name「{name}」不一致；"
                "请把目录名改成与 name 相同后重新打包。",
            )
        )

    description = (fields.get("description") or "").strip()
    if not description:
        issues.append(
            PackageIssue(
                "BAD_DESCRIPTION",
                "frontmatter 缺 description；请用一句话说明这个技能做什么、什么时候触发。",
            )
        )
    elif len(description) > MAX_DESCRIPTION_LENGTH:
        issues.append(
            PackageIssue(
                "BAD_DESCRIPTION",
                f"description 超过 {MAX_DESCRIPTION_LENGTH} 个字符；请精简后再导入。",
            )
        )
    elif "<" in description or ">" in description:
        issues.append(
            PackageIssue(
                "BAD_DESCRIPTION",
                "description 不能包含尖括号；请去掉 < > 后再导入。",
            )
        )

    for key in POLICY_KEYS:
        raw = fields.get(key)
        if raw is None:
            continue
        word = raw.strip().lower()
        if word not in _TRUE_WORDS and word not in _FALSE_WORDS:
            issues.append(
                PackageIssue(
                    "BAD_POLICY",
                    f"{key} 只接受 true/false 一类的布尔值"
                    "（也接受 yes/no、on/off、1/0）；请改正后再导入。",
                )
            )
    return issues


def check_meta_json(raw: bytes | None) -> list[PackageIssue]:
    """`_meta.json` 可选；存在时要求 JSON 对象 + 非空 id + 语义化 version。"""
    if raw is None:
        return []
    try:
        payload: object = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return [
            PackageIssue(
                "BAD_META",
                "_meta.json 不是合法的 UTF-8 JSON；请修正它，或删掉这个可选文件后重新打包。",
            )
        ]
    if not isinstance(payload, dict):
        return [
            PackageIssue(
                "BAD_META",
                '_meta.json 必须是 JSON 对象；请改成形如 {"id": "...", "version": "1.0.0"}。',
            )
        ]
    skill_id = payload.get("id")
    if not isinstance(skill_id, str) or not skill_id.strip():
        return [
            PackageIssue(
                "BAD_META",
                "_meta.json 缺非空 id；请补一个稳定 id，或删掉这个可选文件后重新打包。",
            )
        ]
    version = payload.get("version")
    if not isinstance(version, str) or SEMVER_PATTERN.match(version.strip()) is None:
        return [
            PackageIssue(
                "BAD_META",
                "_meta.json 的 version 必须是语义化版本，例如 1.0.0；请改正后重新打包。",
            )
        ]
    return []


def check_skill_directory(root: Path) -> list[PackageIssue]:
    """校验一个技能目录（`quick_validate.py` 的入口）。"""
    if not root.is_dir():
        return [
            PackageIssue(
                "MISSING_SKILL_MD",
                f"找不到技能目录「{root.name}」；请传入包含 SKILL.md 的技能目录。",
            )
        ]
    skill_md = root / "SKILL.md"
    if not skill_md.is_file():
        return [missing_skill_md_issue()]
    try:
        text = skill_md.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return [
            PackageIssue(
                "MISSING_SKILL_MD",
                "SKILL.md 读不出或不是 UTF-8 文本；请另存为 UTF-8 后重试。",
            )
        ]
    issues = check_skill_text(text, root.name)
    meta_path = root / "_meta.json"
    meta_raw: bytes | None = None
    if meta_path.exists():
        try:
            meta_raw = meta_path.read_bytes()
        except OSError:
            return [
                PackageIssue(
                    "BAD_META",
                    "_meta.json 读不出；请修正权限，或删掉这个可选文件后重试。",
                )
            ]
    return issues + check_meta_json(meta_raw)
