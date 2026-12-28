# bl06-plan-advisory — 契约与对齐复核（apply 前）

**复核对象**：`change/bl06-plan-advisory@3a7d735`（基线 `exp/agent-team-0.1.5@353ad33`，`merge-base` 实测即 `353ad33`，分支只有 1 个提交、7 个文件、纯文档）的 `proposal.md` / `design.md` / `specs/{assistant-tools,memory}/spec.md` / `tasks.md` / `docs/adr/0041-*.md` / `docs/verification/bl06-plan-advisory-uat.md`。
**对照材料**：一手 npm 包 `@deepseek-ai/dsh-plan-mode@0.3.0-rc.2`、`@deepseek-ai/dsh-base@0.3.0-rc.2`（自 `registry.npmjs.org` 取 tarball 解包）；主规格 `openspec/specs/{assistant-tools,memory}/spec.md`；`docs/reference/dsh-alignment-checklist.md`；`docs/process/devops-loop.md` §0.3–§0.4；基线只读实现（`353ad33` + `3a7d735` 同一份 `src/`）。
**复核方式**：独立会话只读复核（`git clone` 到 `/tmp`，未改工作区、未推分支）；代码与规格用 `git show`/`grep`/`python` 实测，DSH 语义用一手 tarball 解包后 `grep -n` 逐句核对。
**结论**：**GAPS**——1 blocker / 5 major / 6 minor。三条 dsh 语义与 rc.4 的等价性主张**成立**（引用有精度瑕疵、不影响语义）；A 案口径**未被偷换**（硬拦确为三条、五类写操作确全退出、`DENIED_BY_PLAN` 仍可达、作用域写清）；两处偏差里**词表计数是硬错误（实测 39，不是 38）**，`policy` 版本位**是必要机制、不是过度设计**。

---

## 〇、三个直接答案

| 问题 | 答案 | 证据等级 |
|---|---|---|
| 三条 dsh 语义真核过吗？`0.3.0-rc.4` 与 rc.2 真逐文件相同吗？ | **核过且对得上**；`dsh-plan-mode` 与 `dsh-base` 两包的 `rc.4` 与 `rc.2` **只有 `package.json` 不同**，源码/README/`cordis.patch.yml` 逐字节相同。但 `package.json` 的差异**不只是版本号**（还含全部依赖钉子 `rc.2→rc.4` 与 `cordis ~4.2.0→~4.2.1`），design §7 的「只报 version」措辞不准确。另有 2 处引用位置精度问题（见 m-03）。 | measured |
| A 案口径被偷换了吗？ | **没有**。`PLAN_BLOCKED_TOOLS` 现状确为 8 名（`dispatch.py:41-43`），三处产物一致写三条；`write`/`edit`/`bash`/`memory`/`memory_write_topic` 在 delta 里以 MUST NOT 退出拦截；`DENIED_BY_PLAN` 由 `subagent`/`team_spawn`/`team_stop` 仍可达；「plan 不跨会话继承」有独立 Requirement + 3 条 Scenario。全仓 `plan_active` 只有 `dispatch.py` 一处做闸，无隐藏的第二道门。 | measured |
| 两处偏差？ | a) **词表实测 39 词（`OK` + 38 个非 OK）**，契约写 38（`OK`+37）——错 1，且错在 `tasks.md` 1.10 的判据里，照抄会红。b) `policy` 版本位：**必要机制**；「只对无版本位旧日志跳过注入」**就是现案的同一件事**，不能替代写入侧字段（否则新日志永远不注入）；唯一更小方案是「旧日志可破一次」，那与 ADR-0029 的先例相反。 | measured |

---

## 一、六项检查

| # | 检查项 | 判定 | 说明 |
|---|---|---|---|
| ① | 可追溯（目标 → 可观察行为 → 判据） | 部分通过 | 主干（三条硬拦、释放五类、提示段、作用域、重放/恢复）都有 seam + 判据；但**词表计数与实测不符**（B-01），**拒绝文案**与**三份参考文档**没有对应 task（M-02、M-03）。 |
| ② | 可证伪（判据能失败） | 通过 | M1–M16 种子逐条对应可失败断言；`plan` 下 `write` 走审批、`read-only` 拒写、反向闸、旧日志指纹、顺序守卫都有坏法。唯一空洞：replay 判据只钉退出码 0 与「无 `REPLAY_MISMATCH`」，空日志（`no_context_assembled`）也会退 0（m-04）。 |
| ③ | 坏法覆盖（≥3 个「做完但不对」） | 通过 | 16 颗种子，含用户点名的 6 颗（M3/M5/M8/M9/M11/M12），并要求「版本门与 `active` 各改一次」「只改标点算 dud」。 |
| ④ | 范围（不验什么明确、无实现细节） | 通过 | proposal「不做什么」6 条明确；design 只写 seam 边界与判据，不写实现代码；`不验什么` 与 UAT 的排除项一致（渐进披露、fork、团队编排重写都不碰）。 |
| ⑤ | 可读（非实现者能读懂目标） | 通过 | proposal 首段一句话可读懂；决策状态一段把 A 案边界写死。 |
| ⑥ | 对齐（同名机制指到一手赋值点） | 通过（有精度瑕疵） | 6 条 dsh 语义全部指到包内文件行号且**原文逐字对得上**；无「无对照」冒充 aligned。瑕疵见 m-03：`README.md:12,32` 不含「do not read or write plan state」那句；`src/index.ts:1-6` 该句实际收在第 7 行。 |

---

## 二、DSH 十项对齐

| # | 项 | DSH 怎样（一手） | mini 怎样 | 结论 |
|---|---|---|---|---|
| 1 | 形状 | 每 agent 的 plan 状态是「选中态 + 待接受选择」，落成 `plan/mode` 由 `agent/pre-step` 在步被接受后 append；另有 `plan` projection 折叠 | 单个 `plan/mode {active}` 整值替换，本 change 加可选 `policy`；无 projection 缓存 | `simplified`（代价：无「待接受选择」的中间态，命令即刻生效） |
| 2 | 机制 | plan-mode 组件在 pre-step 里装配 guidance、渐进披露 `exit_plan_mode`（`README.md:93`） | `fold` 从日志前缀折出段、`dispatch` 一处闸、命令面两处写 `plan/mode` + 批准退出一处（`turn_loop.py:550`） | `simplified`（`exit_plan_mode` 常驻不披露，G-3 已记账） |
| 3 | 语义 | guidance 文本由 deployment 的 `config.section` 注入（`dsh-base/cordis.patch.yml:357-360`，全包唯一的 `section:` 键） | 文本冻结成常量 + `policy` 版本位，不可配置 | `simplified`（代价：改文案要升版本；收益：文本进日志后仍可重放） |
| 4 | 不变量 | 无 plan 专属不变量 | 骑在 A–F 上：`plan/mode` 只追加（A 不放宽）、拒绝是结果词（B）、闸在 `dispatch` 唯一（E 反向加强依赖） | `aligned` |
| 5 | 面 | 模型见 guidance + 渐进披露的 exit 工具；UI 有 `plan-review` 专用渲染 | 模型见提示段 + 常驻 exit 工具；人见审批问题与命令回执；日志见 `plan/mode` | `simplified`（G-3） |
| 6 | 失败与降级 | 未进入时调用 → `PlanModeError PLAN_NOT_ACTIVE`；复核中断 → `PLAN_REVIEW_INTERRUPTED` fail closed，`/plan off` 是手动出口（`README.md:93`） | 反向闸 → `TOOL_ARGS_INVALID` 且不触发审批；复核不可用 → 保持 active（结果词回给模型） | `aligned`（同向，词面不同是既有约定） |
| 7 | 组合与扩展 | cordis 插件 + `config.section` 注入 | 常量在 `events/fold.py`，无扩展点 | `simplified`（deferred：可配置 guidance，无触发条件前不做） |
| 8 | 资源与约束 | 工具目录跨模式不变，理由是**请求缓存稳定**（`cordis.patch.yml:365`） | 工具目录同样不变（`session/start.tools` 冻结），但提示段进受保护头部→`header_fingerprint` 变 | `simplified`（代价：计划模式进出各破一次 provider 侧缓存，DSH 靠 guidance 变化也破，同源） |
| 9 | 信任与授权 | 明说 plan **不做授权**：「every tool stays callable, so use sandbox mode and approval prompts for enforced limits」（`README.md:32`） | 保留三条编排类硬拦（`mutates=False`，审批与档位都看不见，plan 是唯一闸） | `simplified`（**有意加强**，ADR-0041 记账，人裁） |
| 10 | 回放与确定性 | plan 状态由 session log 的 projection 折回，resume/fork 恢复（`src/index.ts:9-11`） | 同形：`fold(prefix)` 推导，`--resume` 不重写 `session/start`（`cli/main.py:1044` 实测） | `aligned` |

---

## 三、一手来源独立复核（`@deepseek-ai/*@0.3.0-rc.2`）

**取法（实测）**：`curl https://registry.npmjs.org/@deepseek-ai/{dsh-plan-mode,dsh-base}/-/<pkg>-<ver>.tgz` → `tar -xzf` → `diff -rq`。

| 包 | sha256 |
|---|---|
| `dsh-plan-mode-0.3.0-rc.2.tgz` | `4eabd8e48fd06232212cdfb0bd47b02b997c722731741daca153722b550bb324` |
| `dsh-base-0.3.0-rc.2.tgz` | `fb29ce81a035a097b7e37f02e081f0bdaf8b4798541334728e5adfeeae786c4c` |
| `dsh-plan-mode-0.3.0-rc.4.tgz` | `eceeb9c888bb855a5c184d094337fe23f2c471f2ec20d7ecb2fb62791b9ab130` |
| `dsh-base-0.3.0-rc.4.tgz` | `9b6f7798be046b7bf3c825403b6c9af3683444c8e86b926925a1e4dd3805c9b7` |

**rc.2 ↔ rc.4**：两包 `diff -rq` 均**只报 `package/package.json`**；`diff` 该文件显示差异是 `version`、全部 `@deepseek-ai/*` 依赖钉子（`rc.2→rc.4`）与 `@deepseek-ai/cordis`（`~4.2.0→~4.2.1`）。→ 本 change 依赖的 `dsh-plan-mode/src/**`、`README.md` 与 `dsh-base/cordis.patch.yml` **逐字节相同**，语义结论跨 rc 成立；但「只报 version」不准确（依赖闭包整体移版），引用时应写成「除 `package.json` 的版本与依赖钉子外逐文件相同」。

| # | 契约断言 | 一手位置（实测） | 原文 | 判定 |
|---|---|---|---|---|
| S1 | 不读写 plan state | `dsh-plan-mode/src/index.ts:5-7`（契约写 `1-6`）；`README.md:12,32`（这两行**没有**该句） | 「Sandbox mode and approval policy enforce restrictions independently and do not read or write plan state.」 | 语义**成立**；引用精度见 m-03 |
| S2 | 工具目录跨模式不变 | `dsh-base/cordis.patch.yml:365`（在契约写的 `355-375` 区间内） | 「The tool catalog stays the same across modes for request-cache stability. … those tools remain listed to keep the tool catalog unchanged.」 | **逐字成立** |
| S3 | `exit_plan_mode` 唯一且最后 | 同文件 `:371` | 「Make exit_plan_mode the only and final tool call in that assistant response」 | **逐字成立** |
| S4 | 不用 todo 跟踪规划 | 同文件 `:365` | 「Do not use todo_write to track this planning phase」 | **逐字成立** |
| S5 | 软引导、不拦工具 | `README.md:32`（「every tool stays callable」）、`:12`（「every tool remains available」） | 两处并存，契约只引后一句 | **成立** |
| S6 | 子代理不能开复核 | `README.md:190`（契约写 `188-190`） | 「Subagents cannot open the review」 | **成立** |

**附带实测**：`dsh-plan-mode/README.md:189`「forked agents inherit logged plan state, while newly spawned agents begin inactive」——与 mini「plan 不跨会话继承、已派生成员不受父 plan 约束」同向，可作为 G-2 的一手旁证（契约未引用，建议补进 design §3.5 作为「非缺口」的依据）。

---

## 四、A 案口径核对（逐条实测）

| # | 口径 | 实测 | 判定 |
|---|---|---|---|
| 1 | 硬拦只剩 `subagent`/`team_spawn`/`team_stop` | 现状集合 8 名（`dispatch.py:41-43`）；三方产物一致写三条；三条 `mutates=False`（`subagent.py:431`、`team_messaging.py:339`(team_spawn)、`:364`(team_stop)）且 `args_model.per_call_mutates` 均为默认 `False`（只有 `memory.py:98` 为 `True`） | 一致 |
| 2 | `write`/`edit`/`bash`/`memory`/`memory_write_topic` 全部退出拦截 | delta 明文 MUST NOT 因计划模式被拒（assistant-tools ADDED `:37`、memory ADDED `:15`、`:54`）；全仓 `plan_active` 只在 `dispatch.py:74,111` 做闸，`write_deny.py` 是 OS 写拒绝（m15b），与 plan 无关 | 一致，无隐藏第二道门 |
| 3 | `DENIED_BY_PLAN` 仍可达 | 审计 `subagent` 拦截分支在联网判定之前（`dispatch.py:72-84` 早于 `:88-97`），因此可达性判据不需要联网即可触达；`team_spawn`/`team_stop` 同理 | 一致 |
| 4 | 词表 38 不缩 | **实测 39**（`registry.py:39-78`，`get_args` 去重后 39；既有判据 `tests/test_tool_registry.py:115,118` 就写着 `thirty_nine` / `== 39`） | **不一致（B-01）** |
| 5 | plan 不跨会话继承 | ADDED Requirement 独立成条 + 3 条 Scenario（父进 plan 不约束成员 / 子日志无 `plan/mode` / 子会话 `exit_plan_mode` 被反向闸拒）；design §3.5 与 G-2 同口径 | 一致且写清 |
| 6 | 代价边界是否如实 | 默认 `sandbox=workspace-write`、`approval=ask`（`loop/settings.py:109-110`），`auto` 需显式 `--yes` 或 host 的 `--allow-auto-approval`（`session/assembly.py:408-412`）→ ADR 的「`approval=auto` + `workspace-write` 下可直接写」**只在显式放开时成立**，代价是 opt-in | 如实，且比契约写得更窄 |

---

## 五、两处偏差的判定

### a) 词表计数：实测 **39**，契约写 38

- 实测：`ToolOutcome` 39 个取值 = `OK` + 38 个非 OK（`tools/registry.py:39-78`；`get_args` 无重复）。仓库既有判据早就叫 `test_the_outcome_vocabulary_has_thirty_nine_values_and_no_not_implemented`（`tests/test_tool_registry.py:115`），断言 `len(outcomes) == 39`（`:118`）。`origin/main` 是 34，`exp/agent-team-0.1.5` 是 39，说明 38 不是任何一支的真实值。
- 影响面 4 处：`proposal.md:18`、`design.md:29`、`design.md:88`、`design.md:122`（M7）、`tasks.md:8,24`（1.10 判据）、`docs/adr/0041-*.md:11`。
- 为什么是 blocker 而不是措辞：`tasks.md:24` 要求「`ToolOutcome` 恰 38 词」，照它写判据会得到一个**对正确实现必红**的测试；apply 会在第一颗切片就撞墙，或者更糟——有人为了让判据变绿去删一个词。

### b) `policy` 版本位（D-1）：**必要机制**，不是过度设计

- 必要性（可证伪的因果链）：`replay` 的判据是 `fold(point.prefix)` 与记录的 `context/assembled` 逐点相等（`cli/main.py:1302`）；实时装配与回放走**同一个** `fold`（`components.py:354-355` → `events/fold.py:290`）。旧日志里 `plan/mode {active:true}` 存在、段不存在；若新代码「只要 active 就注入」，这些日志必然 `REPLAY_MISMATCH`。要让新会话有段、旧日志不变，**必须**有一个只由新代码写入的日志信号——这就是 `policy`。
- 「只对无版本位的旧日志跳过注入」**不是替代品**：它就是现案的门（design §3.3 注入条件 `policy in PLAN_POLICY_SECTIONS`）。把写入侧的 `policy` 删掉，门就永远关着，段在新会话里也不会出现——feature 直接失效。
- 先例同形：ADR-0029 把 `platform` 写进 `session/start`，理由逐字是「`session/start` 没有 `platform` 的旧日志头部逐字节不变、重放照旧」。本 change 把版本位写在 `plan/mode` 上是同一手法、更小落点（一次开关一行）。
- 唯一更小的方案 = proposal 的 fallback「旧日志可破一次」：删版本位、改为按 `active` 无条件注入。代价是**所有已归档的计划会话日志永久不可重放验证**，且与 ADR-0029 的取舍相反。建议人裁**保留版本位**。
- 版本位是字符串而非布尔：成本相同，收益是将来改文案升 `v2` 时不会让已写日志失配；布尔等价于「文本永不改」的承诺，做不到就别用。
- 建议补一条：spec 把字段值钉成字面量 `policy: "v1"`（现在只说「可识别的政策版本」，判据仍然可写但不够硬）。

---

## 六、与现存规格/文档的冲突核对（含 ADR-0041）

| # | 核对问题 | 结论 | 依据 |
|---|---|---|---|
| 1 | ADR-0041 改写成 `accepted` 后有没有与旧表述矛盾 | **有三类矛盾，其中一类是流程问题** | ① 文件名仍是 `0041-plan-mode-blocks-writes-before-dispatch.md`，标题已是「只硬拦编排类工具」——文件名断言与正文相反。② `docs/reference/plan-and-todo.md:98`、`:53`、`:31` 仍写「硬拦四类」，task 3.1 已列、apply 收口。③ **task 3.x 没列**的三处：`docs/reference/memory.md:45`（「计划模式 → `DENIED_BY_PLAN`」）、`docs/reference/host-security-threat-model.md:30`（「`read-only` 与计划模式拒绝写」——这是安全面文档）、`docs/agent-team/03-decisions-and-risks.md:18,34`（把 ADR-0041 概括为「plan 模式硬拦写与 `subagent`」）。④ 流程：本仓对「推翻」的既有做法是 `status: superseded by ADR-XXXX`（`0007`/`0025`/`0039`/`0047`/`0048` 共 5 例），就地改写正文 + `accepted` 没有先例；AGENTS.md 的 ADR-FORMAT 明写「推翻就新开一份并在旧份标 superseded」，且「改 ADR」本身是停点 4（需人裁）。 |
| 2 | 主规格的 REMOVED/MODIFIED 名称是否能对上 | **能对上** | `openspec/specs/assistant-tools/spec.md:32`「`plan` 模式与精确批准」= delta REMOVED；`:194`「团队编排工具在计划模式被拒」= delta MODIFIED；`openspec/specs/memory/spec.md:130`、`:439` = delta 两条 REMOVED。`openspec validate bl06-plan-advisory --strict` 实测 `valid`（exit 0）。 |
| 3 | 主规格里残留的 `DENIED_BY_PLAN` 是否都在被删改的 Requirement 内 | **是** | assistant-tools `:36,46,56,71,76` 全在 `:32-86` 内；memory `:133,151,455-457` 全在 `:130-155`、`:439+` 内；`:367`、`:436`（`recall` 不被计划拒绝）与新口径同向，无需改。 |
| 4 | delta 会不会让 `validate --all --strict` 新增红 | **不会，且 task 4.3 的数字是对的** | 基线 `353ad33`：`20 passed, 30 failed (50 items)`；本 change：`21 passed, 30 failed (51 items)` → +1 绿、0 新增红，与 `tasks.md:46` 写的完全一致。另实测 delta 的 7 条 Requirement 正文最长 448 字，均 < 500，不新增「Requirement text is very long」警告。 |
| 5 | memory 拆条的理由是否真实 | **真实** | 主规格 `memory_write_topic` 那条正文实测 1041 字（> 500），合并改法确实会触发长度警告；拆后为 448 + 431。 |
| 6 | 新增 `policy` 会不会打到别的面 | **不会（负证据）** | 全仓（含 `shell/`、`desktop/`、`*.ts/*.tsx/*.js`）除 `src/` 外**没有任何** `plan/mode` 消费点；host/cli 都是写入方，`fold_plan_mode` 只读 `active` 键（`fold.py:404-411`），多一个键不影响。 |
| 7 | 「现状」表是否可支撑 apply | **有一处错、两处行号漂移** | 错：item 9 说「`plan/mode` 只在 CLI 与 host 的命令结果里写」——实测还有**第三个写入点** `loop/turn_loop.py:550`（批准退出写 `{active: false}`）。功能上不需改（退出不带 `policy`），但 design 的写入层清单漏了它，且 §1 只列两个文件，apply 若只按 design 走会漏看。漂移：`turn_loop.py:377`（实测 `fold_plan_mode` 调用在 `:434`）、`registry.py:39-89`（实测块止于 `:78`）。 |

---

## 七、Gap 清单

### Blocker

**B-01 [blocker] 词表计数写错（38 → 实测 39），且错在判据里**

- 位置：`proposal.md:18`、`design.md:29`、`design.md:88`、`design.md:122`（M7）、`tasks.md:8`、`tasks.md:24`、`docs/adr/0041-*.md:11`。
- 事实：`ToolOutcome` 实测 39 词（`src/mini_harness/tools/registry.py:39-78`），仓库既有判据 `tests/test_tool_registry.py:115,118` 断言 `== 39`。
- 后果：`tasks.md:24`「`ToolOutcome` 恰 38 词」写成断言即对正确实现必红；M7「删词会红」的期望也无法按现状成立（删一臂后是 38，与写的 38 撞巧，断言失去区分力）。
- 收口：六处全部改为「39 词（`OK` + 38 个非 OK）」；`tasks.md:24` 的判据改为「恰 39 词」。

### Major

**M-01 [major] ADR-0041 不是「改写」而是「推翻」，就地置 `accepted` 违反 ADR-FORMAT，且文件名与结论相反**

- 位置：`docs/adr/0041-plan-mode-blocks-writes-before-dispatch.md:1-11`；`tasks.md:38`（3.2 写「已在本 change 改写为 accepted」）。
- 事实：原决策是「派发前硬拦写类工具」，新决策是「只拦编排类、写类放行」——这是推翻。本仓 5 例推翻都用 `status: superseded by ADR-XXXX`；AGENTS.md 的 ADR-FORMAT 要求「推翻就新开一份并在旧份标 superseded」。当前做法让 `git log` 上看不到「哪一天谁推翻了什么」，也让「改 ADR」这个停点 4 被人审跳过。
- 收口：新开 `docs/adr/00XX-plan-mode-only-blocks-orchestration.md` 承接现正文；0041 标 `status: superseded by ADR-00XX` 并保留原文；或在 proposal 里明写「人已批准就地改写 ADR-0041」并留日期与人。两条路都要人点头，agent 不得自行定案。

**M-02 [major] 三份参考文档仍写「计划模式拒绝写」，tasks 未列**

- 位置：`docs/reference/memory.md:45`、`docs/reference/host-security-threat-model.md:30`、`docs/agent-team/03-decisions-and-risks.md:18`、`:34`；`tasks.md:37`（3.1 只列 `plan-and-todo.md`）。
- 后果：归档后同一仓里同时存在「写类交审批」与「计划模式拒绝写」两种说法；其中 `host-security-threat-model.md` 是安全面文档，读它的人会得到错误的授权模型。
- 收口：task 3.1 扩成四份文档；threat-model 那一行改为「计划模式不再额外拒绝写，强制力来自档位与审批」。

**M-03 [major] 拒绝文案仍写「再执行写操作」，与三条硬拦的语义不符**

- 位置：`src/mini_harness/tools/dispatch.py:81`、`:119`（`"计划模式：先提交计划并获批准，再执行写操作。"`）；spec 只钉前缀（assistant-tools ADDED `:37`）；`tasks.md` 无对应项。
- 事实：收敛后唯一被拦的是「派生/终止执行体」，它们都不是写操作。模型与用户都会看到「再执行写操作」，而这正是本 change 想消除的误导。
- 收口：在 tasks 2.x 增一条文案改动（例如「计划模式：先提交计划并获批准，再派生或终止执行体」），并在 spec 里把内容钉到可断言的一句；UAT U3 的观察项同步。

**M-04 [major] 提示段条款清单比一手原文少三句，「直接照抄语义」略超实际**

- 位置：`design.md:73`（条款清单）、`proposal.md:32`（「本 change 直接照抄语义」）；一手 `dsh-base/cordis.patch.yml:357-371`。
- 缺：① 「Stay in plan mode until the user approves your plan … or switches the session mode」（段首总纲）；② 「Do not paste the final plan as a plain reply or ask "should I proceed?" through prose or ask_user_question」；③ 「Prefer existing functions and patterns over new machinery」。
- 后果：段文本一进日志就是 durable，缺的这三句将来补要升 `PLAN_POLICY_VERSION`；现在补是零成本。
- 收口：把三句补进 §3.3 的条款清单与 spec 的最小内容（或明写「故意不抄，理由 X」）。

**M-05 [major] 事件形状在 delta 里有两个口径**

- 位置：assistant-tools ADDED `:37` 写「以 `plan/mode {active}` 记录状态」；同文件 `:101` 写「`/plan` SHALL 写入 `policy`」；`design.md:65` 才是真形状 `{"active": true, "policy": "v1"}`。
- 后果：归档 sync 进主规格后，同一个事件在两处描述不一致；UAT/判据按 `{active: true}` 逐字节核对时会对不上实现。
- 收口：把 `:37` 写成 `plan/mode {active, policy?}`，并在 `:101` 钉字面量 `policy: "v1"`。

### Minor

**m-01 [minor] 现状表 item 9 漏了第三个 `plan/mode` 写入点**

- `design.md:27` 说「只在 CLI 与 host 的命令结果里写」；实测还有 `src/mini_harness/loop/turn_loop.py:550`（批准退出）。功能上不需改（退出不带 `policy`），但写入层清单应补一行，避免 apply 或后续 change 漏看。

**m-02 [minor] 收敛后第二处 plan 拦截分支成死代码**

- `dispatch.py:109-120` 的第二处分支要求 `per_call_mutates=True`，而三条都不满足（只有 `memory.py:98` 为 `True`，已退出集合）。`design.md:7` 说「两处 plan 拦截分支保留」但没写理由。要么删，要么在 design 写一句「留给未来 `per_call_mutates=True` 的成员」——否则下一个 agent 会照抄一条永不可达的守卫，并误以为它有判据覆盖。

**m-03 [minor] 引用精度三处**

- ① `README.md:12,32` 不含「do not read or write plan state」（该句只在 `src/index.ts:5-7`），README 那两行说的是「every tool stays callable / remains available」；② `src/index.ts:1-6` 该句实际收在第 7 行；③ rc.4 与 rc.2 的差异不止版本号（含依赖钉与 `cordis ~4.2.1`）。三处都不改语义，但引用纪律要求可复核，建议按本报告 §三 的写法改。

**m-04 [minor] replay 判据可被空日志空过**

- `tasks.md:23`（1.9）只钉「退出码 0、无 `REPLAY_MISMATCH`」。实测 `_replay` 在没有任何装配点时打印 `no_context_assembled` 并**退 0**（`cli/main.py:1296-1298`）→ 一条 plan 会话若没有装配点，判据会假绿。
- 收口：判据加「至少一条 `verified seq=`」，并钉住条数（本仓既有做法见 `tests/test_cli_replay.py:172`）。

**m-05 [minor] G-1 未覆盖 `interrupt_agent`**

- `design.md:153` 的绕行口只记 `send_message`。`interrupt_agent` 也能打断成员正在跑的一轮（`team_messaging.py:340-352`，`mutates=False` 故不被拦）。它不改变「执行体存续」，但会改变「正在发生的执行」。
- 收口：G-1 补一句「`interrupt_agent` 可打断成员在跑的轮，同样只记账不拦」，触发条件与 G-1 共用。

**m-06 [minor] 行号漂移**

- `design.md:25`「`loop/turn_loop.py:377`」→ 实测 `fold_plan_mode` 调用在 `:434`；`design.md:29`「`tools/registry.py:39-89`」→ 实测块止于 `:78`。其余引用（`dispatch.py:41-43`、`:72-84`、`:109-120`、`:124-128`、`fences.py:361-398`、`fold.py:122-149`、`:151-183`、`:290-312`、`:405-411`、`commands.py:235-238`、`cli/main.py:995-996`、`host.py:736-737`）**逐个核对无误**。

---

## 八、replay 与 `--resume` 能否落到命令

| 判据 | 能落到命令吗 | 观察点 | 备注 |
|---|---|---|---|
| 每个装配点逐点相等（含 `header_fingerprint`） | **能**：`minihns replay <id>`（seam ⑥，`tests/test_cli_replay.py` 既有 `_cli` 跑真实命令） | stdout 的 `verified seq=…` 行 + 退出码 + `final_context` | 必须加「至少一条 `verified seq=`」防空过（m-04） |
| `--resume` 后段仍在、指纹与中断前相等 | **能**：`--resume <id>` 跑一场（`cli/main.py:326`），随后读该会话日志里新写的 `context/assembled` | 日志中 resume 后第一条 `context/assembled.header_fingerprint` | 注意：这不是「逐点相等」——resume 只能比「中断前最后一次」与「恢复后第一次」。spec 现有措辞（ADDED `:144`）正是这么写的，**不要**在 tasks 里写成逐点相等 |
| 旧日志头部不变 | **能**：造一条无 `policy` 的 `plan/mode` 日志跑 `replay`，或直接比 `fold(prefix).header_fingerprint` | 退出码 0 + 指纹相等 | 这条是本 change 唯一必须「跑到」而非「读到」的兼容性判据 |

**结论**：两条 Requirement 都可判、都可落到真实命令；唯一要补的是 m-04 的防空过断言，以及别把 resume 的强度写成 replay 的强度。

---

## 九、处置建议（不改判据、不放宽 A–F 的前提下）

1. **apply 前必须收口**：B-01（计数改 39）、M-05（形状双口径）、M-01（ADR 推翻路径，**须人裁**：新开 ADR 还是就地改写）。
2. **同轮可收口**：M-02（三份文档进 task 3.1）、M-03（拒绝文案 + spec 钉句）、M-04（补三句或写明不抄的理由）、m-01/m-02/m-04/m-06。
3. **记账即可**：m-03（引用精度）、m-05（G-1 扩到 `interrupt_agent`）。
4. **D-1 建议**：保留 `policy` 版本位（理由见 §五 b），并把 spec 的值钉成 `"v1"`；「旧日志可破一次」的备选与 ADR-0029 的取舍相反，不建议。
5. 本报告不构成对 A 案方向的意见——方向已由人定稿；这里只核「契约有没有把方向写对、写全、写可证伪」。

---

## 十、Attention（本回复核自身的弱点）

- **没有跑测试**：本 change 是纯文档，四道门禁在 `3a7d735` 上与基线等价，我未跑 pytest/覆盖率；所有「现状」结论来自 `grep`/`sed`/`python` 读码，标 `measured` 的是我亲手跑过的读数（npm tarball、`diff -rq`、`openspec validate`、词表计数、行号），其余如「按此实现会红」属推断。
- **rc.4 的等价性只核到本包**：两包的源码逐字节相同已实测，但依赖闭包（`dsh-agent`、`dsh-tools` 等 rc.2→rc.4 的兄弟包）未核；若将来引用 rc.4 的兄弟包语义，需重做。
- **`dsh-plan-mode` 的运行时行为未跑**：只读源码与 README，未起 DSH。所以「DSH 一个工具都不拦」来自 README 与 `index.ts` 的**声明**，不是运行观察——本 change 用它作「有意偏离」的对照，够用；若要写成「DSH 实测不拦」，需另做一次运行取证。
- 最可能错的地方：M-04 的「少三句」判断依赖我把 `cordis.patch.yml:357-371` 当作 guidance 的**完整**期文本；如果 DSH 在别处还有第二段 guidance（例如 agent 级 preset 覆盖），清单就不是缺三句而是缺一整段。该段是该包里唯一的 `section:` 键，我按此判断，但未穷举全包。
