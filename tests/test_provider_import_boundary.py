"""seam ⑤：provider 的依赖方向——只允许 events 与 contracts（`scripts/check-import-boundaries.py`）。

判据钉的是「值」不是「形状」：provider 包里任何一条指向 `mini_harness.attachments`（或 events /
contracts / provider 之外的顶层模块）的 import 都必须被拦下；同时门禁脚本本身必须还能拦下回潮，
不能靠改规则变绿。
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_PROVIDER_DIR = _ROOT / "src" / "mini_harness" / "provider"
_GATE = _ROOT / "scripts" / "check-import-boundaries.py"
_ALLOWED = {"events", "contracts", "provider"}


def _imported_top_levels(path: Path, package_parts: tuple[str, ...]) -> set[str]:
    """这个模块 import 的 `mini_harness.<顶层模块>` 集合；相对 import 按包内层级解析。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        modules: list[str] = []
        if isinstance(node, ast.ImportFrom):
            if node.level == 0:
                if node.module == "mini_harness":
                    modules.extend(f"mini_harness.{alias.name}" for alias in node.names)
                elif node.module and node.module.startswith("mini_harness."):
                    modules.append(node.module)
            else:
                base = package_parts[: len(package_parts) - (node.level - 1)]
                if node.module:
                    modules.append(".".join(("mini_harness", *base, node.module)))
                else:
                    modules.extend(
                        ".".join(("mini_harness", *base, alias.name)) for alias in node.names
                    )
        elif isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        for module in modules:
            if module.startswith("mini_harness."):
                found.add(module.split(".")[1])
    return found


def _provider_imports() -> dict[str, set[str]]:
    return {
        str(path.relative_to(_PROVIDER_DIR)): _imported_top_levels(path, ("provider",))
        for path in sorted(_PROVIDER_DIR.rglob("*.py"))
    }


def test_provider_does_not_import_attachments() -> None:
    offenders = {
        name: targets & {"attachments"}
        for name, targets in _provider_imports().items()
        if "attachments" in targets
    }
    assert offenders == {}


def test_provider_only_depends_on_events_and_contracts() -> None:
    outside = {
        name: sorted(targets - _ALLOWED)
        for name, targets in _provider_imports().items()
        if targets - _ALLOWED
    }
    assert outside == {}


def test_the_gate_still_rejects_a_provider_that_imports_attachments(tmp_path: Path) -> None:
    """合成一棵最小树：门禁规则没被改弱，回潮仍会被拦下（退出码 1 + 点名越界边）。"""
    src = tmp_path / "mini_harness"
    (src / "events").mkdir(parents=True)
    (src / "provider").mkdir(parents=True)
    (src / "events" / "__init__.py").write_text("", encoding="utf-8")
    (src / "provider" / "__init__.py").write_text("", encoding="utf-8")
    (src / "contracts.py").write_text("", encoding="utf-8")
    (src / "attachments.py").write_text(
        "def read_from_root(root, attachment_id):\n    return None\n", encoding="utf-8"
    )
    (src / "provider" / "openai_compat.py").write_text(
        "from mini_harness.attachments import read_from_root\n", encoding="utf-8"
    )

    result = subprocess.run(
        [sys.executable, str(_GATE), str(src)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 1
    assert "provider -> attachments" in result.stderr
