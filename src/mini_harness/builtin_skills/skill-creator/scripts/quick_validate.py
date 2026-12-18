#!/usr/bin/env python3
"""Validate a skill folder with the same rules the host import endpoint uses."""

import sys
from pathlib import Path

from mini_harness.skill_package import check_skill_directory


def validate_skill(skill_path: str | Path) -> tuple[bool, str]:
    """返回 (是否通过, 第一条问题或成功提示)。规则在 `mini_harness.skill_package`。"""
    issues = check_skill_directory(Path(skill_path))
    if issues:
        return False, issues[0].message
    return True, "Skill is valid"


def main() -> int:
    if len(sys.argv) != 2:
        print("用法：uv run python scripts/quick_validate.py <技能目录>")
        return 1
    valid, message = validate_skill(sys.argv[1])
    print(message)
    return 0 if valid else 1


if __name__ == "__main__":
    sys.exit(main())
