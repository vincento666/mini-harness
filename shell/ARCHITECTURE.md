# 壳架构约束（先于实现）

**目的**：把事件投影、传输与连接状态放在框架无关的纯 TS 层；UI 层（React）只是订阅与渲染。换 UI 栈时只重写组件与适配层，不碰 API 契约、事件词表与验收判据。

## 分层与依赖方向

```
components (React)  →  stores (Zustand adapter)  →  runtime (controller / http / sse)  →  core (pure TS)
```

- **`src/core/`**：纯 TS。只做「帧 → 状态」的纯函数（`reduce` / `transcript` / `paging` / 连接状态转移）与「输入 → 请求体」的纯解析（`workspaces`：工作区实体、归属分组、`planSessionBody` 两级默认值）。禁止 React / Zustand / DOM / `fetch` / 定时器 / `localStorage`。
- **`src/runtime/`**：框架无关的副作用边界。持有 `fetch`、`AbortController`、重连定时器、token 读写、两段式连接、401 归一、本地偏好读写（含工作区 `shell:workspaces:1`）。可以有浏览器 API，但禁止 import 任何 UI 框架。
- **`src/stores/`**：Zustand 适配层。只做订阅、选择器与意图方法转发；不写业务规则，不解析帧。换 UI 栈时整个替换。
- **`src/components/`**：React 组件。只渲染 + 派发意图；不 `fetch`、不解析 durable 帧、不 `setTimeout`、不去重/分页。

## 硬规则

1. `src/core/**` 禁止 import `react` / `react-dom` / `zustand` 或任何 UI 框架。
2. `src/core/**` 禁止 `fetch(`、`EventSource`、`setTimeout`、`setInterval`、`localStorage`、`window`、`document`。
3. `src/components/**` 禁止 `fetch(`、`EventSource`、`setTimeout` / `setInterval`；只能调 store / controller 暴露的意图方法。
4. 单一投影入口：只有 `core/reduce` 解释 durable 事件；组件与 store 不得各写一套。
5. 安全：禁止 `dangerouslySetInnerHTML` / `innerHTML`；assistant 正文与用户消息按 Markdown 子集渲染成 React 节点（原始 HTML 是字面文本），其余事件 payload 与错误 detail 一律按纯文本渲染。
6. 测试边界：`core` 纯单测；`runtime` 用假时钟/假 fetch；组件用 React Testing Library 只断言可观察输出；E2E 只依赖 `data-testid` 与用户可见行为。

## 门禁（`scripts/shell-gates.sh` 扫描）

- `src/core` 出现 `react` / `react-dom` / `zustand` / `fetch(` / `EventSource` / `setTimeout` / `setInterval` / `localStorage` / `window` / `document` / import `runtime`·`stores`·`components` → 失败。
- `src/runtime` 出现 `react` / `react-dom` / `zustand` → 失败。
- `src/components` 出现 `fetch(` / `EventSource` / `setTimeout` / `setInterval`、直接 import `core/reduce` 或 `runtime/controller`（必须经 store 意图方法）→ 失败。
- `src/stores` 出现 `fetch(` / `EventSource` / `setTimeout` / `setInterval` / `localStorage` → 失败；投影/业务规则由组件测试与两轴复核兜底。
- `src` 出现 `dangerouslySetInnerHTML` / `innerHTML` → 失败。
- 运行时代码出现 `19410` / `19420` 硬编码 → 失败。
- 每条扫描在脚本里注明「规则出处：shell/ARCHITECTURE.md」。

## 换 UI 栈的边界

- **必须重写**：`src/components/**`、`src/stores/**`、组件测试、构建插件（Vite React 插件）、`tsconfig` 的 JSX 配置。
- **原样保留**：`src/core/**`、`src/runtime/**`、`/api` 类型、fixtures、内核 `fold` 差分、E2E 场景与验证契约。
- **验收**：同一 spec 与 E2E 全绿；不得修改 `/api` 契约、事件词表或不变量 A–F。

## 为什么

没有这层约束，“core 框架无关”只是口号：一个 `useEffect` 里的连接、一个 `ref` 传进 reducer、一次组件内 `fetch`，都会把 UI 栈重新焊死到状态逻辑上。反过来，守住这四条边界，换 UI 的成本就被限制在「组件 + store 适配 + 组件测试」这一层。
