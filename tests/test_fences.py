"""seam ②：围栏判定——路径键、工作区边界、档位、两条轴各自独立。"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from mini_harness.loop.settings import ApprovalMode, SandboxLevel
from mini_harness.tools.fences import DispatchContext, judge_fence, path_key
from paths import case_sensitive
from tool_harness import dispatch_context


def _context(
    workspace: Path,
    *,
    sandbox: SandboxLevel = "workspace-write",
    approval: ApprovalMode = "ask",
) -> DispatchContext:
    return dispatch_context(workspace, sandbox=sandbox, approval=approval)


def test_the_same_file_written_two_ways_gets_one_path_key(tmp_path: Path) -> None:
    (tmp_path / "Notes").mkdir()
    (tmp_path / "Notes" / "Plan.MD").write_text("内容\n", encoding="utf-8")

    upper = path_key(tmp_path, "Notes/Plan.MD")
    lower = path_key(tmp_path, "notes/plan.md")

    if (tmp_path / "notes" / "plan.md").exists():
        assert upper == lower, "这份文件系统折叠大小写：换一种写法不能绕过 CAS"
    else:
        assert upper != lower, "大小写敏感的文件系统上它们本来就是两个文件"


def test_two_real_files_differing_only_in_case_get_two_path_keys(tmp_path: Path) -> None:
    """F-B：同目录共存的 `a.md` 与 `A.MD` 是两份真实文件，MUST 是两个键。

    折叠会把它们折进同一格（留哪个由 `iterdir` 顺序决定），于是读一份就能写另一份。
    """
    if not case_sensitive(tmp_path):
        pytest.skip("这份文件系统折叠大小写：两份仅大小写不同的文件无法共存")
    (tmp_path / "a.md").write_text("小写\n", encoding="utf-8")
    (tmp_path / "A.MD").write_text("大写\n", encoding="utf-8")

    lower = path_key(tmp_path, "a.md")
    upper = path_key(tmp_path, "A.MD")

    assert Path(lower).name == "a.md"
    assert Path(upper).name == "A.MD"
    assert lower != upper, "两份真实文件不能折成一个键"


def test_default_ntfs_folds_while_a_case_sensitive_directory_does_not(tmp_path: Path) -> None:
    """判据 5：默认 NTFS 目录照旧折叠（既有保证不退化），`fsutil` 打开的敏感目录是两键。"""
    if os.name != "nt":
        pytest.skip("这条判据要在 Windows 上真跑 fsutil 的目录级大小写敏感")
    (tmp_path / "a.md").write_text("小写\n", encoding="utf-8")
    (tmp_path / "A.MD").write_text("大写\n", encoding="utf-8")
    assert path_key(tmp_path, "a.md") == path_key(tmp_path, "A.MD"), "默认 NTFS 折叠：两种写法同键"

    sensitive = tmp_path / "sensitive"
    sensitive.mkdir()
    made = subprocess.run(
        ["fsutil", "file", "setCaseSensitiveInfo", str(sensitive), "enable"],
        capture_output=True,
        text=True,
    )
    if made.returncode != 0:
        pytest.skip(
            f"这台机器不允许开启目录级大小写敏感：{made.stdout.strip() or made.stderr.strip()}"
        )
    (sensitive / "a.md").write_text("小写\n", encoding="utf-8")
    (sensitive / "A.MD").write_text("大写\n", encoding="utf-8")
    if not case_sensitive(sensitive):
        pytest.skip("fsutil 报成功但探测显示这个目录仍折叠大小写，两键侧无法成立")
    assert path_key(sensitive, "a.md") != path_key(sensitive, "A.MD")


def test_a_fold_that_cannot_be_verified_keeps_the_requested_spelling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """折叠是便利不是权限：复核不出「折过去还是同一个文件」时保留请求写法，绝不放宽判定。

    复现 `_fold_cache` 陈旧的情形（目录列举过一次之后条目被删）：缓存里还留着旧名字。
    复核那一步（`samefile`）给不出结论时退让成「不折」，最坏多一把锁、多要一次读。
    探测点这里直接换成「失败」，好让前置条件在任何文件系统上都成立：要的是复核无结论，
    不能靠 `A.MD` 与 `a.md` 是两个目录项来构造，折叠大小写的卷（APFS）上它们是同一个文件。
    """
    (tmp_path / "A.MD").write_text("大写\n", encoding="utf-8")
    path_key(tmp_path, "A.MD")
    (tmp_path / "A.MD").unlink()
    (tmp_path / "a.md").write_text("小写\n", encoding="utf-8")

    def cannot_verify(left: object, right: object) -> bool:
        raise OSError("这份文件系统上复核不了两个写法是不是同一个文件")

    monkeypatch.setattr(os.path, "samefile", cannot_verify)

    assert Path(path_key(tmp_path, "a.md")).name == "a.md"


def test_dot_dot_path_parts_collapse_into_one_key(tmp_path: Path) -> None:
    assert path_key(tmp_path, "a/../b.md") == path_key(tmp_path, "b.md")


def test_a_symlink_key_resolves_to_its_target(tmp_path: Path) -> None:
    target = tmp_path / "target.md"
    target.write_text("内容\n", encoding="utf-8")
    link = tmp_path / "link.md"
    try:
        os.symlink(target, link)
    except OSError as exc:
        pytest.skip(f"这台机器不允许创建符号链接：{exc}")

    assert path_key(tmp_path, "link.md") == path_key(tmp_path, "target.md")


def test_a_junction_key_resolves_to_its_target_without_privileges(tmp_path: Path) -> None:
    """seam ②：Windows 侧的链接判据用 junction——建它不需要特权。

    上面那条符号链接判据在这台机器上跑不起来（创建符号链接要特权），它在 CI 的 Linux 上真跑；
    两条判据断言同一件事：键解析到目标，不解析到链接本身。
    """
    if os.name != "nt":
        pytest.skip("junction 是 Windows 的形状；POSIX 侧看上面那条符号链接判据")
    target = tmp_path / "nested"
    target.mkdir()
    (target / "a.md").write_text("内容\n", encoding="utf-8")
    link = tmp_path / "via"

    made = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        capture_output=True,
        text=True,
    )
    if made.returncode != 0:
        pytest.skip(f"这台机器不允许创建 junction：{made.stdout.strip() or made.stderr.strip()}")

    assert path_key(tmp_path, "via/a.md") == path_key(tmp_path, "nested/a.md")
    assert path_key(tmp_path, "via/a.md") != path_key(tmp_path, "a.md")


def test_a_write_outside_the_workspace_is_denied(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside.md"

    decision = judge_fence(_context(tmp_path), raw_path=str(outside), mutates=True)

    assert decision.outcome == "DENIED"
    assert decision.code == "OUTSIDE_WORKSPACE"
    assert not outside.exists()


def test_read_like_tools_are_not_bounded_by_the_workspace(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside.md"

    decision = judge_fence(_context(tmp_path), raw_path=str(outside), mutates=False)

    assert decision.outcome == "ALLOWED"


def test_read_only_denies_every_mutating_tool(tmp_path: Path) -> None:
    decision = judge_fence(_context(tmp_path, sandbox="read-only"), raw_path="a.md", mutates=True)

    assert decision.outcome == "DENIED"
    assert decision.code == "SANDBOX_DENIES_WRITE"

    read_only = _context(tmp_path, sandbox="read-only")
    assert judge_fence(read_only, raw_path="a.md", mutates=False).outcome == "ALLOWED"


def test_danger_full_access_lifts_the_workspace_boundary(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside.md"

    decision = judge_fence(
        _context(tmp_path, sandbox="danger-full-access", approval="auto"),
        raw_path=str(outside),
        mutates=True,
    )

    assert decision.outcome == "ALLOWED"


def test_the_two_axes_stay_independent(tmp_path: Path) -> None:
    # 最高档位仍默认问人。
    top_level = judge_fence(
        _context(tmp_path, sandbox="danger-full-access"), raw_path="a.md", mutates=True
    )
    assert top_level.outcome == "NEEDS_APPROVAL"

    # 全自动不放宽档位。
    auto_read_only = judge_fence(
        _context(tmp_path, sandbox="read-only", approval="auto"), raw_path="a.md", mutates=True
    )
    assert auto_read_only.outcome == "DENIED"
    assert auto_read_only.code == "SANDBOX_DENIES_WRITE"
