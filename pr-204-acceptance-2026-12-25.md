# PR #204 独立验收报告

- 验收时间：2026-12-25（Asia/Shanghai）
- 验收人：测试工程师（独立会话，只读）
- 仓库：`vincento666/mini-harness`
- 对象：PR #204（draft）`fix(shell): kernel_projection 写 utf-8 字节，修 Windows 的 vitest 编码红`
  - base：`exp/agent-team-0.1.5@3673af1f79738496ad9cb136417ddc13b9517334`
  - head：`39422542856b5e2a422b7b5ed90f940628a90527`（分支 `fix/win-shell-vitest-encoding`，单 commit `3942254`，parent `3673af1`）
- 验证分支：`verify/win-shell-vitest-encoding-on-203@de622264eb299e65541bff82ace982c22839ffa4`（parent `60e2b42` = #203 head）

## 结论：**PASS**

6 条验收判据全部通过，未发现阻塞问题。修复语义正确、测试判据先红后绿、三端 CI 证据与基线对照成立。

## 判据逐条核对

| # | 判据 | 结果 | 证据 |
|---|---|---|---|
| 1 | diff 仅 `shell/tests/kernel_projection.py` + `shell/tests/core/kernel-diff.test.ts`；无 `src/`、无 `.github/`、无 #203 改动 | PASS | `git diff --name-status 3673af1..origin/pr-204` 仅 2 个 `M` 文件；`gh pr view` `changedFiles: 2`（+26/-9）；`git diff --stat 3673af1 60e2b42 -- shell/` 为 0 行，验证分支相对 `60e2b42` 的 diff 与 PR #204 逐字节相同 |
| 2 | `kernel_projection.py` 改为 `sys.stdout.buffer.write(json.dumps(...).encode("utf-8") + b"\n")`，`ensure_ascii=False` 与输出内容不变 | PASS | 代码为 `json_text = json.dumps(messages, ensure_ascii=False, indent=2)` + `sys.stdout.buffer.write(json_text.encode("utf-8") + b"\n")`；本地对比 base 默认 UTF-8 输出与修复后 `PYTHONIOENCODING=cp1252` 输出：`cmp` 退出码 0（字节完全一致，144 字节，含中文且 `ensure_ascii=False`） |
| 3 | 新增 `PYTHONIOENCODING=cp1252` 用例修复前红、修复后绿，无 skip、无放宽 | PASS | 本地在 `/tmp` 副本实测：换回 base helper → `Tests 1 failed \| 1 passed (2)`，`UnicodeEncodeError: 'charmap' codec can't encode characters in position 1-4`；恢复修复后 → `Tests 2 passed (2)`。用例断言 `expect(kernelProjection({ PYTHONIOENCODING: "cp1252" })).toEqual(shellProjection())` 与原用例同断言；diff 中无 `skip` / `only` / `todo` |
| 4 | shell 全量 84 文件 / 689 用例、`tsc --noEmit` 绿 | PASS | 本地 PR 副本：`Test Files 84 passed (84)`、`Tests 689 passed (689)`（exit 0）；`npx tsc --noEmit` exit 0。CI 验证分支 windows job 同读数 |
| 5 | 验证分支 `de62226` run `51671250190` 三端 3/3 success；windows job `159723902964` coverage 94.35% → `壳 · vitest` 2 tests / 84 files 全过；ubuntu `159723903170`、macOS `159723902802` success | PASS | run 结论 `success`，三 job `success`；windows 日志 `TOTAL 9507 537 94.35%`、`tests/core/kernel-diff.test.ts (2 tests)`、`Test Files 84 passed (84)`、`Tests 689 passed (689)`；ubuntu `TOTAL 9507 497 94.77%`、84 passed；macOS `TOTAL 9507 495 94.79%`、84 passed |
| 6 | PR #204 自身 windows gates 红在覆盖率地板 92.44%，是 base 缺 N2（#203）导致，不是本修复；macOS 自身 run 被 cancelled，证据取验证分支 | PASS | PR 分支 run `51667795935` windows job `159712432521`：`TOTAL 9587 725 92.44%` / `Coverage failure: total of 92.44 is less than fail-under=94.00`，vitest 步骤 skipped；基线 `exp@3673af1` 零改动 run `51671254613` windows job `159723916132`：`TOTAL 9587 725 92.44%` 逐位相同；PR 分支 macos job `159712432070` `cancelled`、`runner_id: 0`、`steps: []`，与 runner 未分配一致 |

## 关键命令与日志原文（measured）

### 1. PR 元数据与 diff 范围

```
$ gh pr view 204 --repo vincento666/mini-harness --json ... --jq ...
{"base":"3673af1f79738496ad9cb136417ddc13b9517334","changed_files":2,"draft":true,"head":"39422542856b5e2a422b7b5ed90f940628a90527","mergeable":true}

$ git diff --name-status 3673af1..origin/pr-204
M	shell/tests/core/kernel-diff.test.ts
M	shell/tests/kernel_projection.py

$ git diff --stat 3673af1..origin/pr-204
 shell/tests/core/kernel-diff.test.ts | 28 +++++++++++++++++++++-------
 shell/tests/kernel_projection.py     |  7 +++++--
 2 files changed, 26 insertions(+), 9 deletions(-)

$ git rev-list --parents -n 1 origin/pr-204
39422542856b5e2a422b7b5ed90f940628a90527 3673af1f79738496ad9cb136417ddc13b9517334

$ git rev-list --parents -n 1 de622264eb299e65541bff82ace982c22839ffa4
de622264eb299e65541bff82ace982c22839ffa4 60e2b4222dab1e819ee401ceb855a09e48da87d5

$ git diff --stat 60e2b42..de622264eb299e65541bff82ace982c22839ffa4
 shell/tests/core/kernel-diff.test.ts | 28 +++++++++++++++++++++-------
 shell/tests/kernel_projection.py     |  7 +++++--
 2 files changed, 26 insertions(+), 9 deletions(-)
# 与 3673af1..origin/pr-204 的 diff 内容逐字节一致

$ git diff 3673af1 60e2b42 -- shell/ | wc -l
0
```

### 2. 本地复现：修复前 cp1252 红 / 修复后绿

```
$ cd /tmp/accept204/base && PYTHONIOENCODING=cp1252 uv run --frozen --project . \
    python shell/tests/kernel_projection.py shell/tests/fixtures/mock-turn.jsonl
base cp1252 exit=1
  File "/usr/lib/python3.13/encodings/cp1252.py", line 19, in encode
    return codecs.charmap_encode(input,self.errors,encoding_table)[0]
UnicodeEncodeError: 'charmap' codec can't encode characters in position 1-4: character maps to <undefined>

$ cd /tmp/accept204/pr && PYTHONIOENCODING=cp1252 uv run --frozen --project . \
    python shell/tests/kernel_projection.py shell/tests/fixtures/mock-turn.jsonl
fixed cp1252 exit=0   # stderr 0 字节，stdout 144 字节

$ cmp /tmp/accept204/base_utf8.out /tmp/accept204/fix_cp1252.out && echo "OUTPUT BYTES IDENTICAL"
OUTPUT BYTES IDENTICAL
```

输出内容（utf-8、`ensure_ascii=False` 保留）：

```
[
  {
    "role": "user",
    "content": "差分捕获"
  },
  {
    "role": "assistant",
    "content": "你好，我是 mock 回答。"
  }
]
```

### 3. 本地 vitest：先红后绿

```
# 在 /tmp/accept204/pr 副本中把 kernel_projection.py 换回 3673af1 版本
$ npx vitest run tests/core/kernel-diff.test.ts --reporter=basic
UnicodeEncodeError: 'charmap' codec can't encode characters in position 1-4: character maps to <undefined>
...
 Test Files  1 failed (1)
      Tests  1 failed | 1 passed (2)

# 恢复 PR 版本
$ npx vitest run tests/core/kernel-diff.test.ts --reporter=basic
 ✓ tests/core/kernel-diff.test.ts (2 tests)
 Test Files  1 passed (1)
      Tests  2 passed (2)
```

### 4. 本地 shell 全量 + tsc

```
$ cd /tmp/accept204/pr/shell && npx vitest run --reporter=basic
 Test Files  84 passed (84)
      Tests  689 passed (689)
vitest exit=0

$ cd /tmp/accept204/pr/shell && npx tsc --noEmit
tsc exit=0
```

### 5. 验证分支 run `51671250190`（`de62226`）三端

```
$ gh run view 51671250190 --repo vincento666/mini-harness --json ...
{"conclusion":"success","databaseId":51671250190,"event":"workflow_dispatch",
 "headBranch":"verify/win-shell-vitest-encoding-on-203",
 "headSha":"de622264eb299e65541bff82ace982c22839ffa4",
 jobs: windows-latest 159723902964 success / ubuntu-latest 159723903170 success / macos-latest 159723902802 success}

# windows job 159723902964
TOTAL                                            9507    537  94.35%
✓ tests/core/kernel-diff.test.ts (2 tests)  630ms
  ✓ 内核 fold ↔ 壳 reducer 差分 > 输出流是窄编码（Windows cp1252）时仍输出 utf-8  312ms
 Test Files  84 passed (84)
      Tests  689 passed (689)

# ubuntu job 159723903170
TOTAL                                            9507    497  94.77%
✓ tests/core/kernel-diff.test.ts (2 tests)  590ms
 Test Files  84 passed (84)

# macos job 159723902802
TOTAL                                            9507    495  94.79%
✓ tests/core/kernel-diff.test.ts (2 tests)  1175ms
 Test Files  84 passed (84)
```

### 6. PR 自身 run 与基线对照（覆盖率红非本修复）

```
# PR #204 分支 run 51667795935，windows job 159712432521
TOTAL                                            9587    725  92.44%
Coverage failure: total of 92.44 is less than fail-under=94.00
# 步骤：覆盖率地板 failure；壳 · npm ci / tsc / vitest 均 skipped

# 基线 exp@3673af1 零改动 run 51671254613，windows job 159723916132
TOTAL                                            9587    725  92.44%
Coverage failure: total of 92.44 is less than fail-under=94.00

# PR #204 分支 run 51667795935，macos job 159712432070
{"conclusion":"cancelled","runner_id":0,"runner_name":"","steps":[],"labels":["macos-latest"]}

# PR #204 分支 run 51667795935，ubuntu job 159712432466（success）
TOTAL                                            9587    507  94.71%
✓ tests/core/kernel-diff.test.ts (2 tests)  421ms
 Test Files  84 passed (84)
```

## 说明与遗留（不构成 ISSUES）

1. PR #204 自身 windows gates 仍会在覆盖率地板（92.44% < 94）处红，与基线 `exp@3673af1` 零改动实测逐位一致，属 base 缺 N2（#203）的既有缺口；#203 的 windows 实测为 94.35%～94.38%。该红不阻塞本修复验收，但意味着本 PR 不能单独让 base 的 windows gates 全绿。
2. PR #204 自身 macOS job 因 hosted runner 未分配被 cancelled（`runner_id: 0`，无步骤日志），非代码失败；macOS 证据取自验证分支 job `159723902802`（success）。
3. 验证分支 `verify/win-shell-vitest-encoding-on-203` 为一次性验证分支，不参与合入；合入前应确认其清理策略由用户/团队助理决定。
4. 本验收为只读，未执行 merge / push / 改代码；本地复现仅在 `/tmp/accept204` 临时副本中进行，未污染仓库工作区。
