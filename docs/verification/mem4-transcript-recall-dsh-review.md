# MEM4 会话流水召回 — apply 前契约与对齐复核

**复核对象**：`openspec/changes/mem4-transcript-recall/{proposal,design,tasks,verification-contract}.md`、`specs/{memory,cli,config-layering}/spec.md`、`docs/verification/mem4-transcript-recall-uat.md`、`docs/roadmap.md` 的 MEM4 段。
**复核依据**：`docs/process/devops-loop.md` §0.4 六项检查、`docs/reference/dsh-alignment-checklist.md` 十项、DSH 一手包 `@deepseek-ai/dsh-session-query-sqlite`（0.0.1-rc.1）与仓库既有事实。
**复核方式**：只读；不修改被复核文件；不读实现叙事。

## 结论

**GAPS** — 契约不能直接进入 apply。共 **2 个 blocker、8 个 major、10 个 minor**。

即使修完上述缺口，proposal「人裁（待审，未决）」的 4 项与 verification-contract「进入条件现状」的 0/2 触发证据、隐私评审仍未决，apply 仍受人工门禁；本复核只判文档与对齐质量，不代替人裁。

## 六项检查

### ① 可追溯 — GAPS

目标句（verification-contract 开头）可拆成六条可观察行为：默认关闭、项目过滤、排除当前会话、`session_id#seq` 与片段、脱敏、可审计。每条都有对应判据，主干成立。

缺口在于「有行为、没判据」：

- `cli` spec 要求 `project_root` 由 **所有入口**（run/chat/serve/host/subagent）写入，契约必验 4 只覆盖 run 与 subagent；chat/serve/host 缺失。
- `memory` spec 限定可召回记录类型只有 `user/message`、`tool/result`、`model/response`；契约只实际构造 `user/message`，没有 `tool/result` / `model/response` 的正例，也没有「其它记录类型不召回」的负例。
- `query` 的「至多 20 个空白分隔片段」无任何判据；200 码点的度量口径（折叠前 / 折叠后）在 design 与 spec 之间不一致。
- 「一次最多扫描 200 份（mtime 倒序）」「超出份数计数」无判据。
- 「坏时间置后」无判据。
- 「并发类别为 `parallel`」无判据。
- 配置错误码 `CONFIG_UNKNOWN_KEY` / `CONFIG_INVALID_VALUE` 是配置层代码，CLI 实际以 `INVALID_ARGUMENT` + 退出码 2 呈现；契约必验 10 未说明哪一层断言哪个码。

### ② 可证伪 — GAPS

多数判据能红（默认关闭、过滤、排除当前会话、上限、六类脱敏、`limit` 越界、坏日志、只读、配置错误）。

不能可靠证伪的几处：

- **必验 2 未钉「默认模式」**。默认模式下每个会话的 `workspace` 不同，用 `workspace` 兜底的实现会召回不到同项目旧会话，判据能红；但若测试用显式 `--workspace` 跑，旧日志与当前会话的 `workspace` 相同，兜底实现会通过。「不得用 `workspace` 兜底」因此不是稳定可证伪的，除非契约写明必须无 `--workspace` 运行。
- **必验 7 的脱敏**只测完整密钥落在片段内。design 先取 60/140 码点窗口、再脱敏、最后截到 200；跨窗口边界的密钥或超过 200 码点的 PEM 块会被截半，正则可能不匹配，判据却仍可能因为「片段里有 `[REDACTED]`」的其它密钥而通过。
- 「空查询**不读日志**」不可观察；只能断言返回码，不能断言没有 IO。
- 「MUST NOT 在工具描述或结果里声称能保证移除所有密钥」没有判据。

### ③ 坏法覆盖 — PASS（有未映射项）

坏法清单有 7 条，超过「至少 3 条」的要求，且覆盖了最危险的几类（`workspace` 当锚、只在前缀脱敏、坏日志静默当空、默认关闭做成运行时拒绝、只读走审批、`ts` 字符串排序）。主干合格。

未映射到判据的坏法：

- `/p` 与 `/p2` 前缀混淆、大小写 / 符号链接误判：spec 只写 `resolve()` 后比较，没有判据；大小写规范化也没有要求。
- 「先截断再脱敏」：design 的窗口提取本身就是先截断，见 M4。
- 「把会话目录上级当项目，倒出别的项目」：design 的项目锚恰好是默认会话目录的上级，见 B2。

### ④ 范围 — PASS

「不验证」写得明确：召回质量、FTS5/向量/语义排序/分页、跨项目或跨用户检索、脱敏完备性。没有混入函数名、类名等实现细节；`session/start.payload.tools`、`replay`、退出码都是可观察契约。`不验证跨项目检索` 与 `验证跨项目隔离` 不矛盾：前者指不提供跨项目检索能力，后者指不把别的项目内容倒出来。

### ⑤ 可读 — PASS（有一处语义需点明）

目标句「只在当前项目的历史会话里做字面召回，结果带 `session_id#seq`、片段已脱敏，默认关闭、可用日志审计」非实现者可直接读懂。

唯一歧义是「项目」：design 把它定义为「启动目录（发现根）」，但目标句没有点明；读者容易默认成仓库根 / git root。建议在目标句或 design 首段加半句，否则 UAT 执行者可能按「项目」的日常含义判读。

### ⑥ 对齐 — GAPS

proposal 给出了一手包 URL 与版本（0.0.1-rc.1），方向正确；但 design §7 的十项表**没有逐项赋值点**：

- `openAt: never`、`SESSION_QUERY_SEARCH_DISABLED`、`defaultLimit 20` / `maxLimit 100` / `snippetChars 240` 只出现在 proposal/design 的转述里，没有指到包文档的具体段落或源码符号。
- `bestMatch`、NUL 拒绝、谓词预算 / 绑定上限、200 条分页、取消可传播等 DSH 侧描述，不在已给的一手摘要里，表里也没有标「无对照」。
- `#10` 的结论写成 `aligned（更弱但同向）`：没有索引、每次现扫，属于 `simplified`，不是 aligned。
- `#3`（NUL 拒绝被省略）与 `#6`（DSH 工具在但返回禁用码，mini 工具直接不存在）是明确的语义/面差异，但表里没有写代价与触发条件；全局代价段只覆盖「线性扫描 / 无相关性 / 无分页」，没有覆盖 `#5` 投影三态与 `#6` 禁用码。

## DSH 十项

| # | 项 | DSH（一手 / 已给事实） | mini | 结论 | 代价与触发条件 / 备注 |
|---|---|---|---|---|---|
| 1 | 形状 | `searchSessions` / `searchEvents`，分页 hit，含 `bestMatch` 与 snippet | `recall(query, limit)` 返回扁平命中，`session_id#seq + 片段` | **simplified** | 代价：无分页、无 `bestMatch`。触发：单次命中超过 20 条或需要相关性排序时另立 change。`bestMatch` 无对照，需补锚点。 |
| 2 | 机制 | 观察 session 持久化，增量建 FTS5 索引，按需 reconcile | 每次调用按 mtime 倒序线性扫描 JSONL | **simplified** | 代价：调用延迟随份数线性增长；无增量索引。触发：日志份数超过 200 或真实检索明显变慢。reconcile 无对照。 |
| 3 | 语义 | 字面短语、空白归一、NUL 拒绝、`defaultLimit 20` / `maxLimit 100` / `snippetChars 240` | 字面 + 空白弹性 + `IGNORECASE`，默认 5 / 上限 20 / 片段 200 | **simplified** | 代价：默认更小、片段更短、未拒绝 NUL。触发：需要与 DSH 默认值对齐或发现 NUL 查询异常时补。NUL 拒绝无对照。 |
| 4 | 不变量 | 后端可信、无调用方授权；模型工具面自己控权 | 工具层强制项目锚 + 默认关闭；日志只读 | **aligned** | 授权位置同形（后端不做授权，工具面做策略）。锚点：一手摘要「无调用方授权」。 |
| 5 | 面 | `current` / `shadowed` / `log-only` 默认可搜 | 搜 `user/message` / `tool/result` / `model/response` 的 `payload.content`；不区分投影三态 | **simplified** | 代价：可能召回已被折叠/遮蔽的原文；不区分投影三态。触发：需要按投影状态过滤时另立 change。投影三态无对照。 |
| 6 | 失败 | 索引无效 / 搜索禁用有明确错误码；取消可传播 | 坏日志跳过计数；目录不可读 `TOOL_IO_FAILED`；关闭时工具不存在 | **simplified** | 代价：没有运行期「禁用」错误码，无法审计「曾尝试调用但被关闭」；工具面在配置期变化。触发：需要运行期开关或禁用审计时补。`SESSION_QUERY_SEARCH_DISABLED` 有锚点；取消传播无对照。 |
| 7 | 组合 | 服务挂在 `ctx.sessionQuery`，单进程单索引所有者 | 无组件；工具每次调用自扫 | **simplified** | 代价：无缓存、无单写者协调。触发：多实例/多作用域或需要缓存时另立 change。 |
| 8 | 约束 | 谓词预算 / 绑定上限 / 200 条分页 | 200 份会话 / 200 码点片段 / 20 条结果 | **simplified** | 代价：上游约束换成固定上限，超限只跳过不排队。触发：需要分页或与 DSH 约束对齐时。谓词预算 / 绑定上限无对照。 |
| 9 | 信任 | 明写「无调用方授权」，由工具或 UI 做访问策略 | 项目过滤 + 排除当前会话 + 脱敏 + 默认关闭 | **aligned** | 方向一致，都在工具面做访问策略。锚点：一手摘要「无调用方授权」。项目过滤的强度见 B2。 |
| 10 | 回放 | 索引是派生物，可从日志重建 | 无索引；每次从日志现扫；召回结果作为 `tool/result` 进当前日志 | **simplified** | 代价：没有可重建的派生索引；每次结果依赖当时日志内容。触发：需要索引/重建能力时另立 change。design 表里的 `aligned（更弱但同向）` 应改为 simplified。 |

**十项的共同缺口**：`design.md §7` 没有逐项的一手赋值点；建议加一列「锚点」或在无对照处明写「无对照」，否则不满足 §0.4 ⑥ 的「指到一手实现的赋值点」。

## GAPS 清单

### Blocker

**B1. `design.md §2.3` 与 `specs/memory/spec.md`（ADDED Requirement，检索范围/失败面）对 schema 的处置互相矛盾**
- design：「不要求 `schema_version` 匹配：只读需要的字段，旧 schema 也能召回。」
- spec：「单份日志坏行、schema 不匹配或读取失败 MUST 跳过该份并计数。」
- 两者对同一份日志给出相反行为：一份说可召回，一份说必须跳过。判据无法同时成立。必须先定一个，再同步 design、spec、contract 与 UAT。

**B2. `design.md §1.2` + `verification-contract.md` 必验 2：项目锚 = 启动目录，不是项目身份；共同父目录或共享 `session_dir` 时跨项目内容会被召回**
- 默认 `session_dir` 是 `cwd/sessions`，启动目录就是会话目录的上级；design 的 `project_root` 恰好取这个上级。
- 当用户从共同父目录（例如 `$HOME`）启动、或把 `session_dir` 配成共享目录时，不同项目的会话共享同一个 `project_root`，项目过滤全部通过，`recall` 会返回别的项目内容。这违反 roadmap 与 proposal 的「不能把别的项目日志倒给模型」。
- 契约必验 2 用「伪造一个不同 `project_root` 的日志」来测隔离，覆盖不到「同一 `project_root`、不同实际项目」的现实场景；坏法清单里的「把会话目录上级当项目，倒出别的项目」正是 design 现在的做法。
- 需要二选一：① 用更强的项目身份（git root / `.minihns` 标记 / 显式 `project_root` 配置）；或 ② 明确接受「项目 = 启动目录」的限制，写进 ADR 与 UAT，并补一条「共同父目录启动」判据让风险可见。

### Major

**M1. `design.md §1.2` / §2.1 的 `settings.discovery_workspace or settings.workspace` 回落到 workspace**
- spec 明确 MUST NOT 用 `workspace` 兜底；`SessionSettings.discovery_workspace` 是 `Path | None`，任何直接构造或新入口漏设时，`project_root` 会写成每会话目录，复现坏法「recall 静默变成空功能」。
- 改为必填 / 断言非 None；补一条 `discovery_workspace=None` 时不写 workspace 的负例。

**M2. 零命中的输出串三处不一致**
- `design.md §1.3`：`OK 没有命中（扫描 N 份会话）`。
- `tasks.md 3.1` 与 `verification-contract.md` 必验 8：`OK 0 条`。
- 判据钉「值」不钉「形状」；必须统一成一个精确串（或统一只断言 `OK` + 扫描份数）。

**M3. `verification-contract.md` 必验 2 没有钉「默认模式」**
- 若测试用显式 `--workspace` 跑，旧日志与当前会话的 `workspace` 相同，用 `workspace` 当锚的实现会通过，「不得用 `workspace` 兜底」这条判据失去证伪力。
- 写清「不传 `--workspace`」，或显式断言旧日志的 `workspace` 与当前会话不同，仍能被召回。

**M4. `design.md §2.6` 的窗口截断发生在脱敏之前，跨窗口密钥会漏**
- 先取「前 60 / 后 140 码点」窗口，再做脱敏；密钥或 PEM 块若跨窗口边界，会被截半，正则可能不匹配，片段里留下密钥残段。契约必验 7 只放完整密钥在片段内，测不出这个坏法。
- 补判据：密钥起点在窗口前 / 终点在窗口后；PEM 块长度超过 200 码点。并决定是否先对整行脱敏再取窗口。
- 附带：脱敏后「最后截到 200 码点」可能把 `[REDACTED]` 截断；也需钉死行为。

**M5. `verification-contract.md` 必验 2/7 只测 `user/message`，可搜字段边界未验**
- spec 限定三种记录类型；契约没有 `tool/result` / `model/response` 的正例，也没有「其它事件类型不召回」的负例。隐私评审的核心问题（`model/response` 是否可搜）没有对应判据。
- `user/message` 还有 `source`（`skill-catalog` / `workspace-instructions` / `goal` 等）；spec 与 design 都没说这些注入消息是否可召回，契约也没测。

**M6. `cli/spec.md` 的「所有入口写入 `project_root`」只验了 run 与 subagent**
- chat / serve / host 没有判据。虽然它们共用 `start_session`，但 `discovery_workspace` 的设置点不同，缺一个入口就可能静默写成 workspace（见 M1）。
- 补 chat / serve / host 的黑盒或装配级判据，或用一个覆盖全部 `entry` 值的参数化测试。

**M7. `design.md §7` 十项缺逐项一手锚点，且两处结论标签需修正**
- 措辞见「⑥ 对齐」与「DSH 十项」：`bestMatch`、NUL 拒绝、谓词预算、取消传播等无对照；`openAt: never` / `SESSION_QUERY_SEARCH_DISABLED` 未指到具体段落或符号。
- `#10` 应为 `simplified`；`#3` 的 NUL 与 `#6` 的禁用码差异要写代价与触发条件。

**M8. `query` 侧的两个上限没有完整判据，且长度口径不一致**
- design §1.1：「空白折叠后 1-200 码点」；spec：「去掉首尾空白后 1-200 个 Unicode 码点」。同一查询在「折叠前 201、折叠后 150」时两种口径结论不同。
- 「至多 20 个空白分隔片段」在 spec、contract、tasks、UAT 中都没有判据（21 个片段应是什么结果）。
- 契约必验 5 只覆盖片段与 `limit`，完全没提 `query` 长度。补 200/201、20/21 片段两条判据并钉死度量口径。

### Minor

**m1. `design.md §1.1`「`limit` 夹在 `[1, 20]`」与 spec/contract「越界 `TOOL_ARGS_INVALID`」矛盾**
「夹」意味着 clamp，spec 要求拒绝。改为「越界拒绝」，或改 spec。

**m2. `design.md §2.3`「在前 50 行内找 `session/start`」是无出处的魔法上限**
spec 只说缺 `project_root` 的旧日志跳过；若 `session/start` 在第 50 行之后，会被计为「无项目锚」而不是「不可读」。补 requirement/判据，或去掉 50 行限制。

**m3. 「一次最多扫描 200 份（mtime 倒序）」与「超出份数计数」无判据**
补一个 201 份日志的测试（断言取了哪 200 份、超出计数），或删掉计数承诺。

**m4. 「`ts` 倒序（坏时间置后）」无判据**
`datetime.fromisoformat` 遇到混用 naive / aware 时间会抛 `TypeError`；补坏时间与混用时间两条判据，或规定统一归一化。

**m5. `verification-contract.md` 必验 10 的配置错误码层次不清**
`CONFIG_UNKNOWN_KEY` / `CONFIG_INVALID_VALUE` 是配置层代码；CLI 实际输出 `INVALID_ARGUMENT` + 退出码 2。写明「单元测试断言 `validate_config` 的 code，黑盒测试断言 stderr `INVALID_ARGUMENT` 与退出码」，否则两层判据会互相打架。

**m6. 「并发类别为 `parallel`」无判据**
只读工具并发是行为，不是形状；补一条同批次并行调用断言，或从 spec 删除该句。

**m7. 「MUST NOT 在工具描述或结果里声称能保证移除所有密钥」无判据**
可以断言工具描述文本不含「保证 / 全部」类措辞；否则这条 MUST 不可验证。

**m8. `verification-contract.md` 必验 7 没有断言当前会话 `tool/result.content` 是脱敏后的片段**
UAT 场次 4 有这个观察点，但契约本身没有。补上以保证审计链（A 不变量）完整。

**m9. `design.md §5`「不挤占窗口预算」说法过强**
`limit × (200 + 固定前缀)` 在 20 条时仍可能占数千字符；应写成明确上界（例如「单次结果 ≤ `limit × ~300` 码点」），并说明小窗口下由既有预算机制处理，而不是断言「不挤占」。

**m10. `query` 不拒绝 NUL**
DSH 语义里 NUL 被拒绝；mini 只校验空白、长度与片段数。要么补 NUL 拒绝与判据，要么在十项 #3 里记为 simplified 的代价（与 M7 合并处理）。

## 附：通过项

- 目标句可读，范围（不验什么）明确，坏法清单数量与质量达标。
- 默认关闭、项目过滤、排除当前会话、`limit`、六类脱敏、坏日志、只读、配置错误、replay 不变这些主干判据都在契约里，且大多可证伪。
- `session_id#seq` 的引用形状、脱敏只作用于返回片段、不变量 A–F 的方向与 design §5 一致。
- 真实端点与 UAT 的场次骨架、独立代理执行/判决、关键场次先问人的约束都在 UAT 文件里。

## 第二轮复核

**结论：GAPS。** 第一轮 20 条：**CLOSED 16、PARTIAL 3（B2、M1、M5）、OPEN 1（m7）**。另外新增 **1 个 blocker（N1）** 与 1 个非阻塞附注（UAT 场次 4 的查询位置）。apply 仍受 proposal 人裁与 0/2 触发、隐私评审约束。

### 逐条状态

| # | 状态 | 理由 |
|---|---|---|
| B1 | CLOSED | `design.md §2.3`、`specs/memory/spec.md` 正文与 Scenario、`verification-contract.md` 必验 10、`tasks.md 3.1` 已统一为「不单独拒绝 `schema_version`，只读 `type`/`seq`/`ts`/`payload.content`，读不出才跳过」。 |
| B2 | PARTIAL | 「项目 = 发现根」已写进 `design.md §1.2`/§9、contract 必验 3、隐私评审 6、proposal 人裁 5；但「/p/a 与 /p/b 互不召回」靠不同 `session_dir` 就成立，UAT 场次 7 也没有复现「共同父目录 + 共享 session_dir」的实际泄漏，可见判据没有真正落到项目锚。 |
| M1 | PARTIAL | `design.md §1.2` 的写路径已改为只在 `discovery_workspace` 非 None 时写；但 §2.1 仍写 `settings.discovery_workspace or settings.workspace`，读/过滤路径仍回落 workspace。 |
| M2 | CLOSED | `design.md §1.3`、contract 必验 6/10、`tasks.md 3.1`、`specs/memory/spec.md` 正文统一为 `OK 没有命中（扫描 N 份会话）`。 |
| M3 | CLOSED | contract 必验 2、`tasks.md 3.1`、memory Scenario、UAT 场次 2 都钉了「不传 `--workspace`」且旧日志 `workspace` 不同仍召回。 |
| M4 | CLOSED | `specs/memory/spec.md` 正文与 `design.md §2.5`/§3 已改为「整条正文先脱敏再取片段」；contract 必验 9 与 Scenario 补了跨边界、PEM > 200、截断不切断 `[REDACTED]`。`design.md §3` 首句仍有旧措辞，见附注。 |
| M5 | PARTIAL | `specs/memory/spec.md` 正文与 Scenario「三种记录类型都可召回」已补；但 contract 必验 8 的否定句写成「`tool/call`、`session/start`、`compaction/summary` 以外的记录类型不召回」，按字面反而把 `tool/call` 与 `session/start` 归入可召回，和 spec/Scenario 冲突。 |
| M6 | CLOSED | `specs/cli/spec.md` 新增「四个入口写同一个项目锚」Scenario，contract 必验 5 覆盖 run/chat/serve/host/subagent，`tasks.md 1.1` 同步。 |
| M7 | CLOSED | `design.md §7` 增加「DSH（一手）与锚点」列与包文档小节名，`#10` 改为 `simplified`，`#3`/`#6` 写了代价与触发条件；锚点是小节名而非 URL 片段/源码符号，按现有口径可接受。 |
| M8 | CLOSED | `design.md §1.1`、`specs/memory/spec.md` 正文、contract 必验 7、`tasks.md 3.2`、Scenario 参数边界统一为「去首尾空白、不折叠、1–200、≤20 片段、NUL 拒绝」，并补了 200/201 与 20/21。 |
| m1 | CLOSED | `design.md §1.1` 与 spec 都改成「越界拒绝，不做 clamp」。 |
| m2 | CLOSED | `design.md §2.3` 改为「第一遍找第一条 `session/start`；不设行号上限」。 |
| m3 | CLOSED | 200 份上限与「超出扫描上限」计数已进 spec 正文、contract 必验 6、`tasks.md 3.2` 与 Scenario「扫描份数上限」（201 份取 mtime 最新 200）。 |
| m4 | CLOSED | `design.md §2.7`、spec 正文、contract 必验 6、`tasks.md 3.2` 统一为「naive 按 UTC、坏时间置后」。 |
| m5 | CLOSED | contract 必验 12 已分单元层（`validate_config` 返回 `CONFIG_UNKNOWN_KEY` / `CONFIG_INVALID_VALUE`）与黑盒层（退出码 2、stderr `INVALID_ARGUMENT`）。 |
| m6 | CLOSED | spec 已删除「并发类别为 parallel」；`design.md §1.1` 说明由 `ToolDefinition` 按 `mutates=False` 推导，源码 `components.py` 也是这条规则，不再作为独立需求。 |
| m7 | OPEN | `specs/memory/spec.md` 正文仍有「工具描述 MUST NOT 承诺移除所有密钥」，但 contract 与 Scenario 都没有断言工具描述文本，这条 MUST 仍不可验证。 |
| m8 | CLOSED | contract 必验 9 末尾已补「当前会话的 `tool/result.content` 是脱敏后的片段」。 |
| m9 | CLOSED | `design.md §5` 改为 `limit × ~300` 码点上界，并说明小窗口由既有预算与溢出机制处理，不再声称「不占预算」。 |
| m10 | CLOSED | `design.md §1.1`、spec 正文、contract 必验 7、`tasks.md 3.2` 与 Scenario 参数边界都补了 NUL 拒绝。 |

### 仍 OPEN / PARTIAL 的 gap

**N1（blocker，新增）`design.md §2.5` 的脱敏回退与「密钥不可被检索捞出」冲突**
- 原文：「先对整条 `content` 做脱敏，再在这份脱敏后的文本上匹配查询……若脱敏后查不到查询词，用原始匹配偏移在脱敏文本上取窗口（仍不返回原密钥）。」
- 若查询词只出现在密钥里，脱敏后文本查不到；按后半句仍用原始偏移取窗口并返回命中，直接违反 `specs/memory/spec.md` 正文「若查询词只出现在被脱敏的密钥里，MUST NOT 命中」与 Scenario「密钥不可被检索捞出」，也违反 contract 必验 9 的同条判据。
- 修法：删掉该回退，或明确「脱敏后查不到即不命中」。UAT 场次 4 的「查询命中该段」应改为「查询命中密钥旁边的普通文本」，另立一条「查询词在密钥内 → 不命中」的观察。

**B2（major，PARTIAL）contract 必验 3 / UAT 场次 7 的共同父目录可见判据不够**
- 现写「从 `/p/a` 与 `/p/b` 启动互不召回」，但默认 `session_dir` 是各自 `cwd/sessions`，两者本来就分属不同目录；这条判据即使项目锚实现错了也会通过。
- 要复现已接受的限制，需在同一个 `cwd=/p`、不传 `--workspace` 的两次会话里分别处理 `/p/a` 与 `/p/b` 的内容（日志都落 `/p/sessions`、`project_root` 都是 `/p`），再断言从一条能召回另一条。否则 UAT 场次 7 只是记录了一句限制，没有让风险真正可见。

**M1（major，PARTIAL）`design.md §2.1` 读/过滤路径仍回落 workspace**
- §1.2 的写路径已修；§2.1 仍写 `settings.discovery_workspace or settings.workspace`。发现根为 None 时，工具会用每会话 workspace 当当前项目锚，复现「静默空功能」；应改成必填/断言，或与写路径同样省略并直接不命中。

**M5（major，PARTIAL）contract 必验 8 的否定句逻辑反了**
- 「`tool/call`、`session/start`、`compaction/summary` 以外的记录类型不召回」按字面把 `tool/call` 与 `session/start` 归入可召回；应改为「`tool/call`、`session/start` 等其它类型不召回；`compaction/summary` 按 `model/response` 可召回」。

**m7（minor，OPEN）工具描述措辞仍无判据**
- `specs/memory/spec.md` 的 MUST NOT 承诺完整性没有落到 contract/Scenario；加一条「工具描述文本不含『保证 / 全部移除』类措辞」的断言即可。

### 附注（非阻塞）

- `design.md §3` 首句「命中片段先过固定正则表」与同节「脱敏作用于整条候选正文」不一致，建议顺势改成「整条候选正文先过」，避免实现者按旧句写。
- 第一轮 ③ 里未编号的「`/p` 与 `/p2` 前缀 / 大小写 / 符号链接」坏法仍没有判据；不属本轮 20 条，不计入阻塞。

**第二轮最终：GAPS。** N1 是唯一 blocker；B2/M1/M5 是 major PARTIAL，m7 是 minor OPEN；其余 16 条 CLOSED。修完 N1 与三条 PARTIAL 后，仍需人裁接受 proposal 人裁 5 / 隐私评审 6 的「项目 = 发现根」限制，才能进入 apply。

## 第二轮后：撰写者修复记录（未经第三轮复核）

流程允许的复核轮次已用尽（两轮）。以下是撰写者对第二轮仍 OPEN/PARTIAL 项的修复，均为文档改动，**尚未经第三轮复核**，交人审时一并核对：

- **N1（blocker）**：`design.md §2.5` 删除「脱敏后查不到就用原始偏移回退取窗口」；改为查不到即不命中。`specs/memory/spec.md` 同步写明「MUST NOT 用原始偏移回退」。
- **B2（major PARTIAL）**：`verification-contract.md` 必验 3 与 UAT 场次 7 改为真实复现「同一 `cwd=/p`、不传 `--workspace`、两次会话分别处理 `/p/a` 与 `/p/b`，日志都落 `/p/sessions`、`project_root` 都是 `/p`」；断言一条能召回另一条，让限制可见。
- **M1（major PARTIAL）**：`design.md §2.1` 的当前项目锚改为只取 `settings.discovery_workspace`；为 `None` 时直接不命中，MUST NOT 回落 `workspace`。`specs/memory/spec.md` 同步。
- **M5（major PARTIAL）**：`verification-contract.md` 必验 8 改为「`tool/call`、`session/start`、`compaction/summary` 等其它记录类型不召回」；并修正事实：`compaction/summary` 正文在 `summary` 字段，不在 `payload.content`，本轮不召回。
- **m7（minor OPEN）**：`specs/memory/spec.md` 的提示面要求改为可验证的「工具描述 MUST 说明只尽量覆盖已知形状」；`verification-contract.md` 必验 12 增加断言：描述含「尽量 / best-effort」且不含「保证移除全部密钥」。
- **附注**：`design.md §3` 首句改为「整条候选正文先过固定正则表」，与同节一致；`verification-contract.md` 必验 2 与 `tasks.md 3.1` 增加 `/p` vs `/p2` 相似前缀判据。
- 事实修正：原 `compaction/summary` 被写成 `model/response` 可召回，已改为不召回（其正文不在 `payload.content`）。
