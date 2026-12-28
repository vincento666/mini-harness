"""auto-pr workflow 的 base 映射兜底用例。"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "auto-pr.yml"


def _resolve_base(branch: str, mapping_file: Path) -> str:
    """按 auto-pr.yml 的约定解析 base：空/空白/坏 JSON 回落 {}，最长前缀匹配，未命中回落 main。"""
    try:
        raw = mapping_file.read_text(encoding="utf-8")
        parsed = json.loads(raw) if raw.strip() else {}
    except (OSError, json.JSONDecodeError):
        parsed = {}
    mapping = parsed if isinstance(parsed, dict) else {}
    matches = [
        (key, value)
        for key, value in mapping.items()
        if isinstance(key, str)
        and key
        and branch.startswith(key)
        and isinstance(value, str)
        and value
    ]
    if not matches:
        return "main"
    return max(matches, key=lambda item: len(item[0]))[1]


def _base_resolution_script() -> str:
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    start = lines.index("        run: |") + 1
    block: list[str] = []
    for line in lines[start:]:
        if line and not line.startswith("          "):
            break
        block.append(line[10:] if line.startswith("          ") else "")
    script = "\n".join(block)
    return script.split("# 显式更新 base", 1)[0] + '\nprintf "%s\\n" "$BASE"\n'


@pytest.mark.parametrize("content", ["", "  \n\t\n"])
def test_auto_pr_empty_mapping_falls_back_to_main(tmp_path: Path, content: str) -> None:
    mapping_file = tmp_path / ".github" / "auto-pr-bases.json"
    mapping_file.parent.mkdir()
    mapping_file.write_text(content, encoding="utf-8")
    assert _resolve_base("change/foo", mapping_file) == "main"


def test_auto_pr_branch_mapping_resolves_expected_bases() -> None:
    mapping_file = WORKFLOW.parents[1] / "auto-pr-bases.json"
    assert _resolve_base("change/foo", mapping_file) == "exp/agent-team-0.1.5"
    assert _resolve_base("trial/agent-rd", mapping_file) == "main"


@pytest.mark.skipif(
    sys.platform == "win32" or shutil.which("bash") is None or shutil.which("jq") is None,
    reason="需要 POSIX bash 与 jq",
)
@pytest.mark.parametrize("content", ["", "  \n\t\n"])
def test_auto_pr_empty_mapping_shell_falls_back_to_main(tmp_path: Path, content: str) -> None:
    mapping_file = tmp_path / ".github" / "auto-pr-bases.json"
    mapping_file.parent.mkdir()
    mapping_file.write_text(content, encoding="utf-8")
    result = subprocess.run(
        ["bash", "-c", _base_resolution_script()],
        cwd=tmp_path,
        env={**os.environ, "BRANCH": "change/foo"},
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout.strip() == "main"
