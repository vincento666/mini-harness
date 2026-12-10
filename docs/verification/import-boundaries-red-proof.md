# 依赖方向红证（2026-12-10）

判据：`scripts/check-import-boundaries.py` 必须能拦下「内层 import cli」与「events 依赖 provider」。

## 做法

在临时目录建一个最小包：

```text
/tmp/boundary-src/
  cli/__init__.py
  provider/__init__.py
  events/bad.py   # from mini_harness.cli import main / from mini_harness.provider import contract
```

运行：

```bash
uv run python scripts/check-import-boundaries.py /tmp/boundary-src
```

## 红

退出码 1，输出：

```text
依赖方向校验未通过：
  - events -> cli（内层不得依赖 cli）：/private/tmp/boundary-src/events/bad.py
  - events -> provider（events 只允许 contracts, events）：/private/tmp/boundary-src/events/bad.py
```

## 绿

对真实 `src/mini_harness` 运行同一命令，退出码 0，并打印当前顶层依赖边。
