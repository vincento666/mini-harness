# 退役规则

规则从 `docs/lessons.md` 的「规则 ↔ 执行器表」退役时登记在这里。`scripts/check-lessons.py`
会校验每条退役规则都有理由、证据路径与日期，并用 `docs/lessons-rules.lock` 拦住静默删除。

### 退役规则表

| 规则 | 原执行器 | 退役理由 | 证据 | 日期 |
|---|---|---|---|---|
| 收件箱上限与条目结构 | `scripts/check-lessons.py` | 已并入「lessons 结构、寿命与预算」，避免同一执行器拆成四行 | `docs/verification/lessons-digest-red-proof.md` | 2026-12-12 |
| 可执行类必须带执行器 | `scripts/check-lessons.py` | 已并入「lessons 结构、寿命与预算」，Class 分治后仍由同一脚本校验 | `docs/verification/lessons-digest-red-proof.md` | 2026-12-12 |
| 收件箱条目寿命 90 天 | `scripts/check-lessons.py` | 已被「按 Class 分治」取代：只有判断类受 90 天限制 | `docs/verification/lessons-digest-red-proof.md` | 2026-12-12 |
| 文件与规则表预算 | `scripts/check-lessons.py` | 已并入「lessons 结构、寿命与预算」，预算仍是同一脚本的判据 | `docs/verification/lessons-digest-red-proof.md` | 2026-12-12 |
