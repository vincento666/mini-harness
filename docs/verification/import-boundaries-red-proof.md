# 依赖方向红证（2026-12-10）

判据：`scripts/check-import-boundaries.py` 必须能拦下「内层 import cli」与「events 依赖 provider」。

## 做法（真实源码 + 临时 worktree）

```bash
WORK=/tmp/mini-harness-red-proof
git worktree add --detach "$WORK" HEAD
printf '\nfrom mini_harness.cli import main\n' >> "$WORK/src/mini_harness/events/record.py"
uv run python scripts/check-import-boundaries.py "$WORK/src/mini_harness"
git worktree remove --force "$WORK"
```

## 红

退出码 1，输出：

```text
依赖方向校验未通过：
  - events -> cli（内层不得依赖 cli）：/private/tmp/mini-harness-red-proof/src/mini_harness/events/record.py
```

## 绿

对真实 `src/mini_harness` 运行：

```bash
uv run python scripts/check-import-boundaries.py
```

退出码 0，并打印当前顶层依赖边。

## 覆盖的导入形态

同一探针还验证过：

- `from mini_harness import cli`（`ImportFrom` + `names` 展开）→ 拦下；
- `from .. import cli`（相对导入）→ 拦下；
- `from mini_harness import components`（顶层模块，低层不允许）→ 拦下；
- `from mini_harness import contracts`（低层允许）→ 放行；
- `from mini_harness import __version__`（包级符号，不是子模块）→ 跳过，不误报；
- `from .. import __version__`（相对导入的包级符号）→ 跳过，不误报。
