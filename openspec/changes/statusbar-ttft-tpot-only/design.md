# Design

## 边界

- **改动落点**：`openspec/changes/statusbar-ttft-tpot-only/`（delta）、`docs/prd-web-shell.md`（F12）、`docs/adr/`（新增 0072、0063 标 superseded）、`docs/prototype/`（八个速率行 + 删一页与链接同步）。
- **不碰**：`shell/`、`src/mini_harness/`、`pyproject.toml`、发布线与 CI。

## 为什么只改规格

壳的统计行已经是 TTFT / TPOT：`UsageBar.tsx` 渲染 `usage-tpot`（`sessionRate` 会话均值）与 `usage-ttft`（`sessionTtft` 均值），并把两项包进 `usage-group-metrics`；仓库里不存在 `usage-rate` 锚点，也不存在按 reasoning/text 分列的计算。主规格与 PRD 描述的是更早的 S3 形态，属于规格滞后于实现。本 change 用 MODIFIED 追认实现，不动代码——若反过来让实现去满足旧规格，会引入已经被人否掉的分列口径。

## 口径

| 指标 | 锚点 | 值 | 样本 |
|---|---|---|---|
| TPOT | `usage-tpot` | `TPOT {N} tok/s`，N = Σ`output` ÷ Σ生成秒数 | 已定稿且有 usage 的步 |
| TTFT | `usage-ttft` | `TTFT {N ms \| N.N s}`，各步「`model/request` → 首个 `assistant/chunk`」均值 | 已定稿且两端时刻齐全、非时钟回拨的步 |
| 轨迹步速率 | `step-speed` | `{N} tok/s`，只给总数 | 单个 Step |

流式中两项都是 `…`（`data-state="running"`）；无样本时整项不渲染。TTFT 不依赖 usage，只要在跑就占位。

## 测试策略

无代码切片，不新增 seam。验证：

1. `openspec validate statusbar-ttft-tpot-only --strict`；
2. delta 逐条对照 `UsageBar.tsx` / `metering.ts` / `TrajectoryView.tsx` 的锚点与算法（反向核对，见 tasks 4.3）；
3. 原型全树引用检查：`index.html`、场景切换器、README、截图链接 0 断链。

## 风险

- 规格追认实现意味着「规格不再是独立判据」：若实现将来回退到分列，只有本规格与单测能拦住。缓解：TPOT/TTFT 的数值口径写进 delta 的场景，壳单测已钉值。
- 原型删页后与 `docs/design/dsh-alignment-mini-signature.md` §5.1 的 12 场景矩阵差集变化，需在 README 里写清哪些场景暂无专属页。
