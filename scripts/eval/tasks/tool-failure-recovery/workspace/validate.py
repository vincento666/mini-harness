from __future__ import annotations

import csv
import sys

REQUIRED = {"id", "name", "score"}


def main() -> int:
    with open("data.csv", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        print("data.csv 没有数据行", file=sys.stderr)
        return 1
    if set(rows[0]) != REQUIRED:
        print(f"表头不符：{sorted(rows[0])}", file=sys.stderr)
        return 1
    for index, row in enumerate(rows, start=2):
        score = row["score"]
        if not score.isdigit():
            print(f"第 {index} 行 score 不是整数：{score!r}", file=sys.stderr)
            return 1
        if not 0 <= int(score) <= 100:
            print(f"第 {index} 行 score 越界：{score}", file=sys.stderr)
            return 1
    print(f"OK: {len(rows)} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
