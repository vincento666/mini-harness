# Tasks

壳测试自成三层（PRD §8.2）：vitest core/runtime、组件 RTL、Playwright E2E；**不新增 Python 缝、不改 `src/`**。实现顺序：纯投影 → 组件 → 接管 → E2E。每条判据先红后绿；一次提交只覆盖同一 seam 上相邻的 1–2 个 task。

## 1. 流式与过程

- [x] 1.1 判据：`assistant/chunk` 的 `text-delta`/`reasoning-delta` 按 `(step_id, block_index)` 累积；`block-start` 建块、`block-end` 收束；同一 chunk 重复送达因 `seq` 去重只累积一次；无 `id` 的 ephemeral delta 帧不移动游标、不进画布；`model/response` 到达后定稿文本替换缓冲、迟到 chunk 被 `finalized` 丢弃（vitest，`shell/tests/core/stream.test.ts`）
- [x] 1.2 实现 `core/stream.ts` 与 `core/reduce.ts`/`core/transcript.ts` 的流式行接入，到 1.1 绿
- [x] 1.3 判据：思考行三态——流式中摘要取最新非空行、展开后不跟随、`model/response` 后摘要回首个非空行；`model/response.interrupted` 标记「被打断」；`model/attempt.partial_blocks` 显示为临时 interrupted，下一次 attempt/定稿后移除；刷新重放后正文与思考文本与刷新前相等（vitest）
- [x] 1.4 实现 `core/transcript.ts` 的 reasoning/attempt 行与 `ReasoningRow.tsx`，到 1.3 绿
- [x] 1.5 判据：相位按优先级推导（审批/问答 > 重试 > 运行中工具 > 思考/生成/规划 > 等首 token）；等首 token 行在首 chunk 或 `tool/call` 到达后消失，>10s/>30s 文案由 ticker 驱动；静态文本、无动画（vitest + RTL 假时钟）
- [x] 1.6 实现 `core/phases.ts`、`StatusRow.tsx` 与 runtime ticker，到 1.5 绿
- [x] 1.7 判据：同一步连续 `model/retry` 只渲染一行「正在重试（第 n 次）」并显示已等待；后续成功保留静态「已重试」；不显示倒计时/`∞`（vitest）
- [x] 1.8 实现 retry 折叠，到 1.7 绿
- [x] 1.9 判据：`turn/end` 后该轮过程行折叠为摘要，回答正文不折叠；摘要数字取 `steps`/`tool_calls`，时长取 `turn/start.ts`→`turn/end.ts`；过程统计 `已编辑 N 个文件` 按路径去重、读取/命令按调用计、零项省略；用户展开过的轮不再自动折叠（vitest）
- [x] 1.10 实现 `turn-summary` 行、`TurnSummaryRow.tsx` 与 store 的 `touchedTurns`/`expandedTurns`，到 1.9 绿
- [x] 1.11 判据：位于底部时新流式内容自动跟随；上滚后视口不动、出现「↓ 回到最新」与未读计数；点击回底清零并恢复跟随；流式结束不强制拉回（Playwright）
- [x] 1.12 实现滚动跟随 store 意图与 `BackToBottom` 组件，到 1.11 绿

## 2. Composer、命令与取消

- [x] 2.1 判据：草稿按会话保留，切换 A→B→A 后文本与光标恢复；审批/问答接管后 durable 应答到达恢复原草稿与焦点；发送成功焦点留在 composer（RTL + Playwright）
- [x] 2.2 实现 `drafts` store、焦点保存/恢复与 Composer 接缝，到 2.1 绿
- [x] 2.3 判据：`running` 时显示停止按钮，`POST /cancel` 202 后显示「正在取消」并禁用重复点击，durable `turn/end` 后恢复；200 `cancelled:false` 恢复按钮；`ended`/只读/接管期间不可发送且原因在 placeholder（RTL + Playwright）
- [x] 2.4 实现取消调用与 Composer 状态机，到 2.3 绿
- [x] 2.5 判据：输入 `/` 打开目录面板（`GET /commands?session_id`），选中插入 `/<name> `；Enter 命中目录走 `POST /commands`（`name` + 剩余文本），202/200 分别按排队/输出处理；未知 `/xxx` 不发请求、显示「未知命令」、保留草稿；目录请求失败不阻断普通消息（vitest + RTL + Playwright）
- [x] 2.6 实现命令目录缓存、`SlashCommandPanel.tsx` 与 Enter 路由，到 2.5 绿

## 3. 工具卡与详情

- [x] 3.1 判据：`tool/call`+`tool/result`+`tool/cancelled` 投影四态；意图分类 terminal/read/diff/search/generic；摘要按工具名与 `arguments` 派生（bash 首行、read 路径、write/edit 路径 + `+n −n`、memory topic/action、goal action、todo 数量、subagent task 首行、present path）；未注册工具落通用卡；失败卡与成功卡同高同密度（vitest + RTL）
- [x] 3.2 实现 `core/tools.ts`、`ToolRow.tsx` 与展开体，到 3.1 绿
- [x] 3.3 判据：独立「详情」按钮打开右栏工具详情；Summary/Payload/Result/Timing 四 tab 只读，Timing 用 `step/start`→`step/end`，未结束显示「进行中」；无 Schema tab；点击摘要只做行内展开（RTL + Playwright）
- [x] 3.4 实现 `RightRail` 工具详情页签与选中态，到 3.3 绿

## 4. 审批、问答与子代理

- [x] 4.1 判据：`approval/request` 原位接管 composer（不出现画布占位卡），显示工具名/命令或路径/理由/一次性批准拒绝；提交走 `/approvals`；durable `approval/response` 后恢复；404 优雅退场不弹错；同一时刻只显示一个待决（vitest + RTL + Playwright）
- [x] 4.2 实现 `core/pending.ts` 审批队列、`ApprovalBar.tsx` 与 composer 接管，到 4.1 绿
- [x] 4.3 判据：超时按 `capabilities.approval_timeout_seconds` 倒计时；`0` 为正计时+「无限等待」+取消入口；归零不改判定，`approval/response(UNAVAILABLE)` 后工具卡显示「审批已超时，工具被拒」与文字引导，不显示「已批准」（vitest 假时钟 + Playwright）
- [x] 4.4 实现倒计时数学、ticker 与超时呈现，到 4.3 绿
- [x] 4.5 判据：`question/asked` 同款接管，选项与自由输入提交走 `/questions`；`question/answered` 只定稿一次；404 优雅退场；`ask_user` 的 `tool/result(QUESTION_UNAVAILABLE)` 也退场并显示「问题未决」（vitest + Playwright）
- [x] 4.6 实现 `QuestionBar.tsx` 与问答收口，到 4.5 绿
- [x] 4.7 判据：`subagent` 卡显示任务首行/耗时/最终文本；会话头目录只列 `parent_session_id` 匹配且已收尾的子会话，点击进入只读回放；运行中子会话不出现假行；左栏仍不列子会话（vitest + Playwright）
- [x] 4.8 实现子代理卡与 `SubagentDirectory.tsx`，到 4.7 绿

## 5. 回放、安全与门禁

- [x] 5.1 判据：`/history/events` 只读回放同样渲染流式定稿行/工具卡/审批戳/问答戳/轮摘要，但 Composer 与接管条禁用、无操作按钮、不发任何写请求（Playwright）
- [x] 5.2 实现只读模式的富行禁用姿态，到 5.1 绿
- [x] 5.3 判据：捕获 mock 会话的 durable 帧到 `shell/tests/fixtures/`（含 `attempt`：先 partial 后 error 再重试成功的 fixture）；壳 reducer 对同一帧的文本/工具/轮摘要快照稳定；非法/未知 payload 不崩；payload 含 HTML 时按文本渲染、无 `innerHTML`；边界扫描仍全绿（vitest + 源码扫描）
- [x] 5.4 实现 fixtures、快照断言与必要的捕获脚本，到 5.3 绿
- [x] 5.5 判据：Playwright 覆盖 S1 全链路——流式定稿不重复、状态行退场、轮折叠、失败工具卡、审批批准/拒绝、问答、`/` 命令、停止取消、409 队列满不丢草稿；断线续读由 `session-stream.spec.ts` 覆盖；`scripts/shell-gates.sh` 全绿（E2E + 边界扫描）
- [x] 5.6 实现/补齐 E2E 场景与 shell-gates 文档，到 5.5 绿

## 6. 收尾

- [x] 6.1 真实端点验收（OpenRouter `qwen/qwen4-35b-a3b`：经控制面跑一轮含流式正文、一次 write 审批、拒绝/批准后继续、取消后 interrupted；记录 `docs/verification/shell-s1-conversation-real-endpoint.md`）
- [x] 6.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/shell-s1-conversation-uat.md`）
- [x] 6.3 变异测试一轮（记录 `docs/verification/shell-s1-conversation-mutation.md`；种子取验证契约坏法清单，至少覆盖定稿替换、重试折叠、轮折叠、审批超时、404 退场、工具失败态、流式跟随）
- [x] 6.4 Learning Gate（新增 L-160–L-162；收件箱仍超 15 条，本轮 NO-PROMOTION）
