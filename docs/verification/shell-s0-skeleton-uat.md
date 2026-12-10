# shell-s0-skeleton — UAT 场次手册

**状态**：**已跑（2026-12-10）——场 1–6 全部 PASS**（场 6 于 16:57 在补齐右栏后复测）。本次执行者与判决者为独立代理（非实现者）；观察表同时有「原始证据」与「判决」两栏（ADR-0050）。2026-12-10 人已授权场 6 由独立代理代跑并判决（弱证据，主观手感仍标注）。

本 change 只交付壳 S0：令牌门禁、会话列表/新建/关闭、首屏两段式、seq 去重、轮对齐分页、事件时间线最小版、断线重连、已结束会话只读回放。**不含**流式正文、工具卡、审批卡与视觉细节。

## 跑之前的准备

```bash
cd /Users/vincento/work/develop/mini-harness
npm --prefix shell ci
npm --prefix shell run build

export MINIHNS_HOST_TOKEN="svc-token-0123456789abcdef0123456789"
export MINIHNS_WEB_TOKEN="usr-token-0123456789abcdef0123456789"

# 宿主 cwd 在 shell/，mock fixture 路径相对它解析
cd shell
uv run --project .. minihns host --http --port 19410 \
  --workspace ../.tmp/uat-shell --session-dir ../.tmp/uat-shell/sessions &

uv run --project .. minihns web --port 19420 --upstream http://127.0.0.1:19410 \
  --static-dir dist &
```

浏览器打开 `http://127.0.0.1:19420/`。mock 会话的 `fixture` 用 `e2e/fixtures/turns.json`；断线场次用 `e2e/fixtures/two-turns.json`。

## 场次

### 场 1 — 首访与令牌门禁

清空 localStorage；打开壳。期望：只有令牌弹窗，DevTools Network 没有 `/api` 数据请求。输入错令牌 → 401 后回弹窗，URL/错误文案/控制台均无令牌。输入正确令牌 → 列表出现。

### 场 2 — 新建、发送与投影

新建 mock 会话（fixture 指向 hello）。先看到 snapshot 骨架，再补齐消息。发送一句 → 用户气泡一次、assistant 回答一次。刷新页面 → 消息与轮分隔不变、无重复。

### 场 3 — 断线重连

先跑完一轮，让直播流处理到游标；在页面内执行 `window.stop()` 主动掐断已建立的 SSE（`context.setOffline` 只挡新连接，掐不断既有流，见 `docs/lessons.md` L-156），同时让浏览器离线；离线期间用 Playwright 的 API 请求向该会话再发一条消息；恢复网络。期望：出现「连接中断，正在恢复…」；重连请求带 `Last-Event-ID` 且 URL 无 `from`；恢复后消息不重不漏。再删除该会话，确认收到 `session_ended` 后 3 秒内无新 `/events` 请求。

### 场 4 — 已结束会话只读回放

关闭一个空闲会话，列表里点开。期望：只发 `/history/events?from=0`，收到 `history_complete` 即停；Composer 禁用并写「会话已结束（只读）」；无 `/events`、`/resume`、`/messages`。

### 场 5 — 事件时间线与来源

切到「事件」tab：按 seq 列出 durable 类型（含 tool/approval/未知类型），展开 JSON、类型筛选可用；点画布消息的来源能跳到对应 seq 行。

### 场 6 🙋 — 布局与手感（先问人）

三栏布局（右栏可折叠且为空态）、左栏分组与状态点、滚动跟随、错误横幅、token 弹窗的可用性。由人判断是否可接受，或授权代跑。

## 观察表

| 场次 | 步骤 | 期望 | 原始证据 | 判决 | 备注 |
|---|---|---|---|---|---|
| 1 | 清空 localStorage 打开 | 只弹窗、零数据请求 | 新 context 且显式 `localStorage.clear()`；`token-modal` 可见；URL `http://127.0.0.1:19420/`；Network 中 `/api` 请求 **0 条**；console 0 条；无 login/email 标记 | **PASS** | 双重保证：新 context + 显式清空 |
| 1 | 错令牌 | 401 回弹窗、无泄漏 | 提交后仅 `GET /api/health` → 401；弹窗仍在，文案「令牌无效，请重新输入」；令牌在 URL/body/HTML/console 均为 false；localStorage 清空；console 仅浏览器资源 401 记录 | **PASS** | 控制台 401 是浏览器网络记录，非应用异常或令牌泄漏 |
| 1 | 正确令牌 | 列表出现 | `GET /api/health` 200 → `GET /api/sessions` 200；`app-ready` 出现；左栏 9 项 / 9 组（含历史 ended）；console 空 | **PASS** | 列表可为非空（历史会话）或空态，均属列表已渲染 |
| 2 | 新建 mock 会话 | 先基线后补齐 | 面板建 `provider=mock`、`fixture=e2e/fixtures/turns.json`、`workspace=/tmp/uat-ws-5ea273cd`；请求序列 `POST /api/sessions` → `GET /api/sessions` → `GET /api/sessions/{id}/events?snapshot=1` → `GET /api/sessions/{id}/events`（均无 Last-Event-ID、无 `from`）。空会话毫秒级追平未采样到基线；补证：真浏览器 + 500ms 网络延迟，t=425ms 出现 `canvas-baseline` 2 行，t=875ms 被 projection 2 行替换 | **PASS** | 基线可见性用真实网络延迟补证；空会话本身无基线消息 |
| 2 | 发送 | 用户/助手各一次 | `POST /api/sessions/{id}/messages` 202；`message-row` user 1、assistant 1，`turn-row` 1；用户文案与「mock 回答」各出现 1 次；pending 残留 0；console 空 | **PASS** | |
| 2 | 刷新后重开 | 消息与轮分隔一致、无重复 | 请求 `events?snapshot=1` + `events`（无 `from`、无 Last-Event-ID）；刷新前后行键完全相等：`[turn-row:1, message-row:2, message-row:10]`；各文案 1 次；console 空 | **PASS** | |
| 3 | 断线横幅 | 出现「连接中断，正在恢复…」 | 首连 `GET /api/sessions/{id}/events`（无游标，t=959ms）；`context.setOffline(true)` + `window.stop()` 后 t=1478ms 横幅「连接中断，正在恢复…」；`requestfailed .../events net::ERR_ABORTED`；已有 2 行保留 | **PASS** | |
| 3 | 离线期缺口 | 重连带 Last-Event-ID、URL 无 from | 离线期 `POST /api/sessions/{id}/messages` 202（turn s2，cursor 11），宿主 lastSeq 11→22；t=2479ms 重试 `GET .../events` 带 `Last-Event-ID: 11`、`from=null`，失败 `net::ERR_INTERNET_DISCONNECTED`；横幅保持 | **PASS** | |
| 3 | 恢复网络 | 续读不重不漏 | online t=3990ms；t=4481ms 重连 `GET .../events`，`Last-Event-ID: 11`，`from=null`，200；画布 4 行（user 2 / assistant 2 / turn 2），第一问、第一答、第二问、第二答各 1 次；console 仅离线期 `ERR_INTERNET_DISCONNECTED` | **PASS** | 首连无游标不计重连；此后所有重连均带 11 |
| 3 | 关闭会话 | `session_ended` 后不重连 | `DELETE /api/sessions/{id}` 200 → `data-reason=session_ended`，横幅「会话已结束」；删除后新增 `/events` 0 条，3 秒后仍 0；总事件请求 4（snapshot 1 + 首连 1 + 失败重试 1 + 成功重连 1） | **PASS** | |
| 4 | 打开 ended 会话 | 只读回放、不回活流 | 列表项 `data-status=ended`；打开只发 `GET /api/sessions/{id}/history/events?from=0`；无 `/events`（非 history）、无 `/resume`、无 `/messages`；画布 2 行 / 1 轮；`data-reason=history_complete`，文案「回放完成」 | **PASS** | |
| 4 | Composer 只读 | 禁用并显示只读文案 | `composer-input` disabled=true、`composer-send` disabled=true；`composer-ended` 文案「会话已结束（只读）」；console 空 | **PASS** | |
| 5 | 事件 tab | 按 seq 有行、类型齐全 | 事件 tab 12 行，seq 0–11 升序；类型 `session/start, turn/start, user/message, step/start, context/assembled, model/request, assistant/chunk×3, model/response, step/end, turn/end`；筛选下拉列出全部类型 | **PASS** | |
| 5 | 筛选 `user/message` | 只剩该类型 | 选择后 1 行（seq=2，type=user/message）；恢复「全部」正常 | **PASS** | |
| 5 | 展开 JSON | 可读 | 展开 seq=2，`JSON.parse` 成功（265 字符），键 `schema_version,type,session_id,seq,ts,payload`，`payload.content=第一问` | **PASS** | |
| 5 | 消息「来源」跳转 | 跳到对应 seq 行并展开 | 先展开 seq=3；seq=2 未展开（false）→ 对话视图点「来源」→ 事件 tab `data-active=true`，等待 React effect 后 seq=2 `data-expanded=true`，`event-json` 可见且含「第一问」；console 空 | **PASS** | 首脚本在 effect 前读到瞬时 false，补测等待后为 true；无滚动定位（S0 未要求） |
| 5 | 事件视图直播追加 | 新行追加、原展开保留 | 事件视图 Composer 发「第二问」→ `POST .../messages`；行数 12→23（seq 12–22 追加），原 seq=2 保持 `data-expanded=true`；console 空 | **PASS** | |
| 6 | 三栏布局与右栏 | 三栏在位、右栏可折叠空态 | `app-ready` 3 个子元素：`ASIDE` 240px（left 0）+ `MAIN` 800px（left 240）+ `ASIDE[data-testid=right-rail]` 240px（left 1040）；viewport 1280，bodyScrollWidth 1280；右栏 `data-collapsed=false`，空态 `right-rail-empty` 文案「S0 暂无内容」，toggle 文案「收起」 | **PASS** | 补齐后复测；原缺陷见 Attention「已修复缺陷」 |
| 6 | 右栏折叠/展开 | 点 `right-rail-toggle` 折叠为窄条再展开 | 第一次点击：`data-collapsed=true`，rail 240→40px、MAIN 800→1000px、空态消失、toggle「展开」；第二次点击：恢复 rail 240px / MAIN 800px、空态重现、toggle「收起」；两次后 console 空 | **PASS** | |
| 6 | 左栏分组与状态点 | 按 workspace 分组、状态点正确 | 9 个 `session-group`，按 workspace 分组倒序；本次复测会话均为 ended，状态点全为 `bg-neutral-700`；此前实测 idle=`bg-neutral-500`；running 未观测（mock 轮次过快） | **PASS** | running 色值来自源码 `bg-sky-400`，本场未实测 |
| 6 | 打开会话的请求路径 | 请求面符合只读/活流预期 | 复用 ended 会话：`GET /api/health` → `GET /api/sessions` → `GET /api/sessions/{id}/history/events?from=0`；无 Last-Event-ID；末帧「回放完成」；三栏布局不变；console 空 | **PASS** | 场 6 的布局判据不依赖请求面，此项为请求面旁证 |
| 6 | 控制台 | 无 console error | 首访令牌弹窗、进入三栏、两次折叠/展开、打开 ended 会话全程 console error/pageerror 均 0 条 | **PASS** | |
| 6 | 令牌弹窗 | 轻量弹窗、不是登录页 | 清 localStorage 首访：`token-modal` 可见、`/api` 请求 0 条；form 320×180；标题「访问令牌」；input `type=password`；login/email 标记 0；URL 未跳转；console 空 | **PASS** | |
| 6 | 主观手感 | 人判断（代理代跑） | 深色主题；展开时左栏 240px / 主区 800px / 右栏 240px，折叠时主区 1000px / 右栏 40px；Composer 贴底；无横向溢出；截图 `/tmp/uat-run/s6-rerun-expanded.png`、`/tmp/uat-run/s6-rerun-collapsed.png`、`/tmp/uat-run/s6-token-modal.png` | **PASS（弱证据）** | 代理代跑，未经人确认；见 Attention 最弱证据 |
| 补充 | 空 fixture 错误横幅 | 画布出现 `PROVIDER_EXHAUSTED` 横幅 | 新建 `provider=mock`、`fixture=e2e/fixtures/exhausted.json`（空数组）的会话并发一句；请求序列含 `POST /api/sessions`、`events?snapshot=1`、`events`、`POST .../messages`；画布出现 1 条 `error-row`，`data-code=PROVIDER_EXHAUSTED`，文案「PROVIDER_EXHAUSTED：fixture 只有 0 条条目，第 1 次调用没有回复可用」；user 行 1、turn 行 1；无 stream-end；console 0 条 | **PASS** | 2026-12-10 16:59 补充实测；截图 `/tmp/uat-run/s7-error-banner.png` |

## Attention

**执行者 / 判决者**：独立 UAT 代理（非实现者），同一代理执行并判决；场 6 依 2026-12-10 人授权代跑。**时间**：2026-12-10 16:51–16:59（Asia/Shanghai）；场 6 在 `RightRail` 补齐后于 16:57 复测，错误横幅于 16:59 补充实测。所有证据均来自真实浏览器（Playwright Chromium 对 `http://127.0.0.1:19420/`）与真实宿主 HTTP（`127.0.0.1:19410`），未引用仓库已有 E2E 结果。

**判决汇总**：场 1–6 **全部 PASS**。场 6 原「右栏缺失」缺陷已在同日修复并复测通过；空 fixture 的 `PROVIDER_EXHAUSTED` 错误横幅也于 16:59 实测通过（观察表「补充」行）；UAT 全过，本 change 可进入归档（其余门禁另判）。

**已修复缺陷（场 6，2026-12-10）**：
- 原现象：壳只有左栏（240px）+ 中栏，无第三栏、无右栏折叠按钮、无空态右栏。
- 原复现：带令牌打开 `http://127.0.0.1:19420/`，`app-ready` 只有 `ASIDE` 与 `MAIN`，`[data-testid*="rail"]`/`[data-testid*="right"]` 与「折叠/展开」按钮均为 0。
- 期望来源：`openspec/changes/shell-s0-skeleton/design.md` 第 33/54 行（三栏壳、`RightRail.tsx` 可折叠右栏壳）与 `verification-contract.md`（「右栏预留壳」人裁项）。
- 修复与复测：`shell/src/components/RightRail.tsx` 已补并由 `shell/dist` 重新构建；复测三栏 240/800/240、空态「S0 暂无内容」、toggle 折叠为 40px/展开回 240px 均通过，console 空（证据见观察表场 6 行）。

**最弱证据**：
1. 场 6 主观手感为代理代跑（人未确认）；三栏与折叠有客观尺寸证据，但不能替代人的观感判断。
2. 场 2 的 snapshot 基线首次在空会话上未采样到（本无基线内容）；可见性证据来自补充观测的网络延迟 500ms 条件，属人为网络条件。
3. running 状态点未实测（mock 轮次过快），仅源码旁证；本次复测左栏 9 组均为 ended，idle 点沿用修复前同一实现的观测。
4. 场 6 复测只覆盖布局/右栏/折叠/令牌/console，未重跑场 1–5；右栏改动不触及那些数据路径，但严格证据链仍是分开的两轮。

**跳过项**：
- 场 6 的「滚动跟随」未测：不在本次委托的场 6 判据内；S0 `tasks.md` 也未列，属手册与任务清单的覆盖差。错误横幅已于 2026-12-10 16:59 用空 fixture 实测通过（观察表「补充」行），不再列为跳过。
- 真实模型端点验收属另一道门禁（`shell-s0-skeleton-real-endpoint.md`），不在本 UAT 场次内。
