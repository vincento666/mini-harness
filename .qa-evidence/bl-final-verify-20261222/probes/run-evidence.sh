#!/bin/bash
# 重新生成报告引用的全部原始输出（只读探针；不改产品代码）。
set -u
cd /tmp/exp00d7 || exit 1
EV=/workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222
export UV_FROZEN=1

{
  echo '$ rm -rf /tmp/qa-cli && mkdir -p /tmp/qa-cli/ws /tmp/qa-cli/sessions2'
  rm -rf /tmp/qa-cli
  mkdir -p /tmp/qa-cli/ws /tmp/qa-cli/sessions2
  printf '[{"content":"完成","finish_reason":"stop"}]' > /tmp/qa-cli/fixture.json
  echo '$ minihns run --os-write-deny --provider mock --fixture /tmp/qa-cli/fixture.json -p 你好 --workspace /tmp/qa-cli/ws --session-dir /tmp/qa-cli/sessions2 --yes'
  uv run --frozen minihns run --os-write-deny --provider mock --fixture /tmp/qa-cli/fixture.json -p "你好" \
    --workspace /tmp/qa-cli/ws --session-dir /tmp/qa-cli/sessions2 --yes
  echo "exit=$?"
  echo '--- 会话目录内容'
  ls -la /tmp/qa-cli/sessions2
} > "$EV/raw/cli-deny.log" 2>&1

{
  echo '$ minihns run（不带 --os-write-deny，对照）'
  mkdir -p /tmp/qa-cli/sessions3
  uv run --frozen minihns run --provider mock --fixture /tmp/qa-cli/fixture.json -p "你好" \
    --workspace /tmp/qa-cli/ws --session-dir /tmp/qa-cli/sessions3 --yes
  echo "exit=$?"
  echo '--- 会话目录内容'
  ls -la /tmp/qa-cli/sessions3
} > "$EV/raw/cli-control.log" 2>&1

uv run --frozen python /tmp/qa-probes/probe_write_deny.py > "$EV/raw/probe-write-deny.log" 2>&1
uv run --frozen python /tmp/qa-probes/probe_normcase.py > "$EV/raw/probe-normcase.log" 2>&1

uv run --frozen python -m pytest -q tests/test_write_deny.py tests/test_cli_os_write_deny.py -rs \
  > "$EV/raw/pytest-write-deny.log" 2>&1

uv run --frozen coverage run --rcfile=/tmp/qa-probes/covrc -m pytest -q tests/test_fences.py tests/test_write_scope_lease.py \
  > "$EV/raw/coverage-run.log" 2>&1
uv run --frozen coverage report --rcfile=/tmp/qa-probes/covrc --show-missing \
  --include='*/mini_harness/tools/fences.py' > "$EV/raw/coverage-report.log" 2>&1

cp /tmp/qa-probes/probe_write_deny.py /tmp/qa-probes/probe_normcase.py /tmp/qa-probes/minibwrap.sh "$EV/probes/"
echo done
