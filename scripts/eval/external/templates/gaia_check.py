"""Judge a GAIA task with the official answer normalization."""

from __future__ import annotations

import json
import os
import re
import string
import sys
import warnings
from pathlib import Path


def normalize_number_str(number_str: str) -> float:
    for char in ("$", "%", ","):
        number_str = number_str.replace(char, "")
    try:
        return float(number_str)
    except ValueError:
        print(f"String {number_str} cannot be normalized to number str.", file=sys.stderr)
        return float("inf")


def split_string(s: str, char_list: list[str] | None = None) -> list[str]:
    char_list = [",", ";"] if char_list is None else char_list
    return re.split(f"[{''.join(char_list)}]", s)


def normalize_str(input_str: str, remove_punct: bool = True) -> str:
    no_spaces = re.sub(r"\s", "", input_str)
    if remove_punct:
        translator = str.maketrans("", "", string.punctuation)
        return no_spaces.lower().translate(translator)
    return no_spaces.lower()


def is_float(element: object) -> bool:
    try:
        float(element)  # type: ignore[arg-type]
        return True
    except (TypeError, ValueError):
        return False


def question_scorer(model_answer: str | None, ground_truth: str) -> bool:
    if model_answer is None:
        model_answer = "None"
    if is_float(ground_truth):
        return normalize_number_str(model_answer) == float(ground_truth)
    if any(char in ground_truth for char in [",", ";"]):
        gt_elems = split_string(ground_truth)
        ma_elems = split_string(model_answer)
        if len(gt_elems) != len(ma_elems):
            warnings.warn("Answer lists have different lengths, returning False.", UserWarning)
            return False
        comparisons = []
        for ma_elem, gt_elem in zip(ma_elems, gt_elems):
            if is_float(gt_elem):
                comparisons.append(normalize_number_str(ma_elem) == float(gt_elem))
            else:
                comparisons.append(
                    normalize_str(ma_elem, remove_punct=False)
                    == normalize_str(gt_elem, remove_punct=False)
                )
        return all(comparisons)
    return normalize_str(model_answer) == normalize_str(ground_truth)


def main() -> int:
    task_dir = Path(os.environ.get("EVAL_TASK_DIR", ""))
    workspace = Path(os.environ.get("EVAL_WORKSPACE", ""))
    try:
        expected = json.loads((task_dir / "expected.json").read_text(encoding="utf-8"))["answer"]
    except (OSError, ValueError, KeyError) as exc:
        print(f"cannot read expected.json: {exc}", file=sys.stderr)
        return 2
    answer_path = workspace / "answer.txt"
    if not answer_path.is_file():
        print("missing answer.txt", file=sys.stderr)
        return 1
    answer = answer_path.read_text(encoding="utf-8")
    if not question_scorer(answer, expected):
        print(f"answer mismatch: {answer!r} vs {expected!r}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
