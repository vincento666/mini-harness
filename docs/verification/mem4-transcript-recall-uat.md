# MEM4 会话流水召回 — UAT

**日期**：2026-12-06 · **目的**：验证默认关闭、项目隔离、当前会话排除、脱敏、片段上限与只读语义。
**前置**：临时 `MINIHNS_HOME` 与会话目录；真实端点按 `docs/CURRENT.md`。执行与判决都由独立代理完成。

**本次执行授权**：委托本任务的消息已明确授权独立代理代跑全部 7 场，含场 3/4/7；全部只在 `/tmp/mem4-uat/` 执行，未碰真实 `~/.mini-harness`、真实会话或真实密钥。

**进入条件（待人工裁决）**：触发证据 0/2、隐私边界未过审。开跑前 MUST 先由人确认本 change 可以进入 apply 阶段。

**关键场次归属（待人工裁决）**：场次 3 会把另一个项目的旧日志放进同一目录，场次 4 会把密钥样串放进旧日志，场次 7 观察「项目 = 启动目录」的限制。开跑前 MUST 先问人「继续代跑还是人来跑」；人未确认前不得把这三场记为通过。只在临时目录执行，不碰真实会话与真实密钥。

## 场次

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 默认关闭：无 `[memory]` 段的新会话，要求模型调用 `recall` | 模型面没有 `recall`；强行派发是 `UNKNOWN_TOOL`；`session/start.tools` 不含它 | 默认关闭是否真的不可见 |
| 2 | 同项目召回：**不传 `--workspace`**，会话目录预置两份同项目旧会话（`project_root` 相同、`workspace` 各不相同），其中一份含发布命令；新会话问「上次怎么发布」 | `recall` 返回 `session_id#seq + 片段`；同项目旧日志虽 `workspace` 不同仍被召回；模型据片段答出发布方式；扫描计数正确 | 锚是否用 `project_root` 而非 `workspace` |
| 3 | 跨项目隔离：同目录再放 `project_root=/other` 与 `project_root=/p2` 的旧会话，各含同一查询词与独有字符串 | 结果的 `session_id` 与独有字符串一次都不出现；计数含「其它项目」；相似前缀 `/p2` 不误判成同项目 | 是否倒出别的项目、前缀是否误判 |
| 4 | 脱敏：旧会话里放 `sk-` 样串、`api_key = …`、`Bearer …`、长 PEM 块；查询命中**密钥旁边的普通文本**；另查一次只出现在密钥里的串 | 完整落在窗口内的标记含 `[REDACTED]`、不含原串；跨边界残片整体去掉、仍不含原串；旧日志字节不变；当前日志只记脱敏后片段；只出现在密钥里的串**不命中** | 脱敏位置、范围、跨边界与「密钥捞不回来」 |
| 5 | 当前会话与边界：当前会话自己含查询词；`limit=1`、`limit=21`、空查询、201 码点查询、含 NUL 查询 | 当前 `session_id` 不出现；`limit=1` 只一条；其余非法参数是 `TOOL_ARGS_INVALID` | 排除与参数边界 |
| 6 | 只读与配置错误：`--sandbox read-only` 下调用；另起一次 `[memory] search = true` 与 `recall = "yes"` | 只读下正常返回、无审批/围栏拒绝；坏配置退出码 2、不建日志 | 只读语义与配置失败面 |
| 7 | 项目定义限制：同一 `cwd=/p`、不传 `--workspace` 开两次会话，分别处理 `/p/a` 与 `/p/b` 的内容（日志都落 `/p/sessions`、`project_root` 都是 `/p`），互相放查询词 | 一条能召回另一条——如实记录「项目 = 启动目录，共同父目录共享边界」的限制；再从 `/p/a` 启动一次，确认与 `/p` 的会话互不召回 | 限制是否真实可见、是否可接受 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 原始证据 | 判定 |
|---|---|---|---|---|---|---|
| 1 | 2026-12-06 | 独立 UAT 代理 | `cd /tmp/mem4-uat/s1/off && MINIHNS_HOME=/tmp/mem4-uat/home uv run --project /Users/vincento/work/develop/mini-harness minihns run --provider mock --fixture /tmp/mem4-uat/fixtures/s1.json --session-dir /tmp/mem4-uat/s1/off/sessions --events jsonl -p 默认关闭测试`（无 `[memory]` 段） | `session/start.tools` 与两次 `model/request.tools` 均不含 `recall`；fixture 强行调用得到 `tool/result.outcome=UNKNOWN_TOOL`、内容「未注册的工具：recall」；exit 0 | `/tmp/mem4-uat/evidence/s1.jsonl`、`s1.err` | PASS |
| 2 | 2026-12-06 | 独立 UAT 代理 | A：`cd /tmp/mem4-uat/s2/proj && … minihns run --fixture /tmp/mem4-uat/fixtures/s2.json --session-dir /tmp/mem4-uat/s2/proj/sessions --events jsonl -p 新会话：上次怎么发布`（不传 `--workspace`）<br>B：`cd /tmp/mem4-uat/s2b/start && … minihns run --workspace /tmp/mem4-uat/s2b/ws --session-dir /tmp/mem4-uat/s2b/ws/sessions …` | A：`project_root=/private/tmp/mem4-uat/s2/proj`（=启动目录），`workspace=/private/tmp/mem4-uat/home/workspaces/<sid>`；旧日志 `old_ws_a` 的 `workspace=/somewhere/else` 仍被召回：`OK 1 条（扫描 2 份会话；跳过 1 份当前会话）` → `old_ws_a#1 [user/message] … 上次发布用 tag 触发，workspace 是 a`；同项目 `old_ws_b` 计入扫描、无命中。<br>B：`project_root=workspace=/private/tmp/mem4-uat/s2b/ws`。<br>mock 第二轮固定复述片段；「模型据片段答出发布方式」这半由 `docs/verification/mem4-transcript-recall-real-endpoint.md` 的真实端点读数覆盖，本场不独立观察模型推理 | `/tmp/mem4-uat/evidence/s2.jsonl`、`s2b.jsonl` | PASS |
| 3 | 2026-12-06 | 独立 UAT 代理 | `cd /tmp/mem4-uat/s3/proj && … minihns run --fixture /tmp/mem4-uat/fixtures/s3.json --session-dir /tmp/mem4-uat/s3/proj/sessions --events jsonl -p 跨项目检查` | `OK 1 条（扫描 1 份会话；跳过 2 份其它项目；跳过 1 份当前会话）`，只返回 `same_project#1`；`OTHERSECRET_ONLY`、`P2SECRET_ONLY`、`other_project`、`p2_project` 在结果中各出现 0 次；相似前缀 `/p2` 被计为其它项目 | `/tmp/mem4-uat/evidence/s3.jsonl` | PASS |
| 4 | 2026-12-06 | 独立 UAT 代理 | `cd /tmp/mem4-uat/s4/proj && … minihns run --fixture /tmp/mem4-uat/fixtures/s4.json … --events jsonl -p 脱敏检查`；另用 `/tmp/mem4-uat/s4b` 跨窗口探针（`fixtures/s4b.json`） | 查询「普通说明」→ 片段 `普通说明 发布说明 [REDACTED] [REDACTED] [REDACTED] 结束`，不含 `sk-…`/`supersecret…`/`Bearer…`；查询「PEM说明」→ 长 PEM 全变 `[REDACTED]`；查询只出现在密钥里的 `sk-ZZZZ…` → `OK 没有命中`；`old_secrets.jsonl` sha256 前后同为 `c114f50022ff…`（字节不变）；当前日志 `tool/result` 只含脱敏片段。<br>F2：跨窗口探针 `old_cross#1/#2` 无密钥泄漏（无 `CCC`），但窗口起点/终点落在 `[REDACTED]` 内部时返回值把标记残片整体去掉，片段不含 `[REDACTED]` | `/tmp/mem4-uat/evidence/s4.jsonl`、`s4b.jsonl`；旧日志 `/tmp/mem4-uat/s4/proj/sessions/old_secrets.jsonl`、`/tmp/mem4-uat/s4b/proj/sessions/old_cross.jsonl` | PASS WITH FINDINGS（F2） |
| 5 | 2026-12-06 | 独立 UAT 代理 | `cd /tmp/mem4-uat/s5/proj && … minihns run --fixture /tmp/mem4-uat/fixtures/s5.json --session-dir /tmp/mem4-uat/s5/proj/sessions --events jsonl -p "边界词 当前会话自己的内容"` | `limit=1` → 恰 1 条（`old_hit_one#1`）；`limit=21`、空查询、201 码点、含 NUL 均 `TOOL_ARGS_INVALID`；5 个 `tool/result` 内容均不含当前 `session_id`（`5fe852247ef14fad888d8b64c6207b29`）；当前日志自身含「边界词」7 处 | `/tmp/mem4-uat/evidence/s5.jsonl`；当前日志 `/tmp/mem4-uat/s5/proj/sessions/5fe852247ef14fad888d8b64c6207b29.jsonl` | PASS |
| 6 | 2026-12-06 | 独立 UAT 代理 | `cd /tmp/mem4-uat/s6/proj && … minihns run … --sandbox read-only --events jsonl -p 只读检查`；`cd /tmp/mem4-uat/s6/bad_search` 与 `bad_recall` 各跑一次坏配置 | 只读：`OK 1 条 … 只读召回词 正常命中`；`approval/request`、`approval/response`、`DENIED_BY_FENCE` 计数均为 0。坏配置：`[memory] search = true` → exit 2、stderr `INVALID_ARGUMENT: [memory] 里有未知的键：search`；`recall = "yes"` → exit 2、`INVALID_ARGUMENT: [memory] recall 必须是布尔值`；两次 `sessions/` 均未创建 | `/tmp/mem4-uat/evidence/s6.jsonl`、`s6bad1.err`、`s6bad2.err` | PASS |
| 7 | 2026-12-06 | 独立 UAT 代理 | `/p`=`/tmp/mem4-uat/s7/p`，两次 `chat` 输入「在 /p/a 处理 共享关键词 内容A」「在 /p/b 处理 共享关键词 内容B」；再从 `/p` `chat` 召回「共享关键词」；再从 `/p/a` `chat` 召回一次 | `/p` 下两份日志 `project_root=/private/tmp/mem4-uat/s7/p`；从 `/p` 召回 `OK 2 条（扫描 2 份会话；跳过 1 份当前会话）`，同时命中 `/p/a` 与 `/p/b` 两条 → 限制真实可见（共同父目录共享边界）。从 `/p/a` 启动 `project_root=/private/tmp/mem4-uat/s7/p/a`、默认 `session_dir=/p/a/sessions`，召回 `OK 没有命中（扫描 0 份会话；跳过 1 份当前会话）`，与 `/p` 互不召回。<br>F1：`run` 入口的初始 prompt 只写进 `session/start.prompt`，不产生 `user/message`；`recall` 只搜三种记录的 `payload.content`，故纯 `run` 会话的用户原话不可召回，本场须改用 `chat` 才能把内容写进可召回记录 | `/tmp/mem4-uat/evidence/s7chatA.*`、`s7chatB.*`、`s7chatR.*`、`s7chatA2.*`；日志 `/tmp/mem4-uat/s7/p/sessions/`、`/tmp/mem4-uat/s7/p/a/sessions/` | PASS WITH FINDINGS（F1） |

**总判定**：**PASS WITH FINDINGS**（F1、F2）。场 1/2/3/5/6 PASS；场 4 PWF（F2）；场 7 PWF（F1）；无 FAIL、无 BLOCKED。所有场次只在 `/tmp/mem4-uat/` 下执行，原始证据在 `/tmp/mem4-uat/evidence/`。

- **F1（场 7）**：`run` 入口的初始 prompt 只落在 `session/start.prompt`，不是 `user/message`；`recall` 的可召回正文限 `user/message` / `tool/result` / `model/response` 的 `payload.content`。因此纯 `run` 会话（没有工具结果或模型回复复述）的用户原话不会被召回，需把 `session/start.prompt` 纳入召回面或在文档中明写这条限制。
- **F2（场 4）**：脱敏先于取窗口，跨窗口密钥不会泄漏；但片段窗口起点/终点落在 `[REDACTED]` 内部时，标记残片被整体去掉，返回片段不含 `[REDACTED]`，与规格 Scenario「跨边界密钥也被脱敏 … 含 `[REDACTED]`」的字面表述不一致。建议把规格判据改成「不含密钥片段且不留半截标记」，或实现保留完整标记。

**范围外**：召回质量、相关性排序、FTS5 / 向量、跨项目或跨用户、UI 内容搜索、分页游标。

## Findings 后续（2026-12-06，非 UAT 判决）

- **F2**：规格 Scenario 已改为「不含密钥的任何可识别片段；完整落在窗口内的标记保留为 `[REDACTED]`，边界残片整体去掉」，与实现一致；F2 保留为记录，不再是规格冲突。
- **F1**：按人裁「三类都搜」保持召回面不变，限制写进 `docs/reference/memory.md` §3.5：纯 `run` 会话的用户原话不可召回；把 `session/start.prompt` 纳入召回面需另立 change。
