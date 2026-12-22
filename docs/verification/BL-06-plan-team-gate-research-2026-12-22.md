# BL-06 调研判读：plan 模式与团队工具到底该不该有交集

**日期**：2026-12-22 · **性质**：只做调研与判读，不改代码、不建分支、不提交
**被审对象**：`BL-06-task-card-2026-12-22.md`（建议 change `agent-team-plan-gate`）
**基线**：`exp/agent-team-0.1.5` 线的 `7b8e3eb`（卡片口径）；本报告同时核了该线远端 head `353ad33`，两处拦截表逐字相同，结论不受影响
**标注口径**：`measured` = 我本次直接读到/跑到的原文或输出；`inferred` = 由 measured 的代码结构或规格推出、未实机观察；`guess` = 仅是估计

---

## 0. 结论（先行）

**三选一：改口径。** 既不是照卡片做（+`send_message` +`interrupt_agent`），也不是不做（保持现状），而是把"六件套逐条判据"从**工具名清单**换成**能力分类**：

| 类别 | 工具 | 计划模式 | 判据 |
| --- | --- | --- | --- |
| 能发车（能新起或改写一次执行） | `team_spawn`、`send_message` | **拦**（`DENIED_BY_PLAN`） | 计划期不得产生/指挥新的执行 |
| 只观察 | `list_agents`、`wait_agent` | 放 | 拦了 Lead 读不到现状，写不出计划 |
| 只刹车 | `interrupt_agent`、`team_stop` | **放**（现状是 `team_stop` 拦） | 拦刹车不服务"先交计划"，只让 Lead 在计划期无法止损 |

净改动 = **现行集合 + `send_message` − `team_stop`**（`team_spawn` 保留）。

支撑这条结论的三条硬事实：

1. **dsh 侧没有任何 plan×team 纠缠，因此"对齐 dsh"既不能论证"该做"也不能论证"该删"。** dsh 的 plan 模式是**纯软引导**：只加一段提示词段与一个 `exit_plan_mode`，**不裁剪、不拦截任何工具**（`docs/subsystems/plan.md:5`、plan-mode README:12,32、base 组合的 plan section 原文）。dsh 的 team 层（0.3.0-rc.2 的 `dsh-agent-team` / `dsh-tool-agent-team`）与 `dsh-tool-subagent-control` 对 plan **零引用**（grep 全 0），两套东西在同一个 `dsh-base` 组合里相邻挂载、互不感知（`dsh-base@0.3.0-rc.2/cordis.patch.yml:357` 与 `:387-393`）。——`measured`
2. **我们那两个 team 名字不是误抄，是 mini 自定口径的延伸。** 六件套的主体是对 dsh 的**有意偏离**（ADR-0041 原文："DSH 的 plan mode 是软引导……mini 选择相反"），`team_spawn`/`team_stop` 是在这条自定口径上按 `subagent` 类比扩表，有 spec、有 D7 人裁记录。删掉 `team_spawn` **会红**（1 条测试 + 1 个 Scenario），删掉 `team_stop` **不会红**（零测试）。——`measured`（见 §6.3 的实跑）
3. **卡片要补的两件里，`send_message` 是真漏洞、`interrupt_agent` 是反向操作。** 实测：`plan_active=True` 时 `send_message` 返回 `OK` 且目标 Inbox 深度 +1；规格明确"收到消息 SHALL 开新轮并回到 running"（`openspec/specs/subagent-delegation/spec.md:253`）——这是"计划期指挥别人动手"的绕行口。而 `interrupt_agent` 只让成员停轮、不产生新执行，拦它只会让计划期的 Lead 失去刹车；且 `team_stop` 现在也被拦，等于计划期**完全没有刹车**。——`measured` + `inferred`（绕行后果未端到端实跑）

**如果人裁"一个字都不放宽"**（不接受 −`team_stop`），退路就是卡片原案：+`send_message` +`interrupt_agent`，代价是计划模式下团队面**只许看、不许刹车**，且要接受 `team_stop`/`interrupt_agent` 同属刹车却一个拦一个不拦的口径不自洽。这是 L1 选择，我可以按裁决落 change，但不建议。

---

## 1. 取证方式与限制

### 1.1 dsh 一手来源（版本与方式）

| # | 来源 | 版本/commit | 方式 | 用途 |
| --- | --- | --- | --- | --- |
| S1 | npm `@deepseek-ai/dsh-plan-mode`（**含 `src/` 源码**） | `0.3.0-rc.2`（dist-tag `next` = `0.3.0-rc.4`） | `curl registry.npmjs.org` + 解包 | plan 语义、工具面改动的唯一实现处 |
| S2 | 同上 `0.3.0-rc.4` | rc.4 | 同上，逐文件 diff | 版本时效性核对 |
| S3 | `@deepseek-ai/dsh-base` 的 `cordis.patch.yml` | `0.3.0-rc.2` | 同上 | plan 与 team 是否同组合、preset 里 plan section 原文 |
| S4 | `@deepseek-ai/dsh-tool-agent-team` / `dsh-agent-team` | `0.3.0-rc.2` | 同上 + README | team 工具面与准入条件 |
| S5 | `@deepseek-ai/dsh-tool-subagent-control` / `dsh-tool-subagent` | `0.3.0-rc.2` | 同上 | 四个 subagent 控制工具 |
| S6 | `dsh-tools`、`dsh-agent`（工具管线与核心循环） | `0.3.0-rc.2` | 同上，grep | 管线是否读 plan 状态 |
| S7 | GitHub raw `deepseek-ai/deepseek-harness@fcc0ad46`：`docs/subsystems/plan.md`、`packages/plan/plan-mode/README.md`、`docs/subsystems/agent-team.md`、`packages/team/*/README.md` | `fcc0ad46`（与 C-09 复核同一 commit） | `raw.githubusercontent.com` | 官方文档原话 |

**版本时效**：S1 的 `0.3.0-rc.2` 与 `0.3.0-rc.4` 解包后除 `package.json` 的 `version` 外**逐文件相同**（`diff -rq` 只报 package.json）——`measured`。S7 的 `fcc0ad46` 文档与 S1 的 rc.2 包 README 内容也一致（限制条目、软引导措辞逐字相同）——`measured`。

**没拿到的**：桌面端实机（本沙箱无 `app.asar`，仓库 `docs/dsh-reference/` 只有 0.2.0-rc.2 的静态分析图集）、DSH UI 在 plan 模式下是否隐藏团队面板（属 UI 侧，按理不算 plan 语义）。凡涉及实机观感的判断一律标 `inferred`，不编。

### 1.2 我们仓库的可追范围

`git rev-list --max-parents=0 --all` 只有**一个根提交** `dd45448`（2026-12-16，2714 文件全量快照）。**2026-12-16 之前的 git 历史在本 clone 里不存在**——`measured`。因此六件套"谁最早写的"只能靠文档反推，不能靠 `git log -S`（`-S'PLAN_BLOCKED_TOOLS'` 只命中根提交）。

**卡片口径偏差（不影响结论）**：卡片写基线 `exp/agent-team-0.1.5@7b8e3eb`，实测该线远端 head 是 `353ad33`，`7b8e3eb` 是它的**祖先**（落后 42 个提交，含 BL-08 合入）。两处 `PLAN_BLOCKED_TOOLS` 逐字相同，`team_messaging.py` 在该区间零改动——`measured`。

---

## 2. Q1：dsh 当前版本的 plan 模式到底是什么语义

### 2.1 一句话

**plan 模式不拦任何工具。** 它的全部工具面动作是**给进入过计划模式的 Agent 增加一个 `exit_plan_mode`**；约束只落在提示词段与独立的 sandbox / approval 层。

### 2.2 禁掉哪些工具：零个

> "when active, a deployment-owned guidance section is included in each model request … **The exit tool is disclosed progressively**: the service adds it for an Agent when that Agent's selected state first becomes active and keeps it for the rest of the Session, so leaving plan mode **changes only the guidance section**." ——`@deepseek-ai/dsh-plan-mode@0.3.0-rc.2` `src/index.ts:1-20`（`measured`）

> "It does not restrict the agent: **every tool stays callable**, so use sandbox mode and approval prompts when you need enforced limits." ——同一包 `README.md:32`（`measured`）

> "when plan mode is active … `Plan mode is **soft guidance**`. Sandbox mode and approval policy enforce restrictions independently; **neither reads or writes plan state**." ——`docs/subsystems/plan.md:5`（@`fcc0ad46`，`measured`）

### 2.3 判定依据是什么：没有判定（既非白名单，也非读写属性）

- `dsh-tools@0.3.0-rc.2`（工具管线/注册表）与 `dsh-agent@0.3.0-rc.2`（核心循环）对 `planMode` 的引用数 **= 0**——`measured`（`grep -rc planMode`）。
- plan-mode 包只在 `agent/pre-step` 里做两件事：追加待提交的 `plan/mode`、`offerExit(agent)`（给该 Agent 设 `[EXIT_PLAN_MODE]` 或 `[]`）——`src/index.ts:236-253, 424-428`（`measured`）。
- 提示词里 dsh 自己写死了"不改工具目录"的理由：
  > "The tool catalog stays the same across modes for request-cache stability. These plan-mode rules override any later tool description or guidance that suggests using mutation tools; **those tools remain listed to keep the tool catalog unchanged**." ——`dsh-base@0.3.0-rc.2/cordis.patch.yml:365`（`measured`）

所以：**没有工具名白名单，也没有 `mutates` / 读写属性之类的判定**。若有人拿"dsh 也拦某些工具"当依据，那是错的。

### 2.4 plan 模式下能不能 spawn / 发消息 / 等子代理

| 动作 | dsh 行为 | 依据 | 标注 |
| --- | --- | --- | --- |
| spawn 子代理 | **能**（工具照常在目录里、照常可调） | 2.2 的三条原文 + `dsh-tool-subagent` 对 plan 零引用 | `measured`（无拦截）/ `inferred`（模型是否真会这么做看提示词） |
| 给子代理发消息 | **能** | `dsh-tool-subagent-control@0.3.0-rc.2` 对 `planMode` 零引用；plan-mode 不做工具准入 | `measured` |
| 等子代理（`wait_agent`） | **能** | 同上 | `measured` |
| 唯一的语义约束 | 提示词："Do not edit or write files … **or otherwise carry out the plan**"；**没有点名 subagent / team** | plan section 原文（§2.5） | `measured` |

即：plan 模式下"派一个只读探索者"在文字上是被鼓励的（"Explore first. Use non-mutating reads, searches, static analysis, and checks"），"派一个去实现"违反"carry out the plan"——但这**只是提示词约束，没有任何机制拦截**。`inferred`（提示词的约束力，不构成可观察行为）

### 2.5 plan section 原文（base 组合实际下发的文本，节选）

> "Explore first. Use non-mutating reads, searches, static analysis, and checks to ground the plan in the actual repository. Do not edit or write files, change configuration, run formatters or code generation that rewrites tracked files, commit, or otherwise carry out the plan. Prefer existing functions and patterns over new machinery." ——`dsh-base@0.3.0-rc.2/cordis.patch.yml:363`（`measured`）

**没有一句提到 subagent、team、delegate、spawn。**

---

## 3. Q2：dsh 的 plan 与 agent team 有没有纠缠

### 3.1 结构层：两套独立机制，同一组合共存、互不感知

| 事实 | 证据 | 标注 |
| --- | --- | --- |
| 同一个 `dsh-base` 组合里**相邻挂载**：`plan-mode` 在 :357，`agent-team` :387 / `tool-agent-team` :393，`tool-subagent-control` :407 | `dsh-base@0.3.0-rc.2/cordis.patch.yml` | `measured` |
| 两者之间**没有任何条件、isolate 或注入关系**（plan 在根层，team 也在根层；只有 `planning` 组在 web-app 的 preset 里带 `isolate: {planMode: true}`） | 同上 + `dsh-web-app@0.3.0-rc.2/presets/standard.patch.yml:51-58` | `measured` |
| `dsh-tool-agent-team@0.3.0-rc.2` 与 `dsh-agent-team@0.3.0-rc.2` 对 plan 的引用 **= 0**（唯一 2 处 `plan` 命中是生成物 `typert.host.js` 里的类型串 `'plan-mode': { kind: 'plan-mode' }`） | grep | `measured` |
| `dsh-tool-subagent-control@0.3.0-rc.2`、`dsh-tool-subagent@0.3.0-rc.2` 对 plan 的引用 **= 0** | grep | `measured` |
| `dsh-plan-mode` 对 team 的引用 **= 0**（`agentTeam` / `team_spawn` / `spawn_teammate` 全 0） | grep `src/` + `lib/` | `measured` |
| team 工具的准入开关是 **`team/mode`（根会话级）**，不是 plan："Team tools are offered to an Agent only while its **root Session enables Team mode**." | `dsh-tool-agent-team@0.3.0-rc.2/README.md:28` | `measured` |

### 3.2 唯一真实的交叉：在 **subagent 层**，不在 team 层

dsh 的 plan-mode README 在"已知限制"里写了两条，这是全仓唯一一处把 plan 与"子代理"绑在一起的正式说明：

> "**No creation-time plan option** — forked agents inherit logged plan state, while newly spawned agents begin inactive."
> "**Subagents cannot open the review** — a Session with subagent origin fails the `exit_plan_mode` call and is told to include the unresolved decision in its final result; historical ordinary forks can open the review despite retained parent metadata."
> ——`@deepseek-ai/dsh-plan-mode@0.3.0-rc.2/README.md:189-190`（`measured`；`fcc0ad46` 同文）

机制解释（`inferred`）：plan 状态是**按 agent/session 记日志**的投影（`src/index.ts:172-177, 443-448`），fork 复制父日志 → 继承；spawn 是空日志 → 折叠为 inactive；子代理没有 `userQuestions` 通道 → `exit_plan_mode` 走到 `ctx.get('userQuestions') === undefined` 分支失败（`src/index.ts:346-351`），README 把它写成"子代理不能开复核"。

**这与 team 无关**：dsh 0.3.0 里"建 teammate"用的是**普通 `subagent` / `subagent_fork` 工具**，而不是独立的 `team_spawn`：

> "Teammates are created and reached through the standard `subagent`, `subagent_fork`, `send_message`, `list_agents`, and `interrupt_agent` tools" ——`dsh-tool-agent-team@0.3.0-rc.2/README.md:34`（`measured`）

所以 dsh 里 plan×team 的交集，实际上是 **plan×subagent** 的交集，而被 team 复用。

**顺带一条与 BL-06 命名相关的实测（0.2.x → 0.3.0 的重构）**：0.2.2-rc.1 的 `dsh-experimental-tool-agent-team` 是**九个自己的团队工具**（`spawn_teammate` / `send_message` / `list_agents` / `wait_agent` / `interrupt_agent` + 四个 `team_task_*`，见其 README "nine tools"）；到 0.3.0-rc.2，`dsh-tool-agent-team` **只保留四个 `team_task_*`**，建人/消息/打断/等待全部改由 `subagent` / `subagent_fork` / `dsh-tool-subagent-control` 承担，`spawn_teammate` 这个名字在 0.3.0 包里 **grep 为 0**。——`measured`。含义：**我们的 `team_spawn` 在 dsh 0.3.0 里没有同名工具可对齐**；拿"dsh 的 team_spawn 在 plan 下怎么判"当问题是问错了对象。

### 3.3 逐条对照：dsh vs 我们

| 维度 | dsh 0.3.0-rc.2 | 我们（`7b8e3eb`） | 差异性质 |
| --- | --- | --- | --- |
| plan 是否拦工具 | 不拦任何工具，只加 `exit_plan_mode` | 派发前硬拦 8 个名字 | **既有有意偏离**（ADR-0041），非本轮议题 |
| 拦的判定依据 | 无 | 工具名字面量 + `per_call_mutates` 例外 | mini 自定 |
| plan 下能否 spawn | 能 | `subagent` / `team_spawn` 都被拦 | mini 更严（ADR-0041 明确"比 DSH 更强的偏离"） |
| plan 下能否给子代理发消息 | 能 | `send_message` **能**（实测 `OK`） | **恰好同向**，但 mini 无规格依据 |
| plan 下能否打断/停 | 能（`interrupt_agent` 默认不挂，见下） | `interrupt_agent` **能**；`team_stop` **不能** | mini 内部不自洽 |
| plan 状态是否传给子代理 | fork 继承、spawn 从 inactive 起 | 成员日志自有 fold，恒为 `False`（实测） | **实测同向**（都只有 spawn） |
| 子代理能否提交计划 | 不能（无问人通道） | 不能（成员审批门 `UNAVAILABLE`） | 同向 |
| team 准入开关 | `team/mode`（根会话） | `--team` / preset opt-in | 概念不同、作用相同 |
| `interrupt_agent` 是否默认可用 | **默认关**：base 组合 `interrupt: false`，标准预设同 | 默认可用 | 产品选择差异，与 plan 无关 |

> `interrupt: false` 证据：`dsh-base@0.3.0-rc.2/cordis.patch.yml:407-410`、`dsh-web-app@0.3.0-rc.2/presets/standard.patch.yml`（`tool-subagent-control` 段）；README:43 "Set `config.interrupt: false` to omit `interrupt_agent`. The default is `true`."（`measured`）

### 3.4 Q2 的直接回答

**若拿不到实机也不编**：我这里拿到的是**发布包源码 + 官方文档 + 组合配置**，不是运行中的 dsh。据此可以确证的是"代码与配置层零纠缠"（`measured`）；"用户在 dsh 里开 plan 后团队面板/工具实际表现如何"没有实机观察，属 `inferred`：由"plan 不裁剪工具目录""team 工具只受 `team/mode` 控制"两条原文推出——**plan 打开不会改变 team 的行为**。

---

## 4. Q3：我们的 `PLAN_BLOCKED_TOOLS` 是谁引进的、照谁抄的

### 4.1 六件套的主体：mini 自定，且有 ADR 明确记录"这是偏离 dsh"

`git blame` 显示 41–43 行整行归 `dd45448`（2026-12-16，`vincento666`，导入根提交）；`git log --all -G'PLAN_BLOCKED_TOOLS'` 在该文件上**只命中根提交**——历史不可追（`measured`，见 §1.2）。但**意图是可追的**，因为 ADR-0041 的原文就是这件事的说明书：

> "DSH 的 plan mode 是**软引导**：只注入 `plan:policy` 提示，写不写由 sandbox 与 approval 各自判定，plan 状态不参与拦截。mini 选择相反：`plan/mode` 为 true 时，`write` / `edit` / `bash` / `subagent` 在派发前被拒，结果词 `DENIED_BY_PLAN`……Consequences：安全性强于 DSH，但这是一处**有意的偏离**，已写进 `docs/reference/plan-and-todo.md` 的边界" ——`docs/adr/0041-plan-mode-blocks-writes-before-dispatch.md:7-11`（`measured`）

配套：`docs/reference/plan-and-todo.md:53,98` 同口径，且**只列四件**（`write`/`edit`/`bash`/`subagent`）；`openspec/specs/assistant-tools/spec.md:36` 主规格也只列这四件。`memory` / `memory_write_topic` 是各自 change 追加的（`memory` 侧有独立 Requirement：`openspec/specs/memory/spec.md:130-150`）。

→ 定性：**自己加的（有意偏离），不是抄 dsh，也不是"从 dsh 的部分观察推的"**——dsh 侧根本不存在可被"部分观察"的拦截。

### 4.2 team 那两个名字：C-10 按 `subagent` 类比扩表

| 项 | 值 | 标注 |
| --- | --- | --- |
| 引入提交 | `f1fa88c`（2026-12-21，作者 `开发工程师 (agv2_dc7d3d02)`，`feat(team): C-10 1.1-4.3 成员创建、额度、存活与回收`） | `measured` |
| diff | `{"write","edit","bash","subagent","memory","memory_write_topic"}` → 追加 `"team_spawn","team_stop"`（`dispatch.py` 一行） | `measured` |
| 提交信息 | 结尾写"…**plan 拦截**与十键读面**不变**"——但 diff 恰恰改了 `PLAN_BLOCKED_TOOLS`：**提交信息与改动自相矛盾** | `measured` |
| 规格 | 主规格新增 Requirement「团队编排工具在计划模式被拒」+ 2 个 Scenario（`openspec/specs/assistant-tools/spec.md:194-205`） | `measured` |
| change 记录 | `agent-team-policy-and-roster`：proposal:29（"plan 模式硬拦 `team_*`（D7）"）、design:74/115-116、tasks 3.1（已勾） | `measured` |
| 人裁 | `docs/agent-team/03-decisions-and-risks.md:18` D7「`team_*` 与 `subagent` 一样被 `DENIED_BY_PLAN`」，状态写"讨论已收敛"；而 C-10 proposal:49 写"D3 / D7 **已拍板**（2026-12-20）"——**两处状态口径不一致** | `measured` |
| ADR | **无**。`03-decisions-and-risks.md:34` 记着"ADR-0041 | … | 拦截表补 `team_*`（D7）"是待办，但 ADR-0041 正文至今只写四件，且 frontmatter 仍是 `status: proposed` | `measured` |
| dsh 对照 | **无**。C-09 的一手复核（`docs/verification/agent-team-dsh-parity-review.md`）逐条核了 `send_message`/`interrupt_agent`/`wait_agent` 的一手出处，**全文没有一处 plan**；C-10 的 change 目录里也没有 `-dsh-review.md` | `measured` |

### 4.3 六件套里另外四个是什么、当初为什么没进

另外四个 = `send_message` / `list_agents` / `wait_agent` / `interrupt_agent`，由 **C-07**（`agent-team-messaging`）引入（`tools/team_messaging.py:296-360` 注册六个，前四个经 `with_team` 并入工具面）。

为什么只加两个：在 C-07 的全部记录里 `plan` 出现 **0 次**（`git grep -n plan 7b8e3eb -- openspec/changes/agent-team-messaging/` 无命中），C-10 扩表时只加了自己新产出的两个工具，**没有回头审 C-07 那四个**。这是 `inferred`（没有任何文档说明这个决定，只能由"无记录 + 时间顺序"推出），不是 measured。卡片 §1 第 4 条说"这四个没有任何 plan 判据"，与此一致（`measured`）。

---

## 5. Q4：当前 agent team 实现是否依托 plan 模式

**结论：零依托。** 三个方向都查了：

| 方向 | 结论 | 证据 | 标注 |
| --- | --- | --- | --- |
| C-10 的 `team_spawn`/`team_stop` 是否以 plan 为前提 | 否 | `grep plan` 在 `tools/team_messaging.py`、`tools/subagent.py`、`session/delegation.py`、`components.py` 全 0 命中 | `measured` |
| C-07 的消息通道是否以 plan 为前提 | 否 | 同上 + C-07 的 change 文档 0 处 plan | `measured` |
| BL-08 的回执是否以 plan 为前提 | 否 | BL-08 只在 `session/host.py` / `tools/subagent.py` 动，`team_messaging.py` 零改动；两份 README/规格无 plan | `measured` |
| plan 状态是否经 `SessionSettings` 传导给成员 | **否**：`SessionSettings` 里没有 plan 字段；`plan_active` 只由 `fold_plan_mode(prefix)` 从**本会话自己的日志**折出（`loop/turn_loop.py:434`，`events/fold.py:405-411`）；子会话/成员各自新开日志 | `measured` |
| 实测：成员自己的 plan 状态 | `False`（成员日志 `fold_plan_mode` = `False`，事件列表为空） | 本次实跑（`/tmp/measure_bl06.py`） | `measured` |

**反过来**：plan 也不会经 `SessionSettings` 传导——因为**根本不在设置对象里**。这意味着一个副作用值得记一笔：**进入 plan 模式前已存在的成员不受影响**，它们在计划期照常可写（成员用自己的 `plan_active=False` 上下文派发）。这是 `inferred`（机制明确，未端到端实跑"Lead 在 plan 期、成员写文件"）。它同时说明：**光拦 `send_message` 并不能堵住这个口子**——成员本来就在跑。

---

## 6. 三选一裁断

### 6.1 判据线：从"名字清单"改成"能力分类"

现行集合的内在矛盾（`measured`）：

- `team_spawn`（发车）拦，`send_message`（发车）不拦 → **绕行口**；
- `team_stop`（刹车）拦，`interrupt_agent`（刹车）不拦 → **同类不同判**；
- ADR-0041 列的判据是"写类工具 + 会继承工具表的 `subagent`"，`team_stop` 两个条件都不满足。

所以不是"加两个名字"的问题，是**判据本身没有把"刹车"这一类说出来**。

### 6.2 六件套建议判定（改口径版）

| 工具 | 现状 | 改口径后 | 理由 | 依据 |
| --- | --- | --- | --- | --- |
| `team_spawn` | 拦 | **拦** | 新建一个能写的工作者 = 计划期最直接的"动手" | 与 `subagent` 同理由（`assistant-tools/spec.md:36`"子会话会继承工具表"） |
| `send_message` | 放 | **拦** | 能让 idle 成员开新轮、让运行中成员改输入 → 指挥执行 | 实测 Inbox +1；`subagent-delegation/spec.md:253`"收到消息 SHALL 开新轮" |
| `interrupt_agent` | 放 | **放** | 只停不启；拦了计划期无法止损 | 实测 `OK`，无新执行 |
| `team_stop` | **拦** | **放**（放宽） | 同上；且它不写文件、不继承工具表，不符 ADR-0041 判据 | 零测试覆盖（§6.3） |
| `list_agents` | 放 | **放** | 只读 roster | 卡片 P6 同向 |
| `wait_agent` | 放 | **放** | 只等；拦了 Lead 读不到进展 | 卡片 P5 同向 |

### 6.3 影响面（全部实跑，内存改集合、不落盘）

跑法：`PYTHONPATH=/tmp NOPLAN_MODE=<模式> uv run --frozen pytest -q -p noplan tests/test_plan_mode.py tests/test_team_policy_roster.py`（插件在 `/tmp/noplan.py`，只在内存里改 `PLAN_BLOCKED_TOOLS`，仓库零改动）。

| 变体 | 结果 | 含义 |
| --- | --- | --- |
| 基线 | `42 passed` | 门禁基线 |
| 删 `team_spawn` | **`1 failed, 41 passed`**（`test_plan_mode_denies_team_spawn_without_a_child_log`：`assert 'OK' == 'DENIED_BY_PLAN'`） | **删它会红**，且只有这一条 + 1 个 Scenario 依赖它 |
| 删 `team_stop` | `42 passed` | **删它不红**，零判据依赖 |
| 加 `send_message` | `42 passed` | 现在**没有**任何判据依赖它 |
| 加 `interrupt_agent` | `42 passed` | 同上 |

**plan=ON 时六件套的实测结果**（`/tmp/measure_bl06.py`，真实 dispatch 链路）：

```
team_spawn       DENIED_BY_PLAN   inbox {} -> {}          新子会话=[]
team_stop        DENIED_BY_PLAN   inbox {} -> {}          新子会话=[]
send_message     OK               inbox {} -> {'s-builder': 1}       ← 卡片 §1.6 的 inferred 现在升为 measured
interrupt_agent  OK               inbox {'s-builder': 0} -> 同上
list_agents      OK
wait_agent       OK
成员自己的 plan_active(fold) = False
```

### 6.4 三个问句的直接回答

**（a）dsh 的 plan 与 team 无纠缠，那两个 team 工具是自创约束还是误抄？删掉会不会破坏既有判据？**

- **自创约束，不是误抄**：dsh 没有可被误抄的对象（plan 不拦任何工具）。它们是在 mini 自定的硬拦口径（ADR-0041）上按 `subagent` 类比扩表，有 spec、有 D7 裁决记录。
- **删 `team_spawn`**：会红 1 条测试 + 1 个 Scenario，且要重写主规格 Requirement → **破坏既有判据，不建议删**。
- **删 `team_stop`**：零测试依赖，但主规格 Requirement 里点名了它（`assistant-tools/spec.md:196`）→ **不红，但要改规格文本**（属于"放宽既有判据"，按仓库纪律要一次规格改动 + 判据更新，不是回滚）。

**（b）如果两者有纠缠，具体要对齐什么？**

dsh 侧**没有 team 面的 plan 纠缠**可对齐；唯一可对齐的是 **plan×subagent** 的两条（§3.2）：

| dsh 条目 | 我们 | 判定 |
| --- | --- | --- |
| fork 继承 plan 状态 | **不适用**：mini 按 ADR-0035 明确不做 fork | 无可对齐 |
| spawn 出的子代理从 inactive 起 | 成员日志各自 fold，实测 `False`（`turn_loop.py:434` 只折本会话日志） | **已等价**（`measured`） |
| 子代理不能开计划复核（没有问人通道） | 成员审批门 `UNAVAILABLE`、`present`/`ask_user` 不继承（`tools/subagent.py:213-215`） | **已等价**（`measured`） |

所以**不存在"逐条对齐 dsh 行为差异"这张表**；能列的只有 §3.3 那张"mini 比 dsh 更严"的偏离表，而那些偏离由 ADR-0041 授权，不属 BL-06 范围。

**（c）不做的影响面（有没有测试或规格依赖这个拦截）**

- **测试**：0 条依赖 `send_message` / `interrupt_agent` / `wait_agent` / `list_agents` 的 plan 行为；1 条依赖 `team_spawn`；0 条依赖 `team_stop`。
- **规格**：主规格 1 个 Requirement（`assistant-tools/spec.md:194`，含 2 个 Scenario）点名 `team_spawn` + `team_stop`；change 侧 proposal:29 / design:74,115 / tasks 3.1。
- **不做会留下的洞**：①`send_message` 仍是"计划期指挥别人动手"的绕行口（实测 Inbox +1、规格明说会开新轮）；②"六件套哪几个拦"继续没有规格，下一位 agent 会照抄这个不完整的集合；③ADR-0041 的拦截表与实现继续对不上（ADR 只写四件，实现是八件，`03-decisions-and-risks.md:34` 的待办挂着）。
- **不做不会坏任何东西**：门禁、真实端点、UAT 都不依赖这四件的 plan 行为。

### 6.5 改口径的代价与落地顺序（供人裁）

1. **规格**：`assistant-tools` 的那个 Requirement 从"team_spawn 与 team_stop 被拒"改写成三类判据表（发车/观察/刹车）+ 六个 Scenario（每行一条"plan 关时不拦"的反向判据）。
2. **代码**：`dispatch.py:40-43` 一行（+`send_message`，−`team_stop`）。
3. **ADR**：ADR-0041 现在只写四件、且 `status: proposed`。按 `domain-modeling` 的 ADR 判据，这一处"难回退 / 无上下文会困惑 / 真实取舍"三条都成立 → 要么把 0041 升为 `accepted` 并补齐"发车/观察/刹车"三类与 team 六件，要么新开一份 `superseded` 掉它。**建议补 0041**（它已经承担这条判据，再开一份会让"plan 拦什么"有两个真相源）。
4. **判据**：`tests/test_team_plan_gate.py` 六行表；变异三条（删 `send_message`→P3 红、加 `list_agents`→P6 红、`team_stop` 改回拦→新加的那条红）。

**不做**也可以是一个合法答案（若人裁"计划期团队面维持现状，先不碰"），但它必须同时接受：`send_message` 的绕行口留着、ADR-0041 与实现的差继续挂着、下一位 agent 没有判定表可抄。

---

## 7. 可复跑的证据命令

```bash
# dsh：plan 不拦任何工具（源码 + 文档）
curl -s https://registry.npmjs.org/@deepseek-ai/dsh-plan-mode/-/dsh-plan-mode-0.3.0-rc.2.tgz | tar xz -C /tmp/plan && sed -n '1,25p;310,430p' /tmp/plan/package/src/index.ts
curl -s https://raw.githubusercontent.com/deepseek-ai/deepseek-harness/fcc0ad46/docs/subsystems/plan.md | sed -n '5p'
curl -s https://raw.githubusercontent.com/deepseek-ai/deepseek-harness/fcc0ad46/packages/plan/plan-mode/README.md | sed -n '12p;32p;188,189p'

# dsh：plan 与 team 同组合、互不引用
curl -s https://registry.npmjs.org/@deepseek-ai/dsh-base/-/dsh-base-0.3.0-rc.2.tgz | tar xz -C /tmp/base && sed -n '355,412p' /tmp/base/package/cordis.patch.yml
for p in dsh-tool-agent-team dsh-agent-team dsh-tool-subagent-control dsh-tool-subagent; do
  curl -s "https://registry.npmjs.org/@deepseek-ai/$p/-/$p-0.3.0-rc.2.tgz" | tar xz -C /tmp/$p
  grep -c "planMode" /tmp/$p/package/lib/index.js || true   # 期望 0
done

# 我们：引入提交与规格
git show f1fa88c -- src/mini_harness/tools/dispatch.py
git blame -L 40,43 src/mini_harness/tools/dispatch.py
sed -n '194,205p' openspec/specs/assistant-tools/spec.md

# 我们：判据依赖面（内存改集合，不动仓库）
PYTHONPATH=/tmp NOPLAN_MODE=drop_team_spawn uv run --frozen pytest -q -p noplan tests/test_plan_mode.py tests/test_team_policy_roster.py
PYTHONPATH=/tmp NOPLAN_MODE=drop_team_stop  uv run --frozen pytest -q -p noplan tests/test_plan_mode.py tests/test_team_policy_roster.py
```

---

## 8. 标注汇总与未取证

| 结论 | 标注 |
| --- | --- |
| dsh plan 不拦任何工具、只加 `exit_plan_mode` | `measured`（源码 + 文档 + 组合配置） |
| dsh 无"工具名白名单"也无"读写属性"判定 | `measured`（管线/核心循环 `planMode` 引用数 0） |
| dsh 的 team 层对 plan 零引用，plan 层对 team 零引用 | `measured`（grep 全 0） |
| dsh 里 plan 不改变 team 行为 | `measured`（结构）+ `inferred`（无实机观察，由"不裁剪工具目录""team 只认 team/mode"推出） |
| dsh 里 fork 继承 plan、spawn 从 inactive 起、子代理不能开复核 | `measured`（README 原文）；机制解释 `inferred` |
| 六件套主体是 mini 有意偏离 dsh | `measured`（ADR-0041 原文） |
| `team_*` 两个名字由 `f1fa88c` 引入，提交信息与改动矛盾 | `measured` |
| C-07 那四个当初没进集合，是因为 C-10 没回看 | `inferred`（无文档） |
| `send_message` 在 plan 期可投递并让成员开新轮 | **`measured`**（本次实跑 + 规格原文） |
| plan 期指挥成员动手 = 绕行口（端到端后果） | `inferred`（未跑"Lead 在 plan、成员写文件"整链） |
| 删 `team_spawn` 红 1 条、删 `team_stop` 不红 | `measured`（实跑） |
| 成员不继承 plan 状态 | `measured`（fold=False + 无 `SessionSettings` 字段） |

**未取证**：dsh 桌面端实机（plan 开时团队面板是否可见、是否置灰）；dsh 0.2.x 的 `spawn_teammate` 命名在 0.3.0 是否已完全退役（只核到 0.2.2-rc.1 的 README 与 0.3.0 的 `subagent` 口径）；我们的 `send_message` 端到端"成员按消息写入工作区"没有真实端点跑过。

---

## 附注（与本卡无关，未处理）

`src/mini_harness/tools/dispatch.py:244-249` 有一段**重复的 `if tool_name == "read": return result`**（同一文件里出现两次，第 247-249 行是死代码）。属"只记账不动手"的范围，留给对应里程碑，不在本报告结论内。
