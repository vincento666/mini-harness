# 06 · Step 3 任务契约卡（DoR）：S3-A / S3-B / S3-C1

**日期**：2026-12-27 · **代码基线**：`origin/exp/agent-team-0.1.5` @ `360780c2` · **范围来源**：`05-super-agent-confirmed-2026-12-26.md` §3.7
**状态**：契约卡草案，待人审；三张卡都未开工、未加 `triage/accepted`。本文不含实现代码。

**怎么读**：

- 每张卡的验收标准都写成「命令 + 判据」。判据钉值，不钉形状；「通过」只认命令输出，不认自述。
- **证据标注**：每条验收结果必须带一个标注，写进该 change 的 `docs/verification/<change-id>-uat.md`。
  - `measured`：命令输出原文已粘贴，命令别人能复跑。
  - `inferred`：由 measured 的结果推出，写明推出依据。
  - `guess`：没有依据的判断。只有 `measured` 的条目可以判 PASS；`inferred` 的条目最多判「待确认」；`guess` 一律不算证据。
- **行数与拆分**：均为 `guess`，开工前以 `git diff --shortstat` 实测为准；任一 PR 超过 400 改动行或 20 个文件就继续拆，不申请豁免。
- **测试缝**：按仓库约定只落在七个 seam 上，每条验收标准注明所属 seam。

**三张卡的公共前置**：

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
- 被依赖：S3-C2（运行中成员接管，只设计）依赖本卡的端点扩展。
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
- 不做运行中成员由人直接接管（S3-C2）。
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
| B4 | ② 工具管线 | 新增用例 | `answer_question` 对不存在、已回答、已作废的 `question_id` 返回非 `OK` 结果，且不改任何成员的审批状态（成员 `approvals` 登记数前后相同） |
| B5 | ② 工具管线 | `uv run pytest -q tests/test_host_approval.py` 及新增交叉用例 | Lead 调用 `answer_question` 时，成员若有未决审批，该审批仍未决；只有 HTTP 审批端点能了结它。用例须在「Lead 代答了审批」的变异下变红 |
| B6 | ⑥ CLI 黑盒 | 新增用例，超时配置为最小正值、Lead 不回答 | 超时后成员的 `tool/result.outcome` 为约定的不可用结果词；账本四字段里 `answer` 为空、`answered_by` 为空、`answered_at` 为空；成员轮以 fail-closed 继续 |
| B7 | ② 工具管线 | 新增用例：成员超时后任务重派 | 旧 `question_id` 的状态为作废；之后对它调用 `answer_question` 返回非 `OK`；新 attempt 有自己的新 `question_id` |
| B8 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_team_presets.py tests/test_cli_config.py` | 分流三档各一条：默认档下 Lead 能决则不调 `ask_user`；「一律上人」档下每个 question 都使 Lead 的 `ask_user` 被调用 1 次；「关闭」档下成员调用 `ask_lead` 得到非 `OK` 结果且不挂起 |
| B9 | ④ 日志与词表 | `uv run pytest -q tests/test_event_vocabulary.py` | 零修改、全绿（不新增事件类型） |
| B10 | ① 回合循环 | `uv run pytest -q tests/test_team_messaging.py tests/test_team_idle_reclaim.py tests/test_team_cancel_propagation.py` | 现有用例零修改、全绿 |

**待 propose 定值的两处**：B6 的结果词、B4/B7 的非 `OK` 结果词，都要从既有 `ToolOutcome` 词表里选或经裁决新增，propose 时写死，本卡不预设。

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

## 卡 3 · S3-C1 已结束成员续聊（保留团队归属）

### 目标

- 已结束的成员 resume 后仍属原团队：保留 `parent` / Lead 绑定、`task` 关联和 roster 条目。
- `POST /sessions/{id}/messages` 支持成员会话，只在该成员处于 idle 或 finished 时接受。
- 每轮结束向原 Lead 发一条短回执，走团队通道；任务进度随之更新。
- **Lead 不在世时会话只读**：可看历史，不能续聊。
- 不复用「装配成根会话」的 resume 路径。

### 非目标

- 不做运行中成员由人接管（S3-C2，只设计）。
- 不新增协议事件（propose 时再次确认）。
- 不改 `resolve_question`、不改 S3-A 的审批端点语义。
- 不做「默认团队助理指针」、项目总览看板（Step 4 的壳层部分，UI 挂起）。
- 不在壳里新增 Team 面板；壳只放开一处拦截并接到成员 resume 语义。

### 改动白名单

| 路径 | 允许的改动 |
| --- | --- |
| `src/mini_harness/session/host.py` | `resume_session` / `_reassemble_session` 增加成员分支，或新增一条成员 resume 路径；成员消息入口；回执发送；只读判定；成员数上限的检查 |
| `src/mini_harness/cli/host.py` | `_post_message`、`_resume_session` 的成员分支 |
| `src/mini_harness/tools/subagent.py` | 仅在成员 fence 继承需要读原任务 fence 时 |
| `src/mini_harness/session/delegation.py` | 成员数上限的常量或读取处（现有 `MAX_ACTIVE_SUBAGENTS = 8` 在 `:18`） |
| `src/mini_harness/config/assembly.py`、配置文档对应段 | 成员数上限的配置键（`[team]` 下新增，须进 `_TEAM_KEYS`，`config/assembly.py:56`） |
| `shell/src/stores/app.ts` | `:1143-1145` 一处拦截改为调用成员 resume 语义 |
| `tests/test_team_restart_semantics.py`、`tests/test_cli_host.py`、`tests/test_host_approval.py`、`tests/test_team_messaging.py`、`tests/test_team_presets.py`、`shell/tests/stores/resume.test.ts` | 对应判据 |
| `docs/verification/s3c1-member-resume-team-bound-*.md`、`docs/adr/`（新增一份） | 收尾产物 |

### 依赖与阻塞项

- **ADR 前置（硬）**：本卡触碰 ADR-0071 / 0072 的 roster / inbox 进程内边界。propose 时要写清「续聊成员如何重新登记进 roster、Lead 重启后如何绑定」。这份 ADR 与 05 文档里 D-5 / D-8 和 1a 阶段二的冲突（待用户裁决）直接相关，裁决未下之前本卡不得开工。
- 冲突点一：`tests/test_team_restart_semantics.py:232` 钉的是「已收尾成员按根会话 resume」，与本卡相反，必须随本卡改写。
- 冲突点二：`shell/tests/stores/resume.test.ts:154`、`:169` 钉的是「深度大于 0 的会话只读、不自动 resume」，必须随本卡改写。
- 依赖 S3-B：回执走团队通道、任务进度更新都要有 `task` 关联；S3-B 未合入时，回执可先走既有 `send_message`，任务进度更新留未勾。
- UI 闸门：壳的改动只有 `app.ts` 一处及其测试，已由 S3-C1 的范围确认解冻；内核 PR 与壳 PR 分开，内核不因 UI 闸门被阻塞。

### 唯一写者

一个分支一个写者。执行者：开发工程师 Agent；验收者：测试工程师 Agent（新会话）。

### 可执行验收标准

| # | seam | 命令 | 判据（钉值） |
| --- | --- | --- | --- |
| C1 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_cli_host.py -k resume` | 对已结束成员调 `POST /sessions/{成员id}/resume` 返回 200；随后 `GET /sessions/{成员id}` 的 `parent_session_id` 等于原 Lead 的 id、`depth` 仍为 1；Lead 的 roster 里出现该成员 |
| C2 | ④ 日志与折叠 | `uv run pytest -q tests/test_cli_host_history.py` | resume 不写 `session/start`；`GET /sessions/{成员id}/history/events?from=0` 能完整回放成员原日志，末条之后才是新轮的记录 |
| C3 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_cli_host.py -k message` | `POST /sessions/{成员id}/messages` 对 idle 成员返回 202；成员日志新增一条 `user/message`，其 `source.kind` 为 `user`；新轮的 `model/request` 请求体包含成员原日志折叠出的上下文（断言请求体里出现原任务正文） |
| C4 | ① 回合循环 | 新增用例，用固定应答的假端点 | 新轮结束后，成员日志出现 `assistant` 的最终回复；假端点收到的最后一条用户消息等于 C3 发送的内容 |
| C5 | ⑦ 委派与目标 | `uv run pytest -q tests/test_team_messaging.py` 及新增用例 | 成员每轮结束后，Lead 收到恰好 1 条来自该成员的消息，正文含该轮 `turn/end` 与末条回复摘要；不出现第 2 条 |
| C6 | ⑦ 委派与目标 | 新增用例（依赖 S3-B 已合入） | 该轮结束后任务账本里对应任务的进度字段发生变化，变化值与回执内容一致 |
| C7 | ⑥ CLI 黑盒 | 新增用例 | 成员正在跑一轮时，`POST /sessions/{成员id}/messages` 返回 409 `SESSION_BUSY`，成员日志不新增 `user/message` |
| C8 | ⑥ CLI 黑盒 | 新增用例：Lead 已结束或已不在 `state.sessions` | `POST /sessions/{成员id}/messages` 返回 4xx，`code` 的取值在 propose 时钉死；`GET /sessions/{成员id}/history/events?from=0` 仍返回 200 并完整回放 |
| C9 | ② 工具管线 | 新增用例：原任务 fence 为只读目录子集，续聊后调用越界写 | 结果为 `DENIED_BY_FENCE`；原 fence 之外的目标文件内容不变。用例须在「续聊后退化成会话级 fence」的变异下变红 |
| C10 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_cli_host.py` | 已有 4 个根会话在跑时，成员 resume 与续聊仍返回 202；第 5 个根会话仍被 `TOO_MANY_SESSIONS` 拒绝（根会话 4 个名额未被占用） |
| C11 | ⑥ CLI 黑盒 | 新增用例 | 同时续聊的成员数达到配置上限（默认 8）时，下一次成员 resume 返回 4xx；把上限改成 2 后同一用例在第 3 个成员时被拒 |
| C12 | ⑥ CLI 黑盒 | `uv run pytest -q tests/test_cli_host_protocol_surface.py tests/test_event_vocabulary.py` | 零修改、全绿：`protocol` 仍为 `1`，词表不变，条目键数不变 |
| C13 | 壳 | `cd shell && npx vitest run tests/stores/resume.test.ts` | 深度为 1 的已结束会话被选中并发消息时，调用的是成员 resume 请求（请求路径或语义与根会话 resume 可区分，断言具体请求）；深度为 0 的会话行为不变 |
| C14 | 壳 | `cd shell && npx tsc --noEmit` | 退出码 0 |

**端到端场次（UAT 必跑，由独立代理执行）**：打开已结束成员 → 看到完整历史 → 发一条消息 → 模型按上下文作答 → Lead 收到回执 → 任务进度更新 → 关闭 Lead 后再对成员发消息被拒。每一步的观察项与期望值写进 `s3c1-member-resume-team-bound-uat.md`。

**变异种子（至少六个）**：

1. resume 走回根会话装配路径 → C1 红。
2. 续聊后 `parent_session_id` 丢失 → C1 红。
3. Lead 不在世仍接受消息 → C8 红。
4. 续聊后不限制成员数 → C11 红。
5. fence 退化成会话级 → C9 红。
6. 每轮回执发两条或不发 → C5 红。

### 回滚方式

- 代码：`git revert <合并提交>`；新配置键的处理同卡 2。
- 数据：成员日志里续聊追加的轮次**不会**随回滚消失。回滚后这些日志仍是合法的成员日志（没有新增事件类型），只是其中的轮次不再对应任何 roster 条目。

### 可逆性

代码与配置可逆（配置需一步手工清理）。日志层面**不可逆**：追加的轮次永久留在成员日志里。这一点须写进 ADR。

### 证据标注规则

- C1–C14 每条记命令、退出码、关键输出原文、标注。
- 「模型按上下文作答」只能由 C4 的请求体与回复对照得出，标 `inferred`；真实端点记录另跑一次真实模型的续聊，标 `measured`。
- 真实端点至少覆盖「续聊后回执到 Lead」一条链路；拿不到凭据保持 BLOCKED。

### 预估行数与 PR 拆分

| 项 | 估计（`guess`） |
| --- | --- |
| 源码 | 250–350 行（`host.py` 为主） |
| 测试 | 300–420 行（Python）+ 壳测试 40–80 行 |
| PR | 三支串行：C1-K1「成员 resume 保留归属 + 只读边界 + 成员数上限」（C1、C2、C8、C10–C12）；C1-K2「消息入口 + 回执 + fence 继承 + 进度更新」（C3–C7、C9）；C1-S「壳放开一处」（C13、C14，约 60–120 行，不超过 3 个文件）。C1-K2 基于 C1-K1；C1-S 在 C1-K1 合入后可做 |
| 分支名 | `change/s3c1-member-resume-team-bound`、`change/s3c1-member-chat-and-receipt`、`change/s3c1-shell-member-resume` |

---

## 汇总

| 卡 | 是否可独立开工 | 硬前置 | PR 数（估） | 不可逆项 |
| --- | --- | --- | --- | --- |
| S3-A | 可以 | ADR 草稿；`triage/accepted` | 1 | 无 |
| S3-B | 可以，但任务 `blocked` 与四字段落点依赖 Step 1 / Step 2 | `triage/accepted`；两处结果词在 propose 时定值 | 2 | 账本快照里多出的四字段 |
| S3-C1 | 不可以 | ADR 草稿；D-5 / D-8 与 1a 阶段二冲突的裁决；`triage/accepted` | 3 | 成员日志里追加的轮次 |

**开工前须人裁的三件事**：

1. S3-C1 的 ADR：续聊成员如何重新登记进 roster、Lead 重启后如何绑定。
2. S3-B 的结果词：超时与无效 `question_id` 用哪个结果词。
3. S3-C1 的只读拒绝码：Lead 不在世时消息端点返回哪个 `code`。
