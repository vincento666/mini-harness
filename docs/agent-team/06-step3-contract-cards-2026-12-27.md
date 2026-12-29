# 06 · Step 3 任务契约卡（DoR）：S3-A / S3-B / 成员续聊两支 PR / S3-D

**日期**：2026-12-27 · **代码基线**：`origin/exp/agent-team-0.1.5` @ `360780c2` · **范围来源**：`05-super-agent-confirmed-2026-12-26.md` §3.7
**状态**：契约卡草案，待人审。五张卡都未加 `triage/accepted`；卡 3 按用户告知已在实现中，卡 5（S3-D）按设计稿要点写入、未开工，其余未开工。本文不含实现代码。

**怎么读**：

- 每张卡的验收标准都写成「命令 + 判据」。判据钉值，不钉形状；「通过」只认命令输出，不认自述。
- **证据标注**：每条验收结果必须带一个标注，写进该 change 的 `docs/verification/<change-id>-uat.md`。
  - `measured`：命令输出原文已粘贴，命令别人能复跑。
  - `inferred`：由 measured 的结果推出，写明推出依据。
  - `guess`：没有依据的判断。只有 `measured` 的条目可以判 PASS；`inferred` 的条目最多判「待确认」；`guess` 一律不算证据。
- **行数与拆分**：均为 `guess`，开工前以 `git diff --shortstat` 实测为准；任一 PR 超过 400 改动行或 20 个文件就继续拆，不申请豁免。
- **测试缝**：按仓库约定只落在七个 seam 上，每条验收标准注明所属 seam。

**各卡的公共前置**：

1. 人工加 `triage/accepted` 后才开跑（功能类）。
2. 每个分支只推分支、开 draft PR；三端 `gates` 绿、独立验收 PASS 后由用户人审合并，agent 不合并。
3. 验收由测试工程师在**新会话**独立执行并判决，结论三态 PASS / ISSUES / BLOCKED；失败回新委派，不回流原开发者自证。
4. 四道门禁全绿（退出码 0，覆盖率额外看 `TOTAL`）：

```bash
uv run ruff format --diff src tests
uv run ruff check src tests
uv run mypy --strict src
uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine
uv run coverage report --fail-under=94 --show-missing
```

5. 壳有改动的卡另跑壳的两道（`shell/` 目录下）：

```bash
npx tsc --noEmit
npx vitest run --reporter=basic
```

6. 收尾四项每个 change 各做一遍：真实端点、UAT、变异一轮、Learning Gate；另有契约与对齐复核产物 `<change-id>-dsh-review.md`。

---

## 卡 1 · S3-A 审批通道复用

### 目标

- 成员会话的审批门从「固定不可用」换成与根会话同一个 `HostApprovalGate`（`src/mini_harness/tools/subagent.py:370`）。
- 围栏判定为 `NEEDS_APPROVAL` 时，在成员会话上登记 approval，等人通过 HTTP 应答；超时或取消一律 fail-closed。
- `resolve_approval` 的查找范围扩到「根会话 + 运行中成员」（`src/mini_harness/cli/host.py:936-951`，取句柄在 `:938`）。

### 非目标

- 不动 `resolve_question`（`session/host.py:1515`、`cli/host.py:968`）：问题通道仍只认根会话。
- 不放开成员的 `ask_user`（D-4 已被取代，成员没有 `ask_user` 目标形态）。
- 不新增协议事件、不改 `PROTOCOL_VERSION`、不改事件词表。
- 不改围栏判定规则本身（`tools/fences.py`），只改「谁来回答审批」。
- 不做成员 `ask_lead`（归 S3-B）。

### 改动白名单

| 路径 | 允许的改动 |
| --- | --- |
| `src/mini_harness/tools/subagent.py` | `:370` 的审批门取值；成员 `SessionEnv` 的构造 |
| `src/mini_harness/session/host.py` | 成员审批的登记与查找（`HostSession.approvals` 的同类结构或成员条目上的等价物）；成员收尾时清理未决审批 |
| `src/mini_harness/cli/host.py` | `_post_approval` 的句柄查找（`:938`） |
| `src/mini_harness/session/delegation.py` | 仅在成员条目需要新增字段时 |
| `tests/test_subagent.py`、`tests/test_host_approval.py`、`tests/test_cli_host.py`、`tests/test_cli_host_approval_timeout.py`、`tests/test_cli_host_protocol_surface.py` | 对应判据 |
| `docs/verification/s3a-member-approval-gate-*.md`、`docs/adr/`（新增一份，取代 M12 design D4 的「子会话问人恒不可用」） | 收尾产物 |

白名单之外一律不改。`openspec/changes/s3a-member-approval-gate/` 下的规格文本是 propose 时新增的，不在此列但也不得夹带别的 change 的内容。

### 依赖与阻塞项

- 依赖：无（可独立于 S3-B、S3-C1 开工）。
- **可并行**：卡 3（运行中成员收件箱）不依赖本卡，两者可并行；写域不重叠（卡 3 不碰 `tools/subagent.py:370` 与 `cli/host.py` 的 `_post_approval`）。
- 冲突点：`tests/test_subagent.py:856` 的 `test_a_child_approval_is_unavailable` 钉的正是本卡要推翻的行为，必须随本卡改写；它的 docstring 引用的是 M12 design D4，需同步更新引用出处。
- 规格前置：本卡推翻一条既有设计决定，propose 前须先有 ADR 草稿。

### 唯一写者

一个分支一个写者。执行者：开发工程师 Agent；验收者：测试工程师 Agent（新会话）。两者不得是同一会话。

### 可执行验收标准

| # | seam | 命令 | 判据（钉值） |
| --- | --- | --- | --- |
| A1 | ② 工具管线 | `uv run pytest -q tests/test_subagent.py -k approval` | 成员调用写工具、围栏判 `NEEDS_APPROVAL` 时，审批门的 `request` 被调用恰好 1 次，`tool_call_id` 等于该次 `tool/call` 的 id；**不返回 `UNAVAILABLE`** |
| A2 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_cli_host.py -k approval` | 运行中成员有未决审批时，`POST /sessions/{成员id}/approvals/{tool_call_id}` 带 `{"decision":"approve"}` 返回 200 `{"resolved": true}`；成员日志随后出现该工具的 `tool/result`，`outcome == "OK"` |
| A3 | ⑥ CLI 黑盒 | 同 A2，`decision` 用 `deny` | 返回 200；成员日志里 `tool/result.outcome == "DENIED_BY_APPROVAL"`，对应 `error/fence.code == "APPROVAL_DENIED"` |
| A4 | ⑥ CLI 黑盒 | 同 A2，启动参数 `--approval-timeout 1`，不发应答 | 1 秒后成员自己继续：`tool/result.outcome == "DENIED_BY_APPROVAL"`，`error/fence.code == "APPROVAL_UNAVAILABLE"`；期间**没有**写工具被执行（目标文件内容不变） |
| A5 | ① 回合循环 | `uv run pytest -q tests/test_team_cancel_propagation.py` 与新增取消用例 | 成员在等审批时被取消：`request` 以 `UNAVAILABLE` 收尾，成员日志以 `session/end` 闭合，`stop_reason` 等于既有的取消词；审批门的 future 被清理，之后对该 `tool_call_id` 再发应答返回 404 |
| A6 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_cli_host.py tests/test_host_approval.py tests/test_cli_host_approval_timeout.py tests/test_cli_host_protocol_surface.py` | 现有用例零修改、全绿：根会话的批准、拒绝、超时行为与改动前逐字段相同 |
| A7 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_cli_host.py -k protocol` | `GET /health` 的 `protocol` 仍为 `1`；`GET /sessions/{id}` 的条目键数不变 |
| A8 | ④ 日志与词表 | `uv run pytest -q tests/test_event_vocabulary.py` | 零修改、全绿（词表快照不变） |
| A9 | ⑦ 委派与目标 | `uv run pytest -q tests/test_team_messaging.py tests/test_team_policy_roster.py` | 零修改、全绿（Team 通道与 roster 不受影响） |

**变异种子（至少四个，每个须被至少一条判据杀死）**：

1. 成员审批门仍返回 `UNAVAILABLE` → A1、A2 红。
2. 批准与拒绝的结论对调 → A2、A3 红。
3. 超时后改成默认批准 → A4 红。
4. 取消时不清理未决审批 → A5 红。

### 回滚方式

- 代码：`git revert <合并提交>`。没有数据迁移、没有日志格式变化，回滚后旧行为完全恢复。
- 回滚后已登记未决的成员审批会随进程内状态一起丢弃，成员按 fail-closed 继续；这与回滚前的超时行为相同。

### 可逆性

完全可逆。唯一不可自动回滚的是测试改写（`test_subagent.py:856`），revert 会一并还原。

### 证据标注规则

- A1–A9 每条在 `docs/verification/s3a-member-approval-gate-uat.md` 里记一行：命令、退出码、关键输出原文、标注。
- 「成员确实在等 HTTP 应答」这条只能由 A2/A3/A4 的成员日志与 HTTP 响应对照得出，标 `inferred`，依据写明是哪两条输出。
- 真实端点记录 `s3a-member-approval-gate-real-endpoint.md`：至少一次真实模型驱动的成员写操作触发审批并被批准；拿不到凭据时保持 BLOCKED 并写恢复路径，不得伪 PASS。

### 预估行数与 PR 拆分

| 项 | 估计（`guess`） |
| --- | --- |
| 源码 | 60–100 行（`subagent.py` 约 10 行、`host.py` 40–70 行、`cli/host.py` 5–10 行） |
| 测试 | 150–220 行 |
| 文档与规格 | 另计，不进代码 PR |
| PR | 1 支：源码 + 测试约 210–320 行，不超过 8 个文件 |
| 分支名 | `change/s3a-member-approval-gate` |

---

## 卡 2 · S3-B 问题通道

### 目标

- 成员工具 `ask_lead(question, options?, task_id)`；Lead 工具 `answer_question(question_id, answer)`，只对成员会话生效。
- 账本记四个字段：`question / answer / answered_by / answered_at`。
- 超时 fail-closed；任务重派时作废旧 question。
- Lead 分流三档：默认「能决则决」/「一律上人」/「关闭」。Lead 不能决时用自己的 `ask_user` 上人。
- Lead 不能代批审批：`answer_question` 只回答 question，不触碰 approval。

### 非目标

- 不放开成员的 `ask_user`。
- 不做运行中成员的收件箱与回执（卡 3），也不做已结束成员的续聊（卡 4）。
- 不新增协议事件；question 与 answer 写进任务账本已有的任务快照字段（propose 时再次确认这一点）。
- 不实现任务 DAG、调度器、ready 重算（归 Step 2）。

### 改动白名单

| 路径 | 允许的改动 |
| --- | --- |
| `src/mini_harness/tools/team_messaging.py` | 新增 `ask_lead`、`answer_question` 两个工具定义（能力标记沿用 `team`） |
| `src/mini_harness/session/host.py` | 成员轮的挂起与恢复；question 的登记、超时、作废 |
| `src/mini_harness/tools/subagent.py` | 仅在成员轮等待需要新钩子时 |
| 账本所在模块（Step 1 的 `task/changed` 写入面；Step 1 未合入前用进程内 question 对象） | 四字段的读写 |
| `src/mini_harness/config/assembly.py`、配置文档对应段 | 分流三档的配置键（`[team]` 下新增一个键，须进 `_TEAM_KEYS`，`config/assembly.py:56`） |
| `tests/test_team_messaging.py`、`tests/test_host_approval.py`、`tests/test_cli_host.py`、`tests/test_team_presets.py` | 对应判据 |
| `docs/verification/s3b-ask-lead-channel-*.md` | 收尾产物 |

### 依赖与阻塞项

- **任务 `blocked` 依赖 Step 2**（调度器与账本的 blocked 状态）。若本卡先做，则先落 question 对象，任务 `blocked` 的联动留未勾并在 tasks 里写明。
- 依赖 Step 1 的账本四字段落点：Step 1 未合入前，四字段只能放进程内对象，不跨重启保留；这一点须在 design 里写明并在 Step 1 合入后补判据。
- 与 S3-A 的关系：`answer_question` 必须证明不碰审批，这一条依赖 S3-A 已合入后才有可对照的成员审批面；S3-A 未合入时，本条只能判「待确认」。
- 配置新增键属于不兼容的配置面变化吗：新增键有默认值，旧配置不受影响；propose 时写明。

### 唯一写者

一个分支一个写者。执行者：开发工程师 Agent；验收者：测试工程师 Agent（新会话）。

### 可执行验收标准

| # | seam | 命令 | 判据（钉值） |
| --- | --- | --- | --- |
| B1 | ② 工具管线 | `uv run pytest -q tests/test_team_messaging.py -k ask_lead` | 成员调用 `ask_lead` 后，该次 `tool/call` 落盘且没有对应的 `tool/result`；成员的 `step/end` 与 `turn/end` 此时不出现（轮在挂起） |
| B2 | ② 工具管线 | 同 B1，随后 Lead 调用 `answer_question` | 成员日志出现与 B1 同一 `tool_call_id` 的 `tool/result`，`outcome == "OK"`，`content` 等于 Lead 给的 `answer` 原文；成员轮继续并走到 `turn/end` |
| B3 | ⑦ 委派与目标 | `uv run pytest -q tests/test_team_messaging.py -k roster` | `ask_lead` 只出现在成员的工具表里，`answer_question` 只出现在 Lead 的工具表里；成员表里没有 `answer_question`，Lead 表里没有 `ask_lead` |
| B4 | ② 工具管线 | 新增用例 | `answer_question` 对不存在、已回答、已作废的 `question_id` 返回 `QUESTION_NOT_FOUND`，且不改任何成员的审批状态（成员 `approvals` 登记数前后相同） |
| B5 | ② 工具管线 | `uv run pytest -q tests/test_host_approval.py` 及新增交叉用例 | Lead 调用 `answer_question` 时，成员若有未决审批，该审批仍未决；只有 HTTP 审批端点能了结它。用例须在「Lead 代答了审批」的变异下变红 |
| B6 | ⑥ CLI 黑盒 | 新增用例，超时配置为最小正值、Lead 不回答 | 超时后成员的 `tool/result.outcome == "TIMED_OUT"`；账本四字段里 `answer` 为空、`answered_by` 为空、`answered_at` 为空；成员轮以 fail-closed 继续 |
| B7 | ② 工具管线 | 新增用例：成员超时后任务重派 | 旧 `question_id` 的状态为作废；之后对它调用 `answer_question` 返回非 `OK`；新 attempt 有自己的新 `question_id`；旧调用在成员日志里的 `tool/result.outcome == "INVALIDATED"` |
| B8 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_team_presets.py tests/test_cli_config.py` | 分流三档各一条：默认档下 Lead 能决则不调 `ask_user`；「一律上人」档下每个 question 都使 Lead 的 `ask_user` 被调用 1 次；「关闭」档下成员调用 `ask_lead` 不挂起，`tool/result.outcome == "QUESTION_UNAVAILABLE"` |
| B9 | ④ 日志与词表 | `uv run pytest -q tests/test_event_vocabulary.py` | 零修改、全绿（不新增事件类型） |
| B10 | ① 回合循环 | `uv run pytest -q tests/test_team_messaging.py tests/test_team_idle_reclaim.py tests/test_team_cancel_propagation.py` | 现有用例零修改、全绿 |

**已裁决的取值**：

- `ask_lead` 的结果词三个：`ANSWERED`（拿到回答）/ `TIMED_OUT`（超时，fail-closed）/ `INVALIDATED`（因重派等原因作废）。这三个词不在现有 `ToolOutcome` 词表里（`360780c2` 实测，`src/mini_harness/tools/registry.py` 的 `ToolOutcome`），属于新增结果词；是否进事件词表快照以 `tests/test_event_vocabulary.py` 的实测为准，若快照要变，须在 propose 里写明。
- **与 1a 的先后（已裁决）**：1a 契约（PR #169 @ `0306a6bd`）的两个 change 把「`ToolOutcome` 词数不变」当作冻结面。**S3-B 先落**；1a 的那条判据在它的 propose 时改为「以 S3-B 落地后的词表为基线」。本卡不需要为 1a 留位。
- `answer_question` 对无效 `question_id` 的结果词：`QUESTION_NOT_FOUND`（用户裁决）。它同样不在现有词表里，属于新增。
- **关闭档结果词（已定）：`QUESTION_UNAVAILABLE`**。复用现有词、不新增，语义与 `ask_user` 问不到人相同。`360780c2` 实测该词已在 `ToolOutcome` 词表里；此前裁决的 `UNAVAILABLE` 不在词表里，已由用户改定。

**变异种子（至少五个）**：

1. 答案回投到另一次调用（`tool_call_id` 错位）→ B2 红。
2. `answer_question` 顺带了结审批 → B5 红。
3. 超时后答案仍可写入账本 → B6 红。
4. 重派后旧 question 仍可回答 → B7 红。
5. 「一律上人」档不调 `ask_user` → B8 红。

### 回滚方式

- 代码：`git revert <合并提交>`。新配置键在回滚后变成未知键，会让带该键的配置文件报 `CONFIG_UNKNOWN_KEY`，回滚前须先从配置文件删掉该键。
- 回滚时在途的 question 随进程内状态丢弃，等待中的成员按超时路径收尾。

### 可逆性

代码可逆；配置面需要一步手工清理（见上）。已写进账本快照的四字段在回滚后成为任务快照里的多余键，读取方须容忍——这一点要在 Step 1 的账本读取判据里覆盖，否则判为不可逆。

### 证据标注规则

- B1–B10 每条记命令、退出码、关键输出原文、标注。
- 「成员轮确实挂起」由 B1 的日志缺项推出，标 `inferred`，并附上 B2 恢复后的日志作为对照。
- 真实端点记录至少覆盖「成员问 Lead、Lead 自答」与「成员问 Lead、Lead 上人」两条链路；拿不到凭据保持 BLOCKED。

### 预估行数与 PR 拆分

| 项 | 估计（`guess`） |
| --- | --- |
| 源码 | 200–280 行 |
| 测试 | 300–420 行 |
| PR | 很可能超 400 行，按两支准备：B-1「工具 + 挂起恢复 + 四字段」（B1–B4、B9），B-2「超时 + 重派作废 + 分流三档」（B5–B8、B10）。两支串行，B-2 基于 B-1 |
| 分支名 | `change/s3b-ask-lead-channel`、`change/s3b-ask-lead-channel-routing` |

---

## 卡 3 · PR1 运行中成员收件箱 + 回执

**change 名（拟）**：`member-session-inbox`。**已合入 exp（2026-12-27，measured）**：PR **#219**（`change/member-session-inbox`）于 05:04:12Z 合入（merge `972fb9de`），判据补强 PR **#221**（`test/member-session-inbox-criteria-v2`，替代 closed unmerged 的 #220）于 05:32:03Z 合入（merge `defec11b`）。

**事后契约回填（2026-12-27 @ `defec11b`，按本节原约定执行）**：下文目标、白名单、验收标准 I1–I9、变异种子与行数均已按实测对齐；与原估计不符处以【回填】标出。源码行号均按 `defec11b`。

### 目标

- 【回填·范围收窄】`POST /sessions/{id}/messages` 支持根会话与 **`HostState.children` 里 `name is not None` 的运行中团队成员**（`cli/host.py:815-820` 分流，成员经 `children` 查找）；普通子代理（`name=None`）返回 404 `SESSION_NOT_FOUND`（`test_a_plain_subagent_is_not_treated_as_a_member`），已结束（不在 `children`）的成员同样 404，归卡 4。
- 成员忙时：消息进入该成员的团队 Inbox（`deliver_human_message` 把 `HumanMessage` 追加进 `state.inbox(session_id)`，`session/host.py:528-535`），按单一 FIFO 在轮边界注入 `user/message`，`source == {"kind": "user"}`。
- 成员空闲时（停在轮边界 `wait_team_message`）：在下一个轮询间隔内自取并开新轮（`test_an_idle_member_starts_a_turn_when_a_message_arrives` 断言 `< 2.0s` 内出现新 `turn/start`）。
- 【回填·回执粒度】成员**每一轮**轮末（`turn/end` 与 `settle_turn` 成功后）向 Lead 发一条短回执：`emit_member_turn_receipt`（`loop/turn_loop.py:2038`）→ `HostTeamChannel.receipt_turn` → `member_turn_receipt`（`session/host.py:705`），正文形如 `成员 <name> 第 N 轮收尾：stop_reason=<词>，累计 K 步；<末条助手摘要>`（摘要上限 `NOTICE_SUMMARY_LIMIT=600`）。这不是任务进度账本字段，只带轮号、累计步数与摘要；任务 `task_id` 进度仍依赖 Step 1/2 账本。
- **绝不 mid-turn 打断**：不取消、不插队；注入只发生在轮边界。

### 非目标

- 不做已结束成员的 resume（归卡 4）。
- 不做 mid-turn 注入、抢占或取消语义。
- 不新增协议事件；不改 `PROTOCOL_VERSION`、词表。
- 不动 `resolve_question`、`resolve_approval`。
- 不改壳。

### 改动白名单

**实测实际改动文件（#219 `git show --stat` 与 #221，measured；未改 `subagent.py`）**：

| 路径 | 实测改动 | 与原白名单的关系 |
| --- | --- | --- |
| `src/mini_harness/cli/host.py` | `_post_message` 成员分流（`:815-820`）、新增 `_post_member_message`（`:843-867`） | 在白名单内 |
| `src/mini_harness/session/host.py` | 新增 `deliver_human_message`（`:515-542`）、`member_turn_receipt`（`:705` 起）等；**未改 `submit_message`**（`submit_message` 在 `:1647` 仍只服务根 `HostSession`） | 文件在白名单内；函数落点是新增 `deliver_human_message` 而非改 `submit_message` |
| `src/mini_harness/loop/turn_loop.py` | `emit_member_turn_receipt`（`:2038`）与成员循环轮末取件/回执接线（`:2103-2128`） | 在白名单内 |
| `tests/test_member_session_inbox.py`（新增，#219 +250 行、#221 +220 行） | 13 个测试函数集中在此文件，**未放 `test_cli_host.py`** | 【回填·白名单外】原白名单列的是 `test_cli_host.py` 等既有文件，实际新建了专测文件 |
| `tests/test_team_idle_reclaim.py`、`tests/test_team_messaging.py`、`tests/test_team_policy_roster.py` | #219 分别改 9、2、3 行（适配成员常驻与回执新增条数） | 【回填】前两个不在原白名单（`test_team_messaging.py` 在） |
| `src/mini_harness/tools/subagent.py` | **未改**（复用既有 `Inbox` 与 `team_member_name`，未加队列字段） | 符合原表「仅在需要时」 |
| 其他 | 未新增 `docs/verification/member-session-inbox-*.md` 收尾文档（随 PR 直接合入） | 【回填·未做项】真实端点 / 独立 UAT 记录未见独立文件，见本节末尾缺口 |

### 依赖与阻塞项

- 硬前置：无。可与 S3-A、S3-B 并行，写域不重叠（本卡不碰 `tools/team_messaging.py` 与 `tools/subagent.py:370`）。
- **已裁决：`source.kind` 复用 `user`，不新增 `human`。** 代码现值就是 `user`（`360780c2` 实测）：人话的 `user/message` 缺省写入 `{"kind": "user"}`（`loop/turn_loop.py:1319`），成员消息才是 `agent`（`tools/team_messaging.py:73`）；`src` 下没有 `human` 这个字面量。
- **已裁决：成员轮末单一队列，按到达顺序先进先出，人话不插队。** 排队人话与 Team 消息进同一条队列；先到的 Team 消息排在后到的人话之前（实测实现即 `HumanMessage` 与 `AgentMessage` 共用 `state.inbox(...)` 一条 deque，`deliver_human_message` 直接 `append`；代码层 FIFO 成立，measured，但「Team 消息在前、人话在后」混排顺序尚无专门断言，见下方缺口）。这与根会话「人话优先于回执」（`host.py:1783-1788`，原 `1704-1716`）的口径不同，是有意为之，须在规格里写明并加判据（I2 补一条混排用例）。
- 任务进度：依赖 Step 1 / Step 2 的账本；未合入时回执只带轮末与摘要，进度部分留未勾。

### 唯一写者

一个分支一个写者。执行者：开发工程师 Agent；验收者：测试工程师 Agent（新会话）。

### 可执行验收标准

| # | seam | 命令 | 判据（钉值） |
| --- | --- | --- | --- |
| # | seam | 实测测试 / 命令（均 `uv run pytest -q ...`，measured 函数名存在） | 回填后判据（钉实测值） |
| --- | --- | --- | --- |
| I1 | ⑥ CLI 黑盒 | `tests/test_member_session_inbox.py -k test_a_busy_member_queues_without_interrupting_the_turn`（`:167`） | 对正在跑一轮的成员 HTTP `POST` 返回 `202`，body `queued == true` 且 `turn_id is None`；此刻成员日志 `turn/start` 仍为 1、`user/message` 为空；收尾后新增的 `user/message` 落在原 `turn/end` 之后，且 `payload["source"] == {"kind": "user"}` |
| I2 | ① 回合循环 | `tests/test_member_session_inbox.py -k test_queued_messages_are_injected_in_order_at_turn_boundaries`（`:208`） | 【回填·与原判据不同】原写「该轮 `turn/end` 后先连落 3 条 `user/message` 再开下一个 `turn/start`」**不成立**。实测为每次轮边界只取 1 条开一轮：首轮在跑时连发「第二条」「第三条」，最终成员日志共 **3 个 `turn/start`**（累计 3 轮），人话正文列表 `bodies == ["第二条", "第三条"]` 按序、每条各在自己轮内 |
| I2b | ① 回合循环 | **无专测（测试缺口）** | 【回填·未钉】「先到 1 条 Team 消息、后到 1 条人话，轮末 Team 在前人话在后」由单一 deque + `popleft` 保证（`inferred` 成立），但没有专门混排测试断言两者的先后顺序与 `source.kind`；补测建议：同队列先 `deliver_to_session` 一条再 `deliver_human_message` 一条，断言两轮 `user/message` 的 `source.kind` 依次为 `agent`、`user` |
| I3 | ⑥ CLI 黑盒 | `tests/test_member_session_inbox.py -k test_an_idle_member_starts_a_turn_when_a_message_arrives`（`:226`） | 【回填·与原判据不同】原写「`turn_id` 非空」**不成立**。实测 `_post_member_message` 对所有成员请求固定返回 `202 {"turn_id": null, "cursor": ..., "queued": ...}`（`cli/host.py:864-866`）；空闲成员 `queued == false`（投递时未在跑轮），在下一个轮询间隔内自取，`< 2.0s` 内出现新 `turn/start` 与新 `user/message` |
| I4 | ⑦ 委派与目标 | `tests/test_member_session_inbox.py -k "test_each_member_turn_sends_a_receipt_to_the_lead or test_every_member_turn_sends_its_own_receipt or test_an_aborted_member_turn_still_sends_a_receipt"`（`:241/355/456`） | 【回填·回执载体】每轮结束给 Lead 发 1 条 `user/message`（`source.kind == "agent"`），正文以 `成员 builder 第 N 轮收尾：` 开头、含 `stop_reason=MODEL_COMPLETED` 与 `累计 N 步`、末段为末条助手正文原样；3 轮对应 3 条回执（轮号与累计步数递增）；**ABORTED（中断/取消）轮也发回执**（#221 钉住，原卡未写）；回执不写子日志（子日志事件全在既有词表内） |
| I5 | ① 回合循环 | `tests/test_member_session_inbox.py -k test_a_message_waiting_during_a_tool_call_lands_at_the_turn_boundary`（`:375`） | 工具调用进行中 HTTP `POST` 返回 `202 queued=true`；该轮日志无中途注入，原轮 `tool/result` 与原 `turn/end` 都在注入的 `user/message` 之前（`results[0] < ends[0] < injected[0]`） |
| I6 | ⑥ CLI 黑盒 | `tests/test_member_session_inbox.py -k "test_a_full_member_inbox_refuses_with_429 or test_a_member_message_body_must_be_json_with_content"`（`:308/331`） | 队列达 `AGENT_INBOX_DEPTH`（64）时再发，HTTP 返回 **429**，body `error.code == "SESSION_BUSY"`，队列长度仍为 64、成员日志零新增；非法 JSON 或空 content 返回 **400** `INVALID_ARGUMENT`（#221 补钉） |
| I7 | ⑥ CLI 黑盒 | `tests/test_team_cancel_propagation.py`（既有）+ **缺口：无新增排队丢弃专测** | 【回填·未钉】原判据「排队期间取消，队列里人话被丢弃、不起新轮、以 `session/end` 闭合」由 `turn_loop.py:2113`（`None if cancel.is_set() else take_team_message(env)`）实现保证，但新测试文件里没有「先排队、再取消、断言未注入」的用例（现有 `_stop` 的 `cancel.set()` 是清理而非判据） |
| I8 | ⑥ CLI 黑盒 | `tests/test_cli_host_protocol_surface.py tests/test_event_vocabulary.py`（既有） | 词表快照文件与协议常量零修改（`PROTOCOL_VERSION = 1`，`cli/host.py:93`）；卡 3 合入前两 PR 均走 exp PR 门禁流程（三端结果以 GitHub checks 为准，本次只读 API 未逐项展开 checks 明细，标 `待核`） |
| I9 | ⑥ CLI 黑盒 | `tests/test_member_session_inbox.py -k "test_the_root_session_message_endpoint_is_unchanged or test_a_member_session_keeps_its_own_entries_only"`（`:265/287`） | 根会话 `POST /messages` 响应 `turn_id == "s1"`（非 null）保持不变；成员会话只写自己的 `user/message`，不写入 Lead 的会话日志 |

**实测新增的端到端回执唤醒判据（超出原卡范围）**：`test_a_receipt_wakes_an_idle_lead`（`:439`）钉住「成员每轮短回执把停在轮边界等消息的 idle Lead 唤醒，Lead 新轮 `user/message` 的 `source.kind == "agent"`」——即回执驱动的自动续轮闭环已通。

**卡 3 剩余收尾缺口（如实记录，不阻塞已合入事实）**：① I2b 混排 FIFO 顺序专测与 I7 取消丢消息专测未写（D-8 另外两条丢消息路径——预算熔断 `turn_loop.py:2108` 与 `settle_turn` 失败 `:2101`——同样只在 docstring 声明、未专测）；② `docs/verification/member-session-inbox-*.md` 独立验收 / 真实端点 / 变异记录文件未见落盘；③ 原变异种子 2「轮末只注入队首一条 → I2 红」**已变成 dud mutant**（现状本来就是每轮只取 1 条），回填为有效变异种子如下：

1. 把 `deliver_human_message` 改成 mid-turn 直写 `user/message` 或触发 `cancel` → I1 / I5 红。
2. 把 `turn_loop.py:2113` 改成一次把 `inbox` 全部 `popleft` 塞进同一轮（或改成每轮不取消息）→ I2 红（现有断言 `_types(log).count("turn/start") == 3` 不符）。
3. 把 `emit_member_turn_receipt` 改成只在会话收尾发一次 → I4（`test_every_member_turn_sends_its_own_receipt`）红。
4. 把队列满分支改成仍 `inbox.append` 并返回 OK → I6 红。
5. 把 `HumanMessage` 的 `source()` 改成 `{"kind": "agent"}` → I1 的 `source == {"kind": "user"}` 断言红。

**变异种子（至少四个）**：

1. 改成 mid-turn 注入（取消当前工具调用后插入）→ I5 红。
2. 轮末只注入队首一条 → I2 红。
3. 回执发两条或不发 → I4 红。
4. 队列满仍接受 → I6 红。

### 回滚方式

`git revert <合并提交>`。没有配置变化、没有日志格式变化。回滚时成员队列里未注入的人话随进程内状态丢弃。

### 可逆性

代码可逆。日志层面不可逆：已注入并开跑的轮次永久留在成员日志里（都是既有事件类型）。

### 证据标注规则

- I1–I9 每条记命令、退出码、关键输出原文、标注。
- 「没有 mid-turn 打断」由 I5 的日志缺项与步数对照得出，标 `inferred`，并写明对照的两份输出。
- 真实端点至少覆盖「成员忙时发消息，轮末被接上并作答」一条链路；拿不到凭据保持 BLOCKED。

### 实测行数与合并 PR（回填替换原 `guess`）

| 项 | 实测（`git show --shortstat`，measured） |
| --- | --- |
| #219 合计 | `7 files changed, 395 insertions(+), 5 deletions(-)`（merge `972fb9de`） |
| #219 源码 | 3 文件：`cli/host.py` +33、`turn_loop.py` +24、`session/host.py` +79（合计插入 136 行；含删改的净行数 <136） |
| #219 测试 | 新文件 `tests/test_member_session_inbox.py` 250 行 + 改 `test_team_idle_reclaim.py` 9、`test_team_messaging.py` 2、`test_team_policy_roster.py` 3 |
| #221 合计 | `1 file changed, 220 insertions(+)`（merge `defec11b`），全部加在 `tests/test_member_session_inbox.py` |
| 两支合计 | 源码约 136 行插入（低于原估 150–220），测试约 476+ 行插入（高于原估 200–300）；单支 #219 总改动 400 行（含 5 删）恰在 ≤400 约束边界内、#221 单文件 220 行 |
| 合并 PR 与分支 | #219 `change/member-session-inbox` → `972fb9de`；#221 `test/member-session-inbox-criteria-v2` → `defec11b`（#220 closed unmerged、#217 closed unmerged） |

---

## 卡 4 · PR2 已结束成员 resume 保留团队归属 + 消息端点

**change 名（拟）**：`s3c1-member-resume-team-bound`。

### 目标

- 已结束的成员 resume 后仍属原团队：保留 `parent` / Lead 绑定、`task` 关联和 roster 条目。
- 消息端点支持已结束成员的续聊入口（resume 后空闲时收件）；**运行中成员收件箱与每轮短回执已由卡 3 交付并随 #219/#221 合入，本卡复用、不重做**（原「每轮回执」增量已被卡 3 提前覆盖）。
- **Lead 不在世时会话只读**：可看历史，不能续聊。
- 不复用「装配成根会话」的 resume 路径。
- 壳放开 `shell/src/stores/app.ts:1143-1145` 一处拦截，接到成员 resume 语义。

### 非目标

- 不重做运行中成员的收件箱与回执（卡 3）。
- 不新增协议事件（propose 时再次确认）。
- 不动 `resolve_question`、`resolve_approval`。
- 不做 Team 面板、项目总览看板、默认团队助理指针（UI 挂起）。
- 不做 S3-B 的 `ask_lead` / `answer_question`。

### 改动白名单

| 路径 | 允许的改动 |
| --- | --- |
| `src/mini_harness/session/host.py` | `resume_session` / `_reassemble_session`（`defec11b` 时在 `:1899`）的成员分支，或新增一条成员 resume 路径；只读判定；成员数上限的检查 |
| `src/mini_harness/cli/host.py` | `_resume_session`、`_post_message` 的成员分支（后者只加「已续聊成员」一种情形） |
| `src/mini_harness/tools/subagent.py` | 仅在 fence 继承需要读原任务 fence 时 |
| `src/mini_harness/session/delegation.py` | 成员数上限的常量或读取处（现有 `MAX_ACTIVE_SUBAGENTS = 8` 在 `:18`） |
| `src/mini_harness/config/assembly.py`、配置文档对应段 | 成员数上限的配置键（`[team]` 下新增，须进 `_TEAM_KEYS`，`config/assembly.py:56`） |
| `shell/src/stores/app.ts` | `:1143-1145` 一处 |
| `tests/test_team_restart_semantics.py`、`tests/test_cli_host.py`、`tests/test_cli_host_history.py`、`tests/test_team_messaging.py`、`tests/test_team_presets.py`、`shell/tests/stores/resume.test.ts` | 对应判据 |
| `docs/verification/s3c1-member-resume-team-bound-*.md`、`docs/adr/`（新增一份） | 收尾产物 |

### 依赖与阻塞项

- **卡 3 已合入 exp（前置已满足，measured）**：#219 `972fb9de` + #221 `defec11b`。成员查找走 `_post_message`（`cli/host.py:815-820`）的 `children` 分支，每轮轮末回执由 `emit_member_turn_receipt`（`loop/turn_loop.py:2038`）发出；续聊成员重新起协程时须复用同一条成员 `run_session_env` 循环（而不是根会话 `_run_turn`），每轮回执才自动继续生效（`inferred`，design 时确认接线点）。
- **P6 与卡 3 边界对齐（R28 备注）**：P6 的 `POST /messages` 返回 409 `SESSION_READ_ONLY` 针对**需要 resume 的已结束成员**；#219 已合入的运行中成员分支（在 `children` 内）对正常情况返回 202 入队，不改其既有判据。另外卡 4 目标写「只在该成员处于 idle 或 finished 时接受」，而卡 3 已允许运行中忙成员 `queued=true` 入队——P3 判据写的是「续聊后处于 idle 的成员」，两者兼容，续聊入口按 P3 执行即可。
- **ADR**：本卡触碰 ADR-0071 / 0072 的 roster / inbox 进程内边界。用户已裁决：保留进程内边界，1a 阶段二整段后置。ADR 编号定为 **0081**（`0080` 已被 #210 占用），随本 PR 起草，**不作为开工前置**。本卡只做「Lead 在世时的归属绑定」，Lead 不在世时会话只读（P6），不引入持久 roster。起草时要写清「续聊成员如何在 Lead 在世时重新登记进 roster」。
- 冲突点一：`tests/test_team_restart_semantics.py:232` 钉的是「已收尾成员按根会话 resume」，与本卡相反，必须随本卡改写。
- 冲突点二：`shell/tests/stores/resume.test.ts:154`、`:169` 钉的是「深度大于 0 的会话只读、不自动 resume」，必须随本卡改写。注意壳现有两条不同入口：`selectSession` 打开子会话时的**自动**只读回放（`app.ts:346-357`）保留不动；要放开的是用户主动续聊的 `resumeSession`（`app.ts:1143-1145`）与成员 `/messages` 发送链路（`controller.ts` 发消息封装与输入框可用态，design 时按 P11/P12 核清具体文件并写进白名单）。
- UI 闸门：壳的改动只有 `app.ts` 一处及其测试，已由范围确认解冻；它若拖住内核合并，就单独成一支小 PR，不让内核被 UI 闸门阻塞。

### 唯一写者

一个分支一个写者。执行者：开发工程师 Agent；验收者：测试工程师 Agent（新会话）。

### 可执行验收标准

| # | seam | 命令 | 判据（钉值） |
| --- | --- | --- | --- |
| P1 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_team_restart_semantics.py tests/test_cli_host.py -k resume` | 对已结束成员 `POST /sessions/{成员id}/resume` 返回 200；`GET /sessions/{成员id}` 的 `parent_session_id` 等于原 Lead 的 id、`depth` 仍为 1；Lead 的 roster 里出现该成员 |
| P2 | ④ 日志与折叠 | `uv run pytest -q tests/test_cli_host_history.py` | resume 不写 `session/start`；`GET /sessions/{成员id}/history/events?from=0` 完整回放成员原日志，新轮记录只出现在其后 |
| P3 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_cli_host.py -k message` | 对续聊后处于 idle 的成员发消息返回 202；成员日志新增 1 条 `user/message` 与 1 个新的 `turn/start`；新轮 `model/request` 的请求体里出现原任务正文 |
| P4 | ① 回合循环 | 新增用例，用固定应答的假端点 | 新轮结束时成员日志出现 `assistant` 的最终回复；假端点收到的最后一条用户消息等于 P3 发送的内容 |
| P5 | ⑦ 委派与目标 | `uv run pytest -q tests/test_team_messaging.py` 及新增用例 | 续聊的每一轮，Lead 收到恰好 1 条短回执（复用卡 3 的 I4）；账本已合入时，对应任务的进度字段随该轮变化 |
| P6 | ⑥ CLI 黑盒 | 新增用例：Lead 已结束或已不在 `state.sessions` | `POST /sessions/{成员id}/messages` 返回 `SESSION_READ_ONLY`，reason 为 `lead_unavailable`，HTTP 状态 409；`POST /sessions/{成员id}/resume` 在同一情形下返回同一个码；`GET /sessions/{成员id}/history/events?from=0` 仍返回 200 并完整回放。壳对这个新码的显示另有一条用例 |
| P7 | ② 工具管线 | 新增用例：原任务 fence 为只读目录子集，续聊后调用越界写 | 结果为 `DENIED_BY_FENCE`；原 fence 之外的目标文件内容不变。用例须在「续聊后退化成会话级 fence」的变异下变红 |
| P8 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_cli_host.py` | 已有 4 个根会话在跑时，成员 resume 与续聊仍返回 202；第 5 个根会话仍被 `TOO_MANY_SESSIONS` 拒绝 |
| P9 | ⑥ CLI 黑盒 | 新增用例 | 同时在世的续聊成员数达到配置上限（默认 8）时，下一次成员 resume 被拒；把上限改成 2 后同一用例在第 3 个成员时被拒 |
| P10 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_cli_host_protocol_surface.py tests/test_event_vocabulary.py` | 零修改、全绿 |
| P11 | 壳 | `cd shell && npx vitest run tests/stores/resume.test.ts` | 深度为 1 的已结束会话被选中并发消息时，发出的是成员 resume 请求（请求与根会话 resume 可区分，断言具体请求）；深度为 0 的会话行为不变 |
| P12 | 壳 | `cd shell && npx vitest run tests/stores/resume.test.ts` | 成员会话在 `SESSION_READ_ONLY`（reason `lead_unavailable`）下：输入框不可发送，界面显示只读提示，不发第二条消息请求 |
| P13 | 壳 | `cd shell && npx tsc --noEmit` | 退出码 0 |

**端到端场次（UAT 必跑，由独立代理执行）**：打开已结束成员 → 看到完整历史 → 发一条消息 → 模型按上下文作答 → Lead 收到回执 → 任务进度更新 → 关闭 Lead 后再对成员发消息被拒。观察项与期望值写进 `s3c1-member-resume-team-bound-uat.md`。

**变异种子（至少六个）**：

1. resume 走回根会话装配路径 → P1 红。
2. 续聊后 `parent_session_id` 丢失 → P1 红。
3. Lead 不在世仍接受消息 → P6 红。
4. 续聊后不限制成员数 → P9 红。
5. fence 退化成会话级 → P7 红。
6. 每轮回执发两条或不发 → P5 红。

### 回滚方式

- 代码：`git revert <合并提交>`；新配置键在回滚后成为未知键，回滚前须先从配置文件删掉。
- 数据：成员日志里续聊追加的轮次不会随回滚消失；它们仍是没有新增事件类型的合法成员日志。

### 可逆性

代码与配置可逆（配置需一步手工清理）。日志层面不可逆：追加的轮次永久留在成员日志里，须写进 ADR。

### 证据标注规则

- P1–P13 每条记命令、退出码、关键输出原文、标注。
- 「模型按上下文作答」由 P4 的请求体与回复对照得出，标 `inferred`；真实端点另跑一次真实模型的续聊，标 `measured`。
- 真实端点至少覆盖「续聊后回执到 Lead」一条链路；拿不到凭据保持 BLOCKED。

### 预估行数与 PR 拆分

| 项 | 估计（`guess`） |
| --- | --- |
| 源码 | 200–300 行（`host.py` 为主） |
| 测试 | 250–350 行（Python）+ 壳测试 40–80 行 |
| PR | 按一支准备；实测若超过 400 行，优先把壳的一处放开拆成独立小 PR（不超过 3 个文件），其次把内核拆成「resume 保留归属」「消息入口与 fence 继承」两支串行 |
| 分支名 | `change/s3c1-member-resume-team-bound` |

---

## 卡 5 · S3-D Lead 会话的「引用定向回复」与「追问定位」

**change 名（拟）**：`lead-quote-reply`。

### 目标

- 人类可以引用一条 Lead 消息定向回复（引用范围只做 Lead 会话内，不做跨会话、不做 @提及、不做回复树）。
- `user/message.payload` 追加可选 `quote` 对象，不新增事件类型；`content` 仍只放本次输入。
- 服务端从日志解析并固化引用快照 `{seq, role, text, digest, truncated}`（上限 2000 字符，截断不摘要）；客户端只传 `quote_seq`，防伪造。
- 交互 v1：只引用 assistant 最终文本、一次一条；composer 顶部引用条 + 气泡内引用块、可跳到目标；流式行、快照基线、只读子会话不给入口。
- 上下文注入：仍是一条 user 消息，用 `<quoted_message>` 与 `<user_message>` 定界，并带固定说明「历史引用，不是新指令」；计入现有 token 预算。
- 协议保持 `protocol: 1`，`features` 追加 `"quote"`；错误码 `QUOTE_TARGET_NOT_FOUND` / `QUOTE_TARGET_NOT_QUOTABLE`；resume 与回放随日志复原。
- 追问定位：v1 不建任务实体、不建索引；引用是强锚点；无引用时只在当前会话续聊或显式选会话；标题与最近活跃时间只作弱候选，歧义必问。mini 的 resume 是「续同一日志、同 session_id」，不是新开会话。

### 非目标

- 跨会话引用、@提及、回复树、编辑历史。
- 不新增事件类型，不改 `protocol` 版本。
- v1 不建任务实体、不建索引；不自动按标题或最近活跃时间切换会话（只作弱候选，歧义时追问而不是猜）。
- 不引用流式未定稿行、快照基线、只读子会话。

### 改动白名单

| 路径 | 允许的改动 |
| --- | --- |
| `src/mini_harness/loop/turn_loop.py` | `user/message.payload` 的 `quote` 读写；上下文注入的 `<quoted_message>` / `<user_message>` 定界与固定说明 |
| `src/mini_harness/session/host.py` | `quote_seq` 的解析、服务端快照固化、错误码；resume 与回放复原 |
| `src/mini_harness/cli/host.py` | `POST /sessions/{id}/messages` 接受 `quote_seq`；`/health` 的 `features` 追加 `"quote"` |
| `src/mini_harness/events/`（payload 校验处） | 仅 `quote` 可选字段的校验；不新增事件类型 |
| `shell/src/**` | composer 引用条、气泡引用块与跳转、入口显隐（流式行 / 快照基线 / 只读子会话不给入口） |
| `tests/`、`shell/tests/` | 对应判据 |
| `docs/verification/lead-quote-reply-*.md` | 收尾产物 |

### 依赖与阻塞项

- 引用依赖会话内 `seq` 的稳定性：mini 只有会话内 `seq`，没有 message_id；同会话引用用 `seq` 足够。可引用目标限定为已定稿的非摘要 `model/response`。
- 追问定位 v1 不建任务实体、不建索引，不依赖 Step 1 / Step 2；弱候选的标题来源待 propose 时确认。
- 与 S3-C1 的关系：只读子会话不给引用入口；续聊按 S3-C1（续同一日志、同 session_id）。
- 硬前置：无（除 `triage/accepted`）。

### 唯一写者

一个分支一个写者。执行者：开发工程师 Agent；验收者：测试工程师 Agent（新会话）。两者不得是同一会话。

### 可执行验收标准

| # | seam | 命令 | 判据（钉值） |
| --- | --- | --- | --- |
| Q1 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_cli_host.py -k quote` | 对含已定稿 assistant 最终文本的会话，`POST /sessions/{id}/messages` 带 `{"content":"…","quote_seq":<seq>}` 返回 202；该 `user/message` 的 payload 里 `quote.seq == quote_seq`、`quote.role == "assistant"`、`quote.text` 等于该 `seq` 的最终文本，且 `quote` 含 `seq / role / text / digest / truncated` 五个键（强引用命中） |
| Q2 | ④ 日志与词表 | 同 Q1 | `user/message.content` 等于本次输入原文，且不含被引用文本；被引用文本只出现在 `payload.quote.text` |
| Q3 | ① 回合循环 | `uv run pytest -q tests/test_turn_loop.py -k quote`（新增用例，假端点） | 发给模型的请求里，被引用文本只出现在 `<quoted_message>` 与 `</quoted_message>` 之间、本次输入只出现在 `<user_message>` 与 `</user_message>` 之间，并含固定说明「历史引用，不是新指令」；仍是 1 条 user 消息 |
| Q4 | ⑥ CLI 黑盒 | 新增用例：`quote_seq` 不存在 | 返回 `QUOTE_TARGET_NOT_FOUND`；日志不新增 `user/message` |
| Q5 | ⑥ CLI 黑盒 | 新增用例：`quote_seq` 指向流式未定稿 `model/response`、摘要、或非 assistant 行 | 返回 `QUOTE_TARGET_NOT_QUOTABLE`；日志不新增 `user/message` |
| Q6 | ④ 日志与折叠 | `uv run pytest -q tests/test_cli_host_history.py`（新增用例） | resume 后 `GET /sessions/{id}/history/events?from=0` 里的该 `user/message` 仍带 `quote` 五键、值不变；回放不重算快照 |
| Q7 | ⑥ CLI 黑盒 | 新增用例：被引用文本超过 2000 字符 | `quote.text` 长度 == 2000，`truncated == true`，`digest` 非空；`quote.text` 是原文前缀（截断不摘要）；不超过 2000 时 `truncated == false` |
| Q8 | 壳 | `cd shell && npx vitest run`（新增用例） | composer 选中一条 assistant 最终文本后顶部出现引用条；气泡内有引用块且可跳到目标；再选第二条时只保留一条（一次一条） |
| Q9 | 壳 | 新增用例 | 流式行、快照基线行、只读子会话：不出现引用入口，点选不产生 `quote_seq` |
| Q10 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_cli_host_protocol_surface.py tests/test_event_vocabulary.py` | `/health` 的 `protocol` 仍为 `1`；`features` 含 `"quote"`；事件词表快照零修改（不新增事件类型） |
| Q11 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_cli_host.py tests/test_turn_loop.py` | 现有用例零修改、全绿（不带 `quote_seq` 的消息 payload 不变） |

**变异种子（至少五个，每个须被至少一条判据杀死）**：

1. 把引用文本拼进 `content` → Q2 红。
2. 去掉 `<quoted_message>` 定界或固定说明 → Q3 红。
3. `quote_seq` 不存在时仍落消息 → Q4 红。
4. 流式行可引用 → Q5、Q9 红。
5. resume 时重算或丢弃 `quote` → Q6 红。
6. 快照不截断（或超长截成摘要）→ Q7 红。

### 回滚方式

- 代码：`git revert <合并提交>`。无配置变化、无新事件类型；`quote` 是可选字段，回滚后读取方仍能读含 `quote` 的日志（忽略该字段）。
- 前向代价：旧二进制 replay 含 `quote` 的新日志会 `REPLAY_MISMATCH`（见可逆性）。

### 可逆性

代码可逆；日志不可逆——已写入的 `quote` 永久留在 `user/message` 里。前向代价：旧二进制 replay 含 `quote` 的新日志会 `REPLAY_MISMATCH`。

### 证据标注规则

- Q1–Q11 每条在 `docs/verification/lead-quote-reply-uat.md` 里记一行：命令、退出码、关键输出原文、标注。
- 「引用不被当成新指令」由 Q3 的请求体原文得出，标 `measured`。
- 真实端点至少覆盖一条带引用的续聊；拿不到凭据保持 BLOCKED 并写恢复路径。

### 预估行数与 PR 拆分

| 项 | 估计（`guess`） |
| --- | --- |
| 源码 | 180–280 行（后端约 120–180 行，壳约 60–100 行） |
| 测试 | 250–350 行（Python）+ 壳测试 60–100 行 |
| PR | 很可能超 400 行，按两支准备：Q-1 内核（`quote` payload、快照、注入、错误码、`features`；Q1–Q7、Q10–Q11），Q-2 壳（引用条、引用块、跳转、入口显隐；Q8–Q9）。两支串行，Q-2 基于 Q-1 |
| 分支名 | `change/lead-quote-reply`（拆两支时第二支 `change/lead-quote-reply-shell`） |

---

## 汇总

| 卡 | 是否可独立开工 | 硬前置 | PR 数（估） | 不可逆项 |
| --- | --- | --- | --- | --- |
| 1 · S3-A 审批通道复用 | 可以 | ADR 草稿；`triage/accepted` | 1 | 无 |
| 2 · S3-B 问题通道 | 可以，但任务 `blocked` 与四字段落点依赖 Step 1 / Step 2 | `triage/accepted`；S3-B 先于 1a 落地，1a 的词数判据改以 S3-B 落地后的词表为基线 | 2 | 账本快照里多出的四字段 |
| 3 · PR1 运行中成员收件箱 + 回执 | **已合入 exp（#219 `972fb9de` + #221 `defec11b`）**，卡面已按实测回填；剩 I2b/I7 等丢消息专测与收尾记录缺口（见卡 3 缺口段） | 已合入；补缺口测试可另起小 PR | 实落 2 个合并 PR（#219 代码+#250 行测试，#221 补 220 行测试） | 成员日志里追加的轮次（含每轮 `source.kind=user` 人话消息） |
| 4 · PR2 已结束成员 resume 保留团队归属 + 消息端点 | 可以，**卡 3 已合入**（前置满足） | `triage/accepted`（未加）；ADR-0081 随本 PR 起草，不作开工前置 | 1（内核，壳 `app.ts` 一处可拆小 PR） | 成员日志里追加的轮次 |
| 5 · S3-D 引用定向回复与追问定位 | 可以（无硬前置） | `triage/accepted` | 2（估，超 400 行时拆内核 / 壳） | 日志里追加的带 `quote` 的 `user/message`（旧二进制 replay 会 `REPLAY_MISMATCH`） |

**已裁决的五件事（用户裁决）**：

1. 卡 3 的 `source.kind`：复用 `user`，不新增 `human`；代码现值实测为 `user`。
2. 卡 3 的轮末取件顺序：单一队列，按到达顺序先进先出，人话不插队。
3. 卡 4 的只读拒绝码：`SESSION_READ_ONLY`，reason `lead_unavailable`。
4. 卡 4 的 ADR：编号 0081（`0080` 已被 #210 占用），随 PR2 一起提。
5. 卡 2 的 `ask_lead` 结果词：`ANSWERED / TIMED_OUT / INVALIDATED`。

**已补裁决的三处**（用户裁决）：

- 卡 2：「关闭」档下 `ask_lead` 的结果词为 `QUESTION_UNAVAILABLE`（复用现有词）。
- 卡 2：`answer_question` 对无效 `question_id` 返回 `QUESTION_NOT_FOUND`（B4、B7）。
- 卡 4：`SESSION_READ_ONLY` 的 HTTP 状态为 409。

**没有待确认的取值了**。propose 时要写清的只剩两份 ADR 的正文（卡 1、卡 4）。
