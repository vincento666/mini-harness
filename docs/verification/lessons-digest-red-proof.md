# lessons 收件箱静态门禁的红证（2026-12-12）

执行器：`scripts/check-lessons.py`（归档前由 `scripts/check-change.sh` 调用）。
用途：给「收件箱上限与条目结构」「可执行类必须带执行器」两条 enforced 规则留红证，也给 `shell-v2-process-groups` 的退役/几何两条规则留执行器出处。

## 红：消化前的 `docs/lessons.md`（107 条 inbox）

命令与退出码：

```text
$ uv run python scripts/check-lessons.py
lessons 校验未通过：
  - L-075: inbox 条目缺 Class
  - L-076: inbox 条目缺 Class
  - L-077: inbox 条目缺 Class
  - L-078: inbox 条目缺 Class
  - L-079: inbox 条目缺 Class
...
  - 收件箱 107 条，超过上限 15：先合并同类并删掉已自证的条目，原文移进 docs/lessons-archive.md
exit=1（共 175 条错误行）
```

为什么算红：判据的两条都在**真实历史状态**上失败——条目缺结构化字段、收件箱超上限；不是先写实现再凑一条永远为真的断言。

## 绿：消化后（12 条 inbox，原文移进 `docs/lessons-archive.md`）

```text
$ uv run python scripts/check-lessons.py
lessons 校验通过：收件箱 12 条（上限 15），规则表 18 行，11 条 enforced
exit=0
```

## 变异校准（脚本自身，均在 `/tmp` 副本上做，不动仓库文件）

```text
# 1. 把每条 Status: inbox 改成 Status: 待办
  - L-181: Status 取值不对：待办
exit=1

# 2. 把 L-183 的 Executor 指向不存在的路径
  - L-183: Executor 路径不存在：shell/e2e/does-not-exist.spec.ts
exit=1

# 3. 追加 4 条合法 inbox（12 → 16）
  - 收件箱 16 条，超过上限 15：先合并同类并删掉已自证的条目，原文移进 docs/lessons-archive.md
exit=1
```

说明：三条变异各自只动一个判据面（取值域 / 路径存在 / 计数），且都在**合法输入**下变红——不是靠构造畸形文本来凑。
