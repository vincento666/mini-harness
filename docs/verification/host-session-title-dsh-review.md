# host-session-title — 契约与 DSH 对齐复核（apply 前）

**日期**：2026-12-08。**复核者**：独立子代理，与撰写者不共享上下文。**总判定**：GAPS。

## 输入清单

- `openspec/changes/host-session-title/proposal.md`
- `openspec/changes/host-session-title/design.md`
- `openspec/changes/host-session-title/tasks.md`
- `openspec/changes/host-session-title/verification-contract.md`
- `openspec/changes/host-session-title/specs/host-api/spec.md`
- 主规格 `openspec/specs/host-api/spec.md` 的「会话列表与状态」（128–145）
- 实现事实：`src/mini_harness/session/host.py`（`_session_entry` 69–90、`_scan_session_index` 93–119、`register_child_session` 122–140、`view` 284–298、`create_session` 331–380、`submit_message` 492–503、`expand_skill_command` 466–489）；`src/mini_harness/cli/host.py`（`_list_sessions` 531–536、`_get_session` 559–568、`_post_command` 587–618、`_post_message` 620–645、`_resume_session` 656–661、`_delete_session` 663–671）；`tests/test_cli_host.py`（1176–1200、2282）；`tests/test_cli_subagent.py`（61–94）
- 相关事实：`src/mini_harness/loop/turn_loop.py`（`session/start` 1084–1162、`run_turn` 1180–1210、注入 `user/message` 1281–1324 与 1391–1416、发射点 1468–1478）；`src/mini_harness/tools/subagent.py`（238–240）；`src/mini_harness/cli/main.py`（242、387–389、450–452）；`src/mini_harness/skills.py`（307–315）
- 参考：`docs/process/devops-loop.md` §0.4、`docs/reference/dsh-alignment-checklist.md`、`docs/prd-web-shell.md`（331、627）、`docs/dsh-reference/DSH逆向分析报告.md:458`、`docs/dsh-reference/DSH运行时架构剖析.html:1091/1094`
- 结构校验：`openspec validate host-session-title --strict` 通过（只证明结构，不证明语义）。

**证据等级**：DSH 一侧只有二手汇编，无上游 URL + commit；本机无法访问 `re\verified\dsh\`。因此十项一律 `deferred`，不声称对齐。

## 一、六项检查

| 项 | 结论 | 依据 |
|---|---|---|
| ① 可追溯 | GAP | 目标「从日志派生」在子会话上只有「title 非空」（contract:29），而兜底值天然非空，无法追溯到派生行为；判据 4（contract:27）对空消息无区分力（见 G4）；没有「同一日志重启后重算相同」的判据（spec delta:9 要求，contract 未覆盖）。 |
| ② 可证伪 | GAP | 判据 4：空 / 纯空白消息折叠后在任何实现下都落回 id 前 8 位，即使实现「先改标题再拒绝」也得到同一值，测试不会红；判据 6 的 `session_id != 父 session_id` 是构造保证的同义反复，title 只断非空，固定返回兜底值的变异也能通过。 |
| ③ 坏法覆盖 | GAP | 已有 7 个坏法（design:79–87、contract:32–40），但漏了三个最高风险的「做完但不对」：① 把注入的 `workspace-instructions` / `skill-catalog` 消息当成首条用户消息（G1）；② 首条摘要恰好等于 id 前 8 位时第二条会覆盖（G2）；③ 用 `/commands` 调技能时首条消息是 `<skill_content …>`（G7）。 |
| ④ 范围 | PASS | `不验什么`（contract:42–47、proposal:34–40）明确排除模型生成标题、改名 / pin、排序过滤分页与壳样式；未混入实现细节。附注：PRD:331 写「截断 20 字」，与本 change 的 80 码点冲突，需在 tasks 5.5 一并改。 |
| ⑤ 可读 | PASS（minor） | 目标一句话可懂。小问题：contract:3「通过后进入 propose」顺序与仓库流程（propose → 复核 → apply）不符；tasks.md 组号从 3 跳到 5，缺 4。 |
| ⑥ 对齐 | GAP | proposal:9–10 只写「只有 sessionTitle 服务名、一律 deferred」，没有十项逐项结论与触发条件（checklist §用法要求 propose 时十项各一行）；且二手汇编实际给出了语义线索（见第二节），proposal 的「无一手形状」不等于「无二手语义」；其中「只有人类 user/message 的文本块合格」正是本规格违反的那一条。 |

## 二、DSH 十项（结论只用 aligned / simplified / deferred）

| # | DSH（二手线索，均无一手赋值点） | mini | 结论 | 触发条件 / 备注 |
|---|---|---|---|---|
| 1 形状 | `sessionTitle` 服务；`readTitleSnapshots` 在 `sessionQuery` 的 12 个能力里；`sessionListMetadata` 投影（`DSH运行时架构剖析.html:1091/1092/1094`） | `GET /sessions` / `GET /sessions/{id}` 条目多一个 `title: string`；不存 title 快照，重启重算 | **deferred** | 拿到上游 `packages/*title*` 或 `readTitleSnapshots` schema、commit 后重评 |
| 2 机制 | 三来源（fallback / provider / user）最新者胜出；`user` 来源钉住会话（同上:1094） | 计划时：扫描日志；活会话首条消息时设一次；无 provider / LLM 生成，无改名 pin | **deferred** | 同上；mini 的「首条消息一次」是简化，人裁后记账 |
| 3 语义 | 只有**人类** `user/message` 的文本块合格；user 来源钉住（同上:1094） | 当前规格写「首条 `user/message.payload.content`」，未限定人类来源；注入的 `workspace-instructions` / `skill-catalog` 也是 `user/message` | **deferred** | 一手确认「人类」判定字段后重评；本项同时是 G1 的依据 |
| 4 不变量 | 「标题绝不进入模型输入」（同上:1094） | mini 的 title 是派生值，不写日志、不进 `fold`，模型面看不到 | **deferred** | 需一手确认 DSH 的「不进模型输入」由哪一层保证；mini 侧可先按 A/F 自查 |
| 5 面 | 标题在会话列表元数据投影里（佐证：`sessionListMetadata`） | 只出现在 REST 列表 / 详情（以及 `view()` 复用的 resume / delete 响应），不新增 SSE 帧 | **deferred** | 一手确认 DSH 的客户端如何拿到标题 |
| 6 失败与降级 | 无二手细节 | 日志读失败 / 缺 `session/start` 时跳过该文件；prompt 缺失或折叠为空时回落 id 前 8 位（但见 G6，规格未写清） | **deferred** | 需一手确认 DSH 的缺失 / 读取失败行为 |
| 7 组合与扩展 | `dsh-session-title-llm` / `-title-first-prompt-llm` 是可组合的标题提供方（同上:1094） | 单一内置派生，无插件点、无 provider 来源 | **deferred** | mini 侧是明确简化；一手确认插件契约后重评 |
| 8 资源与约束 | 二手未给截断值 | 80 个码点 + `…`，总长 81；不按字节 | **deferred** | 无 DSH 数据；80 是人裁值，不是对齐值 |
| 9 信任与授权 | 无二手细节 | 标题来自用户文本，宿主鉴权后可见；不新增端点、不改权限 | **deferred** | 需一手确认 DSH 的标题是否可用于跨会话展示 |
| 10 回放与确定性 | DSH 侧有 title 快照能力（`readTitleSnapshots`），暗示标题可持久化；是否落事件未知 | mini 不写日志、不缓存到磁盘，重启从日志重算；同一日志结果应稳定 | **deferred** | 一手确认 DSH 的 title 是否进日志；本项与 G1 / G2 的稳定性断言有关 |

**使用说明**：本 change 的 mini 侧设计可以继续（80 码点、回退 prompt、id 兜底都是人裁或工程取舍），但 spec / ADR / 汇报不得把 DSH 侧写成已对齐；proposal / design 应补上这张表或明确引用本文件。

## 三、GAPS

| # | 严重度 | 位置 | 问题 | 建议 |
|---|---|---|---|---|
| G1 | **blocker** | spec delta:9；design:31–35；contract:16/28 | 派生规则写「首条 `user/message.payload.content`」，没有限定**人类**来源。`run` / `serve` / `subagent` 的日志里，`session/start.prompt` 之后 `_run_steps` 还会写 `workspace-instructions`（`turn_loop.py:1281–1324`、发射点 1468–1478）与 `skill-catalog`（1391–1416）两条 `user/message`；`run` / `subagent` 根本没有人类 `user/message`（`turn_loop.py:1181`、`subagent.py:238–240`）。按现规格，`run` 会话与子会话会拿 AGENTS.md / 技能目录正文当标题，contract 行为 5 的「title == prompt」会在有项目契约或全局技能的环境里直接失败。二手 DSH 也明写「只有人类 `user/message` 的文本块合格」。 | 规格改为「首条 `source.kind == "user"` 的 `user/message`」（注意注入记录的 `source` 是字符串，人类是 `{"kind":"user"}`），扫描 / 子会话登记同过滤；补坏法「把注入消息当首条用户消息」。 |
| G2 | **major** | proposal:21–22；design:27–30；spec delta:9 | 用 `title == session_id[:8]` 充当「还没收到首条消息」的判据，与「首条消息被接受后标题 MUST NOT 再变」不等价：若用户首条消息折叠后恰好等于 id 前 8 位（用户可从创建响应里复制），第二条消息会再次覆盖，直接违反 MUST。另 design 把赋值放在「入队或起轮之前」，按字面实现时 429 队列满被拒的消息也会改标题。 | 用显式状态（如 `title: str \| None`，`view()` 回落 id 前 8 位；或 `title_from_message: bool`）代替值比较；只在返回 `MessageAccepted` 后赋值；补场景「首条消息 == id 前 8 位，第二条不覆盖」。 |
| G3 | **major** | tasks.md:9；`docs/verification/host-session-title-uat.md` 不存在 | 0.3 标 `[x]`，但 UAT 场次骨架文件不存在；process 明确要求 propose 时立骨架，且该表未填完不得归档 / 合入。 | 补骨架（场次 + 观察表）；或把 0.3 改回未完成并写明原因。 |
| G4 | **major** | contract:27（判据 4） | 「空消息 400 后 title 仍为 id 前 8 位」不可证伪：空 / 纯空白内容折叠后在任何实现下都回落到 id 前 8 位，即使实现「先改标题再校验」也得到同一值，测试不会红。 | 删掉该判据，或改为断言「400 响应后日志没有新增 `user/message`」；不要把它当作拒绝路径的判据。 |
| G5 | **major** | contract:29（判据 6） | 子会话判据只断 `title` 非空 + `session_id != 父 session_id`。后者是构造保证，前者由兜底值天然满足；「永远返回 id 前 8 位」的变异也能通过，没有验证「从日志派生」。 | 断言子会话 `title` 等于其 `request.task` 折叠截断后的文本（或至少 != id 前 8 位），并补对应变异。 |
| G6 | **major** | design:14–20；spec delta:9；`cli/main.py:387–389`、450–452 | `-p/--prompt` 只拒绝 `== ""`，纯空白 prompt 可进入日志；design 说「只接受非空 `str`」再 `split()`，纯空白折叠后是 `""`，会产出空标题，违反「title MUST 非空」（除非「全部为空」按折叠后定义，但现文没写）。 | 规格与派生函数明确「候选折叠后为空则跳过」；补一条 `run -p "   "` 的判据（标题回落 id 前 8 位），或让 CLI 拒绝纯空白 prompt（另立取舍）。 |
| G7 | **major** | `session/host.py:466–489`；`skills.py:307–315`；tasks 坏法清单 | 会话第一条消息若来自 `POST /sessions/{id}/commands` 的技能命令，`expand_skill_command` 会把 `<skill_content name="…">…` 整段作为人类消息提交（`source={"kind":"user"}`）。按现规格标题会变成这段 XML 的开头，违背「可读标题」目标，且不在坏法清单里。 | 需要人裁：标题取技能命令的 `instruction`，或把技能展开体排除出标题（例如该会话回落兜底）；至少写进 proposal 取舍与坏法。 |
| G8 | **major** | proposal:9–10；tasks.md:5–6；design 无 DSH 节 | 没有十项逐项结论与触发条件（checklist 要求 propose 时十项各一行），0.1 标完成但没有产物；「只有 sessionTitle 服务名」低估了二手汇编的可用语义（三来源、只认人类消息、user pin、标题不进模型输入；`readTitleSnapshots` / `sessionListMetadata`），其中「只认人类消息」正是 G1 的关键线索。 | 把第二节的表补进 proposal / design（或明确引用本文件）；修正「无一手形状」的表述，同时仍全记 `deferred`。 |
| G9 | **minor** | tasks.md:10–11 | 0.4 说 `_session_entry` 只有两个调用点；实际三个：`host.py:109`（索引扫描）、`131`（子会话登记）、`289`（`view()`）。design 把 `title` 定义成必填参数，三个调用点都要改，否则 `mypy --strict` 不过。 | 改为「三个调用点 + `HostSession.view()`」并点明 289 也要传。 |
| G10 | **minor** | contract:26；design:46 | 只测了 100 码点，没测边界：恰好 80 不截断、81 变成 80 + `…`；也没测 emoji / 组合字符。规格说「码点」，所以计数无歧义，但没说明是否会切开字素簇（ZWJ emoji、组合附加符），壳侧可能显示半个 emoji。 | 补 80 / 81 边界用例与一条 emoji / 组合字符用例证明按码点计数；在 design 里写明「不保证字素簇完整」是可接受代价，或改为字素截断（人裁）。 |
| G11 | **minor** | design:7；`host.py:284–298` | `HostSession.title: str = ""` 有默认空串，`view()` 原样传出；一旦某条构造路径忘记赋值（含未来新增入口或测试直接构造），就会返回空串，违反「title MUST 非空」，且没有兜底。 | 改为 `str \| None` 并在 `view()` 回落 `session_id[:8]`，或去掉默认值让类型系统强制赋值。 |
| G12 | **minor** | design:28–30 | 赋值点写「通过未结束检查后、入队或起轮之前」；按字面，队列满 429 的拒绝也会先改标题。当前因「值比较」在正常会话里不会触发，但与 G2 一起修最省。 | 赋值只在 `submit_message` 返回 `MessageAccepted` 的路径上做。 |
| G13 | **minor** | spec delta:9；`cli/host.py:661`、671 | 「已结束会话与子会话的标题在索引扫描 / 子会话登记时派生」没有覆盖「活会话被 DELETE 结束」这一形态（标题来自内存）；同时 `resume` / `delete` 响应复用 `view()`，也会多出 `title`，但 design §1/§4 只写了列表与详情。 | 措辞改成「所有 `view()` 响应与索引条目都带 title」，或明写 resume / delete 不在本 change 的契约内；否则壳的旧断言（若有）可能被误伤。 |
| G14 | **minor** | spec delta:7（主规格 128） | 列表要求「MUST NOT 返回密钥」；title 取用户原文前 80 码点，若用户把密钥贴在首条消息里，列表会回显它。该条通常指服务端配置密钥，不是用户内容，但现文没有划清。 | 在规格里加一句「title 是用户内容回显，不在此条范围内」，或明确是否要做脱敏（后者超出本 change 范围）。 |
| G15 | **minor** | `docs/reference/runtime-layers-and-control-plane.md:169`；tasks 5.5 | 该参考文档列的是「status / workspace / last_seq / turns」，本 change 后过时；tasks 5.5 只安排了 PRD OQ2 与 CURRENT。 | 把该文件列入 5.5，或在 design 里说明它是二手参考、不随协议字段同步。 |

## 四、结论

**GAPS**（blocker 1 条、major 7 条、minor 7 条）。先修 G1（派生规则必须限定人类消息），再修 G2（标题赋值状态）与 G4/G5（不可证伪判据），补 G3 的 UAT 骨架；其余 major 可在同一轮文字修订里做。修完后按 §0.4 同一契约最多复核两轮。

## 五、第二轮复核

**日期**：2026-12-08。**复核者**：第二位独立子代理（不共享上一轮上下文）。**总判定**：**GAPS**（新增 major 1 条、minor 3 条；第一轮 8 条全部 PASS）。

### 5.1 第一轮 gap 逐条

| # | 结论 | 依据 |
|---|---|---|
| G1（blocker，来源过滤） | **PASS** | spec delta:9 明确「首条**人类** `user/message`，`payload.source` 是对象且 `kind == "user"`，注入 / goal MUST NOT 参与」；design:34–43 的索引扫描与子会话登记同过滤；contract:34 用手工注入日志判据；UAT:151–178 给可执行夹具。`turn_loop.py:1200–1207` 人类消息确为 `{"kind":"user"}`，注入为字符串、goal 为 `{"kind":"goal"}`，过滤可区分。 |
| G2（major，兜底值当状态位） | **PASS** | design:8–9 用 `title: str \| None = None`，`view()` 回落；design:27–30 只在 `MessageAccepted` 后赋值；spec:11 同步；contract:31 与 UAT:62 补了「首条恰等于 id 前 8 位，第二条不覆盖」的可证伪边界。 |
| G3（major，UAT 骨架缺失） | **PASS** | `docs/verification/host-session-title-uat.md` 已存在，场 1–8 与观察表齐全；tasks:10 的 `[x]` 现在与事实一致。可执行性问题另见 N1。 |
| G4（major，空消息判据不可证伪） | **PASS** | contract:33 改为「400 后再发 `"真正的任务"`，标题应为 `"真正的任务"`」。若实现错误地在空消息上把标题置为兜底值，后续有效消息会因 `title is not None` 不再赋值，判据变红。 |
| G5（major，子会话判据同义反复） | **PASS** | spec:56–59、contract:37、UAT:140–150 均改为「title 等于委派任务正文」（`session/start.prompt`），固定兜底值的变异会被杀死。 |
| G6（major，纯空白 prompt 产空标题） | **PASS** | spec:9 / 54、design:20–21 明确「候选折叠后为空则跳过」；contract:36 覆盖 `run -p "   "` 回落 id 前 8 位；UAT:126 有对应命令。`cli/main.py:387–389` 确实只拒绝 `== ""`，不会被前置校验挡住。 |
| G7（major，技能命令取展开体） | **PASS** | design:31–33 活会话取 `raw_input`；design:37–39 与 spec:9 索引扫描在 `<skill_content` 前缀时回取此前 `command/run.payload.raw_input`；contract:35 / UAT:102–119 给 `/review 检查一下` 判据。主路径已闭合；运行缺口见 N1（场 5 的 `$SID2` 未定义）。 |
| G8（major，缺 DSH 十项与触发条件） | **PASS** | proposal:9–14 记录二手线索并引用本文件；design:110–115 单列 §9；tasks:5–7 以本文件为产物；本文第二节已有十项 `deferred` 表与触发条件。 |

### 5.2 新 major

| # | 严重度 | 位置 | 问题 | 建议 |
|---|---|---|---|---|
| N1 | **major** | UAT:75–81、104–111、130–132、142–143、153–169 | 骨架存在，但场 3 / 5 / 6 / 7 / 8 不能按原文执行：场 3 只创建 80 码点会话，81 码点仍是注释且 `S81` 未定义；场 5 的 `$SID2` 从未创建（缺 `POST /sessions`），技能又建在 `$work/ws`，会话工作区未交代；场 6 第二个 host 的启动命令缺失，`$work/other` 未创建，「按 prompt 识别」没有命令；场 7 的 delegating fixture 只有文字描述，没有 JSON / 创建命令；场 8 只造了日志，没有用 `--session-dir "$work/injected"` 启动 host 并查询的命令。另外 UAT:43 的 `$SID[:8]` 不是 shell 语法，场 0 的 curl 未带 `--noproxy '*'`。 | 补齐每条场次的完整命令与夹具（可直接复用 `tests/test_cli_subagent.py:29–49` 的 delegating fixture），或在场次里明确「由执行者补全」；观察表的 `$SID[:8]` 改为文字期望。当前状态下独立 UAT 代理无法逐条执行与取证。 |

### 5.3 minor（只列最关键 3 条）

| # | 位置 | 问题 | 建议 |
|---|---|---|---|
| m1 | spec delta:9；design:37–39；design:28–30 | 用 `content.startswith("<skill_content")` 识别技能展开不充分：用户若把 `<skill_content …>` 作为首条真实消息粘贴，索引扫描会改取此前最近一条 `command/run.raw_input`（可能是 `/plan` 等无关命令），若无前置命令则未定义回落；而活会话路径直接取 `content`。同一日志重启后可能得到不同标题，与 spec:11「同一日志重算结果相同」冲突。 | 只在「此前存在对应技能 `command/run`」时才改取 `raw_input`，否则取 `content`；补一条粘贴前缀的边界判据。 |
| m2 | spec delta:9；`turn_loop.py:1200–1207` | 过滤要求 `payload.source` 是对象且 `kind == "user"`；M13 之前（或外部导入）的人类 `user/message` 没有 `source` / source 是字符串，会被当成非人类消息，`run` 之外的旧 host 会话重启后标题退化为 id 前 8 位。 | 明确旧日志的兼容口径（缺 `source` 是否按人类处理），或写进「不验什么」；若按人类处理，filter 需同时接受 `source is None`。 |
| m3 | design:31–33；spec delta:11 | 技能命令在 `submit_message` 之前就写标题；若 `submit_message` 返回 `SESSION_BUSY` 等失败，标题已变，与「被拒绝的消息 MUST NOT 改变标题或占用首条消息名额」字面冲突。当前「title is None 且会话 running」不可达，属顺序隐患而非现网 bug。 | 把技能命令的标题赋值移到 `submit_message` 确认接受之后（或让 `submit_message` 接收一个可选标题），与第 2 条同一处逻辑。 |

### 5.4 第二轮结论

**GAPS**（1 major + 3 minor；第一轮 G1–G8 全部 PASS）。第一轮的 G1–G8 已实质闭合；N1 是 UAT 场次的可执行性缺口，不改 spec 形状；m1 是唯一需要先定口径的语义边界（前缀粘贴与会话重启一致性）。修完 N1 与 m1 可进入 apply；m2 / m3 可在同一轮文字修订里处理。
