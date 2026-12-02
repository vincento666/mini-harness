# 场次 4 — 人读产物笔记（复验，提交 b3616a3）

**读者**：独立执行代理（非实现者）　**日期**：2026-12-02

**阅读对象（复验重跑产物）**

- `scene1/a/summary.md`、`scene1/b/summary.md`
- `scene2/a/summary.md`、`scene2/b/summary.md`
- `scene1/compare/compare.md`（n=3，样本不足）
- `scene2/compare/compare.md`（n=400）

## 一分钟测试记录

1. 先读 `scene2/compare/compare.md`：首屏 `samples per side: 400`、`power: ... 193 trial`、success `0.4 vs 0.5`、`95% CI 0.0225 .. 0.1725`、`可分辨 = 是`，Attribution `stabler ... winner: 'b'`。**判断：真实差异，B 更好。**
2. 再读 `scene1/compare/compare.md`：`samples per side: 3`、`power: ... 193 trial`、success `1.0 vs 1.0`、`CI 0.0 .. 0.0`、`可分辨 = 否`、`winner: 'insufficient'`；note 明确“每侧少于 193 trial 时只报告描述性差异；差值 CI 为 0.0..0.0 表示配对差恒定，不代表个体无不确定性”。**判断：样本不足，不可分辨。**
3. 两份 `summary.md` 首屏均有 `runs`、`success 95% CI`、`pass@k / pass^k`、`口径`、`power`，单次/3 次分数不会被当成稳定结论。

**结论**：真实差异与噪声仍可在 1 分钟内区分；F2–F4 已消除，F1 降级（自然场次冲突消失，但探针显示 underpowered 下 attribution 仍给 winner）。

## F1–F4 复验

| 编号 | 状态 | 复验证据 |
|---|---|---|
| F1 | **降级（部分消除）** | 场 1 自然重跑中 `wall_clock` 行已为 `否`（CI `-0.001 .. 0.011` 含 0），不再出现唯一的 `可分辨 True` 与 `faster: insufficient` 相互矛盾。补充探针 `scene1/f1-label-probe/compare.md` 在 n=3、CI `0.5 .. 0.5` 时把行标为 `描述性（样本不足）`；但同一探针的 Attribution 仍写 `faster ... winner: 'a'`，表格层与结论层在“样本不足却给赢家”这一点上仍有轻微张力，note 已提示“只报告描述性差异”。 |
| F2 | **已消除** | 两场 `compare.md` 头部均有 `power: 分辨 10 pp 差异约需每侧 193 trial`，`compare.json` 有 `power` 与 `underpowered`；note 写明样本不足只报告描述性差异。 |
| F3 | **已消除** | note 写明“差值 CI 为 0.0..0.0 表示配对差恒定，不代表个体无不确定性”。 |
| F4 | **已消除** | 两份 `summary.md` 均新增 `口径: pass@3 是 3 次里至少 1 次通过的无偏估计；pass^3 是连续 3 次全过的组占比`。 |

## 残留（不构成新 finding）

- F1 降级后的残留：`underpowered = true` 且差值 CI 不含 0 时，Metrics 表标 `描述性（样本不足）`，Attribution 仍给 `winner`；note 已提示只作描述性。
- `compare.md` 的列名仍是「可分辨」，单元格现在混排 `是 / 否 / 描述性（样本不足）`；语义可懂，但列名与取值不完全同型。
- 单次 `report.md` 仍无样本量/不确定性提示（本次 change 范围外，保持原观察）。
