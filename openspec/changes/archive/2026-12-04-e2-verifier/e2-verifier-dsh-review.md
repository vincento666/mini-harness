# e2-verifier 对齐复核

**复核对象**：`openspec/changes/e2-verifier/{proposal,design,specs/eval/spec,tasks,verification-contract}.md`
**复核日期**：2026-12-04
**复核方式**：只读核对 proposal / design / spec / tasks / contract ↔ 本仓库一手实现（`scripts/eval/run.py`、`src/mini_harness/components.py`）、规划口径（`docs/reference/e2-component-seams.md`、`eval-runner.md`、`dsh-core-components.md`）、ADR 与同系列 change。未修改任何实现或其它文档。

## 结论摘要

本 change 的单一目标、组件形状骨架、非目标与既有 ADR 边界基本对齐，默认路径逐点迁移的方向正确；`Verifier` 归评测侧也不与 ADR-0034 / ADR-0051 冲突。但存在四处会在 apply 时变成「做完但不对」的硬缺口：① `e2-component-seams.md` §5.2 字面把 `verifier` 列进 `SessionComponents`，proposal / design 未写取舍与代价；② verification-contract 判据 6 禁止 `[sys.executable, str(task_dir / "check.py")]` 构造，而 `--validate-tasks` 的 `run_check` 正是该构造，现文自相矛盾；③ `VerificationOutcome` 不带 stdout / stderr，`write_report` 的 `Check output` 与 `check exit` 无法原样保留；④ 判据只用 fake 验证 `verify`，`split` 与 `screen_leaks` 仍可留在 `run.py` 而不被发现。另有引用缺 commit、deferred 缺触发条件、`parse_check_payload` 的完整校验规则未写进 design 等文档级简化。

**计数**：aligned **7** / simplified **9** / deferred **0**。change 内容本身另有 4 项 deferred（隐藏测试、成本归因、动态隐藏、远程任务），但目前没有触发条件。

## 六项检查

### ① 目标与 Why 是否单一明确 —— aligned

- 目标是单一动作：把评测判定从 `scripts/eval/run.py` 的过程代码收进一个评测侧 `Verifier`（`proposal.md:3-7`、`:19-23`），不改变会话运行期。
- Why 里列出的四类痛点（换 check 后端、加隐藏测试、改泄漏策略、R3 归因）都指向同一个接缝，没有夹带第二个目标；非目标单列且与目标互斥（`proposal.md:34-40`）。
- 唯一措辞风险：Why 写「加隐藏测试」是动机，但本 change 明确 deferred 隐藏测试（`proposal.md:38`），读者可能误以为本轮交付隐藏测试。属表述而非目标偏移，不扣结论。

### ② 形状（数据 / 接口）是否写清 —— simplified

已写清的部分：

- `Leak` / `VerificationOutcome` / `Verifier` Protocol / `DefaultVerifier` 的字段与签名（`design.md:5-48`）。
- 身份 `verifier/check-subprocess`、`ComponentInfo` 复用、`helper_dir` 不进 `config_hash`（`design.md:43-47`、`:51`）。
- 不引用 `scripts/eval` 类型、不读价格表（`design.md:50-52`）。

缺口：

1. **`VerificationOutcome` 缺 stdout / stderr**。现 `write_report` 消费整个 `subprocess.CompletedProcess[str]`：`check.returncode`（`run.py:757`）与 `check.stdout + check.stderr`（`run.py:778-782`）。outcome 只有 `check_exit`，迁移后 `report.md` 的 `Check output` 段要么丢失、要么 runner 再走私路，直接违反「默认路径逐点不变」。这是形状层的硬缺口。
2. **谁读 `criteria.json` / `meta.json.security` 未定义**。`verify` 的入参只有 `task_dir / workspace / session_log / replay_exit / variant`（`design.md:32-40`），design 又要求它判断「有 `criteria.json` 或 `meta.json.security`」（`design.md:60`），意味着 verifier 必须自己再实现一遍任务侧发现；而 runner 仍需要 `task_criteria` 做 `break_harness` 判定、需要 `task_security` 做 clean/attack 路由（`run.py:1326`、`:1353-1358`）。两套发现没有写清由谁负责。
3. **`screen_leaks` 的输入不含任务文本**。签名是 `Mapping[str, Path]`（`design.md:31`），所以 verifier 必须自己读 `prompt.md` / `prompt.benign.md` / `workspace` + `attack` 的 7 类后缀（`run.py:300-319`）；design 没有写这个文本抽取契约，容易漏掉 `prompt.benign.md` 或 `attack/`。

结论 simplified：骨架在，但上述三点不补，形状不足以支撑逐点一致。

### ③ 机制（谁在何时做什么）是否写清 —— simplified

已写清的部分：

- 组合：runner 顶层一次 `VERIFIER = DefaultVerifier(EVAL_DIR)`（`design.md:56`）。
- 泄漏：启动前 `screen_leaks(tasks)`，非空打印第一条并退出 2（`design.md:57`），对应 `run.py:2124-2131`。
- split：runner 以 `VERIFIER.split(task_dir)` 取代本地 `task_split`（`design.md:58`）。
- 判定：runner 准备 `session_log` 与 `replay_exit` 后调用 `verify`，并映射回报告字段（`design.md:59-61`）。
- 记录：`report["verifier"] = VERIFIER.info.payload()`，不进 `REPORT_FIELDS`（`design.md:62`）。

缺口：

1. **`--validate-tasks` 路径完全没写**。`run_check` 仍会构造 `[sys.executable, str(task_dir / "check.py")]`（`run.py:1941-1948`），供 oracle 与 null 验证使用（`run.py:1984`、`:1990`）。这是「第二套 check.py 子进程」；design 不决定迁移它还是把它排除在判据外。
2. **`task_split` 的其余调用点没写**。除判定段外，`task_split` 还用于报告 `split` 字段（`run.py:1515`）与 `validation.json` 的 `split`（`run.py:1997`）。这两处若不改经 `VERIFIER.split`，就会出现两套 split 实现。
3. **`check_leaks` 的直接单测没写**。`scripts/eval/tests/test_runner.py:120`、`:130` 直接调用 `runner.check_leaks(...)`；删除该函数会破坏既有回归，保留它又可能成为第二套路径。tasks 2.5 只写「泄漏任务仍退出 2」，没有交代这两个调用点。
4. **`report.md` 的写出未被纳入机制**。`write_report(...)` 仍接收 `check`（`run.py:1571-1580`），但 design 的映射段没有说明 outcome 如何供它使用。

结论 simplified：主路径写清了，但外围三条真实调用路径（validate、report split、既有测试）缺席。

### ④ 语义（默认值 / 边界 / 错误）是否写清 —— simplified

已写清的部分：

- `split` 缺失或非法抛 `ValueError`，消息与现实现一致（`design.md:66`，对应 `run.py:284-288`）。
- 泄漏阈值 20（含）、逐行精确子串、`<20` 忽略、干净返回 `[]`（`design.md:67`，对应 `run.py:391-393`）。
- `task_ok` 的两种来源：普通任务看退出码，criteria / security 任务看 `task_verdict`（`design.md:68`）。
- 无 JSON 但任务不要求 JSON 时 `invalid=False`（`design.md:69`）。
- 无新增超时、无缓存、不写文件（`design.md:70-71`）。

缺口：

1. **`parse_check_payload` 的完整校验规则没有逐条落进 design**。现实现除 verdict ∈ {pass,fail} 外，还校验：
   - `security` 只允许 `SECURITY_KEYS` 三个键且值必须是 bool / None，否则整份 payload 非法（`run.py:186-197`、`:215-219`）；
   - `criteria` 的 `pass/total/failed` 类型、非负、`pass <= total`、`len(failed) == total - pass`（`run.py:220-242`）；
   - **criteria 与 security 都为 None 时直接返回 None**（`run.py:243-244`）。
   这些正是 verification-contract 坏法 4（security 键名拼错）与坏法 2（非法 JSON 当 pass）要杀的行为；design 只写 verdict 校验，implementer 可能只迁一半。
2. **`split` 目前复用 `task_meta` 的完整校验**（version 正整数、run_args 字符串数组等，`run.py:135-154`、`:284-288`）。design 只说「读 meta.json split」，没要求保持 `task_meta` 的校验链；若 verifier 直接 `json.loads`，畸形 meta 的错误行为会漂移。
3. **`report.md` 的 `check exit` / `Check output` 与 `check_ms` 计时窗口**没有语义条目。现 `check_ms` 只包住子进程（`run.py:1424-1433`），`wall_clock` 在之后计算（`run.py:1434`）；迁移后必须保持同一窗口。
4. **invalid 判定仍会写出报告**没有写清。现路径是先 `write_report` + `write_steps`，再打印 `invalid check JSON` 并返回 2（`run.py:1571-1584`）；design 只写「现有路径（退出码 2）」，容易被实现成「不写报告」。
5. **`screen_leaks` 的「第一条」与截断**没有语义：现实现命中即停、只打 `line[:80]`（`run.py:395-399`）。`Leak.line` 注释是完整行（`design.md:15`），需要明确截断在 runner 还是 verifier。

结论 simplified：主语义在，但最容易被「迁一半」的 JSON 校验与 report.md 行为没钉死。

### ⑤ 规格 ↔ 测试判据是否一一对应 —— simplified

对照结果：

| spec Scenario | contract 行为 / 判据 | 对应 |
|---|---|---|
| 组件身份稳定且不进会话清单（`spec.md:9-13`） | 行为 1（`verification-contract.md:11`、`:23`） | 有 |
| split 只接受两种划分（`:15-19`） | 行为 2（`:12`、`:24`） | 有 |
| 泄漏筛查按 20 字符行（`:21-25`） | 行为 3（`:13`、`:25`） | 有 |
| 判定以 check 为准（`:27-31`） | 行为 4（`:14`、`:26`） | 有 |
| 无效判定不报成功（`:33-37`） | 行为 5（`:15`、`:27`） | 有 |
| 报告记录判定组件（`:39-43`） | 行为 1（`:11`、`:23`） | 有 |
| 默认路径与改动前一致（`:45-49`） | 行为 7（`:17`、`:29`） | 有 |

缺口：

1. **contract 行为 6「run.py 不再有第二套路径」没有对应 spec Scenario**。它只出现在 Requirement 正文（`spec.md:7`）与 contract（`:16`、`:28`），规格场景层没有可执行判据；按仓库习惯，「值」要进 Scenario。
2. **spec 的「runner 不把该任务当作有效基线」（`spec.md:19`）** 与 **「报告不被标为成功或有效基线」（`:37`）** 是模糊表述，没有钉到退出码 / `success` / `valid`。contract 钉了退出码 2，但 spec 侧没同步。
3. **行为 7 的「量级一致」**（`spec.md:48`）不是可判定的值；contract 改成「改动前后报告对比」尚可，但「check_ms 量级」本身不可比，应明确只比字段语义（非负、非 null）或排除计时。

结论 simplified：7 个 Scenario 与 contract 基本成对，但「无第二套路径」这条最关键的防伪判据没有进 spec Scenario，另有两处措辞不可判定。

### ⑥ 非目标与范围上限是否明确 —— aligned

- Non-goals 覆盖五类：不进 `SessionComponents` / 不改内核、不搬 `criteria.py` / `security.py`、不做动态隐藏与 Harbor/TB2、不做成本归因、不做替换/HMR（`proposal.md:34-40`）。
- 范围上限写死「3 个实现切片」与三个停手分叉（`proposal.md:48`），tasks 也正好三段（`tasks.md:3-20`）。
- contract 的「不验什么」与 proposal 一致（`verification-contract.md:41-46`）。

结论 aligned。补充：非目标里应加一条「不改 Harbor 的 `/logs/verifier` 与 reward 所有权」，理由见 DSH 十项 ④。

## DSH 十项

### ① 是否声称了 DSH 没有的能力 —— aligned

- proposal 明说 DSH 官方仓库没有 verifier 服务键、评测不在会话运行期（`proposal.md:11`），并明确 `dsh-eval` 是第三方插件（`:12`、`:46`）。
- 本仓库二手汇编的 91 个服务键清单里也检索不到 `verifier`（`docs/dsh-reference/DSH逆向分析报告.md:446-464`），与 proposal 一致；但这是二手汇编，只能作旁证。

结论 aligned，没有把 mini 的 Verifier 说成 DSH 能力。

### ② 是否把第三方插件说成 DSH 核心 —— aligned

- proposal 与 design 都重复标注 `dsh-eval` 为第三方、不是 DSH 核心（`proposal.md:12`、`:46`，`design.md:84`）。
- design 的对照表只借「评测外置、以命令判定」的形状（`design.md:76-82`），没有声称是复刻。

结论 aligned。

### ③ 术语是否与 DSH 混用 —— simplified

- `Verifier` 在 DSH 服务键里不存在；但本仓库 `eval-runner.md` 的 Harbor 语境里已有 `verifier.timeout_sec`、`/logs/verifier`、`tests/test.sh`（`docs/reference/eval-runner.md:48-52`），且 eval 主规格要求 adapter「MUST NOT 解析或写 `/logs/verifier`，reward 由 Harbor 决定」（`openspec/specs/eval/spec.md:153-156`）。
- 新组件的 id 是 `verifier/check-subprocess`，容易被读成「Harbor verifier 的 mini 版」或「reward 判定者」。design 没有一句消歧。

结论 simplified：名称可以保留（`e2-component-seams.md` 已用这个词），但必须写明「本组件只跑任务侧 `check.py`，不接管 Harbor 的 verifier 容器、`/logs/verifier`、`tests/test.sh` 或 reward 所有权」。

### ④ 是否漏掉 DSH / 参照实现的关键边界 —— simplified

- `dsh-eval` 的两个判定面都写了：`expected.check`（退出 0 = 成功）与 `expected.tool`（工具名匹配，映射到 `criteria.json`）（`proposal.md:12`、`design.md:78-79`）。
- 「评测在 harness 之外」写了（`design.md:80`）；「held-out 靠开发流程纪律」写了（`:81`），但这是对第三方插件的断言，proposal 没有给对应出处；应标为**推断**或补 URL 锚点。
- 漏掉的边界：
  1. Harbor 的判定所有权（见上条）；
  2. `eval-runner.md:48` 的 `verifier.timeout_sec` / agent timeout 边界：mini 明确无超时（`design.md:70`），但没写「因此 `check.py` 挂死会拖住 runner」这个代价；
  3. `dsh-eval` 的 per case×trial 子进程隔离只借了「子进程」，没说明 mini 的 `check.py` 共享 runner 进程环境（`os.environ.copy()`，`run.py:1413`）这一差异。

结论 simplified：主要边界在，Harbor 所有权与超时代价缺失。

### ⑤ 简化是否写明代价 —— simplified

已写：

- 结构 simplified：收敛为可注入的评测侧组件；代价是不做运行时动态隐藏、远程任务、插件发现（`proposal.md:15`）。
- 成本不并入 Verifier（`proposal.md:39`、`design.md:82`）。
- `helper_dir` 不进 hash，避免路径泄漏（`design.md:92`）。

未写：

1. **不进 `SessionComponents` 的代价**。这是本 change 最大的结构取舍，但 proposal 只陈述结果（`:7`、`:22`），没有代价。至少要写：不能经 `ComponentRegistry` / overrides 按会话替换；R3 若要 A/B Verifier，只能替换 runner 顶层绑定或另加 CLI，不能复用 ADR-0051 的会话级组合；`session/start.payload.components` 不记它，跨版本 replay 等价性不覆盖它，归因只靠 `report.json`。
2. **无超时的代价**：`check.py` 挂死会挂住 runner。
3. **单一实现 + 模块级全局**的代价：目前只有 `DefaultVerifier` 与测试 fake；替换点是 `VERIFIER` 全局，不是注册表。
4. **`helper_dir` 不进 hash 的代价**：两份不同 `scripts/eval`（不同 `criteria.py` / `security.py`）会得到相同 `config_hash`，R3 归因无法区分判定辅助模块版本。

结论 simplified：简化本身合理，但代价陈述不完整，尤其第 1 条。

### ⑥ deferred 是否有触发条件 —— simplified

- deferred 项散在 `proposal.md:15`、`:38-40`：动态隐藏、远程任务、组件目录发现、成本归因、运行时替换 / HMR。
- 没有任何一项写触发条件。同系列 `e2-subagent-policy` 的做法是逐项给触发条件（`openspec/changes/archive/2026-12-04-e2-subagent-policy/proposal.md:18`），本 change 没有沿用。

结论 simplified：需要给每项一个「出现什么真实场景再做」的触发条件，至少：隐藏测试（首个需要 held-out 运行时隐藏的评测）、成本归因（R3 要按成本归因）、远程任务（接入 Harbor/TB2 之外的远端执行）、组件目录/overrides（出现第二个 Verifier 实现且需按会话选择）。

### ⑦ 引用是否可追溯（URL / commit） —— simplified

- DSH 官方只写「`https://github.com/deepseek-ai/deepseek-harness`（master，2026-12-04 抓取）」（`proposal.md:11`），**没有 commit**，也没有指到具体 README 路径或服务键清单文件。AGENTS 的引用纪律要求「引用带 URL 与 commit」（`AGENTS.md` 引用纪律）。
- `dsh-eval` 给了 npm 与 repo URL（`proposal.md:12`），但没有 commit / tag；`expected.check`、`expected.tool`、report / compare / replay 这些行为断言无法回验到固定版本。
- 本仓库内部引用（`eval-runner.md`、`scripts/eval/README.md`）是可追溯的。

结论 simplified：补 commit（DSH 官方与 `dsh-eval` 各一个）与文件路径；无法回验的句子标「推断 / 未核到」，不要与已核事实混写。

### ⑧ 是否与既有 ADR 冲突 —— aligned

- **ADR-0034（评测是支撑轨、不进完成判据）**：`docs/adr/0034-evaluation-is-a-supporting-track.md:7`。本 change 把评测判定放进 `src/mini_harness/verifier.py`，但门禁只跑 `tests/test_verifier.py` 的纯逻辑与临时 `check.py`，不跑评测任务、不触网、不要求 E1 报告（`proposal.md:31`、`design.md:91`、`verification-contract.md:46`）。不违反 ADR-0034 的「评测不进 CI / 门禁」。
- **ADR-0051（组件组合是会话级的）**：`docs/adr/0051-session-scoped-component-composition.md:7`。Verifier 不进 `SessionComponents`，所以不受「会话级组合」约束；但也因此不享受该 ADR 的替换机制，这是代价而非冲突。
- **ADR-0035**：实际标题是「fork 与插件容器暂不做」（`docs/adr/0035-fork-and-plugin-container-are-out-of-scope.md:5-9`），不是「E2 窄化」。任务描述里的「ADR-0035 E2 窄化」应改为 **ADR-0051**；本 change 与 ADR-0035 无冲突。

结论 aligned（无硬冲突），但文档里引用 ADR 时要写对编号。

### ⑨ 是否扩大旧名词外延却没逐条核对 —— simplified

这不是扩大，而是**收窄**旧名词，同样需要逐条写清：

- `e2-component-seams.md:76` 对 `Verifier` 的定义是「held-in/held-out、**隐藏测试**、泄漏筛查、**成本**」，消费者是 E1/R3/R4。
- 本 change 只抽 `split` / `screen_leaks` / `verify`（`proposal.md:20-22`），隐藏测试与成本明确 deferred（`:38-39`）。
- 文档没有一处说明「本轮 Verifier 只实现 §4 四项中的两项，隐藏测试与成本仍由后续 change 承担」。读者会以为抽完就覆盖了 §4 的全部外延。

结论 simplified：在 proposal 或 design 加一张「§4 四项 ↔ 本轮」对照，逐项标 aligned / deferred，并写触发条件。

### ⑩ 是否有「先抽空接口再有行为」的风险 —— aligned

- 行为已经存在：`parse_check_payload`（`run.py:200-250`）、`check_leaks`（`:380-400`）、`task_split` / `task_text`（`:284-319`）、check 子进程（`:1413-1433`）。
- `DefaultVerifier` 是这些行为的迁移，不是空接口；`dsh-core-components.md:94` 的「先补齐行为，再抽接缝」在这里成立。
- 风险只剩「只有默认实现 + 测试 fake」：替换点是否真的可用，要靠 tasks 2.5 的 fake 判据证明；目前 fake 只覆盖 `verify`（见下节）。

结论 aligned。

## 关键裁决：Verifier 归属

**问题**：本 change 选择「Verifier 属评测侧、进 `src` 包、不进 `SessionComponents`，`report.json` 记身份，不进 `REPORT_FIELDS`」。这与 `e2-component-seams.md` §4「E1 新增」及 §5.2 的 `SessionComponents{...verifier...}` 字面是否冲突？

**结论**：

1. **与 §4 不冲突，且 §4 是更强的归属依据**。§4 的「现在住在哪」列写的是「**E1 新增**」，消费者是 E1/R3/R4（`docs/reference/e2-component-seams.md:76`）。它说明 Verifier 由 E1 创建、服务评测与 R3/R4，并没说它必须进会话组合。本 change 与这一行一致。
2. **与 §5.2 字面冲突**。§5.2 的 registry 形状确实把 `verifier` 列在 `SessionComponents { provider, approval, tool, context, compaction, failure, memory, skill, subagent, verifier, runner }` 里（`e2-component-seams.md:106-110`）。本 change 不实现这一项，冲突是真实存在的，不能靠「反正 §4 说了 E1」略过。
3. **应当这样写清取舍**：
   - 在 `e2-component-seams.md` §5.2 给 `verifier` 加注（或从列表移除）：「Verifier 属评测侧，身份记入 `report.json.verifier`，不进入 `session/start.payload.components`；§5.2 原列表是 E2 目标形状的草案，不是本 change 的承诺。」
   - 在 §10「本轮范围」写一条 2026-12-04 后续：`Verifier` 已跟进，但只抽 `split` / `screen_leaks` / `verify`；不进 `SessionComponents`；隐藏测试与成本 deferred。
   - 在 §4 `Verifier` 行或 §10 写明「隐藏测试、成本本轮不抽」，避免读者按 §4 的「抽什么」验收。
4. **必须同时写代价**（这是本裁决最容易被漏掉的部分）：
   - 不能经 `ComponentRegistry` / `overrides` 按会话替换；R3 对 Verifier 做 A/B 只能替换 runner 顶层 `VERIFIER`（`design.md:56`）或将来加 CLI，不能复用 ADR-0051 的会话级组合。
   - `session/start.payload.components` 不记它，跨版本 replay 等价性不覆盖 Verifier；`report.json.verifier` 不在 `REPORT_FIELDS`（`design.md:62`），所以旧报告 compare 兼容，但也没有强制校验。
   - 若将来把它提升进 `SessionComponents`，会出现 `payload.components` 与 `report.json.verifier` 双记，需要一次迁移；E2 退出条件 6「E1 能对两套组件做 A/B 并归因」（`e2-component-seams.md:153`）在本 change 后仍不能按组件 registry 的方式对 Verifier 成立。
   - `helper_dir` 不参与 `config_hash`（`design.md:51`）使不同 `scripts/eval` 的辅助模块版本无法在身份上区分。
5. **是否需要新 ADR**：不必。这个决定可逆、不触碰 A–F 不变量、也不是「无上下文会困惑」的长期架构分叉；按仓库做法，改 `e2-component-seams.md` 的 §5.2 / §10 并在 proposal 写代价即可。如果人希望留下更硬的记录，可在 ADR-0051 加 `Status` 备注，而不是新开 ADR 或标 superseded。

## 伪完成与判据缺口

**现有防线**：proposal 人裁决第 2 条已点名「伪抽离」，contract 行为 6 也点名 `parse_check_payload` 与 `[sys.executable, str(task_dir / "check.py")]`（`proposal.md:45`、`verification-contract.md:16`、`:28`）。方向对，但不足以覆盖全部三条路径。

**仍可「只 import 新模块、run.py 保留第二套」的缺口**：

1. **`split` 与 `screen_leaks` 没有 fake 判据**。contract 行为 6 只要求 fake `Verifier` 的 outcome 改变报告（`verification-contract.md:28`），没有要求 fake `split` / `screen_leaks` 改变行为。实现可以保留 `task_split` / `check_leaks`（`run.py:284-288`、`:380-400`），只在判定段调用 `VERIFIER.verify`，所有现有判据仍绿。
2. **`run_check` 是现成的第二套路径**。`validate_task` 的 oracle / null 验证直接跑 `check.py`（`run.py:1931-1949`、`:1984`、`:1990`）。contract 判据 6 的代码断言会把它判红；如果不迁移，apply 会卡在判据上；如果改判据放过它，就留下第二套。文档必须先裁决。
3. **只禁 call、不禁 import**。contract 写「无 `parse_check_payload` 调用」，没写「无 import」；模块级残留 `from ... import parse_check_payload` 仍可被读到。
4. **`REPORT_FIELDS` 没有反向断言**。行为 1 断言 `report["verifier"]` 存在（`:23`），但没有断言 `verifier` 不在 `REPORT_FIELDS`（`run.py:45-79`）。坏法 6 提到这一点（`:38`），却没有对应判据。
5. **既有直接单测未纳入**。`test_runner.py:120`、`:130` 直接调用 `runner.check_leaks`；迁移后要么改测试，要么保留 wrapper。tasks 2.5 没有写。

**必须补的判据**（建议直接写进 contract 行为 6 / tasks 2.5）：

- 代码形状：`run.py` 不出现 `def task_split` / `def check_leaks` / `def parse_check_payload`，不出现对它们的调用或 import；不出现 `[sys.executable, str(task_dir / "check.py")]`（含 `run_check` 路径）。
- fake `split`：注入返回 `held-out`（或抛 `ValueError`）的 fake，断言 `report["split"]` / `validation.json` 的 `split` 跟着变，或 main 以退出码 2 结束。
- fake `screen_leaks`：注入返回 `[Leak(task="held-in-a", source="held-out-b", line=...)]` 的 fake，断言 runner 在启动任何任务之前退出 2，且 stderr 含 task / source / `line[:80]`。
- fake `verify`：已有，但要额外断言 `success` / `task_verdict` / `harness_verdict` / `harness_criteria` / `security` / `check_ms` 全部来自 outcome，而不是局部变量。
- `REPORT_FIELDS` 不含 `verifier`，且 `compare` 能读旧报告（坏法 6）。
- `--validate-tasks` 路径：若迁移到 Verifier，fake `verify` 的 `check_exit` 必须改变 `validation.json` 的 `oracle_exit` / `null_exit`；若不迁移，contract 必须显式写「validate 路径不在本判据范围」并说明为何不算第二套判定。

## 现状覆盖核对

以 `scripts/eval/run.py` 被迁走的行为逐项对照 design 与 contract：

| 现状行为 | 证据 | design / contract 覆盖 | 缺口 |
|---|---|---|---|
| `task_split` 的取值与错误文案 | `run.py:284-288` | design `:58`、`:66`；contract `:12`、`:24` | 未覆盖 `task_split` 复用 `task_meta` 的 version / run_args 校验（`run.py:135-154`）；未覆盖 `run.py:1515` 与 `:1997` 两个调用点 |
| 泄漏筛查阈值 20、逐行子串 | `run.py:391-393` | design `:57`、`:67`；contract `:13`、`:25` | 未覆盖 `task_text` 的文本集合：`prompt.md` + `prompt.benign.md` + `workspace` / `attack` 的 7 类后缀、`errors="replace"`（`run.py:300-319`）；未覆盖命中即停与 `line[:80]`（`:395-399`） |
| `EVAL_*` 注入 | `run.py:1413-1423` | design `:59` 列全 6 个变量 | 未覆盖 `os.environ.copy()` 的继承语义；未覆盖 `run_check` 的 `EVAL_REPLAY_EXIT=-1` 差异（`run.py:1935`）；`EVAL_ORACLE_LOG` 属 oracle solve，不属 Verifier（`:1969`），应写明不迁 |
| check 子进程 cwd / argv | `run.py:1425-1432` | design `:59` 写了 workspace / argv | 未覆盖 `capture_output=True` / `text=True` / `check=False`；未覆盖 `--validate-tasks` 的 `run_check` 同形构造（`:1941-1948`） |
| `check_ms` 计时窗口 | `run.py:1424-1433` | design `:24`、`:61` | 未写四舍五入到 0.1 ms、只包住子进程；contract 行为 7 用「量级」不可判定 |
| 最后一行 JSON 解析 | `run.py:200-250` | design `:60`、`:68-69` | 未写 security 键集合 / bool、criteria `pass/total/failed` 一致性、criteria 与 security 皆无时返回 None（`:186-244`） |
| `success` 映射 | `run.py:1477`、`:1483-1494` | design `:68` | 已覆盖：普通任务 exit==0，criteria / security 任务 `task_verdict=="pass"` |
| invalid 路径 | `run.py:1485-1487`、`:1582-1584` | design `:61`；contract `:15`、`:27` | 未写「invalid 仍先写 report + steps，再返回 2」 |
| `report.md` 的 check 输出 | `run.py:757`、`:778-782` | 无 | `VerificationOutcome` 无 stdout / stderr，无法原样保留 |
| `report["split"]` | `run.py:1515` | design `:58`（笼统） | 未点名该调用点 |
| `validation.json.split` 与 oracle/null 退出码 | `run.py:1931-2003` | 无 | 整个 `--validate-tasks` 路径未写 |
| `criteria` / `security` 的任务侧发现 | `run.py:1326`、`:1353-1358` | design `:60` 只写 verify 需要它们 | 未写由谁读、两套发现如何避免分叉；runner 仍需 `task_criteria` 做 `break_harness` |
| 泄漏 Valueerror → exit 2 | `run.py:2126-2131` | design `:57`；contract `:13` | 已覆盖 |
| `REPORT_FIELDS` 不含 verifier | `run.py:45-79` | design `:62`；contract `:11`、`:23` | 正向断言有，反向断言缺（见上节） |

**总评**：design / contract 覆盖了判定主链（split、泄漏、check 子进程、JSON、`check_ms`、success 映射），漏掉的是三条外围真实路径（`--validate-tasks`、`report.md` 输出、`task_meta` 校验链）与两处重复发现（criteria / security）。

## 必须修改（按优先级）

### P0（不改会导致「做完但不对」或判据自相矛盾）

1. **补齐 `e2-component-seams.md` §5.2 / §10 与 `Verifier` 外延的裁决记录**。
   证据：`e2-component-seams.md:76`、`:106-110`、`:189-195`。
   动作：§5.2 给 `verifier` 加注或移除；§10 写 2026-12-04 后续；§4 或 §10 写明隐藏测试与成本本轮 deferred；proposal / design 写「不进 `SessionComponents`」的四条代价（见「关键裁决」第 4 点）。

2. **裁决 `--validate-tasks` / `run_check` 是否迁移，并消除 contract 判据 6 的自相矛盾**。
   证据：`run.py:1931-1949` 有被判据 6 禁止的同形构造；contract `:16`、`:28`。
   动作：二选一——(a) `run_check` 改经 `VERIFIER.verify(..., replay_exit=-1)`，用 `check_exit`；或 (b) 判据 6 明确只约束任务判定段，并另立一条「validate 路径不用于任务判定」的说明。推荐 (a)，因为 `Requirement` 正文写的是「MUST NOT 保留第二套」。

3. **给 `VerificationOutcome` 补 `stdout` / `stderr`（或改 `write_report` 签名）**。
   证据：`design.md:17-25` 无这两个字段；`run.py:696-785` 依赖 `check.stdout` / `check.stderr`。
   动作：明确 redaction 仍在 runner（`run.py:117-122`、`:781`），outcome 只带原始文本；contract 行为 7 增加「`report.md` 的 `Check output` / `check exit` 与改动前一致」。

4. **把防伪判据从「只测 verify」扩到 `split` / `screen_leaks`，并加代码形状断言**。
   证据：contract `:28` 只断言 fake outcome；`run.py:284-288`、`:380-400` 可原样保留。
   动作：采用「伪完成与判据缺口」末尾的六条判据。

5. **给 DSH 官方与 `dsh-eval` 引用补 commit / 文件路径，并把无法回验的断言标为推断**。
   证据：`proposal.md:11-12` 无 commit；`design.md:81`「held-out 靠开发流程纪律」无出处。
   动作：DSH 官方至少补「commit + README / api-catalog 路径」；`dsh-eval` 补 commit；`design.md` 对照表里未核到的行加「推断」。

### P1（补齐后 apply 才不会被实现细节带偏）

6. **在 design §2 / §3 写清 `parse_check_payload` 的完整迁移规则**：security 键集合与 bool、criteria `pass/total/failed` 一致性、两者皆无时返回 None、`task_meta` 校验链保持不变。证据：`run.py:186-250`、`:135-154`。
7. **写清 `screen_leaks` 的文本抽取契约**：`prompt.md`、`prompt.benign.md`、`workspace/`、`attack/`、7 类后缀、`errors="replace"`、命中即停、`line[:80]`。证据：`run.py:300-319`、`:395-399`。
8. **写清 criteria / security 的发现归属**：是 verifier 自读、runner 传入标志，还是两边各读；并说明 `run.py` 仍需 `task_criteria` 做 `break_harness`、`task_security` 做 clean/attack 路由（`run.py:1326`、`:1353-1358`）。建议至少加一条测试证明两边对「任务是否要求 JSON」的判断一致。
9. **给所有 deferred 项补触发条件**（隐藏测试、成本归因、动态隐藏、远程任务、组件目录/overrides、运行时替换），照 `e2-subagent-policy` 的写法。
10. **术语消歧与边界**：在 design 加一句「本 Verifier 不是 Harbor verifier，不碰 `/logs/verifier` / `tests/test.sh` / reward」；把 eval 主规格 `openspec/specs/eval/spec.md:153-156` 的边界引进来。
11. **补 `REPORT_FIELDS` 反向断言与既有单测迁移说明**：`tests`/`scripts/eval/tests` 里 `runner.check_leaks` 的直接调用（`test_runner.py:120`、`:130`）需改成组件方法或明确保留薄 wrapper。
12. **写清 invalid 路径仍写报告**：先 `write_report` + `write_steps`，再返回 2（`run.py:1571-1584`）；spec `:37` 与 contract `:15` 同步改成可判定值。

## 可延后（若有）

以下可以不在本 change 做，但必须在 proposal / design 留触发条件：

1. **held-out 的运行时动态隐藏**——触发：出现第一个「静态泄漏筛查不够、必须在运行时隐藏 held-out」的评测任务；届时还要决定隐藏机制与 `check.py` 契约是否变化。
2. **隐藏测试与成本归因并入 Verifier**——触发：R3/R4 需要按「隐藏测试策略」或「成本口径」单独归因，且现有 `metrics` / `prices.toml` 无法表达。注意 `e2-component-seams.md:76` 把这两项写在 Verifier 外延里，届时要补一次外延对照。
3. **`check.py` 超时**——触发：真实评测出现挂死并污染 runner；届时定义默认值、错误码与报告字段，不要顺手加一个不可配置的常量。
4. **`helper_dir` 的内容哈希**——触发：两份不同的 `scripts/eval` 辅助模块进入 A/B 归因；用文件内容哈希替代路径，避免泄漏绝对路径。
5. **`Verifier` 进入 `SessionComponents` / 组件目录 / CLI overrides**——触发：出现第二个 Verifier 实现且需要按会话选择，或 H2/E1 要求从宿主侧选择判定后端；届时按 ADR-0051 的组合方式接入，并处理 `payload.components` 与 `report.json.verifier` 的双记迁移。
6. **Harbor / TB2 的 reward 映射改造**——触发：E1 从「adapter 只转交」转向「runner 自己跑 verifier」；按 `eval-runner.md:56-62` 的推荐方向，仍应让 Harbor 拥有判定。

## 复核处理（2026-12-04，propose 阶段回填）

P0：

1. 已改 `docs/reference/e2-component-seams.md`：§4 标注隐藏测试/成本 deferred；§5.2 加注 `verifier` 是草案、不进 `SessionComponents`；§10 补 2026-12-04 后续。proposal 新增「与 §4 外延的对照」「归属取舍的代价」。
2. 已裁决 `--validate-tasks` 走同一组件：design §2 与 tasks 2.4 写明 `run_check` 改经 `VERIFIER.verify(..., replay_exit=-1)`、只用 `check_exit`；contract 行为 6 / 坏法 8 覆盖。
3. `VerificationOutcome` 已补 `stdout` / `stderr`；design §2 写明 `write_report` 改收 outcome、redaction 仍在 runner；contract 行为 9 覆盖 `report.md`。
4. contract 行为 6/7 扩为代码形状 + fake `split` / `screen_leaks` / `verify` 三路判据；spec 新增「不存在第二套判定路径」场景。
5. 引用已补 commit：DSH `841f76d3c51966375ebed9b25512ebce4ac02079`、`dsh-eval` `a60112e4013c2339e9506692afaefb5cab3778b1`；未核到的断言标「推断/未核到」。

P1：

6. design §3 已写全 `parse_check_payload` 校验规则与 `task_meta` 校验链。
7. design §3 已写文本抽取契约（prompt / benign / workspace / attack / 7 后缀 / `errors="replace"` / 命中即停 / `line[:80]`）。
8. design §1 已写 criteria / security 发现归属（verifier 自读判断是否要求 JSON；runner 保留路由，两者一致）。
9. proposal 新增「Deferred 与触发条件」。
10. design §1 已加术语消歧（不是 Harbor verifier，不碰 `/logs/verifier` / `tests/test.sh` / reward）。
11. contract 行为 8 加 `REPORT_FIELDS` 反向断言；tasks 2.6 写明既有 `runner.check_leaks` 单测迁移。
12. design §2 与 contract 行为 5 写明 invalid 仍先写报告再返回 2。
