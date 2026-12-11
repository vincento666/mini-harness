# shell-v2-status-visuals：proposal

## Why

- V1 把过程行去掉了卡片，但画布上「正在发生什么」仍是一行**带边框的裸文本**：[StatusRow.tsx:19](shell/src/components/StatusRow.tsx#L19) 用 `rounded border border-neutral-800 text-xs text-neutral-400`，与 V1 刚立下的「单行状态去边框、只用中性灰」直接矛盾（V1 只迁了思考行/工具行/任务头，状态行被显式记在 V2）。真实端点 UAT 的 U4 也如实记了这一条范围外观察。
- 过程行没有图标槽：PRD F4 的结构是 `[点阵图标 16px] 状态文字 [chevron ▸]`，[ReasoningRow.tsx:28](shell/src/components/ReasoningRow.tsx#L28) 至今没有图标；工具行的 `$ ▤ ± ⌕ •` 是文字符号，运行中与定稿后完全一样，看不出「还在跑」。
- 相位文案已经有了（`derivePhase` 七相位），但**没有时长**：PRD 要求 `正在思考 · 12s` 且按 DSH 规则以 `···` 收尾；现在是光秃秃的「正在思考」+ 一个独立的 `…` 文本。
- 运行中没有任何动效信号：PRD F4 要求低对比中性灰扫光（不改色相，~1.6s 线性）同时掠过文字与点阵图标的点（35%→85%），`prefers-reduced-motion` 退化为静态；当前零动效。
- 预期**零 `src/`（Python）、零协议、零新增运行时依赖**；判据落在壳的 vitest/RTL 与 Playwright。

## What Changes

- **点阵木棉图标（新 `KapokIcon`）**：内联 SVG，`viewBox="0 0 106 102"`，六段轮廓路径与 `<pattern>` 点网格**逐字取自** [kapok-dot-icon.svg](docs/kapok-dot-icon.svg)（中央蕊、左右内瓣、左右外卷瓣、底部花托），禁止手画近似。标准 16px，两层：静态底层 35% 不透明度；高亮层 85%，由同一条移动渐变带（CSS `mask`）裁切，与文字扫光同拍 1.6s。
- **过程行图标三态**：`ProcessRow` 增 `sweepIcon` 布尔——运行中的**字符**图标槽走扫光、定稿后静态；点阵木棉自带两层扫光，调用它的行不再开 `sweepIcon`（不叠两道遮罩）。展开/收起不改变图标状态。思考行传入木棉，工具行保留既有意图符号（扫光打在符号上）。
- **状态行重构（`StatusRow`）**：由带边框卡片改为**静默行**（无边框、无圆角、无底色，`min-h-8`，左右 8px），内容 = `木棉图标 + 相位文案 + · {n}s + ··· + 次行 detail + 等待提示`；文案扫光只打在状态词上，`aria-live="polite"` 也只挂在状态词上，时长 `aria-hidden` 以免每秒播报。同时**收窄渲染条件**：只在 `awaiting`（等首 token）与 `retry` 两个相位渲染——思考/规划/生成/工具已有过程行或正文，审批/问答由 composer 接管条承载，旧代码把七种相位全灌给状态行，与主规格「MUST NOT 与思考行/正文并存」相抵。
- **相位时长**：时长锚定**该相位记录在客户端首次被看到的时刻**（不用服务端 `ts`，避免主机/浏览器时钟偏差），切相位即重置；`document.visibilityState !== 'visible'` 时时钟不触发重渲染，恢复可见后按墙钟继续。
- **思考行**：图标槽放木棉（运行中扫光）；运行中文案改为 `正在思考 · {n}s···`；定稿仍为「已深度思考」（PRD 的完成态「（用时 n 秒）」需 transcript 提供时长，本轮不做）。
- **等首 token 与重试同一视觉族**：两相位共用同一个 `StatusRow`（一条行、同一几何、同一扫光），重试文案 `正在重试（第 n 次）· {n}s`，同屏最多一条状态行；成功后状态行退场，transcript 的 `retry-row` 仍是静态「已重试」（既有）。
- **等待提示降噪**：等首 token 超 10s/30s 的提示由琥珀改为 `--fg-muted`（PRD 颜色纪律：琥珀只留给审批）。

## 明确不做

- 不做 V3：画布左缘历史索引轨与 hover card、侧栏时间轴。
- 不做 V4：composer 外形与底行徽标（模型徽标需协议加 `model/provider`，另案人裁）。
- 不加**重试倒计时**：`model/retry` 无 delay 字段，既有规格已钉「MUST NOT 显示重试倒计时」；常/无限策略的上限（`∞`）同样无数据来源，不做。
- 不做 12px/14px 木棉（PRD 允许 12px 不可辨时锁 16px）；不做 DSH Work details 四档；不做逐字点亮；不做鲸鱼动图。
- 不改正文流式光标、轮分隔线、目标横幅、围栏卡、审批/问答接管条。
- 不改 `src/`、不改宿主协议、不新增运行时依赖、不放宽 A–F 不变量。

## DSH 对齐（一手：`@deepseek-ai/dsh-client-ui-conversation` README，npm 0.0.1-rc.1）

- 一手基线（重试状态行）：「The chat flow projects consecutive model-retry nodes across retry turns into one stable, muted status row updated to the latest attempt… Its frontend countdown anchors the scheduled delay to client receipt, avoiding host/browser clock skew, rounds remaining time up to seconds, and has a one-second floor. The latest unresolved retry uses a left-to-right text shimmer… Activating the row reveals the latest exact retry delay and failure message.」出处：[npm README](https://www.npmjs.com/package/@deepseek-ai/dsh-client-ui-conversation)（本仓 `docs/dsh-reference/` 未收录该包，故按引用纪律取 npm 一手）。
- 一手基线（思考行）：「while its reasoning block is the streaming tail, the summary switches from the settled first line to the latest non-blank line and its one-line scrollport follows each delta… settlement restores the stable first-line summary」——V1 已实现，本轮只补图标与时长文案。
- **思考行的时长与 `···` 收尾在本轮一手资料里没有赋值点**：该段只讲摘要跟随与定稿回退。`正在思考 · 12s` 与「timed running label ends with a space and '···'」出自 PRD F4 转引的 `ui-chat` 包口径（见 [PRD 附录 D](docs/prd-web-shell.md#附录-d-dsh-web-ui-出处对照-dsh-条款的一手来源)），本仓未能独立复核，按「无对照 + 转引 PRD」记账。
- 结论只用 aligned / simplified / deferred：
  - **aligned**：连续重试折叠成**一条**静默状态行、只显示最新一次尝试、左→右文字扫光、成功后保留静态标签；思考行摘要跟随与定稿回退不变。
  - **simplified**：DSH 的倒计时（锚客户端接收、向上取整、1s 下限）落成「已等待时长向上取整到秒」——mini 的 `model/retry` 没有 delay，倒计时是**编不出来的数**；DSH 的「点开看精确延迟与失败详情」落成常显的 detail 次行（状态行本来就一屏可见，隐藏反而要一次点击）。
  - **deferred**：`∞` / 有限上限徽标、失败详情展开、Work details 四档、鲸鱼动图（改点阵木棉）。
  - **无对照**：扫光的 1.6s 周期、35%→85% 点透明度、木棉六段轮廓——DSH 未公开这些像素值，取自 PRD §4.5/F4（人已裁过的像素规格）。
