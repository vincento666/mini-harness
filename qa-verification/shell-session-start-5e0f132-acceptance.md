# 复验：change/shell-session-start@5e0f132（首开顺序）

- 对象：`change/shell-session-start` @ `5e0f132`（父提交 `9a3d677`）
- 方式：只读；独立浏览器复跑 + 计算样式取证 + 1214/720 截图
- 结论：**ISSUES** —— 首开顺序与令牌门禁 PASS；背景不是毛玻璃，按验收判据列 **P1**，不判 PASS。

## 一、逐项结论

| # | 核验项 | 结论 | 证据 |
|---|---|---|---|
| 1 | 无令牌且未配 provider 时首屏只有「连接模型服务」，`token-modal` 为 0 | **PASS** | `app-start=1`、`start-dialog=1`、`token-modal=0`、`app-ready=0`；首屏 `/api` 请求为 `[]` |
| 2 | 保存/稍后后仍无令牌才出现令牌窗；令牌认证可用 | **PASS** | 点「稍后」→ `start-dialog=0`、`token-modal=1`；点「保存并开始」→ `token-modal=1`；输入有效令牌后 `app-ready=1`、`token-modal=0`，随后请求 `/api/health`、`/api/sessions` |
| 3 | 背景是否与「毛玻璃」一致 | **P1 差异** | `Dialog` 遮罩 class 为 `bg-black/50`；计算样式 `backgroundColor: rgba(0,0,0,0.5)`、`backdropFilter: none`、`webkitBackdropFilter: null`。只有 50% 黑色半透明，没有模糊 |
| 4 | 1214/720 首屏、模态、高级展开截图 | **PASS（证据已出）** | 见下方截图清单 |

## 二、P1 详情：不是毛玻璃

实测（Chromium 计算样式，非仅看 class）：

```json
{
  "class": "fixed inset-0 z-dialog flex items-center justify-center bg-black/50",
  "backgroundColor": "rgba(0, 0, 0, 0.5)",
  "backdropFilter": "none",
  "webkitBackdropFilter": null,
  "opacity": "1"
}
```

- 首屏背景是 `StartBackdrop` 手写静态骨架 + `Dialog` 的 `bg-black/50` 遮罩；视觉上是**压暗**，不是磨砂/毛玻璃。
- 对比旧版令牌窗：`TokenModal` 从 `9a3d677` 到 `5e0f132` 无 diff；它是整页 `bg-surface`（计算值 `rgb(255,255,255)`）、无遮罩、无 `backdrop-filter`。也就是说旧令牌窗是白底整页，新首屏是半透明黑遮罩；两者都不是毛玻璃。
- 对比上一版 provider 引导：`9a3d677` 的 `start-dialog` 用的是同一个 `Dialog` 遮罩（`bg-black/50`），`Dialog` 本提交无 diff。因此新首屏与上一版引导的遮罩**一致**，但两者都没有模糊；如果验收基线里的「毛玻璃」指上一版引导，则该基线本身也未实现毛玻璃。
- 结论：按本次验收判据「只是 rgba(0,0,0,.5) 没有模糊 → P1」，此项不通过，整体不能判 PASS。`Dialog` 组件本提交虽未改，但首屏背景形态由本提交引入（`StartBackdrop` + `Dialog`），所以计在本验收面。

修复建议：给 `Dialog` 遮罩加 `backdrop-blur-*`（并确认 `backdrop-filter` 在目标浏览器生效），或在设计 token 里定义统一的 scrim（半透明 + 模糊）；同时明确旧令牌窗是否也要套同一遮罩，避免两种背景语言并存。补一条断言 computed `backdropFilter !== "none"` 的测试，防止只改 class 不生效。

## 三、截图

目录：`qa-verification/shell-session-start-evidence/first-open/`

| 状态 | 1214 | 720 |
|---|---|---|
| 首屏（仅连接模型服务，无令牌窗） | [1214-01-first-open.png](shell-session-start-evidence/first-open/1214-01-first-open.png) | [720-01-first-open.png](shell-session-start-evidence/first-open/720-01-first-open.png) |
| 模态 + 高级展开 | [1214-02-advanced.png](shell-session-start-evidence/first-open/1214-02-advanced.png) | [720-02-advanced.png](shell-session-start-evidence/first-open/720-02-advanced.png) |
| 点「稍后」后的令牌窗（旧版同款背景） | [1214-03-token-modal.png](shell-session-start-evidence/first-open/1214-03-token-modal.png) | [720-03-token-modal.png](shell-session-start-evidence/first-open/720-03-token-modal.png) |

原始测量：[facts-first-open.json](shell-session-start-evidence/first-open/facts-first-open.json)。

观察：
- 1214 首屏：背景骨架被 50% 黑遮罩压暗，能看见「会话 / 暂无会话 / 未分组 / 选择或新建一个会话」，但没有模糊。
- 720 首屏：卡片 `560×288`，位于 `x=80,y=306`，完整落在 720×900 内；页面无横向溢出（`scrollWidth=720`）。
- 令牌窗：整页白底、浅灰卡片，无遮罩；与首屏的灰色压暗背景明显不同。

## 四、门禁与测试（本环境实测）

- `npm run typecheck`：通过。
- `UV_FROZEN=1 npm run test`：76 文件 / 550 用例全绿。
  - 不设 `UV_FROZEN` 时 `kernel-diff` 会因 `uv` 解析 `aiohttp 3.14.5`（上游 yanked）失败；属本沙箱/依赖环境问题，不是本提交引入。
- `start-onboarding` E2E（系统 Chrome）：6 passed（含新增「无令牌首次打开：provider 引导是首屏，令牌窗不叠加」）。
- `token-gate` E2E（系统 Chrome）：3 passed（含「首访无令牌：先引导、零 `/api` 请求、稍后出令牌窗」）。
- 完整 `scripts/shell-gates.sh` 未复跑：本沙箱 Playwright 浏览器二进制下载未完成，改用系统 Chrome 跑上述定向套件；因此不对「全量 47 + 8 + 4 + 6 全绿」背书。

## 五、P0 / P1 / P2

### P0

无。

### P1（阻断本次 PASS）

1. **首屏背景只有 `rgba(0,0,0,0.5)`，无 `backdrop-blur`，不是毛玻璃。** 计算样式 `backdrop-filter: none`，截图可复核；按验收判据必须列 P1。

### P2（不阻断首开顺序，但建议处理）

1. **背景骨架是手写静态壳，不是真实应用空态。** `StartBackdrop` 写死「暂无会话 / 未分组 / 选择或新建一个会话」，720 下没有真实壳的 `sidebar-toggle` 与右栏开关；被遮罩压暗后影响有限，但与真实 720 空态不完全一致。
2. **「稍后」后仍然没有 provider。** 用户点「稍后」→ 令牌窗 → 进入空壳，此时点 `+` 新建会话仍会因 provider 未配置得到技术性错误（宿主默认 mock 时是 `--provider mock 需要 --fixture...`）。建议在空壳里保留一个轻量「配置模型服务」入口或引导回 `start-dialog`。
3. **两种背景语言并存。** 首屏是半透明黑遮罩，旧令牌窗是白底整页；如果设计目标是统一毛玻璃，需要明确令牌窗是否也套同一 scrim，否则视觉上会像两个产品。
