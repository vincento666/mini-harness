# subagent-live-visibility：UAT 场次、逐场判决与证据

> 执行者与判决者均为**独立代理**（测试工程师会话，未参与实现），不采信实现者自述；证据只认命令输出、测试结果、几何/时序数值与接口应答。
> 被测提交 `8c7f9f3f95256f401eba2fe5f2915f7b42c8bed3`（`change/subagent-live-visibility`，基线 `main@dd45448`）。
> 环境：2026-12-19 · linux · Python 3.13.5 · uv 0.12.5 · node 22.23.4。宿主真跑 `minihns host --http --session-dir … --workspace … --provider mock --fixture … --allow-auto-approval`；壳用 `npm run build` 产物 + `minihns web --static-dir dist`；浏览器用 Playwright Chromium，**自建脚本**（`scripts/ui_uat.mjs`），不跑仓库 e2e 断言。
> **真实端点：BLOCKED**。本机 `MINIHNS_API_KEY` / `DEEPSEEK_API_KEY` / `OPENROUTER_API_KEY` 均未设，`~/.config/minihns` 下也没有 provider 记录（只有 `attachments/`），故真实端点场次（tasks 4.1）无 key 可跑，**不用 mock 冒充**。本文件的 U1–U6 按骨架前置用 mock 慢子会话执行，与真实端点场次是两件事。

## 场次与观察表

| # | 场次 | 操作 | 观察点 | 原始证据（命令/产物 + 数值） | 判决 |
|---|---|---|---|---|---|
| U1 | 运行中子会话可打开 | 父轮未结束（子会话阻塞在 `bash sleep 45`）时，在侧栏点开子行 `data-testid=session-item-3e220a69…` | 画布出现子会话自己的记录；composer 只读；无审批/问答控件 | `ui.json` → `u1`：`asked_snapshot=true`（`GET /api/sessions/3e220a69…/events?snapshot=1`）→ `asked_live_events=true`（`GET …/events`）；`asked_history=false`；画布含「先跑一条慢命令」与工具行 `bash · sleep 45`；composer `placeholder=子代理会话（只读查看）`、`disabled=true`；`approval-bar=0`、`question-bar=0`（`session-header-approval` 是头部「审批 自动」模式标签，非控件）。截图 `u1-child-open-running.png` / `u1-sidebar-before-click.png` | **PASS** |
| U2 | 打开不等于运行 | 同上，打开后立刻查 `GET /sessions/{child}` 与整段请求日志 | 子会话状态仍 `running`；壳没有发出 `POST /messages` / `POST /resume` | `ui.json` → `u2_child_status_after_open="running"`、`u2_parent_status="running"`；`u1.post_messages=0`、`u1.post_resume=0`；打开子会话期间的全部请求只有 `events?snapshot=1`、两条 `commands?session_id=<child>`、`events`。接口侧同样成立：`blackbox-deltas.json` → `u2_*` 无、`running_view.status=200 status=running` | **PASS** |
| U3 | 直播跟着写 | 子会话仍在跑时持续采样 `GET /sessions/{child}` 并同时挂着直播 | 新记录到达后画布追加；`turns` / `last_seq` 单调增长 | `blackbox-deltas.json` → `discovery_timeline`：`20.4 ms: turns=0, last_seq=-1` → `53.8 ms: turns=1, last_seq=6`；直播帧按 `seq` 递增落地（`child_stream_A_from0` 18 帧，`id` 0…15）；壳侧同一标签页无刷新即出现子会话收尾答案「子会话的答案」（`ui.json` → `u4.canvas_has_child_answer=true`，而 U1 时刻为 `false`） | **PASS** |
| U4 | 收尾收敛 | 等子会话写完 `session/end` | 流以 `stream/end` 收口（不是断线）；行状态变 `ended`；再点开是只读回放 | `blackbox-deltas.json`：`child_stream_A_from0` 末帧 `event=stream/end, data={"reason":"session_ended"}`（t=20.079 s 关闭，200 而非断线）；随后 `20092.5 ms` 处 `GET /events` → `404 SESSION_NOT_FOUND`；`GET /history/events?from=0` → 200、17 帧（16 条日志 + `stream/end`），事件序列与日志逐条相等。壳侧：行 `data-status` 在 2026-12-19T15:10:52Z 变 `ended`，先点父行再点子行 → `GET /api/sessions/3e220a69…/history/events?from=0`，`POST` 计数 0，画布仍能读全「子会话的答案」。截图 `u4-child-ended.png` / `u4-child-replay.png` | **PASS** |
| U5 | 侧栏父子关系 | 看侧栏结构、几何与分组计数 | 父行下有子行（一层）；子行不参与工作区分组 | `ui.json` → `u5_geometry`：子行 `data-subagent=true`、`data-status=running`，`y` 父 156 → 子 185（紧接父行下方），`same_group=true`、`child_inside_group_items=true`；缩进是 padding：`parent_padding_left=6px` → `child_padding_left=22px`，标签 `.s-name` 的 x 由 50 → 66（+16 px）；分组头文本 `未分组 1`（子会话**不计入**工作区分组总数，`parent_row_count=1`，组内 `session-item` 两个 = 父行 + 子行） | **PASS** |
| U6 | 父流不受污染 | 与子会话并发订阅父会话 `/events?from=0` | 父流里没有子会话的 `session_id` / `session/start` | `blackbox-deltas.json` → `parent_frames`（24 帧）过滤后 `forwarded=[]`（无一条记录的顶层 `session_id` 等于子会话 id），`parent_child_id_inside_payload=[]`（子会话 id 一次都不出现在父流任何 data 里）；父流事件集为父自己的 `turn/start…turn/end` 与心跳注释 | **PASS** |

## 三件必查（逐条）

| # | 必查项 | 观测 | 判决 |
|---|---|---|---|
| ① | 运行中子会话 `/events` 只发 durable 帧、无 delta | **非空判据**：同一次运行里父会话（有 `SessionStream`）的流出现 `model/delta ×2` 与 `assistant/chunk ×4`，父日志里有 `assistant/chunk` 记录（`G1/G2=true`）——证明本观测能看见增量；同一运行里子会话的流（无游标，seq 0…15 共 18 帧）事件集 `{session/start, turn/start, step/start, context/assembled, model/request, model/response, tool/call, tool/result, step/end, turn/end, session/end, stream/end}`，`model/delta` / `reasoning/delta` / `assistant/chunk` **零条**（`A1=true`），每帧 `id == data.seq`（`A3=true`），`data.session_id` 恒为子会话（`A4=true`），子日志里没有任何 `assistant/chunk` 记录（`A5=G3=true`） | **PASS** |
| ② | 收尾后先 `stream/end` 再回落 404，`/history/events` 仍能读全 | 时序：`stream/end{reason:"session_ended"}` 于 `20079.4 ms` 送达并正常关闭流（200）；`20092.5 ms` 才发起 `GET /events` 得到 `404 SESSION_NOT_FOUND`（`B4/B5=true`，先后关系由时间戳定）；`GET /history/events?from=0` → 200，17 帧 = 16 条日志（seq 0…15）+ `stream/end`，事件序列与子日志逐条相等（`B6=true`）；`GET /sessions` 中同一条变 `ended` 且只出现一次（`B7=true`） | **PASS** |
| ③ | `turns` 运行中/收尾后与子日志一致、收尾后不清零 | 运行中两次采样 `0 → 1`，且 `turns=1` 等于子日志 `turn/start` 条数 1（`C1/C4=true`）；收尾后 `GET /sessions/{id}` 与 `GET /sessions` 仍是 `turns=1`，等于同一日志计数（`C2=true`），非 0（`C3=true`）；九键不变（`C6=true`），`created_at` 运行中与收尾后同为 `2026-12-19T15:11:30.739164+00:00`（`C5=true`） | **PASS** |

## 边界与冻结面（补充，不替代 U1–U6）

| 项 | 观测 | 判决 |
|---|---|---|
| 未知 id | `GET /sessions/{32 位十六进制未知 id}/events` → `404 SESSION_NOT_FOUND`（非十六进制串是 400 `INVALID_ARGUMENT`，两者都试过） | PASS |
| 运行中子会话的只读回放与投影 | `/history/events?from=0` → `404 SESSION_NOT_FOUND`；`/projections/todos` → `404 SESSION_NOT_FOUND` | PASS |
| 查询不写子日志 | 子会话阻塞在 `sleep` 期间连开两次 `/events`（均 200），子日志 `sha256` 与字节数前后一致（`14eebba8…` / 6670 B → 相同） | PASS |
| 在连流上限 | 同一子会话 5 条并发：`[200, 200, 200, 200, 429]`（每会话 4 条，与 `MAX_SESSION_STREAMS` 同档）；连上→读一帧→断开 5 轮后第 5 轮仍 200（无计数泄漏） | PASS |
| 冻结面 | `/health`：`protocol=1`、`features=["delta","chunks"]`、`capabilities` 五键（`allow_danger_full_access/allow_auto_approval/max_sessions/queue_depth/approval_timeout_seconds`）；子会话存在期间仍 `protocol=1` | PASS |
| 实现者测试独立复跑 | `pytest tests/test_cli_subagent.py` → **14 passed in 46.87s**；`vitest run tests/components/SessionSidebar.test.tsx tests/stores/resume.test.ts` → **45 passed** | 记录用 |

## 总判决

**场次 6/6 PASS，三件必查 3/3 PASS；本 change 不能判「可归档」。**

- UAT 本体：**PASS**。
- change 级总判决：**ISSUES**。阻断项两条：
  1. **真实端点场次 BLOCKED**（tasks 4.1）：无 key，未跑；按「mock 全绿不算完成」的判据，本里程碑完成判据未满足。
  2. **tasks.md 勾选与实际不符**：1.2 / 1.3 / 1.4 / 1.5 四条仍是 `[ ]`，但对应判据已落盘——1.2 → `d39a012`（`test_a_running_child_stream_carries_no_delta_frames`）、1.3 → `c3ee329`（`test_a_child_stream_ends_when_the_child_finishes`）、1.4 → `35ed595`（`test_a_child_stream_boundaries`）、1.5 → `62aa933`（`test_reading_a_child_stream_does_not_write`，落在 2.1/2.2 的提交里）。`git log` 与 `tasks.md` 的复选框对不上，属可执行记录缺陷。

## 遗留风险与问题单

| # | 级别 | 内容 | 证据/说明 |
|---|---|---|---|
| R1 | 阻断归档 | 真实端点未验证（4.1） | 无 `MINIHNS_API_KEY`/`DEEPSEEK_API_KEY`/`OPENROUTER_API_KEY`，无宿主 provider 记录；需人工给 key 后补跑 |
| R2 | 记录 | `openspec/changes/subagent-live-visibility/tasks.md` 1.2–1.5 未勾选（4.6 归档步骤也未做，1.1 是否已 sync 进主规格未核） | 本文件「总判决」第 2 条 |
| R3 | 观察（不阻断） | 打开子会话时壳会发 `GET /api/commands?session_id=<child>`，宿主回 404，浏览器控制台留三条 `Failed to load resource: 404` | `ui.json` → `http_errors` 3 条均指向 `/api/commands?session_id=<child>`；这是既有的「命令列表只认根会话」，非本 change 引入，也不影响只读画布 |
| R4 | 观察（不阻断） | 子会话 `created_at` 在「派发后、首条记录写出前」先用登记时刻（`…365409`），写出首条记录后换成该记录 `ts`（`…369346`），运行期间会跳一次 | `blackbox.json` → `discovery_timeline` 两条；这是 1.1/2.3 已裁的口径（首条记录未写出时用派发时刻兜底），但排序键在 ~3.5 ms 内会变，客户端若按 `created_at` 缓存排序会看到轻微重排 |
| R5 | 观察（不阻断） | 子日志读坏时的 `stream/end{reason:"error",code:"LOG_UNREADABLE"}` 路径**未独立复现** | 该分支只在本 change 的实现者测试（`test_a_child_whose_log_becomes_unreadable_leaves_no_running_entry`）里覆盖；本机 40 次采样都在同一稳态窗口，没构造出「开流瞬间日志已坏」的场景；属覆盖缺口，非 FAIL |
| R6 | 观察（不阻断） | `src/mini_harness/cli/host.py` 的 `_child_events` docstring 仍写「收尾收口与 `turns` 现算在后续切片（1.3 / 2.1）落」 | 文档与实现不同步，纯注释 |

## 证据路径

- 本文件：`docs/verification/subagent-live-visibility-uat.md`
- 原始产物：`docs/verification/subagent-live-visibility-uat-evidence/`
  - `blackbox.json`（基线跑：无增量的 mock）、`blackbox-deltas.json`（控制组跑：mock 带 `deltas`，证明「无 delta」判据非空）
  - `ui.json`（壳侧 U1/U2/U4/U5：请求日志、几何、DOM 文本、`http_errors`）
  - `stream-limit.json`（5 并发 → 4×200 + 429）、`stream-release.json`（顺序连断 5 次全 200）
  - 截图：`u1-sidebar-before-click.png`、`u1-child-open-running.png`、`u4-child-ended.png`、`u4-child-replay.png`
  - 驱动脚本：`scripts/uat_blackbox.py`、`scripts/ui_uat.mjs`、`scripts/uat_stream_limit.py`、`scripts/uat_stream_release.py`
- 复现：在分支工作树里 `uv sync --frozen`，`shell/` 下 `npm ci && npm run build`，然后用 `.venv/bin/python` 跑 `scripts/uat_blackbox.py`（`UAT_DELTAS=1` 得到控制组）、`node scripts/ui_uat.mjs`；脚本自带起停宿主与 web，不依赖人工 tty。

## 判决口径

- 每条只写 `PASS` / `FAIL` / `PWF`（平台无法观察）；`PASS` 必须附原始证据，没有证据等于未验证。
- `PWF` 要写清「哪一环无法观察」以及「由哪条单测/黑盒判据覆盖正向」。
- 出现 `FAIL` 时不回写实现者的自证：新开委派，修完重跑受影响场次。
- 本次为**只读验收**：未改产品代码与判据；证据单独提交到 `evidence/subagent-live-visibility-uat`（只推不 force，不碰 `main`）。
