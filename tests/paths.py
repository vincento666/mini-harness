"""seam ③④⑤⑥ 共用的 fixture 仓库路径常量、复制 helper 与文件系统探测 helper。

fixture 仓库只读：测试只复制不修改。
`REPO_ROOT` 与 `PYPROJECT_TOML` 是给 seam ⑥ 的子进程用的：CLI 测试的 cwd 在仓库外，
coverage 的配置与 partial 数据文件都要显式指回仓库根（见 `tests/cli_blackbox.py`）。
"""

from __future__ import annotations

import shutil
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
PYPROJECT_TOML = REPO_ROOT / "pyproject.toml"
FIXTURES_DIR = TESTS_DIR / "fixtures"
SCENARIOS_DIR = FIXTURES_DIR / "scenarios"
COMPACTION_SCENARIO = SCENARIOS_DIR / "compaction" / "turns.json"
HELLO_SCENARIO = SCENARIOS_DIR / "hello" / "turns.json"
TOOL_THEN_DONE_SCENARIO = SCENARIOS_DIR / "tool_then_done" / "turns.json"
TOOL_THEN_EXHAUST_SCENARIO = SCENARIOS_DIR / "tool_then_exhaust" / "turns.json"
UNKNOWN_TOOL_SCENARIO = SCENARIOS_DIR / "unknown_tool" / "turns.json"
READ_THEN_WRITE_SCENARIO = SCENARIOS_DIR / "read_then_write" / "turns.json"
EDIT_FIVE_MD_SCENARIO = SCENARIOS_DIR / "edit_five_md" / "turns.json"
WRITE_OUTSIDE_SCENARIO = SCENARIOS_DIR / "write_outside" / "turns.json"
FIXTURE_REPO_DIR = FIXTURES_DIR / "repo"


def copy_repo_to(destination: Path) -> Path:
    """把只读 fixture 仓库整份复制到 destination，返回复制后的根目录。

    跳过 `__pycache__`：显式跑过 fixture 仓库的 pytest 会在它里面留下它，那不是仓库内容。
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        FIXTURE_REPO_DIR,
        destination,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    return destination


def case_sensitive(directory: Path) -> bool:
    """这份文件系统在这个目录里是否区分大小写——实测，不按平台名猜。

    写两份只在大小写上不同的文件，再各读一遍：读回的都是自己写的内容才说明两个条目同时存在。
    折叠大小写的卷（NTFS 默认目录、APFS 默认卷）上第二次写会覆盖第一次，读回的都是后写的。
    探测文件用完即删，调用方拿到的目录不留痕迹。
    """
    lower = directory / "case-probe.md"
    upper = directory / "CASE-PROBE.MD"
    try:
        lower.write_text("lower\n", encoding="utf-8")
        upper.write_text("upper\n", encoding="utf-8")
        return (
            lower.read_text(encoding="utf-8") == "lower\n"
            and upper.read_text(encoding="utf-8") == "upper\n"
        )
    finally:
        lower.unlink(missing_ok=True)
        upper.unlink(missing_ok=True)


__all__ = [
    "COMPACTION_SCENARIO",
    "EDIT_FIVE_MD_SCENARIO",
    "FIXTURES_DIR",
    "FIXTURE_REPO_DIR",
    "HELLO_SCENARIO",
    "PYPROJECT_TOML",
    "READ_THEN_WRITE_SCENARIO",
    "REPO_ROOT",
    "SCENARIOS_DIR",
    "TESTS_DIR",
    "TOOL_THEN_DONE_SCENARIO",
    "TOOL_THEN_EXHAUST_SCENARIO",
    "UNKNOWN_TOOL_SCENARIO",
    "WRITE_OUTSIDE_SCENARIO",
    "case_sensitive",
    "copy_repo_to",
]
