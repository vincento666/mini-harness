# subagent-live-registration UAT（执行记录与判决）

**状态**：**已跑**（独立代理执行与判决，执行者与判决者都不是实现者）。执行日期 2026-12-19，基线 `exp/agent-team-0.1.5@24040a3d`。
**总判决**：**BLOCKED** —— 骨架里 4 个 mock 场次（S1–S4）**全部 PASS**；但 `tasks.md` 4.1 的真实端点场次因环境无任何 provider 密钥**不可执行**，按「三半判据」本 change 尚不具备归档 / 合入条件。

**判据来源**：`openspec/changes/subagent-live-registration/specs/host-api/spec.md`（「会话列表与状态」+「运行中子会话的活登记」三条）；基线 `change/turn-viewport-and-rate@c3cf1ce`（0.1.5 线）。

## 一、执行方式（与骨架的差异）

- 执行者自建驱动 `docs/verification/subagent-live-registration-uat-evidence/driver.py`：**只经真实 CLI 子进程 + 真 HTTP** 驱动，不 import 产品代码、不复用仓库测试 helper、不读实现者自述；每场自己起一台 host（干净 `--session-dir` / `--workspace`）跑完收进程，退出码均为 `0`。
- **骨架的跑前准备与实现不符（观察项 O2）**：骨架写「`TOKEN` 取自宿主启动输出」，实现要求 `MINIHNS_HOST_TOKEN` 由环境变量注入且 ≥32 字符（未设置时宿主直接 `INVALID_ARGUMENT` 退出）。本轮按实现注入，未改骨架以外的行为。
- 每场命令原文见各证据 JSON 的 `commands.host` 字段（真实 `argv`，含端口）。

## 二、场次判决表

| 场次 | 观察项 | 期望 | 实测 | 判决 |
| --- | --- | --- | --- | --- |
| S1 | 运行中子会话在 `GET /sessions` 里 | `status=running`、`depth=1`、`parent_session_id`=父 | 发消息后 **13 ms** 首次可见：`7e18bd13…`，`status=running`、`depth=1`、`parent_session_id=b014c681…`；同一时刻父会话 `status=running`（父轮未结束），条目 `last_seq=-1`（子日志尚无内容） | **PASS** |
| S1 | `title` 来源 | 委派任务正文折叠截断 | `title="把仓库里的慢接口重命名"`（= 委派 `task` 正文），不是 `session_id` 前 8 位 | **PASS** |
| S2 | 收尾后条目 | 一条、`status=ended` | 父轮回 `idle` 后：同 `session_id` **1 条**，`status=ended` | **PASS** |
| S2 | 列表与详情一致 | 九字段逐项相同 | `field_diff_list_vs_detail = {}`；两侧键集合都是九键（含 `turns=1`、无 `parent_tool_call_id`）；`last_seq` 两次采样间隔 1.5 s 均为 `15`（收尾后不再增长） | **PASS** |
| S3 | 列表条数 | > 4 | 4 根 × 1 活子 = **8 条**（4 条 `depth=0 running` + 4 条 `depth=1 running`，`parent_session_id` 各自对得上） | **PASS** |
| S3 | 第五个根会话 | `429 TOO_MANY_SESSIONS` | `429`，`{"error":{"code":"TOO_MANY_SESSIONS","detail":"同时在跑的会话上限是 4"}}` | **PASS** |
| S3 | `/health` | `max_sessions=4`、`protocol=1`、`features` 两项 | `protocol=1`、`features=["delta","chunks"]`、`capabilities={"allow_danger_full_access":false,"allow_auto_approval":true,"max_sessions":4,"queue_depth":1,"approval_timeout_seconds":300}`（五键）、`sessions=4`：派发前后三次采样完全一致 | **PASS** |
| S4 | 子日志尾部 | `session/end`（ABORTED） | 尾部记录：`{"type":"session/end","payload":{"stop_reason":"ABORTED","steps":1},"seq":12}`；其前是 `tool/cancelled` → `error/abort` → `turn/end` | **PASS** |
| S4 | 残留 `running` | 0 条 | 取消后列表 `running` 条目 **0**；该子会话 1 条 `status=ended`、`last_seq=12` 与详情逐项相同 | **PASS** |

### 场次外的收尾项（P1 4.1/4.3/4.4）

| 项 | 判据 | 实测 | 判决 |
| --- | --- | --- | --- |
| R1（4.1 真实端点） | 接真实端点跑「父派子、运行中查到、收尾收敛」 | 环境无任何 provider 密钥：`MINIHNS_API_KEY` / `DEEPSEEK_API_KEY` / `OPENAI_API_KEY` / `OPENROUTER_API_KEY` 全 `UNSET`，`~/.config/minihns` 无 provider 档案。`scripts/real-endpoint-verify.py` 实跑 **EXIT=2**，`CONFIG_ERROR: 环境变量 DEEPSEEK_API_KEY 为空`；`docs/verification/subagent-live-registration-real-endpoint.md` 在本 head **不存在**（`tasks.md` 4.1 未勾） | **BLOCKED**（不以 mock / 回落路径冒充） |
| R2（4.3 变异） | 七个种子逐个改坏、每个至少被一条测试杀死 | 记录在 `docs/verification/subagent-live-registration-mutation.md`：5 杀 + M1 判 dud（`create_task` 与回调间无 await 点，语义等价）+ M4/M5 存活后补判据杀死。**本轮未独立复跑**：改坏 `src/` 违反「只读验收」，故只做文档审查 | **PASS（文档审查，未复跑）** |
| R3（4.4 Learning Gate） | 可复用教训分类落地、收件箱不超上限 | `scripts/check-lessons.py` 实跑 `EXIT=0`：收件箱 15/15、规则表 18/20、11 条 enforced、260/260 行；`24040a3` 的 diff 确认 L-181 / L-183 各补一句 `Next use` | **PASS** |
| R4（mock 侧判据未伪造） | 记录在案的判据在本 head 真实存在且绿 | 定向跑 `tests/test_cli_subagent.py` + `tests/test_subagent.py` + `tests/test_cli_host.py`（`-k "live_children or resumed_session_is_listed_once or subagent or child"`）：`52 passed, 55 deselected`，23.33 s | **PASS** |

## 三、观察项（不改变上述判决）

**O1 · 同一子会话的 `created_at` 在 running → ended 时变值（次要不一致，可复现）**

- 证据：S1 运行中 `created_at=…T13:25:01.127800+00:00`，收尾后同 `session_id` 变 `…T13:25:01.131375+00:00`（+3.575 ms）；S4 运行中 `…58.199271`，收尾后 `…58.202749`（+3.478 ms）。其余八字段不漂。
- 成因（读码确认，`session/host.py:285-302` 与 `session/host.py:310-329`）：活条目用 `datetime.now(UTC)`，索引条目用子日志 `records[0].ts`（`session/start` 落盘时间）。两条来源不同，差的就是这两步之间的间隔。
- 影响面：`created_at` 是 `GET /sessions` 的公开排序键。按它排序 / 分页的客户端，会在子会话收尾瞬间看到该条目轻微「后移」；壳若展示「创建于」也会跳一次。**不违反现规格任何一条**（规格只钉同刻的列表 ↔ 详情一致，未钉跨生命周期的稳定），故不计入 ISSUES，建议 1.2 直播面动读面前补一句来源口径（或落 ADR）。

**O2 · 骨架跑前准备与实现不符**：见 §一第二条。骨架写「`TOKEN` 取自宿主启动输出」，实际必须 `MINIHNS_HOST_TOKEN` 环境变量注入。建议修正骨架，否则下一个照抄的执行者会在启动就撞 `INVALID_ARGUMENT`。

**O3 · `tasks.md` 4.3 记录里的「顺手修掉既有 lessons 校验红」**：`24040a3` 的 `docs/lessons.md` diff 中，L-192 的 `Context` 细节被压缩成「详见 Evidence」但 `Evidence` 行未同步补该细节，且 `- Reconfirmed:` 与下一个标题 `### L-193` 之间缺空行。校验脚本 `EXIT=0` 不受影响，属文档整洁度问题，记录备查。

## 四、遗留风险

1. **真实端点未验**（R1 BLOCKED）：mock 桩只证明读面形状与生命周期，不证明真实模型端点下「父派子 + 运行中可见 + 收尾收敛」的时间窗与错误路径。在有密钥的环境补跑前，4.1 保持未完成。
2. **本 UAT 未覆盖的规格场景**：①「重启后不伪造运行中」（宿主硬杀后同 `--session-dir` 重启，列表不得有 `running` 残条）；②「查询不写日志」（连续 `GET` 前后子日志字节不变）。两者在 `tests/test_cli_subagent.py` 有判据（本轮定向跑绿），但**没有走过 UAT 场次**，属场次覆盖缺口而非实现缺陷。
3. **中间态降级未在壳上验**（design §7 F5）：1.1 合入后旧壳的 `SubagentDirectory` 会多出 `running` 行，点开走 `GET /sessions/{id}/events` 是 `404 SESSION_NOT_FOUND`。本机无壳运行环境，未做视觉/交互验证。
4. **主规格尚未 sync**（`tasks.md` 4.5）：`openspec/specs/host-api/spec.md` 仍是基线「收尾时出现」，delta 只在 change 目录；本机无 `openspec` CLI，`validate --all --strict` 未跑。

## 五、证据文件

均在 `docs/verification/subagent-live-registration-uat-evidence/`（本分支提交）：

| 文件 | 内容 |
| --- | --- |
| `S1.json` | S1 全量 HTTP 观测：health、create、首见时间差、运行中条目/详情、子日志当时记录序列、收尾后列表与详情 |
| `S2.json` | S2：收尾后同 id 计数、列表 ↔ 详情逐字段 diff、键集合、`last_seq` 两次采样、子日志尾部 |
| `S3.json` | S3：4 根 + 4 活子的列表全量、三次 `/health` 采样、第五个 `POST /sessions` 的 429 原文 |
| `S4.json` | S4：取消前后条目、子日志全序列与尾部 `session/end(ABORTED)`、残留 `running` 清单 |
| `real-endpoint-attempt.txt` | R1 的阻塞证据：`scripts/real-endpoint-verify.py` 输出与 `EXIT=2` |
| `env.txt` | 基线 commit、解释器与 httpx/uv 版本、密钥存在性检查（只打印 SET/UNSET）、provider 档案目录 |
| `driver.py` | 本轮执行器全文（可复跑：`python driver.py S1 <out.json>`，S2/S3/S4 同理） |
| `tests-targeted.txt` | R4 定向测试的原始输出 |

每份 JSON 的 `commands.host` 是真实 `argv`，`host_stderr` 是宿主自己的启动横幅，可据此独立复现。
