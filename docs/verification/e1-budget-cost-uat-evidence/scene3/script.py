import importlib.util
import json
import sys
from pathlib import Path

repo = Path("/Users/vincento/work/develop/mini-harness")
run_py = repo / "scripts/eval/run.py"
spec = importlib.util.spec_from_file_location("eval_run", run_py)
assert spec is not None and spec.loader is not None
mod = importlib.util.module_from_spec(spec)
sys.modules["eval_run"] = mod
spec.loader.exec_module(mod)

src = Path(sys.argv[1])
report = json.loads(src.read_text(encoding="utf-8"))
print("budget before:", json.dumps(report["budget"], ensure_ascii=False))
del report["budget"]["max_concurrency"]
print("budget after :", json.dumps(report["budget"], ensure_ascii=False))
print("budget_problem:", mod.budget_problem(report))
print("BUDGET_KEYS:", mod.BUDGET_KEYS)
