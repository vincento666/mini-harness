# lessons 收件箱静态门禁的红证（2026-12-12）

执行器：`scripts/check-lessons.py`（归档前由 `scripts/check-change.sh` 调用）。
用途：给「lessons 结构、寿命与预算」「lessons 退役证明」两条 enforced 规则留红证，也给 `shell-v2-process-groups` 的退役/几何两条规则留执行器出处。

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
$ uv run python scripts/check-lessons.py --today 2026-12-12 --baseline docs/lessons-rules.lock
lessons 校验通过：收件箱 12 条（上限 15），规则表 18 行（上限 20），11 条 enforced，退役 4 条，全文 218 行（预算 260），baseline 18 条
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

## 剪枝、续期与退役的红证（2026-12-12 追加）

所有用例固定 `--today 2026-12-31`，在 `/tmp/lessons-proof` 的真实文件副本上逐项修改；输出只列首条错误。

### 1. 按 Class 分治寿命

```text
# L-181（判断）Date/LastSeen 都改成 2026-08-01
  - L-181: 已 152 天未复发（上限 90 天）：归档进 docs/lessons-archive.md，或确认仍在后更新 LastSeen
exit=1

# L-183（可执行）Date/LastSeen 同样改成 2026-08-01
exit=0
```

### 2. LastSeen 与续期证据

```text
# 删掉 L-181 的 LastSeen
  - L-181: inbox 条目缺 LastSeen（最近一次复发/确认日期）
exit=1

# L-181 LastSeen 改成 2027-01-01，并补合法 Reconfirmed
  - L-181: LastSeen 晚于今天：2027-01-01
exit=1

# L-181 LastSeen 改成 2026-12-20，不补 Reconfirmed
  - L-181: LastSeen 晚于 Date，必须写 Reconfirmed 证据
exit=1

# 同一改法补 Reconfirmed: docs/verification/lessons-digest-red-proof.md
exit=0
```

### 3. 判断类必须写 Why not executable

```text
# 删掉 L-181 的 Why not executable
  - L-181: 判断类必须写 Why not executable
exit=1
```

### 4. 退役证明

```text
# 把退役表第一行的证据改成 —
  - 收件箱上限与条目结构: 退役行必须带证据路径
exit=1

# 在退役表加一行 active 规则「四道门禁顺序」
  - 退役规则仍在 active 表：四道门禁顺序
exit=1
```

### 5. baseline 防静默删除

```text
# 从 active 表删掉「依赖方向」，baseline 与退役表都不动
  - 规则被静默删除：依赖方向 不在 active 或 retired 表
exit=1

# 在 active 表新增「测试新增规则」，baseline 不登记
  - 新增规则未登记 baseline：测试新增规则
exit=1
```

### 6. 预算与重名

```text
# L-181 Observation 改成 500 字符
  - L-181: Observation 500 字符，超过预算 450
exit=1

# 复制一行「四道门禁顺序」
  - 规则表重复规则：四道门禁顺序（合并成一行，别按条目复制）
exit=1

# 在 active 表加 3 行新规则（18 → 21）
  - 规则表 21 行，超过预算 20 行：合并同类规则或删掉不再复发的行
exit=1

# 追加 60 行填充（218 → 278）
  - 本文件 278 行，超过预算 260 行：合并同类条目，把细节移进 docs/lessons-archive.md 或 docs/verification/
exit=1
```

说明：每条只改一个判据面；`可执行` 类不过期与 `Reconfirmed` 通过是正向用例，证明闸门不是「见日期就杀」。
