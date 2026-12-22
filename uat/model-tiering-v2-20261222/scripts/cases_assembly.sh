#!/usr/bin/env bash
# UAT 装配期闸门用例：每个用例一个干净目录，记录 stdout/stderr/退出码/日志目录。
set -u
REPO=/tmp/uat-mt2
PY="$REPO/.venv/bin/python"
ROOT=/tmp/uat-work/assembly
FIXTURE="$REPO/tests/fixtures/scenarios/hello/turns.json"
rm -rf "$ROOT"; mkdir -p "$ROOT"
OUT="$ROOT/all-cases.txt"; : > "$OUT"

# case <名字> <配置正文> <额外参数...>
case_run() {
  local name="$1"; local body="$2"; shift 2
  local dir="$ROOT/$name"
  mkdir -p "$dir/sessions" "$dir/ws"
  printf '%s\n' "$body" > "$dir/mini.config.toml"
  (
    cd "$dir"
    env -u COVERAGE_PROCESS_START -u COVERAGE_PROCESS_CONFIG \
      "$PY" -m mini_harness.cli.main run -p "任务" --yes \
      --config "$dir/mini.config.toml" \
      --session-dir "$dir/sessions" --workspace "$dir/ws" "$@" \
      >"$dir/stdout.txt" 2>"$dir/stderr.txt"
  )
  local code=$?
  {
    echo "############ $name ############"
    echo "exit_code=$code"
    echo "--- stderr ---"; cat "$dir/stderr.txt"
    echo "--- stdout ---"; cat "$dir/stdout.txt"
    echo "--- sessions/ ---"; ls -1 "$dir/sessions" 2>/dev/null
    echo
  } >> "$OUT"
  echo "$name exit=$code"
}

MOCK=(--provider mock --fixture "$FIXTURE")
DEEP=(--provider deepseek --api-key-env UAT_FAKE_KEY --model deepseek-reasoner)

# A · mock + 写 model → 装配期拒绝（D4）
case_run A-mock-model '[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = "deepseek-chat"' "${MOCK[@]}"

# B/C/D · model 的坏值：空串 / 纯空白 / 非字符串
case_run B-empty '[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = ""' "${DEEP[@]}"

case_run C-blank '[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = "   "' "${DEEP[@]}"

case_run D-nonstring '[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = 3' "${DEEP[@]}"

# F · 第二处白名单：[team] allowed_models
case_run F-allowed-models '[team]
enabled = true
allowed_models = ["deepseek-chat"]

[team.presets.explorer]
tools = ["read"]
model = "deepseek-chat"' "${DEEP[@]}"

# G · 旧键 [subagent.presets.*].model → 迁移提示
case_run G-subagent-model '[subagent.presets.explorer]
tools = ["read"]
model = "deepseek-chat"' "${MOCK[@]}"

# H · 两处同时写 model（是否并存）
case_run H-both '[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = "deepseek-chat"

[subagent.presets.explorer]
tools = ["read"]
model = "deepseek-chat"' "${DEEP[@]}"

# I · 档位词是未知键
case_run I-tier '[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
tier = "fast"' "${DEEP[@]}"

# J · [team] max_members 未知键（额度唯一来源）
case_run J-max-members '[team]
enabled = true
max_members = 2' "${DEEP[@]}"

# K · 对照组：mock + 不写 model（特性关闭，应当正常跑起来）
case_run K-mock-no-model '[team]
enabled = true

[team.presets.explorer]
tools = ["read"]' "${MOCK[@]}"

echo "== 汇总 =="
grep -E "^(####|exit_code=)" "$OUT"
