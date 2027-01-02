#!/usr/bin/env python3
"""校验 sidecar/schedule-adapter/vendor/core 副本相对冻结基线的漂移。

判据只有一条：SOURCE.md 清单登记的每个文件，未声明补丁时 sha256 必须等于清单值。
清单是唯一真源——脚本不读源仓（schedule-workbench）本地路径、不联网取 690eed0，
因此在任何机器上都能复核同一份副本；补丁 P1–P2 / P8 落地后按「已声明补丁」另判：
已登记补丁的文件内容必须等于清单登记的补丁后 sha256（不只是与源不同），否则判漂移。

用法：python3 scripts/check-vendored-core-drift.py [--manifest PATH] [--root PATH] [--json]
退出码：0 通过（允许已声明补丁）；1 有漂移（DRIFT / MISSING / EXTRA / PATCH_UNKNOWN）；2 清单或用法错。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = ROOT / "sidecar" / "schedule-adapter" / "vendor" / "SOURCE.md"
VENDOR_PREFIXES = (
    "sidecar/schedule-adapter/vendor/core/",
    "sidecar/schedule-adapter/vendor/tests/core/",
)

MANIFEST_SECTION = "文件清单"
PATCH_SECTION = "已声明补丁"

HEADING_RE = re.compile(r"^##\s+(.*\S)\s*$")
BACKTICK_RE = re.compile(r"`([^`]+)`")
SHA256_RE = re.compile(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")

# 构建/依赖产物不进版本库（.gitignore 已忽略 dist/），不参与漂移判定，只计数。
IGNORED_DIRS = {"node_modules", "dist"}
IGNORED_SUFFIXES = (".tsbuildinfo",)

OK = "OK"
PATCHED = "PATCHED"
DRIFT = "DRIFT"
MISSING = "MISSING"
EXTRA = "EXTRA"
PATCH_UNKNOWN = "PATCH_UNKNOWN"


@dataclass(frozen=True)
class Entry:
    target: str
    source: str
    sha256: str


@dataclass(frozen=True)
class Patch:
    patch_id: str
    target: str
    patched_sha256: str


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def split_cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def parse_manifest(path: Path) -> tuple[list[Entry], list[Patch], list[str]]:
    """返回（清单项、已声明补丁、清单错误）。清单错误会让脚本以退出码 2 结束。"""
    entries: list[Entry] = []
    patches: list[Patch] = []
    errors: list[str] = []
    section = ""

    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        heading = HEADING_RE.match(line)
        if heading:
            section = heading.group(1)
            continue
        if not line.startswith("|"):
            continue

        tokens = BACKTICK_RE.findall(line)
        cells = split_cells(line)
        in_manifest = MANIFEST_SECTION in section
        in_patch = PATCH_SECTION in section
        if not (in_manifest or in_patch):
            continue

        if in_manifest:
            digest = SHA256_RE.search(line)
            if digest is None or len(tokens) < 2:
                continue  # 表头或分隔行
            target, source = tokens[0], tokens[1]
            if not target.startswith(VENDOR_PREFIXES):
                errors.append(f"{path}:{lineno} 目标越出副本目录：{target}")
                continue
            entries.append(Entry(target=target, source=source, sha256=digest.group(0)))
            continue

        targets = [token for token in tokens if token.startswith(VENDOR_PREFIXES)]
        if not targets:
            continue  # 表头或说明行
        patch_id = cells[0].strip("` ") if cells else "?"
        digest = SHA256_RE.search(line)
        if digest is None:
            errors.append(f"{path}:{lineno} 已声明补丁缺补丁后 sha256：{targets[0]}")
            continue
        patches.append(Patch(patch_id=patch_id or "?", target=targets[0], patched_sha256=digest.group(0)))

    seen: set[str] = set()
    for entry in entries:
        if entry.target in seen:
            errors.append(f"清单重复登记：{entry.target}")
        seen.add(entry.target)
    if not entries:
        errors.append(f"{path} 没有解析到任何清单行（需要 `## {MANIFEST_SECTION}` 表格）")

    return entries, patches, errors


def collect_vendor_files(root: Path) -> tuple[list[str], list[str]]:
    """返回（参与判定的文件、未参与判定的构建/依赖产物），路径为相对仓库根的 posix。"""
    tracked: list[str] = []
    skipped: list[str] = []
    for prefix in VENDOR_PREFIXES:
        vendor_root = root / prefix
        if not vendor_root.is_dir():
            continue
        for path in sorted(vendor_root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if IGNORED_DIRS & set(path.relative_to(vendor_root).parts) or rel.endswith(IGNORED_SUFFIXES):
                skipped.append(rel)
                continue
            tracked.append(rel)
    return tracked, skipped


def check(root: Path, manifest: Path) -> tuple[list[dict[str, str]], list[str], list[str]]:
    entries, patches, errors = parse_manifest(manifest)
    if errors:
        return [], [], errors

    declared = {patch.target: patch for patch in patches}
    known = {entry.target for entry in entries}
    results: list[dict[str, str]] = []
    violations: list[str] = []

    for entry in entries:
        path = root / entry.target
        if not path.is_file():
            results.append({"status": MISSING, "target": entry.target, "expected": entry.sha256, "actual": ""})
            violations.append(f"MISSING  {entry.target}（清单登记但文件不存在）")
            continue
        actual = sha256_of(path)
        if actual == entry.sha256:
            results.append({"status": OK, "target": entry.target, "expected": entry.sha256, "actual": actual})
            continue
        patch = declared.get(entry.target)
        if patch is not None:
            if actual != patch.patched_sha256:
                results.append(
                    {
                        "status": DRIFT,
                        "target": entry.target,
                        "expected": patch.patched_sha256,
                        "actual": actual,
                    }
                )
                violations.append(
                    f"DRIFT    {entry.target} 补丁 {patch.patch_id} 后内容期望 {patch.patched_sha256} 实得 {actual}"
                )
                continue
            results.append(
                {
                    "status": PATCHED,
                    "target": entry.target,
                    "expected": entry.sha256,
                    "actual": actual,
                    "patch": patch.patch_id,
                }
            )
            continue
        results.append({"status": DRIFT, "target": entry.target, "expected": entry.sha256, "actual": actual})
        violations.append(f"DRIFT    {entry.target} 期望 {entry.sha256} 实得 {actual}")

    for target, patch in sorted(declared.items()):
        if target not in known:
            results.append(
                {
                    "status": PATCH_UNKNOWN,
                    "target": target,
                    "expected": "",
                    "actual": "",
                    "patch": patch.patch_id,
                }
            )
            violations.append(f"PATCH_UNKNOWN {target}（补丁 {patch.patch_id} 登记了清单外文件）")

    present, skipped = collect_vendor_files(root)
    for rel in present:
        if rel in known:
            continue
        results.append({"status": EXTRA, "target": rel, "expected": "", "actual": sha256_of(root / rel)})
        violations.append(f"EXTRA    {rel}（副本目录里清单未登记的文件）")

    return results, violations, []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验 vendored core 副本相对 SOURCE.md 清单的漂移")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="来源清单路径（默认 sidecar/.../SOURCE.md）")
    parser.add_argument("--root", type=Path, default=ROOT, help="仓库根（默认脚本所在仓库）")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    root = args.root.resolve()
    manifest = args.manifest if args.manifest.is_absolute() else root / args.manifest
    if not manifest.is_file():
        print(f"清单不存在：{manifest}", file=sys.stderr)
        return 2

    results, violations, errors = check(root, manifest)
    if errors:
        for message in errors:
            print(message, file=sys.stderr)
        return 2

    counts: dict[str, int] = {}
    for item in results:
        counts[item["status"]] = counts.get(item["status"], 0) + 1

    if args.json:
        print(
            json.dumps(
                {
                    "manifest": str(manifest),
                    "root": str(root),
                    "ok": not violations,
                    "counts": counts,
                    "results": results,
                    "violations": violations,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for item in results:
            status = item["status"]
            suffix = f"（补丁 {item['patch']}）" if status == PATCHED else ""
            print(f"{status:<13}{item['target']}  {item['actual'][:12] or '-'}{suffix}")
        summary = " / ".join(f"{name} {counts.get(name, 0)}" for name in (OK, PATCHED, DRIFT, MISSING, EXTRA, PATCH_UNKNOWN))
        print(f"共 {len(results)} 项：{summary}")
        if violations:
            print("漂移：", file=sys.stderr)
            for message in violations:
                print(f"  {message}", file=sys.stderr)

    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
