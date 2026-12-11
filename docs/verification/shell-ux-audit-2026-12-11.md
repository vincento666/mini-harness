# Web 壳 UI/UX 全量审计（2026-12-11）

**范围**：`shell/` 当前 `main`（`3201275`）在真实端点环境下的双主题、响应式、可达性与状态呈现。
**方法**：真实 `minihns host`（`127.0.0.1:19451`，9 轮 / 1214 seq 的 idle 会话）+ `shell/dist` 静态服务（`127.0.0.1:19461`），Playwright 直连；用 `getComputedStyle` 采样前景/有效背景并按 WCAG 2.x 相对亮度计算对比度；两套视口（1440×900、375×812）；键盘 Tab 焦点环；点击目标尺寸全量扫描；控制台错误监听。

## 1. 上一轮修复复验

| 修复项 | 证据 | 结论 |
|---|---|---|
| 取消后不再残留「等待模型响应」 | `turn/end` 清相位与 `composerError`：`tests/stores/app.test.ts`（composerError 清除）、`tests/core/phases.test.ts`；全量 197 单测 + 33 E2E 绿 | PASS |
| 审批一次点击生效 | `decidedApprovals` 受理即收起：`tests/stores/app.test.ts:58`；真实端点上一轮已复验 | PASS |
| 任务头永远在最前、只收过程行 | 真实会话：`task-summary` 的 DOM 位置为 `before-first-message`；收起时 tool 0 / reasoning 0，展开后 tool 36 / reasoning 19 | PASS |
| 折叠切换不跳动阅读位置 | 展开态滚到 `scrollTop=1600`，JS 点击任务头（不触发 scrollIntoView）：首条可见消息 `top` 变化 **0px**，`scrollTop` 自适应 1600→859 | PASS |
| 浅色主题状态码块可读 | 默认 `showCodes=false` 不渲染；`true` 时围栏卡 chip 在浅色下与背景对比度仅 ~4.6（边缘），见 U3 | PARTIAL → 本 change 修 |
| 主题刷新后保持 | 设置面板切 `dark` → 重载仍 `dark`；切 `light` → 重载仍 `light`（前次测到的「丢失」是注入脚本每次导航重写 localStorage 的测试假象） | PASS |

## 2. 发现清单

| ID | 现象 | 证据（实测） | 严重度 | 处置 |
|---|---|---|---|---|
| U1 | 暗色次级文本对比度不足 | `text-neutral-500` = `#737373` on `#0a0a0a` → **4.18:1**；`text-neutral-600` = `#525252` → **2.53:1**（任务头、记忆徽标、页签、元信息共 17+66 处） | P1（AA 4.5） | 修：暗色 `--n-500`/`--n-600` 上调 |
| U2 | 浅色次级文本对比度不足 | 浅色 `text-neutral-600` = `#737373` on `#fff` → **4.18:1**（17 处） | P1 | 修：浅色 `--n-600` 下调 |
| U3 | 调试状态码 chip 两主题都靠色相区分、浅色边缘 | 围栏卡 `bg-amber-900/40` + `text-amber-200`，浅色下合成背景约 `#f0c89b`，对比约 4.6；暗色下同色相叠加 | P2 | 修：chip 改中性高对比（`bg-neutral-900 text-neutral-100`） |
| U4 | 响应式底线缺失 | 375px 视口：左栏固定 240 + 右栏 40，中栏仅 **63px**；`usage-occupancy` 右边界 412 > 375 被裁切。PRD §4.1 要求「<1000 右栏抽屉、<720 左栏收起，中栏永远可用」 | P1 | 修：抽屉化 |
| U5 | 键盘焦点依赖浏览器默认 | 首个 Tab 落 `right-rail-toggle`，`outline: auto 1px`；但 5 处输入控件 `outline-none` 仅换边框色 | P2 | 修：全局 `:focus-visible` 2px 环 |
| U6 | 部分点击目标 <24px | 会话项高 20、关闭按钮 24×20、记忆切换 96×22、计量头 434×16、来源徽标 24×16 | P2 | 部分修：会话项/关闭/切换行加内边距至 ≥24；纯展示徽标不动 |
| U7 | 会话列表信息不全 | 每项只有标题与状态点，无 PRD §4.2 的 `turns` 徽标与时间；标题无 `title` 悬停全文 | P2 | 本 change 补（属 S4 回看列表） |
| U8 | 只读回放无「继续此会话」入口 | ended 会话 composer 只写「会话已结束（只读）」，无 resume；跨重启重装配已由 `host-history-access` 落地 | P1（S4 本体） | 本 change 补 |
| U9 | 状态点无「待决琥珀」态 | `GET /sessions` 只有 `running/idle/ended`，无 awaiting 字段；PRD 的优先级语义无数据源 | P2 | **deferred**：需宿主协议字段，记入 B 账，不在壳内猜 |
| U10 | 会话列表加载/失败无骨架 | 初次加载只有空白，失败仅有顶部红字；回放期间只有「正在同步…」 | P3 | 本 change 补最小加载文案 |
| U11 | 子会话不缩进挂父行 | `SessionSidebar` 过滤 `depth === 0`，子会话不在列表（有独立子代理目录） | P3 | **deferred**：与 OQ13 一并裁 |
| U12 | 右栏固定 320px、无拖宽 | PRD §4.4 要求 40%、360–720 可拖（P1） | P2 | **deferred**：独立 change |
| U13 | 历史索引轨（F4 P1）未实现 | 画布左缘无刻度轨 | P2 | **deferred**：独立 change |
| U14 | 长文本溢出可控 | 全页 `scrollWidth <= clientWidth`；`truncate` 元素 3 处均有意截断 | — | 无需处理 |
| U15 | 控制台错误 | 全程 0 条 console error / pageerror | — | 无需处理 |

## 3. 本 change 的修补边界

- 修 U1、U2、U3、U4、U5、U6（最小改动）、U7、U8、U10。
- U9/U11/U12/U13 记入缺口，不顺手扩协议或做新组件。
- 所有对比度以 WCAG AA 普通文本 4.5:1 为线，用单测锁住 `index.css` 两套变量，防止后续调色回退。
