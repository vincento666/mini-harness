# subagent-live-registration DSH 对齐复核（一手）

**日期**：2026-12-18。**复核对象**：`openspec/changes/subagent-live-registration/` 的 proposal / design / `specs/host-api/spec.md`（delta）/ `verification-contract.md`，以及同一 change 的实现（`session/delegation.py`、`session/host.py`、`tools/subagent.py`、`cli/host.py`）。

**一手资料**：`packages/subagent/subagent/README.zh.md` @ `fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159`（<https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad462172522aaf5c93a7b2e01f6b9f0b0159/packages/subagent/subagent/README.zh.md>，2026-12-18 取 raw）。本文的 DSH 列只引这一份；`docs/dsh-reference/` 未作来源。

**结论口径**：只用 `aligned / simplified / deferred`。指不到一手赋值点的，按 `docs/process/devops-loop.md` §0.4 ⑥ 写「**无对照**」，不冒充 aligned；`simplified` 写代价，`deferred` 写触发条件。

## 十项对照

| # | 项 | DSH 一手（原文） | mini（本 change） | 结论 |
| --- | --- | --- | --- | --- |
| 1 | 形状 | 成员关系是**父日志里的会话事件**：`subagent/catalog` + `subagentCatalog` 投影；「目录仅在创建时记录一次成员关系，不携带执行状态」。载荷 v0–v3 记录 `mode` 与子级名称；`listDescendants()` 每行带 `path` | 不新增事件、不新增投影：进程内 `HostState.children` 平表，条目是会话视图的**九键**，另在进程内多持一个 `parent_tool_call_id` | simplified（代价：重启后不可发现，R-1 已裁）；`parent_tool_call_id` 见下行「无对照」 |
| 1b | 形状（主动加法） | 一手 README 的 catalog 载荷字段清单（v0–v3：`mode`、子级名称）**没有**「父会话里那次 `tool/call` 的 id」 | 进程内 `ChildEntry.parent_tool_call_id`，**1.1 不出读面**（列表/详情仍九键），直播面字段形状留 1.2 | **无对照**（§0.4 ⑥） |
| 2 | 机制 | 「本地创建成功后，无论结果交付给谁，都会向父 Session 追加 `subagent/catalog` 事实」；「直接列表读取一个父级投影」；`startActivation()`「仅在子级已接受且句柄可取消该次执行后返回」；manager「发布成对事件」 | `DefaultSubagentPolicy.spawn`：建子日志 → `on_child_started`（`create_task` **之前**）→ 起跑；`finally` 先摘活条目再 `on_child_finished`；读面合并「活根 → 活子 → 磁盘索引」 | aligned（「派发成功即登记」落在 DSH「创建成功即写事实」的同一位置；成对回调对成对事件） |
| 3 | 语义 | 目录「不携带执行状态」；容量耗尽以 `ACTIVATION_LIMIT_REACHED` 拒绝，不排队 | 条目 `status` 恒 `running`、`turns` 恒 `0`，收尾后由索引出 `ended`；超限词与深度词不变 | simplified（代价：读面只区分「在跑 / 已收尾」，没有进度；1.1 不承诺进度，1.2 再定） |
| 4 | 不变量 | 「查询不会激活 Session」；`listDescendants()`「报告不可读分支而不激活 Agent」 | 查询只读 `EventLog.last_seq`，不写日志、不激活子会话；A（日志唯一真源）与 F（全程可观测）不动 | aligned（判据：两次 `GET` 前后子日志字节相等） |
| 5 | 面 | catalog 是宿主/UI 面的事实，不进模型历史 | 活登记只出现在 HTTP 读面；父会话 SSE 帧序列与子 `session/start`、模型上下文一字不变 | aligned（判据 S6 逐帧一致 + `capabilities` 五键） |
| 6 | 失败与降级（退出） | 「宿主必须在释放根句柄前等待 `drainDescendants([root])`，以停止所有成员并等待正在启动的工作」 | 无等价物；父轮取消靠 `asyncio.shield` + `child_cancel` 传播，进程级强杀不在判据内 | deferred（触发条件：宿主需要「退出即收干净全部成员」或 Phase 2 出常驻成员；风险 R-2 已写进 proposal §实施说明） |
| 6b | 失败与降级（重启） | catalog 是父日志里的 durable 事实 → 重启后仍可发现已创建子级 | 只登记在进程内存；硬杀后那次子会话「完全不可见」（列表与详情都没有） | simplified（代价即 R-1，ADR-0071「已知代价」已裁并写再议条件） |
| 7 | 组合与扩展 | 一个服务 + 具名提供方（spawn / fork / ACP / SDK / Codex / Claude Code），共享受理、取消、所有权与发现 | 只有 `DefaultSubagentPolicy`（preset 已在 M14 落），无提供方维度 | deferred（触发条件：需要外部后端时另立 change；本 change 不新增提供方） |
| 8 | 资源与约束 | `maxActiveSubagents` 每树默认 `8`、根不占名额；新建与冷恢复「在让出执行前预留」、释放后归还；「正在停止的 activation 仍计入容量」；「名额仅存在于当前进程」 | 每父 `MAX_ACTIVE_SUBAGENTS = 8`、深度 `MAX_DEPTH = 1`；根配额 `MAX_SESSIONS = 4` 只数 `state.sessions`，活子会话不入该表 | aligned（判据 S4：4 根各带活子 → 列表 8 条、第 5 个 `POST /sessions` 仍 429） |
| 9 | 信任与授权 | 消息与中断按 Session id 授权，「父级或 global 授权不意味着子级访问权」 | 本 change 不新增路径、方法或授权面；读面沿用 Bearer + Host/Origin/`Sec-Fetch-Site` 栅栏；子会话仍无 `cancel` / `DELETE` | aligned（零新增授权面；旧壳点开 `running` 子会话仍是 404，R-4） |
| 10 | 回放与确定性 | catalog 进父日志，回放可取；activation 的在线状态只在当前进程 | 运行中子会话不进任何日志，回放看不到；收尾后由既有 `register_child_session` 写索引（基线语义） | simplified（与 R-1 同一代价，不重复记账） |

## 六项契约复核（§0.4）

| 项 | 结论 | 依据 |
| --- | --- | --- |
| ① 可追溯 | PASS | 三条 ADDED + 一条 MODIFIED 每条都有可观察行为；行为到判据的映射在 `verification-contract.md` 的表格里，判据落在 seam ⑥/⑦ 的测试函数 |
| ② 可证伪 | PASS | 每条判据都能被写坏：回调挪到 `create_task` 之后、只摘不登记、只登记不摘、塞进 `state.sessions`、不去重、`last_seq` 缓存、`view()` 多吐键（design §5 七个种子） |
| ③ 坏法覆盖 | PASS | 7 个「做完但不对」的样子，覆盖时序、成对性、配额、去重、活性、字段面 |
| ④ 范围 | PASS | 「明确不做」与「不验什么」都列了：直播、`cancel`/`DELETE`、重启重建成员关系、总配额、壳渲染 |
| ⑤ 可读 | PASS | 三条 Requirement 的目标句是「派发成功即可查 / 不占根配额 / 收尾清理」，非实现者可直接读 |
| ⑥ 对齐 | PASS（含 1 条无对照） | 十项每条都有结论；`parent_tool_call_id` 明写「无对照」，未当成 aligned |

## 复核发现并已修掉的矛盾（GAPS → 已修）

1. **ADDED 与 MODIFIED 自相矛盾**：ADDED 要求条目「额外带 `parent_tool_call_id`」，MODIFIED 的条目清单是九键、不含该字段。→ 降级为「只在进程内持有，1.1 的读面不加字段」，并补判据 S7 / 任务 2.4（`tests/test_cli_subagent.py::test_a_running_child_view_stays_nine_keys`；把 `view()` 改回多吐一个键即变红）。
2. **design 与实现签名不一致**：design §2.1 写两参 `(env, tool_call_id)`、§2.2 的 `register_child_started` 缺第三参，实现与 tasks 1.1 是三参。→ 统一为 `(env, parent_tool_call_id, task)`，并写明第三参的必要性：登记发生在子日志写出 `session/start` 之前，标题只能由委派任务正文派生。
3. **运行中 `turns` 未写死**：实现恒 `0`，规格没写。→ delta spec / design / verification-contract 三处都写死「`turns` 恒 `0`，1.1 不承诺进度，1.2 再定」。
4. **design 内部合并顺序矛盾**：§2.2 与 §7 F3 的顺序写法互相打架，且与实现不符。→ 按实现写成 `sessions → children → index`（详情逐层查；列表 dict 覆盖、`children` 最后写，因此最高优先），并保留「刚收尾不显示旧 `ended`」的理由。

## 未消除的缺口（不进「已对齐」）

- **主规格未 sync**：`openspec/specs/host-api/spec.md` 仍是基线（「在收尾时出现」），delta 只在 change 目录；本机没有 `openspec` CLI，`sync delta` 与 `validate --all --strict` 待归档时在有 CLI 的环境执行（tasks 4.5），不手改主规格假绿。
- **真实端点 BLOCKED**：没有可用端点密钥，本里程碑的「父派子、运行中查到、收尾收敛」未在真实端点跑过；mock 全绿不算完成（tasks 4.1）。
- **UAT / 变异 / Learning Gate 未跑**（tasks 4.2–4.4）：`docs/verification/subagent-live-registration-uat.md` 仍是骨架且未判决。
- **R-1 / R-2 / R-4** 是已裁或已记账的代价，不作为缺陷验，也不写成通过判据。
- **独立性**：本复核由实现者同一上下文执行，不满足「复核者与撰写者不共享上下文」。故本文件只承担「对齐复核」这一件事，**独立契约复核与独立判决仍由测试工程师在新会话补做**（PR 内留结论）。

## 判决

对齐复核 **PASS**：十项都有结论，`aligned` 没有冒认，矛盾已改到规格与代码同口径。**change 不达归档条件**：4.1–4.5 未完、主规格未 sync、独立验收未做。
