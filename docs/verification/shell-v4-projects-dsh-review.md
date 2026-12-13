# shell-v4-projects 契约与对齐复核（apply 前）

**日期**：2026-12-13 ｜ **依据**：`docs/process/devops-loop.md` §0.4（六项检查 + DSH 十项）、`docs/reference/dsh-alignment-checklist.md`
**评审人**：独立子代理（与撰写者不共享上下文），只读；未修改 proposal / design / spec / tasks，未提交 git。

简称：P=proposal、D=design、S=delta spec（`openspec/changes/shell-v4-projects/specs/web-shell/spec.md`）、T=tasks、VC=verification-contract、M=主规格 `openspec/specs/web-shell/spec.md`、PRD=`docs/prd-web-shell.md`、UAT=`docs/verification/shell-v4-projects-uat.md`。

## 0. 评审范围与基线事实（先核）

| 事实 | 证据 |
|---|---|
| change 结构合法 | `openspec validate shell-v4-projects --strict` → `is valid` |
| 分支叠在 V3 上 | 当前分支 `change/shell-v4-projects`；V3 tip `70f9e71` **不在** `main`；`git diff --stat main...HEAD` = 35 文件 / +2204 −109（全是 V3 的壳代码，与本 change 无关） |
| 提案的规格输入未落盘 | `git status`：` M docs/prd-web-shell.md`（§4.7 未提交）、`?? openspec/changes/shell-v4-projects/`（整个 change 未跟踪） |
| 一手资料不可复核 | 工作区无 `re/`（只有 `docs/dsh-reference/` 索引），P:29-34 / D:106-119 的 DSH 结论无 URL / commit / 原句 |

**结论：GAPS**（blocker 7 / major 13 / minor 9）。按 §0.4，GAPS 先改契约与形状，不进 apply。

## 1. 必须在 apply 前修（blocker）

| # | 位置 | 问题 → 修法 |
|---|---|---|
| B1 | S:87-88、UAT:11（U3） | 判据要求「项目默认 `preset=标准`、`provider=mock`、`fixture=a.json`」且 U3 要「项目默认值设为标准 + mock fixture」，但 `ProjectDefaults`（D:13-24、S:55、PRD:365-370）**没有 `fixture` 字段** → 该 Scenario 与本 change 的数据形状互斥，实现必红。修法：`ProjectDefaults` 增 `fixture?`/`append_system_prompt?`，或把 Scenario 改成只用已有字段 |
| B2 | VC:32（行为 10）、T:34（6.2） | 「既有 vitest 与 E2E 仍绿」与代码事实冲突：主按钮改语义后，`e2e/sessions.spec.ts:112/139/161` 与 `e2e/s3-view.spec.ts:98` 仍靠 `new-session-open` → `new-session-panel`；`e2e/sessions.spec.ts:72-76` 依赖 `session-group[data-workspace]`。T 里没有任何 task 覆盖这三个文件的迁移 → 计划不可执行。修法：加 task 明列改哪些文件；或保留 `new-session-open` 打开面板的入口与 `data-workspace` 属性 |
| B3 | D:75、S:81 vs M:27 | 零项目时「自定义」面板**无入口**：D:75 说入口是项目组头菜单或主按钮旁下拉，零项目时组头不存在、主按钮打开的是建项目面板（S:81）→ 主规格「新建任务面板 SHALL 把请求体字段原样暴露」在零项目下失效；且面板预填来源未定义（现为 `settings.profiles[0]`，见 B2 的既有测试）。修法：写清零项目时的面板入口与预填来源（建议保留 settings 回退） |
| B4 | D:46 vs D:57、T:1.3、VC:38 | `createBodyFor(project, capabilities): CreateSessionBody` 与「在返回值旁边给出不可用原因」互斥——返回形状没定义。修法：定 `{ body: CreateSessionBody; fallbackReason: string \| null }` 并写进 S |
| B5 | D:69、D:34-39、S:55 | `unavailableReason` **无处存放**：`ProjectState` 只有 `version/projects/order/defaultProjectId`，D:69 要求「仅内存态、不写盘」而 D:75 又要求侧栏与面板都显示。塞进 `Project` 会被 `saveProjects` 写盘（违反「不写盘」）。修法：显式加 store 切片 `projectErrors: Record<projectId, string>`（非持久化） |
| B6 | D:69 vs `stores/app.ts:52-55、408` | 「`createError` 的 `INVALID_ARGUMENT` 时置 `unavailableReason`」不可实现：`createSession` 已把错误收敛成字符串（`messageOf` → `"CODE: detail"`），错误码丢失。修法：`createSession` 返回 `{ok, code}`，或 `createSessionInProject` 直连 `requestCreateSession`（stores→runtime 合法，见 `runtime/controller.ts:37-42`） |
| B7 | P:3、T:1–7 | 分支与范围基线未定：V3 未归档、未合 `main`（`70f9e71` 不在 `main`），且 PRD §4.7 与整个 change 目录都未提交 → apply 后第二道门禁的 `git diff main...HEAD` 会把 V3 算成本 change 的改动，归档时的合并范围不明（命中 AGENTS「⑧ 工作区脏 / 未归档 change」停点）。修法：等 V3 归档合入后 rebase；或在 P 明写「本 change 的 diff 基线是 `70f9e71`」并先把 PRD + change 提交落盘 |

## 2. 必须在 apply 前修（major，改形状/规格/判据）

| # | 位置 | 问题 → 修法 |
|---|---|---|
| M1 | S:61-62 vs D:42、D:76 | `upsertProject` 语义两读：「只更新用户改动过的字段」（S）vs「只更新其余字段」（D，即整条覆盖）。建项目面板只有 `path/title/preset/profile`（D:76），按覆盖会把已有 `max_steps` 等清空。修法：定合并语义（缺省键保留）并写示例 |
| M2 | S:7（末句）、S:39 vs S:81 | 「回落原因显示在面板上」与零表单路径互斥：零表单新建不打开面板，用户看不到原因。修法：指定呈现位（侧栏项目行/组头徽标/顶部状态条） |
| M3 | D:75 vs `tests/components/Settings.test.tsx:101-111` | 面板从「settings 预填」改为「项目预填」，既有断言（provider/model/base_url/api_key_env/workspace/window/preset）会红，T:27 只写「改 NewSessionPanel.test.tsx」（该文件不存在，见 m4），未覆盖 Settings.test.tsx。修法：明确「无项目→settings 预填」或把该文件列入 task |
| M4 | D:69 vs M:189 | 主规格「`stores` MUST NOT 承载投影或业务规则」：把「错误归类→标项目不可用」放 store 属业务规则。修法：分类落 `core/projects.ts` 纯函数，store 只转发（不建议为此 MODIFY M:189） |
| M5 | D:74 vs M:189 | 主规格同条禁 components「做去重/分页」，「显示更多（limit+=5 组件本地 state）」落在组件。修法：在 S/D 写明「列表切片 ≠ durable 投影分页」并给理由，或把切片函数放 core |
| M6 | D:46-47 vs ARCHITECTURE.md:8、M:189 | `core/projects.ts` 的签名要用 `CreateSessionBody` / `SessionEntry`（`runtime/types.ts:30-55`），而依赖方向是 `components→stores→runtime→core` → core 反向 import runtime；`shell-gates.sh:28-42` **没有这条规则**，违反不会被门禁抓到。修法：core 自带类型，或显式声明 type-only import 并补门禁/记 ADR |
| M7 | VC:39（判据 2） | 判据不可达：`tests/components/SessionSidebar.test.tsx:38/51/56` 只渲染 `<SessionSidebar />`，不含 composer，断言 `document.activeElement` 无意义；且焦点机制未写（`Composer.tsx:87-95` 只在有草稿时 focus）。修法：移到 App 级测试或 E2E，并在 D 写焦点触发方式 |
| M8 | VC:41（判据 4） | 「`SessionSidebar.test.tsx`：重挂载后顺序与默认项目一致」近乎恒真：prefs 只在 store 模块初始化时读一次（同 `stores/app.ts:277` 的 `settings: loadSettings()`），组件重挂载不重读 `localStorage`。修法：`vi.resetModules()` 重建 store，或交给 E2E 刷新（T:6.1 已覆盖） |
| M9 | VC:46（判据 9） | 不可证伪：行为 9（改项目默认模型不影响旧会话）对应的判据是「`createBodyFor` 是纯函数（同输入恒等）」+「无任何写入已有会话路径」——前者对任何确定性函数恒真，后者无观测手段。修法：断言 `updateProject` 后打开旧会话不产生 `POST`、会话头模型不变 |
| M10 | P:29-34、D:106-119、PRD:355 | 不合引用纪律：只有包名（`ui-workspace`、`agent-default-model`、`ui-permission-presets`），**无 URL / commit / 关键原句**；checklist:67 与 §0.4 ⑥ 要求「指到一手实现的赋值点」，指不到要明写「无对照」。修法：补出处三件套，或把该行改标「无对照（PRD 转述）」 |
| M11 | D:110、D:111、D:117 | checklist:69 要求 `simplified` 写代价与触发条件、`deferred` 写触发条件；D 的三项 simplified 只有第 2 项写了代价，全部缺触发条件。修法：逐项补（例：无 Last updated → 触发条件=宿主提供 `last_updated`） |
| M12 | S:11-14（取代 M:29-32） | MODIFIED 丢掉主规格 Scenario 独有的断言「已结束会话仍可见且状态点为 ended」：新 Scenario 只写「三个组都显示对应会话的状态点」，没有 ended 会话的 WHEN/THEN。修法：新 Scenario 加一个 ended 会话 |
| M13 | PRD:363 vs D:41、S:55 | PRD 写「工作区**绝对**路径」，S/D 只写 `trim` + 去尾斜杠；相对值会被宿主按**宿主进程 cwd** 解析（`session/assembly.py:196-198` `os.path.abspath`），与用户意图不一致。修法：S 要求以 `/` 开头的绝对路径（不合法就拒绝并提示），或明写回落语义 |

## 3. 可留到 apply 中修（minor）

| # | 位置 | 问题 → 修法 |
|---|---|---|
| m1 | D:84 | 计数错：主规格共 39 条 requirement（`grep -c '^### Requirement:'`），MODIFIED 1 条 → 38 条不动，不是 37 |
| m2 | P:7 | 与代码不符：面板已从 settings 预填（`NewSessionPanel.tsx:41-56`），摩擦不是「手填十来个字段」而是「十来个字段始终暴露在表单里」 |
| m3 | P:9 | 把「规格是唯一真相」挂在「不变量 A」名下；A 是日志唯一真源，不是规格纪律 → 改为流程依据 |
| m4 | T:27（5.1） | 「改 `NewSessionPanel.test.tsx`」——该文件不存在（`tests/components/` 无此文件），应为「新增」；现存预填断言在 `Settings.test.tsx:101-111` |
| m5 | D:113（十项 #4） | 「项目零日志、零事件」在 S 无对应条款 → 补一句或删 |
| m6 | D:27、D:10 | `id` 生成来源未定（core 禁随机/时间）→ 写明由 store 生成 uuid 并在测试里注入 |
| m7 | D:47 vs `SessionSidebar.tsx:51` | `groupSessions` 未说谁过滤 `depth > 0`；S:5 仍保留该 MUST → 写明唯一落点（现组件） |
| m8 | UAT:11、UAT:13 | U3 的 fixture 依赖随 B1 同步改；U4 只验坏 JSON，未验 `version !== 1` 与越界 preset（S:71-72 包含） |
| m9 | VC:19 vs D:74 | 「用户需在项目设置里修正预设」但项目菜单只有改名/设默认/移除（D:74），PRD:391 有「改默认值」→ 补入口或改代价文案 |

## 4. 六项检查（§0.4）

| 项 | 结论 | 依据 |
|---|---|---|
| ① 可追溯 | gap | 目标→行为 1–10 基本成对；行为 10 与代码冲突（B2）、行为 9 无有效判据（M9）、行为 2 判据落错文件（M7）、行为 4 判据近乎恒真（M8） |
| ② 可证伪 | gap | M9 恒真；M8 恒真；M7 不可达；B1 的期望体不可产生 |
| ③ 坏法覆盖 | 部分 | 15 条坏法覆盖了请求体/分组/移除/持久化/回落；**缺**「子会话进左栏」（S:5 的 MUST，无坏法无判据）、「刷新失败清空列表」（S:5）、「默认值回溯旧会话」（M9 只写在文字里）。T:41 要求每个变异改变可观察行为，这三条目前无杀手 |
| ④ 范围 | PASS | VC:67-69「不做」明确；P:21-27「明确不做」与 PRD:402-408 一致；未混入实现细节（判据里点文件名属 seam 映射，可接受） |
| ⑤ 可读 | PASS | 目标一句可被非实现者读懂（VC:7） |
| ⑥ 对齐 | gap | 同名机制（workspace 域 / agent-default-model / permission presets / Show more）**没有指到一手赋值点**，无 URL/commit/原句（M10），且本机无 `re/` 可复核；simplified/deferred 缺触发条件（M11） |

## 5. DSH 十项（逐项结论）

| # | 项 | 本 change 的结论 | 复核判定 |
|---|---|---|---|
| 1 | 形状 | simplified | **不完整**：缺 `fixture`（B1）、缺 `unavailableReason` 位（B5）、`createBodyFor` 返回形状未定（B4）、`upsertProject` 合并语义未定（M1）。「仅命名差异」（Workspace/project）已写清，可 |
| 2 | 机制 | simplified | **不成立**：持久化位置（localStorage）与「只作用于未来会话」可对齐；但错误归类路径不可实现（B6）、焦点机制缺失（M7）、depth 过滤落点缺失（m7） |
| 3 | 语义 | aligned | 部分成立：「未选工作区不能建会话」→「无项目先建项目」是等价表达；但「同路径复用」的复用语义没定（M1），故只能算 simplified |
| 4 | 不变量 | aligned | 成立但有缺口：项目零日志/零事件未进 S（m5）；A 未被放宽（项目状态不进日志）。见 §6 |
| 5 | 面 | aligned | 成立：默认值只在新建时读，M:27 与 S:74-77 一致（「默认值不回溯」Scenario S:74-77） |
| 6 | 失败与降级 | aligned | 成立：坏存储→空集合、写失败静默（`prefs.ts:38-44、154-160` 同风格）；但回落原因的呈现位缺失（M2） |
| 7 | 组合与扩展 | deferred | **不合格**：无触发条件（M11） |
| 8 | 资源与约束 | simplified | 部分成立：5 条 + Show more 与 PRD:350 一致，但出处只到 PRD 转述（M10），缺触发条件（M11）；「显示更多」与 M:189 的冲突未处理（M5） |
| 9 | 信任与授权 | aligned | **成立**：宿主在远程模式强制固定工作区（`cli/host.py:581-583`），loopback 下本就接受请求体任意路径（`NewSessionPanel.tsx:161-166` 已是自由输入），故未新增越权面；「完全访问」仍受 capabilities 双开（`NewSessionPanel.tsx:59-61`）。但绝对路径要求缺失（M13） |
| 10 | 回放与确定性 | aligned | 成立：`order` 壳侧显式存储、读取时修复、无时间/随机参与分组；`id` 来源待写（m6） |

## 6. 不变量 A–F 核查

| 不变量 | 判定 | 证据 / 缺口 |
|---|---|---|
| A 日志唯一真源 | 未放宽 | 项目状态只在 `shell:projects:1`，不进日志、不产生事件；缺口：S 未写这一条（m5），P:9 把 A 当「规格唯一真相」用（m3） |
| B 工具是能力契约，失败也是结果 | 未放宽 | 失败仍是结果（`createError` + 项目不可用标记），但错误码在 store 边界丢失（B6）、`INVALID_ARGUMENT` 呈现位未定（M2） |
| C 回合主循环显式 | 不涉及 | 零 `src/` 改动（D:5、P:27） |
| D 窗口预算与 `CONTEXT_WINDOW_EXCEEDED` | 未放宽 | 项目 `window/reserve` 只是透传给 `POST /sessions` 的同一个字段，宿主仍判定 |
| E 围栏双轴 + 工作区边界 + 写前必读 CAS | 未放宽 | 双轴映射沿用 `PRESET_AXES`（`NewSessionPanel.tsx:7-11` → 移入 core），capabilities 双开保留；工作区边界仍由宿主判定（`cli/host.py:581-583`）。**前端能否绕过工作区边界？** 不能新增绕过：现存面板已能自由填 `workspace`（`NewSessionPanel.tsx:161-166`），本 change 只是把同一值持久化成项目。但两处语义需要写清：① 只接受绝对路径（M13）；②「一次配置、长期复用的任意目录」是行为变化，应在 S/ADR 记一句（当前只写在 D:100-102 的代价里） |
| F 全程可观测 | 未放宽 | 项目状态零日志符合预期；可观测缺口=不可用原因没有固定呈现位（M2） |

## 7. delta ↔ 主规格「会话列表、新建与关闭」逐条对照

| 主规格条款（M:27） | delta 处置 | 判定 |
|---|---|---|
| 按 `workspace` 分组 | 改按项目分组 | 有意变更，与 P:8、PRD:200 一致 |
| 组内 `created_at` 倒序 | S:5 保留 | 保留 |
| 每项 `title` + 状态点 | S:5 保留 | 保留 |
| `depth > 0` 子会话不入左栏 | S:5 保留 | 保留（落点待写，m7；无判据，③） |
| 定期刷新 ≤10 秒、失败不清空 | S:5 保留 | 保留（沿用既有行为，本 change 不新增判据，可接受） |
| 面板原样暴露全部字段 | 改为「自定义」面板覆盖全部字段 | 条款保留，但入口在零项目下缺失（B3） |
| 空字段交宿主默认 | S:7 保留 | 保留 |
| 预设双轴 + capabilities 禁用 + 不靠 400 | S:7 保留并加回落 | 保留 |
| 关闭二次确认、只写 `session/end`、仍可见 ended | S:9 保留 | 保留 |
| 关闭后选中回空态 | S:9 保留 | 保留 |
| （Scenario）已结束会话仍可见且状态点 ended | 无对应新 Scenario | **丢失**（M12） |

结论：没有出现「delta 删掉主规格仍有效条款」的硬冲突，唯一真丢的是 M12 的 ended Scenario；10 秒刷新、子会话不入左栏、关闭走 `session/end` 三条都在 S:5/S:9 保留。

## 8. 与现状代码的事实核对

| 描述 | 事实 | 判定 |
|---|---|---|
| P:7「NewSessionPanel 裸暴露全部字段、每次手填十来个字段」 | 面板字段齐全，但已从 `settings.profiles[0]` / `settings.defaults` 预填（`NewSessionPanel.tsx:41-56`），且 `base_url`/`api_key_env`/`proxy`/`max_steps`/`window`/`reserve`/`append_system_prompt` 已在 `<details>` 内（`:169-180`） | 部分不符（m2）；「收进高级」的现状比 P:16 描述的更接近目标 |
| D:5「core 不碰 DOM、stores 不碰 localStorage、components 不碰 fetch/定时器」 | `shell-gates.sh:28-42` 逐条落实；但**无 core 不得 import runtime 的规则** | 缺一条（M6） |
| D:74「替换 `groupByWorkspace`」 | 现组件 `SessionSidebar.tsx:14-32`，组顺序按组内最新会话时间，组内倒序 | 与 D:58「与现有同口径」一致 |
| D:69「复用既有 `createSession`」 | `createSession` 捕获异常后只留字符串（`app.ts:397-410`） | 不可行（B6） |
| D:3 `createdAt` 由调用方注入、core 不取时钟 | 与 `core` 禁 `setTimeout`/`Date` 的纪律一致；`id` 生成未写（m6） | 可行，需补一行 |
| S:5 保留 `session-group` 等锚点（VC:32 行为 10） | 锚点仍在（`SessionSidebar.tsx:94`），但 `data-workspace` 属性被 E2E 依赖（`e2e/sessions.spec.ts:72-76`），VC 未列 | 漏项（B2） |

## 9. 人裁项

1. **分支基线（B7）**：等 V3 归档合入 `main` 后 rebase，还是在 P 里固定「diff 基线 = `70f9e71`」并把 PRD §4.7 + change 目录提交落盘？后者会让第二道门禁与归档范围长期依赖一条叠层分支。
2. **零项目时的「自定义」入口（B3 / M3）**：保留主按钮 + 兼容入口让面板始终可达（并保留 settings 预填），还是接受「必须先建项目」并改 M:27 的措辞？两种读法都需要人定。
3. **stores 边界（M4 / M5）**：把「错误归类」与「列表切片」下沉 core，还是 MODIFY M:189 的措辞？若后者，属「放宽既有规格条款」，须人裁。
4. **DSH 出处（M10）**：补 URL + commit + 原句，还是把涉及「每组 5 条 / Show more / realpath / defaultWorkspaceId」的结论降级为「无对照（PRD 转述）」？本机没有 `re/`，复核者无法替撰写者补证。
5. **项目级 `fixture` / `append_system_prompt`（B1）**：进 `ProjectDefaults`（扩大项目面），还是仅留在「自定义」面板（Scenario 与 UAT 需改）？

---

复核者：独立子代理（非撰写者上下文）　2026-12-13　只读评审；未修改 change 文件，未 git 提交。

## 10. 撰写者处置（2026-12-13，复核后第一轮修订）

| 项 | 处置 |
|---|---|
| B1 | `ProjectDefaults` 增 `fixture` 与 `append_system_prompt`；PRD §4.7 形状、spec Scenario、UAT U3 同步 |
| B2 | 主按钮**保持**打开 `new-session-open` 面板（锚点不变）；新增 task 6.2 迁移 `e2e/sessions.spec.ts` 与 `e2e/s3-view.spec.ts`；`data-workspace` 保留（值 = 项目 path / 未空串） |
| B3 | 零项目时面板内联「先建项目」区块；面板预填顺序定为「项目默认值 → `Settings` 回退」；删掉「面板降级为自定义」的入口歧义 |
| B4 | `planSessionBody` 返回 `SessionBodyPlan{ body, fallbackReason }`，写进 design §2 与 spec |
| B5 | 新增**非持久化** store 切片 `projectErrors: Record<string,string>`；`ProjectState` 形状不变 |
| B6 | `createSessionInProject` 直连 `runtime/requestCreateSession`，错误码经 `core/classifyCreateError` 归类 |
| B7 | P 明写「diff 基线 = `70f9e71`」；分支叠在 V3 上，V3 归档后 rebase/一并归档（人裁项 1 保留） |
| M1 | `upsertProject` 定为**按键合并**，加 Scenario「同路径复用且不清空未出现的键」 |
| M2 | 回落原因呈现位 = 项目组头角标（`title` 全文）+ 面板顶部 |
| M3 | `Settings.test.tsx` 列入 task 5.2 迁移 |
| M4 | 错误归类下沉 `core/classifyCreateError`，store 只转发 |
| M5 | 切片函数 `core/sliceGroup`，并在 design §5 说明「列表切片 ≠ durable 投影分页」 |
| M6 | `core/projects.ts` 自带类型；task 6.3 增门禁规则「core 禁止 import runtime/stores/components」 |
| M7 | 焦点断言移到 E2E；新增 `focusComposerNonce` 机制（task 5.4） |
| M8 | 判据改为 `vi.resetModules()` 重建 store，刷新路径交 E2E |
| M9 | 判据改为「`updateProject` 后 `fetch` 未调用 + 旧会话仍显示原模型」 |
| M10 | design §9 补 DSH/Codex/WorkBuddy/TRAE 的 URL 与 `master@bb6cdc3`；本机无 `re/` 已在文首声明 |
| M11 | simplified/deferred 逐项补触发条件 |
| M12 | 补回「已结束会话仍可见且状态点 ended」Scenario |
| M13 | `path` 要求绝对路径（以 `/` 开头），相对路径拒绝并提示，spec/design/VC 同步 |
| m1–m9 | 38 条不动、P:7 措辞按代码事实重写、A 引用改流程依据、`NewSessionPanel.test.tsx` 改为新增、补「项目零日志」条款、`id` 由 store 注入、`depth` 过滤落点写明、U4 补坏版本与越界 preset、项目菜单补「改默认值」 |

**仍未闭环（待人裁）**：① 分支基线（等 V3 合入后 rebase vs 长期叠层）；② 零项目时是否保留面板入口（已选保留，若人裁「必须先建项目」则需改主规格措辞）；③ 是否 MODIFY 主规格「stores 不承载业务规则」（本轮已用下沉 core 规避，无需改）；④ DSH 出处已补 URL，但无 `re/` 副本可逐句核；⑤ 项目级 `fixture`/`append_system_prompt` 已纳入（拟支持 mock 与追加提示）。

## 11. 2026-12-13 口径变更

本节只追加命名与语义变更，**不改写前 10 节的评审内容与结论**（原评审针对 `shell-v4-projects` 的定稿）。

| 项 | 变更 |
|---|---|
| 实体命名 | 「项目」→「分组」（mini 不是编码助手）：`Project` / `ProjectState` / `projectState` / `defaultProjectId` → `Group` / `GroupState` / `groupState` / `defaultGroupId`；`projectErrors` → `groupErrors`；`project-new-session-<id>` → `group-new-session-<id>`；`core/projects.ts` → `core/groups.ts`；`shell:projects:1` → `shell:groups:1`；change id `shell-v4-projects` → `shell-v4-groups`，UAT 文件同步改名 |
| 删「用户级」分组 | 不再有「用户级」内置分组，`userLevelSessionIds` 及其全部判据删除；用户级配置仍然存在，但只是**全局默认**（`Settings`：`profiles` + `defaults`），不占侧栏分组位、没有「＋」 |
| 「默认」分组 | 原「未分组」改名「默认」，仍是派生视图（`workspace` 不匹配任何分组 `path` 的会话归它）：恒排最后、无「＋」与菜单，不进 `GroupState` |
| 顶栏新建 | 侧栏最上方「新建会话」（`new-session-open`）零表单新建：**未选中分组时落「默认」**（请求体不带 `workspace`），选中分组时落该分组；全字段覆盖入口改为旁边「自定义…」（`new-session-custom`）打开既有面板 |
| 默认值解析 | 顺序为「分组 `defaults` → 全局默认 `Settings` → 宿主默认」，分组删键回落全局默认；UAT 场次改为 U1–U7（含 U7 顶栏落点场次） |

**对 §10 处置表的影响**：B5（`projectErrors` 非持久化）→ 现为 `groupErrors`，语义与判据不变；B7（分支基线）→ 不变（仍为 `70f9e71`），只是 change 名与 UAT 路径改为 `shell-v4-groups`；M1（按键合并）、M2（回落原因挂组头）、M3（`Settings.test.tsx` 迁移）→ 条文不变，措辞里的「项目」一律改「分组」。§9 的 5 个人裁项中，第 2 项（零项目时的面板入口）被本次口径部分覆盖：面板仍保留（改由「自定义…」进入），顶栏按钮改为零表单新建。

## 12. 2026-12-13 口径变更（分组→工作区）

本节只追加命名与语义变更，**不改写前 11 节的评审内容与结论**（原评审针对 `shell-v4-projects` 的定稿，§11 记录「项目→分组」）。

| 项 | 变更 |
|---|---|
| 实体命名 | 「分组」→「工作区」（对齐 DSH 的 workspace）：`Group` / `GroupState` / `groupState` / `groupErrors` / `defaultGroupId` → `Workspace` / `WorkspaceState` / `workspaceState` / `workspaceErrors` / `lastSelectedWorkspaceId`；`group-new-session-<id>` → `new-session-in-<id>`；`core/groups.ts` → `core/workspaces.ts`；`shell:groups:1` → `shell:workspaces:1`；change id `shell-v4-groups` → `shell-v4-workspaces`，UAT 文件同步改名。`upsertGroup` / `removeGroup` / `groupForSession` → `upsertWorkspace` / `removeWorkspace` / `workspaceForSession`；`groupSessions` 函数名保留，返回值改称「工作区组」。 |
| 「默认」组 → 「未分组」 | 派生视图语义不变（会话的 `workspace` 字段不匹配任何工作区 `path` 即归它、恒排最后、不进状态），但**没有任何按钮**：删掉原来的「＋」（`default-new-session`）与菜单；点组头 = 取消选中工作区。 |
| 选中态 | 由「仅内存、刷新回 `defaultGroupId`」改为**持久化**：`lastSelectedWorkspaceId` 与工作区清单同一份状态，点选组头 / 组头「＋」/ 菜单「设为默认工作区」都写它，点「未分组」组头删键。 |
| 顶部「新会话」 | 落点从「当前选中 / 默认」改为「**最后一次选中的工作区**；从未选中或没有自建工作区时落「未分组」」；落「未分组」时请求体仍 MUST NOT 带 `workspace`。 |
| 组头 | 不可折叠（无 chevron、无 collapse 状态）；组头 = 文件夹图标 + 标题（空取路径末段）+ hover 出「＋」与「…」；图标按钮复用 `IconButton`（`aria-label` + `title`）。 |

**对前 11 节结论的影响**：§1 的 blocker（B1–B7）与 §2 的 major（M1–M13）处置**全部保留**，只做名词替换——B5 的 `projectErrors` / `groupErrors` → `workspaceErrors`（仍非持久化，「未分组」用键 `"ungrouped"`）；B6 直连 `requestCreateSession` 不变；M1 按键合并改为 `upsertWorkspace`；M2 回落原因仍挂工作区组头 + 面板顶部；M3 `Settings.test.tsx` 迁移不变；M4 `core/classifyCreateError` 不变；M5 `core/sliceGroup` 不变；M6 `core/workspaces.ts` 自带类型 + task 6.3 门禁不变；M7 `focusComposerNonce` 不变；M8 判据改为「`vi.resetModules()` 重建 store 后与 `lastSelectedWorkspaceId` 一致」；M9–M13 条文不变。§9 人裁项 2（零工作区时的面板入口）仍按已选「保留面板，经『自定义…』进入」；本次新增的人裁项是：组头不可折叠、「未分组」零按钮、选中态持久化。
