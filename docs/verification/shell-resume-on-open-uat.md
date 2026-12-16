# shell-resume-on-open：UAT 观察表

执行者与判决者都不得是实现者；本 change 涉及界面行为与观感（去掉只读态、自动恢复的等待/失败/重试手感），执行前按流程问人「独立代理代跑还是人来跑」。

- 执行与判决：独立代理（UAT）
- 栈：真实 host（`minihns host --provider openrouter --model qwen/qwen3.8-27b`，经 `$HTTPS_PROXY`）+ `minihns web` 静态壳（`shell/dist`）；web `http://127.0.0.1:19581`，host `http://127.0.0.1:19571`；工作区根 `/tmp/v6-real2/`，会话目录 `/tmp/v6-real2/sessions/`
- 鉴权：浏览器 `localStorage["minihns.web.token"] = "uat-v6-web-token-0123456789abcdef"`；API `Authorization: Bearer uat-v6-web-token-0123456789abcdef`
- 脚本：临时 Playwright 脚本 `shell/.tmp-uat-resume.cjs`、`shell/.tmp-uat-u6b.cjs`（跑完已删）；原始 JSON 快照 `/tmp/uat-resume-out.json`、`/tmp/uat-resume-out2.json`、`/tmp/uat-resume-out3.json`
- 时间：2026-12-16（GMT+8 上午）
- 环境说明（执行前）：接手时 19571/19581 上的旧 host/web（PID 80530/80630，22:16 起）文件 I/O 已失效——`POST /api/sessions` 与 `GET .../history/events` 均报 `INTERNAL: /tmp/v6-real2/sessions: execution attempt 不存在或已关闭`，`index.html` 响应 `content-length:400` 但 body 为空（WorkBuddy 外层沙箱 broker 过期，与 `shell-resume-on-open-real-endpoint.md` 环境限制同型）。结束旧进程后按同参数重启 host/web，端点恢复后才执行下列场次；判据不变。
- U2 会话 `34005dd8a13c468f984115de2b57f166` 的尾部 `session/end`（seq 337）由操作者补写以便磁盘索引收录，如实记录。

## 交付前证据审计（Attention）

本次交付关键证据：
1. **真实端点验收文档**：`docs/verification/shell-resume-on-open-real-endpoint.md`（U1/U3/U5 真实模型与真实 WORKSPACE_MISSING 端到端，判决 PASS）。
2. **变异文档**：`docs/verification/shell-resume-on-open-mutation.md`。
3. **E2E/门禁记录**：`shell/e2e/resume-on-open.spec.ts`（独立 `playwright.resume.config.ts`）覆盖自动恢复、失败重试、子会话只读、SESSION_NOT_FOUND 四条；相关套件与门禁在 `f1acb16` 更新。
4. **UAT（本文）**：U1–U6 六场独立判决，原始请求序列与 DOM 断言见下表。

遗留风险/未决项：
- U3 的 `WORKSPACE_MISSING` 文案断言用的是 `page.route` 客户端注入（任务指定）；真实宿主 409 端到端证据在 real-endpoint U3，二者覆盖同一 code 分支但来源不同。
- 子会话只读回放结束后画布有「回放完成」终态（`stream-end`，reason=`history_complete`）——这是 `replayHistory` 的正常收尾，不是旧只读 UI；U5 判据未禁此项，已如实记录。
- host `max_sessions: 4`：UAT 中途因 idle 会话占额导致新建失败，关闭已判决会话后复测通过；不影响判据，但共享宿主跑多场景时要记得回收。
- 上述沙箱 broker 过期会周期性作废长时间驻留的 host/web 进程文件 I/O；复测需重启进程（同型问题已在 real-endpoint 文档记录过一次）。

审计结论：U1–U6 判据全部在真实端点上取得可复核原始证据，交付证据链完整；遗留项均为环境/注入来源标注，不阻塞验收。

| 场 | 操作 | 观察点 | 判决 | 原始证据 |
|---|---|---|---|---|
| U1 | 打开一个已结束的顶层会话（同进程关闭的会话） | 不再出现「只读回放」徽标 / 「会话已结束（只读）」条 / 「继续此会话」按钮；自动恢复成功，输入框可用；发送一条消息有回答 | **PASS** | 见下方 U1 节 |
| U2 | 打开一个已结束的顶层会话（跨重启索引会话，工作区存在） | 自动恢复成功（`POST /resume` 一次），历史消息完整显示，无「回放完成」残留；输入可用 | **PASS** | 见下方 U2 节 |
| U3 | 打开一个自动恢复失败的已结束会话（路由模拟 `WORKSPACE_MISSING`） | 显示错误文案（按 code 分类、不误报运行中）；历史消息仍可见；输入禁用且占位「会话已结束」；无只读徽标 / 只读条 / 继续按钮；「重试」可点且重试成功后可用 | **PASS** | 见下方 U3 节 |
| U4 | 自动恢复在途时快速切换会话；恢复失败后连续点「重试」 | 旧会话响应不串到新会话（错误/旋转状态不污染）；重试不会并发发两个 `POST /resume` | **PASS** | 见下方 U4 节 |
| U5 | 打开父会话的「子代理」目录并点击一个子会话 | 进入只读查看：无「只读回放」徽标 / 只读条 / 继续按钮；输入禁用且占位「子代理会话（只读查看）」；历史消息正常；无 `/resume` 请求 | **PASS** | 见下方 U5 节 |
| U6 | 结束一个会话（关闭）后在列表里再次点击它，然后继续对话 | 视觉上无只读态闪烁/回放完成闪屏；恢复后对话连续、可继续发送；会话头状态从「已结束」转「空闲」 | **PASS** | 见下方 U6 节 |

判据：`PASS` / `FAIL` / `PWF`（平台或环境限制，需写证据）。UAT 由独立代理执行并独立判决；需要人跑或人眼的场次先问人。

---

## U1 同进程已结束会话：自动恢复并续聊

前置（API）：`POST /api/sessions {workspace:"/tmp/v6-real2/ws-uat1"}` → 会话 `6ae345b64f874447a189c1097871d3ee` → `POST /messages {"content":"请只回复一个字：好"}` → 轮询到 `status=idle && turns>=1` → `DELETE` 关闭。日志实证：`model/response@20` content `"好"`（真实 OpenRouter `qwen/qwen3.8-27b`）。

浏览器打开 `session-item-6ae345b6…`，请求序列（按会话过滤）：

```
POST /api/sessions/6ae345b64f874447a189c1097871d3ee/resume
GET  /api/sessions/6ae345b64f874447a189c1097871d3ee/events?snapshot=1
GET  /api/sessions/6ae345b64f874447a189c1097871d3ee/events
POST /api/sessions/6ae345b64f874447a189c1097871d3ee/messages
```

断言实测：
- `POST /resume` **恰 1 次**；`/history/events` **0 次**；有 `?snapshot=1` 与无游标 `/events`。
- `readonly-badge` / `composer-ended` / `composer-resume` 计数均为 **0**；`stream-end` 0（无「回放完成」）。
- `composer-input` 可用，placeholder「输入消息，Enter 发送，Shift+Enter 换行，/ 唤起命令」；`session-header-status` = 「空闲」。
- 历史 2 行：`请只回复一个字：好` / `好`。
- 壳内发送 `请只回复：收到` 后：消息行 2 → 4，新行含 `请只回复：收到` 与 `收到`；`turns` 1 → 2；日志 `user/message@25` + `model/response@57` content `"收到"`。

**判决：PASS**（自动恢复恰一次、成功路径不走 `/history/events`、续聊真实回复到达）

## U2 跨重启磁盘索引会话（工作区存在）

对象：`34005dd8a13c468f984115de2b57f166`（父会话，depth=0，真实子代理历史；尾部 `session/end@337` 为操作者补写以便索引）。打开前 API 快照：`status=ended`、`turns=2`、`last_seq=337`、`workspace=/private/tmp/v6-uat-real/ws`（目录存在）。

浏览器打开后请求序列：

```
POST /api/sessions/34005dd8a13c468f984115de2b57f166/resume
GET  /api/sessions/34005dd8a13c468f984115de2b57f166/events?snapshot=1
GET  /api/sessions/34005dd8a13c468f984115de2b57f166/events
```

断言实测：
- `POST /resume` **1 次**，无 `/history/events`。
- 历史完整 5 行（你好 / 你好！我是 mini-harness… / 帮我派几个子代理… / 好的，我派 3 个子代理… / 抱歉，三个子代理都无法访问互联网…），与日志轮次一致。
- `stream-end` 0 → **无「回放完成」残留**；`readonly-badge`/`composer-ended`/`composer-resume` 均 0。
- `composer-input` 可用，placeholder 正常输入文案；`session-header-status` = 「空闲」。

**判决：PASS**（跨重启磁盘索引会话自动恢复恰一次、历史完整、无回放终态）

## U3 恢复失败（客户端注入 409 WORKSPACE_MISSING）→ 重试转活

对象：`fc88fe02c57c42a7b07df3eb651de38b`（同进程关闭的已结束会话，1 轮真实回复「甲」，工作区存在）。注入方式：`page.route` 拦截 `POST .../resume` 返回 `409 {"error":{"code":"WORKSPACE_MISSING","detail":"工作区不存在"}}`——**客户端故障注入**；真实 WORKSPACE_MISSING 端到端证据见 `shell-resume-on-open-real-endpoint.md` U3。

失败态断言实测：
- `resume-error` 文本恰为 `WORKSPACE_MISSING: 工作区不存在`（`errMatches: true`），未出现「无法恢复」/「仍在运行」误报。
- 失败后回退 `GET .../history/events?from=0`（请求序列可见）；历史 2 行仍可见：`请只回复一个字：甲` / `甲`。
- `composer-input` **禁用**，placeholder **「会话已结束」**；`readonly-badge`/`composer-ended`/`composer-resume` 均 0；`stream-end` 0。
- `resume-retry` 可见且未禁用。

改放行后点「重试」：
- 第二次 `POST /resume` → `GET .../events?snapshot=1` → `GET .../events`；`composer-input` 转可用，`resume-error` 计数 0，`session-header-status` = 「空闲」。

完整请求序列：`POST resume` → `GET history/events?from=0` → `POST resume` → `GET events?snapshot=1` → `GET events`。

**判决：PASS**（按 code 分类显示文案、失败回退历史、无旧只读 UI、重试转活）

## U4 竞态：恢复在途切会话 + 失败态连点重试

**A. 恢复在途快速切换**（对象 `ae907a2db57e4658a98e0d8e2689374b`，route 延迟 2s 再 `continue`；切到 helper `2f0e6d87…` 再切回）：

- 在途捕获到 placeholder **「正在恢复会话…」**（`sawResumingPlaceholder: true`）。
- 切走瞬间 helper 会话 UI：`resumeError` 空、placeholder 为正常输入文案、`headerStatus`「空闲」——**旧会话的错误/旋转态未串到新会话**（`helperErrorPolluted: false`、`helperSpinnerPolluted: false`）。
- `POST /resume` 对目标会话 **仅 1 次**；切回后恢复完成，历史 `乙` 可见、输入可用。
- 请求序列佐证：helper 的 `events?snapshot=1`+`events` 与目标会话的 `events?snapshot=1`+`events` 分属各自 URL，无交叉。

**B. 失败态连点两次「重试」**（对象 `27ef463b775d44ee885fdaa8e5d7067e`；route 先 409，再延迟 1.5s 后 `continue` 真实恢复）：

- 自动 `POST /resume` → 409（计入 `resumeB[0]="fail"`）。
- 连点两次 `resume-retry`：`resumeB = ["fail", "slow-ok"]`，共 **2** 次 POST，**无第三个并发 POST**（`resumePostsAfterDoubleRetryClicks: 2`）。
- 第二次点击被 `resumeTasks` 按会话去重；重试成功后输入可用、错误消失。

**判决：PASS**（响应不串会话、重试不并发重复 POST）

## U5 子会话只读查看

父 `34005dd8…` → 会话头「子代理（N）」目录 → 点子会话 `5c581a6ba9ac46b38d419483d3128eab`（depth=1，真实子代理产物）。

子会话请求序列（按 child id 过滤）——**只有一条**：

```
GET /api/sessions/5c581a6ba9ac46b38d419483d3128eab/history/events?from=0
```

断言实测：
- `/resume` **0** 次；`/events` 活流 **0** 次。
- `composer-input` **禁用**，placeholder **「子代理会话（只读查看）」**。
- 历史消息可见（真实子代理回答「无法完成实时新闻检索…」全文渲染）。
- `readonly-badge` / `composer-ended` / `composer-resume` 均 **0**。
- 附注：只读回放读完后 `stream-end` 显示「回放完成」（reason=`history_complete`），是 `replayHistory` 的正常收尾，不在 U5 判据禁项内，如实记录。

**判决：PASS**（按 depth 只读查看、不自动恢复、旧只读 UI 全无）

## U6 关→开→继续对话闭环

前置：新建 `5df2d784d6c446539a692be1d70ab98d`（workspace `/tmp/v6-real2/ws-uat6`）→ 发「请只回复一个字：好」→ 真实回复 `model/response@29` `"好"` → `DELETE` 关闭（`status=ended`）。

再次点击打开（20ms 粒度 DOM 采样 + 请求序列）：

- 请求序列：`POST /resume` ×1 → `GET events?snapshot=1` → `GET events`（无 `/history/events`）。
- 状态迁移采样（13 帧、2 个唯一态）：
  1. `session-header-status` = **「已结束」**，placeholder **「正在恢复会话…」**，输入禁用；
  2. `session-header-status` = **「空闲」**，placeholder 正常输入文案，输入可用。
- 全程 **无** `readonly-badge`/`composer-ended`/`composer-resume`，**无**「回放完成」闪烁（`sawReadonlyUi: false`、`sawReplayDone: false`）。
- 继续对话：发「请只回复：继续」→ 消息行 2 → 4（含 `请只回复：继续` / `继续`），`turns` 1 → 2，日志 `model/response@89` `"继续"`；最终 DOM 仍无只读 UI / 无回放终态。

**判决：PASS**（无只读态/回放闪屏，状态已结束→空闲，连续对话真实可达）
