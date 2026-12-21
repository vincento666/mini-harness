# subagent-live-visibility：UAT（场次骨架 + 2026-12-20 独立执行记录）

> propose 时立骨架，apply 后由**独立代理**跑并独立判决（执行者与判决者都不是实现者）；只有 tty 交互、屏幕观感等真正需要人的场次才升级给人。表没填完这个 change 不得归档、不得合入 `main`。

**回填（2026-12-21）**：观察表的 U2 / U3 / U4 / U6 四行按 **2026-12-20 同一轮已验收证据**（`subagent-live-visibility-uat-evidence-2026-12-20/u1-u5.json`）逐项回填，只搬运读数、不重新跑、不改任何数值。**判决归属要说清**：该轮独立代理的判决只覆盖 U1 与 U5（U1/U5 **PASS**）；U2/U3/U4/U6 的读数出自同一轮的证据 JSON，**没有**被独立代理按场单独判决，故记「PASS（读数回填，非该场单独委派判决）」。U3 的「`turns` 单调增长」子项在本轮读数里没有出现（子会话只开了一轮，`turns` 恒为 `1`），记「未验证（场次缺口）」。

**总判决**：**不能记为整体 PASS**——U1 / U5 独立判决 PASS，U2 / U3（除 `turns` 子项）/ U4 / U6 读数回填 PASS，U3 的 `turns` 子项**未验证（场次缺口）**，真实端点 4.1 仍 **BLOCKED**（本沙箱无 provider 密钥，且无 `-real-endpoint.md`）。本 change 目前不具备归档条件；本轮只做 4.5 主规格 sync。

**前置**：宿主已用 `--session-dir <dir> --allow-auto-approval` 起好，壳连上；mock provider 能跑「父派一个慢子会话」的 fixture；真实端点场次另记在 `-real-endpoint.md`。

## 场次与观察表

| # | 场次 | 操作 | 观察点 | 原始证据（命令 + 退出码 + 产物路径） | 判决 |
|---|---|---|---|---|---|
| U1 | 运行中子会话可打开 | 父会话派一个慢子会话，父轮未结束时点开该子行 | 画布出现子会话自己的记录；composer 只读；无审批/问答控件 | 见下 §本轮执行记录 U1；`subagent-live-visibility-uat-evidence-2026-12-20/`（`u1-u5.json`、`u1-dom-running.json`、`u1-child-open-running.png`、`u1-child-step2.png`、`child-sse.jsonl`、`progress.log`） | **PASS**（2026-12-20，独立代理） |
| U2 | 打开不等于运行 | 同上，打开子会话后 `GET /sessions/{id}` | 子会话状态仍是 `running`；壳没有发出 `POST /messages` / `POST /resume` | **读数回填（2026-12-21）**：`u1-u5.json` → `u1_child_detail_after_open.body.status = "running"`（`last_seq=6`）；`u1_requests_on_open` 恰三条全 GET（`/events?snapshot=1`、`/commands?session_id=<child>`、`/events`）；全轮 `requests` 41 条里唯一的 POST 是开子会话**之前**的父 `POST /api/sessions/<parent>/messages`，无 `POST /messages`、无 `POST /resume` | **PASS（读数回填，非该场单独委派判决）** |
| U3 | 直播跟着写 | 子会话仍在跑时继续观察 | 新记录到达后画布追加；`turns` / `last_seq` 单调增长 | **读数回填（2026-12-21）**：`u1_sample1`（第一条慢命令运行中）`api_last_seq=6`、DOM「第 1 轮 · 第 1 步」→ `u1_sample2`（第二条慢命令运行中）`api_last_seq=13`、DOM「第 1 轮 · 第 2 步」，两次 `match=true`；子日志 `step/start` 1→2 条、`max_seq` 6→13。**`turns` 两次都是 `1`**：子会话只开了**一轮**（`turn/start=1`），故「`turns` 随新一轮增长」这条子项在本轮读数里无法观察 | **PASS（`last_seq` 与画布追加，读数回填）**；`turns` 单调增长子项 **未验证（场次缺口）** |
| U4 | 收尾收敛 | 等子会话结束 | 流以 `stream/end` 收口（不是断线），行状态变 `ended`，再点开是只读回放 | **读数回填（2026-12-21）**：`child_sse_summary.end = {"reason":"session_ended"}`（20 帧，最后一帧是 `stream/end`）；`u1_row_status_after_end = "ended"`；收尾后点开发 `GET /api/sessions/<child>/history/events?from=0`（`u5_replay_requests`），`u5_replay_dom.header_status = "已结束"`、`stream_end = "history_complete"`、composer 仍只读 | **PASS（读数回填，非该场单独委派判决）** |
| U5 | 侧栏父子关系 | 看侧栏 | 父行下有子行（一层）；子行不参与工作区分组 | 见下 §本轮执行记录 U5；`subagent-live-visibility-uat-evidence-2026-12-20/`（`u5-sidebar-dom-running.json`、`u5-sidebar-dom-ended.json`、`u5-sidebar-child-nested.png`、`u5-child-replay.png`、`u1-u5.json`） | **PASS**（2026-12-20，独立代理） |
| U6 | 父流不受污染 | 同时订阅父会话 | 父流里没有子会话的 `session_id` / `session/start` | **读数回填（2026-12-21）**：`parent_sse_summary` = 12 帧、`session_ids` 只有父会话、`child_session_id_seen=false`、`child_session_start_seen=false`；`u1_parent_canvas_has_child_id=false`、`u1_parent_leaks_child_answer=false`、`u1_parent_leaks_child_command=false` | **PASS（读数回填，非该场单独委派判决）** |

## 本轮执行记录（2026-12-20，独立代理；仅 U1 / U5）

**结论**：U1 **PASS**，U5 **PASS**；两条均无 FAIL、无 BLOCKED。

**环境（真实栈，非 mock 壳）**

- 被测提交：`change/subagent-live-visibility@c44714a5f606964b0758f1ffa405f8734c037a1b`（本地 `uat/subagent-live-visibility-c44714a`，未推送、未合并）。
- 数据面：真实 `minihns host --http` 子进程（`--session-dir` / `--workspace` 均为临时目录、`--allow-auto-approval`）。
- 控制面：真实 `minihns web --upstream <host> --static-dir shell/dist`；`shell/dist` 由本提交 `npm ci && npm run build` 产出。
- 浏览器：真实 Chromium `159.0.8154.6`（Playwright 1.65.2，headless，1440×900）。
- 模型侧：`--provider mock --fixture`（按本文件前置；真实端点属 4.1，不在本场）。
- 驱动脚本：`subagent-live-visibility-uat-evidence-2026-12-20/scripts/uat_u1_u5.mjs`；两轮：`run-a-ungrouped/`（未声明工作区）与顶层（声明「UAT 工作区」）。下述结论取顶层一轮，`run-a` 作复现对照。
- 退出码：脚本 `exit=0`。运行日志：`host.log`、`web.log`、`progress.log`。

**U1 观察（运行中子会话可打开）**

1. 父轮未结束时侧栏已出现子行（`data-subagent="true"`、`data-status="running"`），会话头子代理目录显示「子代理（1）」且条目文本为「慢任务 running」。证据：`u1-subagent-directory-running.png`、`u1-u5.json.directory_entries`。
2. 点开子行只发 `GET /api/sessions/<child>/events?snapshot=1` 与后续 `/events`；**没有** `/history/events`，**没有** `POST /messages`，**没有** `POST /resume`。证据：`u1-u5.json.u1_requests_on_open`。
3. 画布切到子会话自己：`session-canvas[data-session-id]` 与 `session-header-id[title]` 都等于子会话 id，标题「慢任务」，状态「运行中」；画布文本只含子会话的 `bash · sleep 35`、`先跑第一条慢命令` 等记录。证据：`u1-dom-running.json`、`u1-child-open-running.png`。
4. `turns/steps` 与子日志一致：第一次采样（第一条慢命令运行中）API `turns=1`、子日志 `turn/start=1`、`step/start=1`，DOM「第 1 轮 · 第 1 步」；第二次采样（第二条慢命令运行中）API `turns=1`、子日志 `step/start=2`，DOM「第 1 轮 · 第 2 步」，两次均 `match=true`。`created_at` 在 running→ended 间不变（`2026-12-20T11:36:33.488103+00:00`）。证据：`u1-u5.json.u1_sample1/u1_sample2/u1_child_detail_ended`、`u1-child-step2.png`。
5. 只读：`composer-input` `disabled=true`，placeholder「子代理会话（只读查看）」；`approval-bar` / `question-bar` 计数 0，页面无「需要你的审批」。证据：`u1-dom-running.json`。
6. 收尾：侧栏子行 `data-status` 变 `ended`；子会话独立 SSE 末尾为 `session/end(seq=22)` 后 `stream/end{reason:"session_ended"}`；再次点开只发 `/history/events?from=0`（无 `/events`、无 `POST /resume`），画布「回放完成」+「子会话的答案」，状态「已结束」，composer 仍只读。证据：`child-sse.jsonl`、`u1-dom-replay.json`、`u5-child-replay.png`。
7. 父画布不串子事件：切回父会话后 `session-canvas[data-session-id]` 为父会话 id，画布只含父自己的 `subagent · 慢任务` 工具行，不含子会话回答、子命令或子 id；独立订阅的父流 12 帧全部 `session_id=<parent>`，无子 `session_id`、无子 `session/start`。证据：`u1-parent-isolated.png`、`u1-u5.json.parent_sse_summary`。（根会话收尾后回 `idle`，父流保持 `: keepalive` 不送 `stream/end`，故父流在父状态非 running 后主动断开再判。）

**U5 观察（侧栏父子关系 / 只读查看）**

1. 嵌套一层：子行紧跟父行（y 156→185），同属一个 `[data-testid="session-group"]`，`child_is_direct_sibling=true`，`data-subagent="true"`，文档中该子 id 只出现一次；名字起点 x 50→66（缩进 +16 px，`padding-left` 6→22 px）。证据：`u5-sidebar-dom-running.json`、`u5-sidebar-child-nested.png`。
2. 不参与工作区分组：声明「UAT 工作区」后，父会话落在该组，组头读数「UAT 工作区 1」；子行只嵌在父行下，未被计入组内会话数（1 个根会话、2 行 DOM），也未生成自己的组；「未分组」组为 0。收尾后同一几何与归属不变（父 `idle`、子 `ended`）。证据：`u5-sidebar-dom-running.json`、`u5-sidebar-dom-ended.json`；未声明工作区的一轮（`run-a-ungrouped/`）同样为「未分组 1」+ 子行嵌套，结论一致。
3. 只读查看：运行中与收尾后点开均为 composer 禁用 +「子代理会话（只读查看）」；收尾后回落 `/history/events` 回放，`POST /resume` 计数 0。证据：`u1-dom-running.json`、`u1-dom-replay.json`、`u5_replay_requests`。

**观察项（不改变 U1/U5 判决）**

- **O1（已知 R3）**：每次打开子会话，壳都会发 `GET /api/commands?session_id=<child>` 并得到 `404`（本轮 3 次）。阅读与只读行为不受影响，与 `tasks.md` 的 R3 记录一致；不属本场判据。
- **O2（范围外，既有行为）**：声明工作区后侧栏仍渲染空的「未分组 0」组；`shell/src/core/workspaces.ts` 的注释写「未分组仅当它有会话」。该行为在本 change 之前已存在，与子会话可见性无关，本轮不判。
- 本场模型侧为 mock fixture；真实端点（4.1）未跑。U2/U3/U4/U6 不在本次委派范围。


## 判决口径

- 每条只写 `PASS` / `FAIL` / `PWF`（平台无法观察）；`PASS` 必须附原始证据，没有证据等于未验证。
- `PWF` 要写清「哪一环无法观察」以及「由哪条单测/黑盒判据覆盖正向」。
- 出现 `FAIL` 时不回写实现者的自证：新开委派，修完重跑受影响场次。

## 回填记录与未验证项（2026-12-21）

- **读数来源**：`docs/verification/subagent-live-visibility-uat-evidence-2026-12-20/u1-u5.json`（2026-12-20 那一轮的原件，未改一个数值）；逐项搬进 §场次与观察表 的 U2 / U3 / U4 / U6 行。**未补造任何没记录过的观测**。
- **判决归属**：2026-12-20 的独立代理只判了 U1 与 U5；本轮回填的四行是**同一轮证据里的读数**，不是该轮的独立判决结论，因此判决栏写「PASS（读数回填，非该场单独委派判决）」。要做成严格意义的六场独立判决，需另开委派重跑 U2 / U3 / U4 / U6。
- **仍未验证**：
  1. **U3 的 `turns` 单调增长子项**：场次缺口——本轮子会话只开一轮，`turns` 恒 `1`；要观察它须造一个「子会话中途开第二轮」的 fixture。
  2. **真实端点 4.1**：**BLOCKED**——本沙箱无 provider 密钥，`docs/verification/subagent-live-visibility-real-endpoint.md` 不存在。mock 场次全绿不算真实端点，本表不替代它。
  3. **R5（`LOG_UNREADABLE`）**：`stream/end{reason:"error", code:"LOG_UNREADABLE"}` 只有单测覆盖，UAT 未独立复现，沿用 `tasks.md` 的备查记录。
- **本轮回填不做的事**：不改任何判据、不把 mock 读数写成真实端点结论、不动 `src/` / `tests/` / `shell/`。
