#!/usr/bin/env bash
# check-openspec.sh —— openspec 结构校验的 fail-on-new 门禁（ADR-0075）
#
# 用法：
#   scripts/check-openspec.sh            # 跑门禁：只有存量违规时退出码 0，出现新增即 1
#   scripts/check-openspec.sh --update   # 收紧基线：把当前失败集合写回（只许缩，变大则拒绝）
#   scripts/check-openspec.sh --update --seed  # 首次建基线（空基线才允许，之后只许 --update 收紧）
#
# 判据：项目固定用 npx @fission-ai/openspec@2.4.1 validate --all --strict --json。
#   * ERROR 一律红，且永不进基线；
#   * WARNING 按「条目 + 类别」计数，类别见随后的 kind 表；
#   * 当前集合必须是 scripts/openspec-baseline.txt 的子集：新条目红、条目内计数变大红，
#     计数变小只提示（用 --update 收紧，基线只许缩不许长）。
#
# 基线怎么来的：2.4.1 的「Requirement 正文 >500 字符」规则让历史规格整体带警告，
# 存量拆分记在 docs/adr/0075-openspec-long-requirement-is-debt.md，不追求一次全绿。
set -uo pipefail

ROOT=$(git rev-parse --show-toplevel)
BASELINE="$ROOT/scripts/openspec-baseline.txt"
PIN='@fission-ai/openspec@2.4.1'
MODE=${1:-}
SEED=${2:-}

tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT

echo "· openspec validate --all --strict（$PIN）"
if ! ( cd "$ROOT" && npx "$PIN" validate --all --strict --json --no-interactive ) >"$tmp" 2>/dev/null; then
  if ! head -c 1 "$tmp" | grep -q '{'; then
    echo "✗ 校验没跑起来（npx 拉不到 $PIN 或输出不是 JSON）" >&2
    exit 2
  fi
  # 有违规时 npx 退出码本就是 1，JSON 仍是完整报告，继续比对
fi

python3 - "$tmp" "$BASELINE" "$MODE" "$SEED" <<'PY'
import json, sys

report, baseline_path, mode, seed = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]

items = json.load(open(report))["items"]

# 类别：long = Requirement 正文 >500 字符；overview = Purpose 占位/过短；
# scenario = Scenario 结构问题（缺 WHEN/THEN 等）；other = 其它 WARNING；err = ERROR
def kind(path, message):
    if "Requirement text is very long" in message:
        return "long"
    if "Purpose section is" in message:
        return "overview"
    if ".scenarios" in path or "scenario" in message.lower():
        return "scenario"
    return "other"

current, errors = {}, []
for it in items:
    key = f'{it["type"]}/{it["id"]}'
    for issue in it["issues"]:
        if issue["level"] == "ERROR":
            errors.append(f'{key} {issue["path"]}: {issue["message"]}')
        elif issue["level"] == "WARNING":
            k = kind(issue["path"], issue["message"])
            current.setdefault(key, {}).setdefault(k, 0)
            current[key][k] += 1

def load(path):
    base = {}
    for line in open(path):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, *pairs = line.split()
        base[key] = {p.split("=")[0]: int(p.split("=")[1]) for p in pairs}
    return base

def render(data):
    out = ["# openspec 2.4.1 存量违规基线：只许缩不许长（ADR-0075）。",
           "# 每行：<type>/<id> <kind>=<n>；kind 取 long / overview / scenario / other。",
           "# 收紧用 scripts/check-openspec.sh --update，新增违规请修掉而不是加进来。"]
    for key in sorted(data):
        pairs = " ".join(f"{k}={v}" for k, v in sorted(data[key].items()))
        out.append(f"{key} {pairs}")
    return "\n".join(out) + "\n"

if errors:
    print("✗ ERROR 永不进基线，先修：")
    for e in errors:
        print(f"  - {e}")
    sys.exit(1)

try:
    base = load(baseline_path)
except FileNotFoundError:
    base = {}

new_keys = sorted(set(current) - set(base))
grew = [(k, kk, current[k][kk], base[k].get(kk, 0))
        for k in sorted(current) if k in base
        for kk in sorted(current[k]) if current[k][kk] > base[k].get(kk, 0)]
shrank = [(k, kk, current[k][kk], base[k][kk])
          for k in sorted(current) if k in base
          for kk in sorted(base[k]) if current[k].get(kk, 0) < base[k][kk]]
greened = sorted(set(base) - set(current))

if mode == "--update":
    if seed == "--seed" and base:
        print("✗ --seed 只用于首次建基线；基线已有条目时只能 --update 收紧")
        sys.exit(2)
    if (new_keys or grew) and not (seed == "--seed" and not base):
        print("✗ 基线只许缩不许长，以下新增项先修掉再收紧：")
        for k in new_keys:
            print(f"  - 新条目 {k} {current[k]}")
        for k, kk, now, was in grew:
            print(f"  - {k} {kk} {now} > 基线 {was}")
        sys.exit(2)
    with open(baseline_path, "w") as f:
        f.write(render(current))
    note = "（首次建基线）" if not base else ""
    print(f"✓ 基线已收紧{note}：{len(current)} 条目（原 {len(base)}）")
    sys.exit(0)

violations = 0
for k in new_keys:
    violations += 1
    print(f"✗ 新增失败条目 {k}：{current[k]}")
for k, kk, now, was in grew:
    violations += 1
    print(f"✗ {k} 的 {kk} 变多：{now} > 基线 {was}")

total = sum(sum(v.values()) for v in current.values())
print(f"· 存量 {len(current)} 条目 / {total} 条警告，基线 {len(base)} 条目")
for k, kk, now, was in shrank:
    print(f"  · 可收紧：{k} {kk} {now} < 基线 {was}")
for k in greened:
    print(f"  · 已清零：{k}")

if violations:
    print("✗ fail-on-new 未过：新增违规要修掉，不要加进基线（ADR-0075）")
    sys.exit(1)
print("✓ fail-on-new 通过：没有新增违规，剩余全是存量")
PY
