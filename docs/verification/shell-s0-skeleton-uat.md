# shell-s0-skeleton — UAT 场次手册

**状态**：**待跑（S0 提案阶段骨架）**。执行者与判决者均须不是实现者；标 🙋 的场次涉及 UX 手感，**必须先问人「继续代跑还是人来跑」**，人未确认不得记为通过。观察表必须同时有「原始证据」与「判决」两栏（ADR-0050）。

本 change 只交付壳 S0：令牌门禁、会话列表/新建/关闭、首屏两段式、seq 去重、轮对齐分页、事件时间线最小版、断线重连、已结束会话只读回放。**不含**流式正文、工具卡、审批卡与视觉细节。

## 跑之前的准备

```bash
cd /Users/vincento/work/develop/mini-harness
npm --prefix shell ci
npm --prefix shell run build

export MINIHNS_HOST_TOKEN="svc-token-0123456789abcdef0123456789"
export MINIHNS_WEB_TOKEN="usr-token-0123456789abcdef0123456789"

uv run minihns host --http --port 19410 \
  --workspace .tmp/uat-shell --session-dir .tmp/uat-shell/sessions &

uv run minihns web --port 19420 --upstream http://127.0.0.1:19410 \
  --static-dir shell/dist &
```

浏览器打开 `http://127.0.0.1:19420/`。mock 会话的 `fixture` 用 `tests/fixtures/scenarios/hello/turns.json`；断线场次另用含 `bash sleep` 的 fixture。

## 场次

### 场 1 — 首访与令牌门禁

清空 localStorage；打开壳。期望：只有令牌弹窗，DevTools Network 没有 `/api` 数据请求。输入错令牌 → 401 后回弹窗，URL/错误文案/控制台均无令牌。输入正确令牌 → 列表出现。

### 场 2 — 新建、发送与投影

新建 mock 会话（fixture 指向 hello）。先看到 snapshot 骨架，再补齐消息。发送一句 → 用户气泡一次、assistant 回答一次。刷新页面 → 消息与轮分隔不变、无重复。

### 场 3 — 断线重连

用慢 fixture 开一轮（`bash sleep`）。在 Network 面板切 Offline，数秒后恢复。期望：出现「连接中断，正在恢复…」；重连请求带 `Last-Event-ID`；最终消息不重不漏。再删除该会话，确认收到 `session_ended` 后 3 秒内无新 `/events` 请求。

### 场 4 — 已结束会话只读回放

关闭一个空闲会话，列表里点开。期望：只发 `/history/events?from=0`，收到 `history_complete` 即停；Composer 禁用并写「会话已结束（只读）」；无 `/events`、`/resume`、`/messages`。

### 场 5 — 事件时间线与来源

切到「事件」tab：按 seq 列出 durable 类型（含 tool/approval/未知类型），展开 JSON、类型筛选可用；点画布消息的来源能跳到对应 seq 行。

### 场 6 🙋 — 布局与手感（先问人）

三栏布局（右栏可折叠且为空态）、左栏分组与状态点、滚动跟随、错误横幅、token 弹窗的可用性。由人判断是否可接受，或授权代跑。

## 观察表

| 场次 | 步骤 | 期望 | 原始证据 | 判决 | 备注 |
|---|---|---|---|---|---|
| 1 | 清空 localStorage 打开 | 只弹窗、零数据请求 | 待填 | 待判决 | |
| 1 | 错令牌 | 401 回弹窗、无泄漏 | 待填 | 待判决 | |
| 2 | 新建 mock 会话 | 先基线后补齐 | 待填 | 待判决 | |
| 2 | 发送并刷新 | 消息一次、刷新幂等 | 待填 | 待判决 | |
| 3 | Offline → 恢复 | 续读无重复缺口 | 待填 | 待判决 | |
| 3 | 关闭会话 | `session_ended` 后不重连 | 待填 | 待判决 | |
| 4 | 打开 ended 会话 | 只读回放、不回活流 | 待填 | 待判决 | |
| 5 | 事件 tab | seq/类型/展开/跳转 | 待填 | 待判决 | |
| 6 | 布局与手感 | 人判断 | 待填 | 待判决 | 🙋 先问人 |

## Attention

（交付前证据审计时补：哪一条证据最弱、哪一步被跳过、事后看哪里冒险。）
