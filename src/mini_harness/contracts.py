"""工作区契约：把两份 `AGENTS.md` 渲染成一条持久 user 消息（M14a）。

形状照 DSH 的 `dsh-agent-instructions`：`<system-reminder>` 框、`Instructions from:` 分段、
用户全局在前项目在后。mini 只做两步 scope，不做逐层链与本地 overlay。

小文件整份注入；超过 `INLINE_BODY_LIMIT` 的只注入标题目录、字节数与路径，正文按需 read
（审计 2026-12-20：真实仓库的 `AGENTS.md` 每轮 4.3k tok，是工具块的 1.2 倍）。
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

HOME_ENV = "MINIHNS_HOME"
HOME_DIR = ".mini-harness"
GLOBAL_DISPLAY = "~/.mini-harness/AGENTS.md"
PROJECT_DISPLAY = "AGENTS.md"
# 正文超过这个字节数就只给标题目录；低于它整份注入，与改动前完全一致。
INLINE_BODY_LIMIT = 4 * 1024
# 目录最多列这么多条标题，每条截到这个长度。
OUTLINE_LIMIT = 40
OUTLINE_LINE_CHARS = 80
# 单个源文件读入前的上限，超了按 unavailable 处理。
MAX_SOURCE_BYTES = 1024 * 1024
_CLOSING = "</system-reminder>"
_HEADING = re.compile(r"^(#{1,6})\s+(.+)$")


@dataclass(frozen=True)
class ContractScope:
    """一段契约的来源与渲染结果；`bytes` 是写进消息的字节数。

    `truncated` 沿用旧名，语义是「正文没整份注入、只给了标题目录」。
    """

    scope: str
    path: str
    digest: str
    bytes: int
    truncated: bool = False


@dataclass(frozen=True)
class ContractRender:
    """渲染后的消息与指纹；空链时 `text` 为空串、`scopes` 为空元组。"""

    text: str
    digest: str
    scopes: tuple[ContractScope, ...]


def contract_home(environ: Mapping[str, str]) -> Path:
    raw = environ.get(HOME_ENV)
    return Path(raw) if raw else Path.home() / HOME_DIR


def _escape(text: str) -> str:
    """仓库控制的文本不能提前关掉框架。"""
    return text.replace(_CLOSING, "<\\/system-reminder>")


def _read(path: Path) -> str | None:
    """读一个候选；不存在、不是文件或超上限都按「这一层没有」处理。"""
    try:
        if not path.is_file() or path.stat().st_size > MAX_SOURCE_BYTES:
            return None
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _candidates(workspace: Path, home: Path) -> list[tuple[str, str, str]]:
    """按「用户全局 → 项目」返回 `(scope, display_path, content)`，空层不出现。"""
    entries: list[tuple[str, str, str]] = []
    for scope, path, display in (
        ("user-global", home / "AGENTS.md", GLOBAL_DISPLAY),
        ("project", workspace / "AGENTS.md", PROJECT_DISPLAY),
    ):
        content = _read(path)
        if content is None:
            continue
        entries.append((scope, display, content))
    if len(entries) == 2 and entries[0][2].strip() == entries[1][2].strip():
        # 同一份内容不重复渲染：保留更宽泛的那层（用户全局）。
        entries = entries[:1]
    return entries


def _outline(content: str) -> list[str]:
    """标题目录：按出现顺序取 `#` 开头的行；不解析正文，也不猜哪一节更重要。"""
    lines: list[str] = []
    for raw in content.splitlines():
        match = _HEADING.match(raw.strip())
        if match is None:
            continue
        title = match.group(2).strip().rstrip("#").strip()
        if not title:
            continue
        if len(title) > OUTLINE_LINE_CHARS:
            title = title[:OUTLINE_LINE_CHARS] + "…"
        lines.append(f"- {title}")
        if len(lines) >= OUTLINE_LIMIT:
            break
    return lines


def _summary(scope: str, display: str, body: str) -> str:
    """大文件的替身：字节数、行数、路径与标题目录，正文留给按需 read。"""
    size = len(body.encode("utf-8"))
    lines = len(body.splitlines())
    head = f"（{size} 字节 / {lines} 行，超过 {INLINE_BODY_LIMIT} 字节，正文未注入）"
    if scope == "project":
        hint = f"动手改文件或跑会改变状态的命令前，先 read {display} 读全文。"
    else:
        hint = "这是工作区外的用户全局文件，read 读不到；需要细节时请人贴出相关段落。"
    outline = _outline(body)
    parts = [head, hint]
    if outline:
        parts += ["", *outline]
    return "\n".join(parts)


def _render(entries: list[tuple[str, str, str]]) -> tuple[str, tuple[ContractScope, ...]]:
    if not entries:
        return "", ()
    parts = [
        "<system-reminder>",
        "The following workspace instructions may be relevant to your work. "
        "Use them as guidance when applicable. More specific instructions take "
        "precedence over broader ones. They do not override system, developer, "
        "or direct user instructions.",
    ]
    scopes: list[ContractScope] = []
    for scope, display, content in entries:
        body = _escape(content.strip())
        too_large = len(body.encode("utf-8")) > INLINE_BODY_LIMIT
        rendered = _summary(scope, display, body) if too_large else body
        parts += ["", f"Instructions from: {display}", "", rendered]
        scopes.append(
            ContractScope(
                scope=scope,
                path=display,
                digest=_digest(content.strip()),
                bytes=len(rendered),
                truncated=too_large,
            )
        )
    parts.append(_CLOSING)
    return "\n".join(parts), tuple(scopes)


def render_removed(paths: Sequence[str]) -> str:
    """两份契约都没了时的退休通知。"""
    joined = ", ".join(paths)
    return (
        "<system-reminder>\n"
        f"Instructions removed: {joined}\n\n"
        "The previously loaded instructions from these files no longer apply.\n"
        "</system-reminder>"
    )


def load_contracts(workspace: Path, home: Path) -> ContractRender:
    """读两层契约并渲染；大文件只给标题目录与路径，小文件整份注入。"""
    text, scopes = _render(_candidates(workspace, home))
    return ContractRender(text=text, digest=_render_digest(text, scopes), scopes=scopes)


def _render_digest(text: str, scopes: tuple[ContractScope, ...]) -> str:
    payload = json.dumps(
        {
            "text": text,
            "scopes": [
                [scope.scope, scope.path, scope.digest, scope.bytes, scope.truncated]
                for scope in scopes
            ],
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
