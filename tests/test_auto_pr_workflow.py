"""auto-pr workflow 的 base 映射兜底用例。"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "auto-pr.yml"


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


@pytest.mark.skipif(
    sys.platform == "win32" or shutil.which("bash") is None or shutil.which("jq") is None,
    reason="auto-pr 只在 ubuntu 运行；需要 POSIX bash 与 jq",
)
@pytest.mark.parametrize("content", ["", "  \n\t\n"])
def test_auto_pr_empty_mapping_falls_back_to_main(tmp_path: Path, content: str) -> None:
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github" / "auto-pr-bases.json").write_text(content, encoding="utf-8")
    result = subprocess.run(
        ["bash", "-c", _base_resolution_script()],
        cwd=tmp_path,
        env={**os.environ, "BRANCH": "change/foo"},
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout.strip() == "main"
