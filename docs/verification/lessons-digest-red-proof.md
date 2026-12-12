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
lessons 校验通过：收件箱 12 条（上限 15），规则表 20 行（上限 20），13 条 enforced，全文 207 行（预算 260）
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

## 剪枝机制的红证（2026-12-12 追加）

为避免「已消化的收件箱 + 规则表」本身无限增长，`check-lessons.py` 再加三道闸，仍在 `/tmp` 副本上单旋钮验证：

```text
# 4. 把 L-181 的 LastSeen 改成 2026-08-01（距今天 133 天 > 90）
  - L-181: 已 133 天未复发（上限 90 天）：归档进 docs/lessons-archive.md，或确认仍在后更新 LastSeen
exit=1

# 5. 删掉 L-181 的 LastSeen 行
  - L-181: inbox 条目缺 LastSeen（最近一次复发/确认日期）
exit=1

# 6. 复制一行规则（判据禁止自指）
  - 规则表重复规则：判据禁止自指（合并成一行，别按条目复制）
  - 规则表 21 行，超过预算 20 行：合并同类规则或删掉不再复发的行
exit=1

# 7. 追加 60 行填充（207 → 267）
  - 本文件 267 行，超过预算 260 行：合并同类条目，把细节移进 docs/lessons-archive.md 或 docs/verification/
exit=1
```

说明：三条变异各自只动一个判据面（取值域 / 路径存在 / 计数），且都在**合法输入**下变红——不是靠构造畸形文本来凑。
