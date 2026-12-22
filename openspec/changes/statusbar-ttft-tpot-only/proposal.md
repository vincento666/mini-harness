# statusbar-ttft-tpot-only：统计行速率收敛为 TTFT / TPOT

> 基线：`integration/nightly-2026-12-20` @ `c0a16c1`。分支 `change/statusbar-ttft-tpot-only`。只改规格与文档（`openspec/`、`docs/prd-web-shell.md`、`docs/adr/`、`docs/prototype/`），`src/` 与 `shell/` 零改动。

## 为什么

壳的统计行已经只显示 `TPOT <N> tok/s` 与 `TTFT <值>`（`shell/src/components/UsageBar.tsx` 的 `usage-tpot` / `usage-ttft`，值来自 `shell/src/core/metering.ts` 的 `sessionRate` / `sessionTtft`），轨迹页每步也只有总数（`TrajectoryView.tsx` 的 `step-speed`）。但主规格、PRD F12、ADR-0063 与 8 个原型页仍写着「思考 R tok/s · 正文 T tok/s」的分列口径：同一件事有两套规格，界面找不到 `usage-rate` 锚点，原型也在演示一个已不存在的形态。本 change 把规格与文档追认到既有实现，不改产品行为。

## 做什么

- **规格**：`openspec/specs/web-shell/spec.md` 的「计量、窗口预算与压缩呈现」改为 TTFT / TPOT 口径——统计行只有一组 `TPOT <N> tok/s · TTFT <值>`，`TPOT` = 会话内已定稿步 `output` 之和 ÷ 各步生成秒数之和，`TTFT` = 已完成步「`model/request` → 首个 `assistant/chunk`」的算术平均；删除「思考 / 正文」分列与 `usage-rate` 锚点；流式中两项都显示 `…`；轨迹步级只显示该步总数。
- **PRD**：`docs/prd-web-shell.md` F12 的「token 速度」条同步为 TTFT / TPOT，并写明它是观测值、不参与预算判断。
- **ADR**：新开 ADR-0077 记录「步级只保留总速率、不再分列」，把 ADR-0063 标 `superseded` 并指向新份。
- **原型**：`docs/prototype/scenes/` 的 07 / 08 / 09 / 10 / 12 / 13 / 14 / 16 八个页面把静态「思考 12 tok/s · 正文 43 tok/s」换成 `TPOT 43 tok/s · TTFT 820 ms`，与壳的显示一致。

## 不做什么

- 不改 `shell/` 与 `src/mini_harness`：没有新行为、没有新事件、没有新端点、不改协议。
- 不做流中指数平滑，不引入 tokenizer，不按字符数估算（理由见 ADR-0077）。
- 不改轨迹页的步级速率数值口径（它本来就只有总数）。
- 不改 0.1.1 发布线。

## DSH 对照

- **DSH 这么做**：`docs/dsh-reference/` 与 dsh 0.3.0-rc.2 的 token 表 / ContextMeter 没有 tok/s 分列呈现，未取得「分列思考与正文」的一手依据。
- **mini 版选择**：TTFT / TPOT 是 mini 自定的两项时延事实，取「provider 无关、可由既有 durable 记录直接算出」的简化形态；这是简化而非照抄，代价写进 ADR-0077。调研结论只作建议，口径由人裁决。

## 风险与代价

- 用户看不到思考与正文各自的生成速度；换来口径单一、规格与界面一致。
- 规格是追认既有实现，若实现与本文有出入，以本文为准并另开 change 修实现（本 change 不碰代码）。
