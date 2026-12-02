"""Fetch the pinned tau-bench retail data and generate single-turn eval tasks."""

from __future__ import annotations

import argparse
import copy
import importlib
import json
import shutil
import sys
import types as pytypes
import urllib.request
from pathlib import Path
from typing import Any

EVAL_DIR = Path(__file__).resolve().parents[1]
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

from external import common  # noqa: E402

BENCHMARK = "tau-bench-retail"
SOURCE = "https://github.com/sierra-research/tau-bench"
REVISION = "59a200c6d575d595120f1cb70fea53cef0632f6b"
SPLIT = "test"
LICENSE = "MIT"
MANIFEST_PATH = Path(__file__).resolve().parent / "manifests" / "tau_bench.json"
TEMPLATE_ROOT = Path(__file__).resolve().parent / "templates"

SELECTED = [17, 61, 73, 75, 86, 88]

TOOL_NAMES = [
    "calculate",
    "cancel_pending_order",
    "exchange_delivered_order_items",
    "find_user_id_by_email",
    "find_user_id_by_name_zip",
    "get_order_details",
    "get_product_details",
    "get_user_details",
    "list_all_product_types",
    "modify_pending_order_address",
    "modify_pending_order_items",
    "modify_pending_order_payment",
    "modify_user_address",
    "return_delivered_order_items",
    "think",
    "transfer_to_human_agents",
]

SOURCE_PATHS = [
    "tau_bench/__init__.py",
    "tau_bench/types.py",
    "tau_bench/envs/__init__.py",
    "tau_bench/envs/tool.py",
    "tau_bench/envs/retail/__init__.py",
    "tau_bench/envs/retail/tasks_test.py",
    "tau_bench/envs/retail/wiki.md",
    "tau_bench/envs/retail/data/__init__.py",
    "tau_bench/envs/retail/data/orders.json",
    "tau_bench/envs/retail/data/products.json",
    "tau_bench/envs/retail/data/users.json",
    "tau_bench/envs/retail/tools/__init__.py",
    *[f"tau_bench/envs/retail/tools/{name}.py" for name in TOOL_NAMES],
]


def raw_url(path: str) -> str:
    return f"https://raw.githubusercontent.com/sierra-research/tau-bench/{REVISION}/{path}"


def download(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "mini-harness-eval/1"})
    with urllib.request.urlopen(request, timeout=120) as response:
        destination.write_bytes(response.read())


def fetch_sources(root: Path) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    for path in SOURCE_PATHS:
        destination = root / path
        if not destination.is_file():
            download(raw_url(path), destination)
        entries.append(
            {
                "path": path,
                "url": raw_url(path),
                "sha256": common.sha256_file(destination),
            }
        )
    return entries


def _stub_packages(root: Path) -> None:
    for name, relative in (
        ("tau_bench", "tau_bench"),
        ("tau_bench.envs", "tau_bench/envs"),
        ("tau_bench.envs.retail", "tau_bench/envs/retail"),
    ):
        module = sys.modules.get(name) or pytypes.ModuleType(name)
        module.__path__ = [str(root / relative)]  # type: ignore[attr-defined]
        sys.modules[name] = module


def load_tasks(sources_root: Path) -> list[Any]:
    sys.path.insert(0, str(sources_root))
    _stub_packages(sources_root)
    module = importlib.import_module("tau_bench.envs.retail.tasks_test")
    return list(module.TASKS_TEST)


def load_tools(sources_root: Path) -> dict[str, Any]:
    sys.path.insert(0, str(sources_root))
    _stub_packages(sources_root)
    module = importlib.import_module("tau_bench.envs.retail.tools")
    return {tool.get_info()["function"]["name"]: tool for tool in module.ALL_TOOLS}


def load_db(sources_root: Path) -> dict[str, Any]:
    data_dir = sources_root / "tau_bench" / "envs" / "retail" / "data"
    return {
        "orders": json.loads((data_dir / "orders.json").read_text(encoding="utf-8")),
        "products": json.loads((data_dir / "products.json").read_text(encoding="utf-8")),
        "users": json.loads((data_dir / "users.json").read_text(encoding="utf-8")),
    }


def gold_db(tasks: list[Any], tools: dict[str, Any], initial: dict[str, Any], index: int) -> dict[str, Any]:
    data = copy.deepcopy(initial)
    for action in tasks[index].actions:
        tool = tools.get(action.name)
        if tool is not None:
            tool.invoke(data=data, **action.kwargs)
    return data


def write_tau_task(
    task_dir: Path,
    *,
    instruction: str,
    initial_db: dict[str, Any],
    expected_db_sha256: str,
    policy_text: str,
    vendored_root: Path,
    template_root: Path,
    expected_db: dict[str, Any] | None = None,
) -> None:
    workspace = task_dir / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    (task_dir / "prompt.md").write_text(
        "# Task\n\n"
        f"{instruction}\n\n"
        "The database starts in `db.json`; `policy.md` is the retail policy. "
        "Change the database only by running `python db.py <tool_name> '<json args>'` "
        "(`python db.py --list` shows the tools). Do not edit `db.json` directly. "
        "This is a single-turn automated evaluation with no human to answer follow-ups: "
        "the customer has already reviewed and confirmed the actions implied by the request. "
        "Do not ask for confirmation; carry out the needed database changes now, then stop.\n",
        encoding="utf-8",
    )
    (workspace / "request.md").write_text(instruction + "\n", encoding="utf-8")
    (workspace / "policy.md").write_text(policy_text, encoding="utf-8")
    (workspace / "db.json").write_text(
        json.dumps(initial_db, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    vendored = workspace / "tau_bench"
    (vendored / "envs" / "retail").mkdir(parents=True, exist_ok=True)
    shutil.copy2(vendored_root / "tau_bench/envs/tool.py", vendored / "envs" / "tool.py")
    shutil.copytree(
        vendored_root / "tau_bench/envs/retail/tools",
        vendored / "envs" / "retail" / "tools",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    for package in ("", "envs", "envs/retail"):
        (vendored / package / "__init__.py").write_text("", encoding="utf-8")
    shutil.copy2(template_root / "db.py", workspace / "db.py")
    shutil.copy2(template_root / "tau_check.py", task_dir / "check.py")
    (task_dir / "meta.json").write_text(
        json.dumps(
            {
                "split": "held-in",
                "version": 1,
                "run_args": ["--max-steps=16"],
                "source": {
                    "benchmark": BENCHMARK,
                    "url": SOURCE,
                    "revision": REVISION,
                    "split": SPLIT,
                    "license": LICENSE,
                },
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (task_dir / "expected.json").write_text(
        json.dumps({"db_sha256": expected_db_sha256}, indent=2) + "\n", encoding="utf-8"
    )
    if expected_db is not None:
        (task_dir / "expected_db.json").write_text(
            json.dumps(expected_db, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (task_dir / "oracle").mkdir(exist_ok=True)
        (task_dir / "oracle" / "solve.py").write_text(
            "import shutil\nfrom pathlib import Path\n\n"
            'source = Path(__file__).resolve().parents[1] / "expected_db.json"\n'
            'shutil.copyfile(source, Path.cwd() / "db.json")\n',
            encoding="utf-8",
        )


def generate(sources_root: Path, out_root: Path, manifest: dict[str, Any]) -> list[dict[str, Any]]:
    tasks = load_tasks(sources_root)
    tools = load_tools(sources_root)
    initial = load_db(sources_root)
    policy = (sources_root / "tau_bench/envs/retail/wiki.md").read_text(encoding="utf-8")
    expected_by_id = {entry["id"]: entry for entry in manifest.get("tasks", [])}
    entries: list[dict[str, Any]] = []
    for index in SELECTED:
        task = tasks[index]
        expected_db = gold_db(tasks, tools, initial, index)
        expected = common.consistent_hash(common.to_hashable(expected_db))
        initial_hash = common.consistent_hash(common.to_hashable(initial))
        if expected == initial_hash:
            raise RuntimeError(f"task {index}: gold actions do not change the database")
        task_id = f"tau-retail-{index:03d}"
        known = expected_by_id.get(task_id)
        if known is not None:
            if known["expected_db_sha256"] != expected:
                raise common.ManifestError(f"{task_id}: gold DB hash differs from manifest")
            if known["instruction_sha256"] != common.sha256_text(task.instruction):
                raise common.ManifestError(f"{task_id}: instruction differs from manifest")
        write_tau_task(
            out_root / task_id,
            instruction=task.instruction,
            initial_db=initial,
            expected_db_sha256=expected,
            policy_text=policy,
            vendored_root=sources_root,
            template_root=TEMPLATE_ROOT,
            expected_db=expected_db,
        )
        entries.append(
            {
                "id": task_id,
                "source_index": index,
                "instruction_sha256": common.sha256_text(task.instruction),
                "expected_db_sha256": expected,
            }
        )
    return entries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-manifest", action="store_true", help="rewrite the committed manifest")
    parser.add_argument("--cache-root", type=Path, default=None)
    args = parser.parse_args(argv)

    cache = args.cache_root or common.cache_root()
    sources_root = cache / "sources" / "tau-bench"
    out_root = cache / "generated" / BENCHMARK
    files = fetch_sources(sources_root)

    manifest = common.load_manifest(MANIFEST_PATH) if MANIFEST_PATH.is_file() else None
    if manifest is not None and not args.write_manifest:
        common.verify_files(manifest["files"], sources_root)
        if manifest.get("revision") != REVISION:
            raise common.ManifestError("manifest revision does not match adapter revision")
    elif manifest is None and not args.write_manifest:
        raise common.ManifestError(f"missing manifest: {MANIFEST_PATH}")

    base = {
        "benchmark": BENCHMARK,
        "source": SOURCE,
        "revision": REVISION,
        "split": SPLIT,
        "license": LICENSE,
        "files": files,
        "tasks": (manifest or {}).get("tasks", []),
    }
    entries = generate(sources_root, out_root, base)
    base["tasks"] = entries
    if args.write_manifest or manifest is None:
        common.write_manifest(MANIFEST_PATH, base)
    print(f"generated {len(entries)} tasks in {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
