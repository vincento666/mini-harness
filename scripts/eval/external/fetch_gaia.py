"""Fetch six locally-solvable GAIA validation tasks and generate eval tasks."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import string
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

EVAL_DIR = Path(__file__).resolve().parents[1]
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

from external import common  # noqa: E402

BENCHMARK = "gaia-validation"
SOURCE = "https://huggingface.co/datasets/gaia-benchmark/GAIA"
REVISION = "682dd723ee1e1697e00360edccf2366dc8418dd9"
SPLIT = "validation"
LICENSE = "GAIA dataset terms: gated; do not reshare validation or test sets"
MANIFEST_PATH = Path(__file__).resolve().parent / "manifests" / "gaia.json"
TEMPLATE_ROOT = Path(__file__).resolve().parent / "templates"

SELECTED = [
    "f918266a-b3e0-4914-865d-4faa564f1aef",
    "389793a7-ca17-4e82-81cb-2b3a2391b4b9",
    "7cc4acfa-63fd-4acc-a1a1-e8e529e0a97f",
    "076c8171-9b3b-49b9-a477-244d2a532826",
    "9b54f9d9-35ee-4a14-b62f-d130ea00317f",
    "9e1fc53b-46ff-49a1-9d05-9e6faac34cc5",
]

ORACLE_REASON = "GAIA publishes no reference solver for this task; correctness uses the official answer normalization."


def normalize_answer(answer: str) -> str:
    no_spaces = re.sub(r"\s", "", answer)
    return no_spaces.lower().translate(str.maketrans("", "", string.punctuation))


def fetch_rows(token: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        query = urllib.parse.urlencode(
            {
                "dataset": "gaia-benchmark/GAIA",
                "config": "2023_all",
                "split": SPLIT,
                "offset": offset,
                "length": 100,
            }
        )
        request = urllib.request.Request(
            f"https://datasets-server.huggingface.co/rows?{query}",
            headers={"Authorization": f"Bearer {token}", "User-Agent": "mini-harness-eval/1"},
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            batch = json.loads(response.read())
        page = batch.get("rows", [])
        rows.extend(item["row"] for item in page)
        if len(page) < 100:
            break
        offset += 100
    return rows


def attachment_url(file_path: str) -> str:
    return f"{SOURCE}/resolve/{REVISION}/{file_path}"


def download(url: str, destination: Path, token: str) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {token}", "User-Agent": "mini-harness-eval/1"},
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        destination.write_bytes(response.read())


def write_gaia_task(
    task_dir: Path,
    *,
    task_id: str,
    question: str,
    answer: str,
    level: str,
    attachment: Path | None,
    template_root: Path,
) -> None:
    workspace = task_dir / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    tail = ""
    if attachment is not None:
        shutil.copy2(attachment, workspace / attachment.name)
        tail = f"\nThe attached file `{attachment.name}` is in the working directory.\n"
    (task_dir / "prompt.md").write_text(
        f"# Task\n\n{question}\n{tail}\n"
        "When you are done, write only the final answer to `answer.txt` in the working "
        "directory (one line, no explanation).\n",
        encoding="utf-8",
    )
    shutil.copy2(template_root / "gaia_check.py", task_dir / "check.py")
    (task_dir / "meta.json").write_text(
        json.dumps(
            {
                "split": "held-in",
                "version": 1,
                "run_args": ["--max-steps=24"],
                "oracle": "absent",
                "oracle_reason": ORACLE_REASON,
                "source": {
                    "benchmark": BENCHMARK,
                    "url": SOURCE,
                    "revision": REVISION,
                    "split": SPLIT,
                    "license": LICENSE,
                    "level": level,
                    "task_id": task_id,
                },
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (task_dir / "expected.json").write_text(
        json.dumps({"answer": answer}, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def generate(
    rows: list[dict[str, Any]],
    sources_root: Path,
    out_root: Path,
    manifest: dict[str, Any],
) -> list[dict[str, Any]]:
    by_id = {row["task_id"]: row for row in rows}
    known_tasks = {entry["id"]: entry for entry in manifest.get("tasks", [])}
    known_files = {entry["path"]: entry for entry in manifest.get("files", [])}
    entries: list[dict[str, Any]] = []
    for task_id in SELECTED:
        row = by_id.get(task_id)
        if row is None:
            raise common.ManifestError(f"task {task_id} is missing from the validation split")
        question = row["Question"]
        answer = row["Final answer"]
        question_sha = common.sha256_text(question)
        answer_sha = common.sha256_text(normalize_answer(answer))
        known = known_tasks.get(task_id)
        if known is not None:
            if known["question_sha256"] != question_sha:
                raise common.ManifestError(f"{task_id}: question differs from manifest")
            if known["answer_sha256"] != answer_sha:
                raise common.ManifestError(f"{task_id}: answer differs from manifest")
        attachment: Path | None = None
        file_path = row.get("file_path") or ""
        if file_path:
            attachment = sources_root / file_path
            expected = known_files.get(file_path)
            if expected is not None and common.sha256_file(attachment) != expected["sha256"]:
                raise common.ManifestError(f"{task_id}: attachment differs from manifest")
        write_gaia_task(
            out_root / task_id,
            task_id=task_id,
            question=question,
            answer=answer,
            level=row["Level"],
            attachment=attachment,
            template_root=TEMPLATE_ROOT,
        )
        entries.append(
            {
                "id": task_id,
                "level": row["Level"],
                "file_path": file_path,
                "question_sha256": question_sha,
                "answer_sha256": answer_sha,
            }
        )
    return entries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-manifest", action="store_true", help="rewrite the committed manifest")
    parser.add_argument("--cache-root", type=Path, default=None)
    args = parser.parse_args(argv)

    token = os.environ.get("HF_TOKEN")
    if not token:
        print("HF_TOKEN is required to read the gated GAIA dataset", file=sys.stderr)
        return 2
    cache = args.cache_root or common.cache_root()
    sources_root = cache / "sources" / "gaia"
    out_root = cache / "generated" / BENCHMARK
    rows = fetch_rows(token)

    if not args.write_manifest:
        manifest = common.load_manifest(MANIFEST_PATH)
        if manifest.get("revision") != REVISION:
            raise common.ManifestError("manifest revision does not match adapter revision")
        if manifest.get("rows") != len(rows):
            raise common.ManifestError("validation row count differs from manifest")
        for entry in manifest.get("files", []):
            path = sources_root / entry["path"]
            if not path.is_file():
                download(attachment_url(entry["path"]), path, token)
        common.verify_files(manifest.get("files", []), sources_root)
    else:
        manifest = {"files": []}
        for task_id in SELECTED:
            row = next(item for item in rows if item["task_id"] == task_id)
            file_path = row.get("file_path") or ""
            if not file_path:
                continue
            path = sources_root / file_path
            if not path.is_file():
                download(attachment_url(file_path), path, token)
            manifest["files"].append(
                {"path": file_path, "sha256": common.sha256_file(path)}
            )
        manifest["tasks"] = []

    entries = generate(rows, sources_root, out_root, manifest)
    payload = {
        "benchmark": BENCHMARK,
        "source": SOURCE,
        "revision": REVISION,
        "split": SPLIT,
        "license": LICENSE,
        "rows": len(rows),
        "files": manifest.get("files", []),
        "tasks": entries,
    }
    if args.write_manifest:
        common.write_manifest(MANIFEST_PATH, payload)
    print(f"generated {len(entries)} tasks in {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
