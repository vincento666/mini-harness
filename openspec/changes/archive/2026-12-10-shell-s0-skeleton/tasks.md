# Tasks

壳测试自成三层（PRD §8.2）：vitest core/runtime、宿主 `fold` ↔ 壳 reducer 差分、Playwright E2E；不新增 Python 缝。**先落架构约束与门禁扫描，再写第一条实现。**

## 1. 实现

- [x] 1.1 判据（架构约束先落）：`shell/ARCHITECTURE.md` 的分层与硬规则已落盘；写边界扫描脚本，对临时违规样例（core import `react`、runtime import `zustand`、component 里 `fetch(`、component 直接 import `core/reduce`、store 里 `setTimeout`、全树 `dangerouslySetInnerHTML`）分别非零退出，删除样例后为零（源码扫描红证）
- [x] 1.2 实现 `scripts/shell-gates.sh` 的边界扫描与 `shell/` 脚手架（React 18 + Vite + TS strict + Tailwind + Zustand + vitest + Playwright，tsconfig 开 `jsx: react-jsx`），到 1.1 绿
- [x] 1.3 判据：同一 durable 帧喂两次 `reduce` 结果只出现一次，`seq` 游标取最大值；core 测试以 `environment: "node"` 运行（vitest，壳 reducer）
- [x] 1.4 实现 `core/events.ts` 帧类型/守卫与 `core/reduce.ts` 的 `seq` 去重与游标，到 1.3 绿
- [x] 1.5 判据：`transcript` 把 `user/message`（过滤 `workspace-instructions` / `skill-catalog` 注入）、`model/response`（过滤带 `purpose` 的）、`turn/start` 轮序号与 `turn/end` 投影成画布行；`interrupted` 带标记（vitest）
- [x] 1.6 实现 `core/transcript.ts`，到 1.5 绿
- [x] 1.7 判据：>2000 durable 业务事件（`assistant/chunk` 不计）时按 `turn/start` 整轮截头、保留至少最新一轮、产出「更早 M 轮」摘要（vitest）
- [x] 1.8 实现 `core/paging.ts` 并接入 reduce 后处理，到 1.7 绿
- [x] 1.9 判据：无 token 不发任何 `/api` 数据请求；错 token 的 `401` 回到弹窗且令牌不出现在 URL/错误正文；`protocol != 1` 显示不兼容横幅且不渲染会话（Playwright）
- [x] 1.10 实现 `runtime/http.ts`、token store、`TokenModal.tsx`、启动 health 与协议门禁，到 1.9 绿
- [x] 1.11 判据：左栏按 workspace 分组倒序、状态点正确、已结束会话可见、`depth > 0` 子会话不出现；新建面板空字段不发送、权限预设按 `capabilities` 禁用、400 信封在面板内显示；删除需二次确认，成功后列表项仍在且转 `ended`、当前选中回空态（Playwright）
- [x] 1.12 实现 `SessionSidebar.tsx`、`NewSessionPanel.tsx` 与列表轮询，到 1.11 绿
- [x] 1.13 判据：空白不发；Enter 发送 / Shift+Enter 换行；`202, queued: true` 显示「已排队」且 durable `user/message` 到达后不重复；`429 SESSION_BUSY` 显示「上一条还在跑」且保留草稿；`ended` 时 Composer 禁用（Playwright + vitest）
- [x] 1.14 实现 `Composer.tsx` 与乐观消息收口，到 1.13 绿
- [x] 1.15 判据：打开活会话——先收到 `snapshot` 显示基线，随后**无游标** `/events` 全量回放（含 `seq=0`）追平后基线被替换，消息无重复；刷新后消息/轮分隔/事件 seq 集合一致（Playwright，监听 `/events` 请求参数）
- [x] 1.16 实现 `runtime/sse.ts` 手写解析、`runtime/controller.ts` 的两段式连接（snapshot 连接收到首帧即 abort；B 无 `from`、reducer 初值 -1）、追平切换与 `SessionCanvas.tsx` 渲染，到 1.15 绿
- [x] 1.17 判据：`context.setOffline(true)` 断开直播后恢复——出现「连接中断，正在恢复…」，重连带 `Last-Event-ID: <lastSeq>` 且 URL 无 `from`，恢复后消息不重不漏；`session_ended` 后 3 秒内不再发 `/events`（Playwright；slow fixture 用 `sleep` 工具调用制造窗口）
- [x] 1.18 实现 `core/connection.ts` 纯转移与 `runtime/controller.ts` 的指数退避（1/2/4…30s）、`stream/end` 终态横幅，到 1.17 绿
- [x] 1.19 判据：已结束会话打开走 `/history/events?from=0`，`history_complete` 后停止，Composer 禁用；全程无 `/events`、`/resume`、`/messages`（Playwright）
- [x] 1.20 实现只读回放模式与 Composer 禁用态，到 1.19 绿
- [x] 1.21 判据：事件时间线按 seq 列出全部 durable 类型（含未注册类型）、展开 JSON、类型筛选、直播追加；点消息来源跳到对应 seq 行（Playwright + vitest）
- [x] 1.22 实现 `EventTimeline.tsx` 与「对话/事件」视图切换、消息来源跳转，到 1.21 绿
- [x] 1.23 判据（差分）：从真实 mock 会话捕获无游标 `/events` 帧到 `shell/tests/fixtures/*.jsonl`；`uv run python shell/tests/kernel_projection.py <log>` 用内核 `fold` 产出规范化消息 JSON，与壳 reducer 对同一帧序列的产物逐条相等（vitest；不手写期望值）
- [x] 1.24 实现 `shell/tests/kernel_projection.py`、捕获脚本与差分断言，到 1.23 绿
- [x] 1.25 判据（集成与安全）：`npm run build` 产物由 `minihns web --static-dir shell/dist` 托管，`/` 返壳、`/api/*` 同源；`shell/src` 运行时代码无 `19410/19420`、无 `dangerouslySetInnerHTML`/`innerHTML`、core 无框架/DOM/副作用、runtime 无框架 import、components 无 fetch/EventSource/timer 且不越层、stores 无取数/定时器；含 `<img onerror>` 的 payload 渲染为文本、DOM 无新增元素；`scripts/shell-gates.sh` 全绿（E2E + 全部边界扫描）
- [x] 1.26 实现 `scripts/shell-gates.sh` 的完整门禁、`.gitignore` 增补（`shell/node_modules`、`shell/dist`、`shell/test-results`、`playwright-report`）、`shell/README.md` 记录命令，到 1.25 绿
- [x] 1.27 判据（UAT 场 6 发现缺口）：ready 态右栏在位、可折叠、空态（vitest）；`error/*` 投影为画布错误横幅（vitest + Playwright，fixture 空列表触发 `PROVIDER_EXHAUSTED`）
- [x] 1.28 实现 `RightRail.tsx` 三栏布局与 `transcript`/`SessionCanvas` 的错误横幅，到 1.27 绿

## 2. 收尾

- [x] 2.1 真实端点验收（真模型会话经控制面走完：新建 → 发消息 → 收到回答 → 断线恢复；记录 `docs/verification/shell-s0-skeleton-real-endpoint.md`）
- [x] 2.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/shell-s0-skeleton-uat.md`）
- [x] 2.3 变异测试一轮（记录 `docs/verification/shell-s0-skeleton-mutation.md`；种子取验证契约坏法清单，至少覆盖去重、游标、两段切换、分页、stream/end 不重连）
- [x] 2.4 Learning Gate
