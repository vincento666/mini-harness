# shell-s3-finish — 契约与对齐复核

- 复核对象：`openspec/changes/shell-s3-finish/`（proposal / design / tasks / verification-contract / specs/web-shell/spec.md）
- 基准：分支 `change/shell-s3-finish`，HEAD `2b76157`；独立复核代理，非实现者
- 方法：delta ↔ PRD `docs/prd-web-shell.md`（F11/F12/F13/F16、§9 S3、R2）↔ `src/mini_harness` 实际 payload ↔ 已归档主规格 `openspec/specs/web-shell/spec.md` 与 `shell/src` 现状 ↔ npm 一手包文档
- 结论只用 `aligned / simplified / deferred / unverified`；blocking 必须给出文件与条款

## 一、六项结论

| # | 检查 | 结论 | 关键证据 |
|---|---|---|---|
| 1 | 规格 ↔ PRD | **FAIL** | S3 范围（F11/F12/F13/F16/R2/暗色）与 §9 一致；但 F13 缺 PRD 点名的角色着色流（见 B4），F12 流速简化与 PRD P0 冲突且未裁（见 B6），窗口分子口径与 PRD 不同（见 N1） |
| 2 | 规格 ↔ 实现事实 | **FAIL** | `shadowed_range` 形状写错（B1）；`memory/loaded` 的“当前轮”口径与内核注入频率不符（B7）。usage / window / reserve / `error/context` 形状核对通过 |
| 3 | 规格 ↔ 现有壳 | **FAIL** | 自动折叠开关与已归档的“过程区无条件折叠”MUST 冲突（B3）；“两个视图 tab”需措辞收敛（N2）。无重复实现，右栏工具详情复用 S1 |
| 4 | 判据质量 | **FAIL** | 真值 fixture 无 usage，零误差断言空转（B2）；部分断言是定义自指；“80/95 边界、同 scope 重发、回放计时器清理”等真实风险未覆盖（N6/N7） |
| 5 | 任务可执行性 | **FAIL** | 切片顺序、提交粒度、四项收尾合理，UAT 骨架已立；但 1.5/7.2 的 fixture 不可用，且缺“捕获含 usage/记忆/压缩的真实会话”任务（B2） |
| 6 | 风险与开放问题 | **PASS（附建议）** | 无新增依赖/协议/密钥面；回放定时器泄漏已在 design §6 识别但判据未覆盖（N7）；主题范围可控（N5） |

## 二、规格 ↔ 实现事实明细

| 事实 | 规格写法 | 内核实况 | 判定 |
|---|---|---|---|
| usage 四桶 | delta spec:34 与 design:28-33 | `metering.py:68-107`：只认带 `step_id` 且有 usage 的 `model/response`，同 step 后写替换，compaction 计入，`input_tokens` 为未缓存、`prompt_tokens - cache_read` 兜底 | aligned（兜底 `or` 语义见 N4） |
| window/reserve | delta spec:36、design:36 | `session/start` payload 含 `window`/`reserve`（`turn_loop.py:1107-1108`） | aligned |
| `memory/loaded` 形状 | delta spec:5、design:44-45 | payload 含 `scope/path/kind/dir/content/truncated/turn_id/digest/bytes`；`content` 是 `render_memory()` 输出，索引行形如 `- [t](topics/slug.md) — …` | 形状 aligned；**注入时机 FAIL（B7）** |
| `compaction/summary` 形状 | design:38/105 写“非二元数组” | `shadowed_range` 是 `{start, end}` seq 闭区间对象（`context/budget.py:212-219`；CLI 亦按 `.get("start")/.get("end")` 读，`cli/main.py:934-936`） | **FAIL（B1）** |
| `error/context` | delta spec:38 | `{step_id, code: "CONTEXT_WINDOW_EXCEEDED", detail}`（`turn_loop.py:851-852`） | aligned |
| `/health` 宿主状态 | delta spec:103、design:78 | `protocol` / `features` 顶层，`capabilities` 含 `allow_*`、`max_sessions`、`queue_depth`、`approval_timeout_seconds`（`cli/host.py:475-483`） | aligned（`0` 语义见 N8） |

## 三、DSH 对齐表（npm 一手文档，2026-12-10 抓取）

| 能力 | proposal/design 标注 | 复核结论 | 一手证据 |
|---|---|---|---|
| 轨迹是 `conversation.view` tab 环成员 | aligned | **aligned** | trajectory README：“registers one view tab into the conversation's `'conversation.view'` slot ring” |
| Turn 粗分隔 / Step 内联标记 | aligned（design 写“aligned（简化实现）”） | **aligned**，但标注须归一为单一结论 | “Thick rules mark Turn boundaries, compact inline markers identify Steps” |
| 选中记录看 token/时长 | proposal:38 写 **aligned** | **simplified**（mini 只有全局 chips + 工具详情，无 local inspector；design:116 已自认 simplified） | “selection opens a local inspector for token usage, duration, Input, Output, and Timing” |
| `compaction/summary` 单独成行 | proposal:38 写 **aligned** | **simplified**（DSH 是独立 `Between turns` 段，mini 只按 seq 位置单行；design:117 已自认） | “standalone compaction request appears … in its own `Between turns` section” |
| 主题 `light/dark/system` + `prefers-color-scheme` + 根属性 | aligned + simplified（token 表） | **aligned / simplified 成立** | theme README：service 拥有偏好并在 `theme/change` 发 `ThemeSnapshot`；“never touches the DOM — ui-layout's presenter applies … `html { color-scheme }`, `body[data-ds-dark-theme]`” |
| token 表是唯一颜色权威 | 引用准确 | **aligned（mini 故意不引入，属 simplified）** | “The token sheets are the sole color authority” |
| 设置面板按分组注册 | proposal:38 写 **aligned** | **simplified**（mini 单面板四组，无 feature 行注册；design:120 已自认） | settings-general README：General 只注册无主 chrome/General section，feature-owned rows 留在各自 feature 包 |
| host settings API / 打开配置文件 | deferred | **deferred 成立** | settings-general：`settings.describe` / `settings.openDocument` 仅 loopback；theme：Host settings API 持久化 |
| 轨迹 Overview/虚拟滚动/断点/深链 | deferred | **deferred 成立** | trajectory README：Overview、wheel zoom、one older page、Known Limitations“no anchor deep links” |
| 记忆徽标 | unverified | **unverified 成立** | 三个包均无记忆 UI 一手文本 |
| composer 计量条形态 | unverified | **unverified 成立** | 三个包无 composer token meter；PRD 附录 D 为转述 |
| `error/context` 横幅视觉 | unverified | **unverified 成立** | 无一手视觉文本 |

结论：三处把 `simplified` 写成了 `aligned`（B5）；其余标注成立，未发现把 `unverified` 写成 `aligned` 的情况。

## 四、Blocking（必须先修）

**B1. `shadowed_range` 形状写错，会让所有真实压缩行不可展开**
- 位置：`design.md:38`（“已压缩 {shadowed_range 覆盖条数} 条”）、`design.md:105`（“`shadowed_range` 非二元数组：显示「已压缩」且禁止展开”）
- 事实：内核写 `{"start": int, "end": int}` 闭区间（`src/mini_harness/context/budget.py:212-219`、`loop/turn_loop.py:1077`），不是二元数组。按 design 校验会拒绝每一条真实 `compaction/summary`，导致永远不可展开。
- 修法：design/spec 固定为 `{start,end}`；明确“条数”= seq 落在闭区间内的 durable 记录数（是否排除 `assistant/chunk` 必须写死），并在 verification-contract 给一条带字面期望值的 fixture。

**B2. 真值 fixture 不含 usage，零误差判据空转**
- 位置：`tasks.md:11`（1.5）、`design.md:99`、`tasks.md:50`（7.2）
- 事实：`shell/tests/fixtures/s2-goal-real.jsonl` 仅 25 条，事件类型只有 `session/start`、`turn/start`、`user/message`、`tool/call`、`goal/updated`、`tool/result`、`todo/updated`、`turn/end`；**没有 `model/request`、`model/response`、usage、`memory/loaded`、`compaction/summary`**。对它跑 `minihns usage` 得到 `steps: []`、四桶全 0，无法杀死“后写替换/桶口径/compaction 计入”任一坏法；轨迹 chips 也无 Step 可分组。
- 修法：新增明确任务“捕获一份含多步 usage（最好含 compaction 与 memory 索引注入）的真实会话日志”，写入 `usage-expected.json` 的字面四桶与 step 列表；或改用内核测试生成的可信日志，并保留真实端点日志作为第二份 fixture。

**B3. 自动折叠开关与已归档 Requirement 的 MUST 冲突**
- 位置：delta `specs/web-shell/spec.md:107`（关闭自动折叠时轮末保留过程行）
- 冲突：`openspec/specs/web-shell/spec.md:265` 写“`turn/end` 到达后，壳 SHALL 把该轮过程区…折叠为一行摘要”，是无条件 MUST。delta 只有 `ADDED`，没有 `MODIFIED`，归档后主规格将同时存在两条相反规范。
- 修法：增加 `MODIFIED Requirement: 过程状态行与轮完成折叠`，把折叠条件改为“自动折叠开启时”，并保留“手动展开的轮不再自动折叠”的既有语义。

**B4. F13 缺 PRD 点名的角色着色流**
- 位置：delta spec:72（轨迹 Requirement 只写 Turn/Step、工具行、chips）
- PRD：`docs/prd-web-shell.md:509` 与 §3 表 `:164` 明列“SYSTEM/CONTEXT/USER/ASSISTANT/TOOL 着色流”。proposal「明确不做」未点掉它。
- 修法：补 Requirement/Scenario（角色分类的可见区分），或在 proposal 明确记录“人裁 deferred”及代价；不得静默省略。

**B5. proposal 的 DSH 标注与 design 表自相矛盾**
- 位置：`proposal.md:38` 把“选中记录可看 token/时长”“compaction/summary 单独成行”“设置面板按分组注册”列为 **aligned**；`design.md:116-120` 对同三项写 **simplified**。
- 修法：proposal 改为 simplified（与 design 一致）；design 的“aligned（简化实现）”收敛为单一结论 `aligned` 或 `simplified`。

**B6. F12 流式速率简化与 PRD P0 冲突，尚属“待确认”**
- 位置：`proposal.md:45`；PRD `docs/prd-web-shell.md:498` 要求“按最近 3s 的 delta 做指数平滑……reasoning 与正文分列”。
- 问题：change 改成“步结束后”的观测值，是需求弱化；AGENTS 要求简化代价进 ADR、且不得由 agent 自行定案。当前没有对应 ADR。
- 修法：apply 前由人明确裁决；若采纳简化，补 ADR 记代价（流式中看不到速率、与 PRD P0 的差异），并在 spec/verification 写明“流式中只显示 `…`”。

**B7. 记忆徽标的“当前轮”口径与内核注入频率相反**
- 位置：delta spec:5、`design.md:43`、verification-contract「当前轮」行
- 事实：内核只在**会话开始第一轮装配前**为每个 scope 写一条 `memory/loaded`；会话中途文件变化不重发，只有该记录被 `compaction/summary.shadowed_range` 遮蔽后才重发一次（`openspec/specs/memory/spec.md:8-12`、`loop/turn_loop.py:1357`/`1375-1376`、`context/budget.py` 的 `_catalog_shadowed`）。因此“最近一次 `turn/start` 之后”在第 2 轮起恒为空，徽标会从第二轮开始消失。
- delta 的 Scenario“上一轮注入 2 个 topic、当前轮 `turn/start` 后注入 1 个”在真实日志中不会出现，属虚构场景。
- 修法：改为“按 scope 取当前可见的最新 `memory/loaded`（尊重 `removed`/被 `shadowed_range` 遮蔽的旧记录）”，与内核 `MemoryState` 同口径；删除“当前轮重置”场景，补一条“压缩遮蔽后重发 → 徽标更新”的场景。

## 五、Non-blocking 建议

1. **N1 窗口分子偏离 PRD**：PRD `:499` 写“input + output（含 reasoning）”，delta 写四桶（含 cache_read/write）。当前 provider 缓存恒 0 故值相同，但属语义变更，建议在 spec 注明理由或按 PRD 收敛。
2. **N2 “两个视图 tab”措辞**：主规格 `:99` 写“提供「对话 / 事件」两个视图 tab”。建议改为 `MODIFIED` 或“至少保留”，避免与新“轨迹”页签字面冲突。
3. **N3 design 内部二真源**：design §2 说 stores 新增 `memory/usage/window/trajectory` 状态，§4 说它们全部由 `useMemo` 从 `projection.records` 派生。建议只保留 settings/replay 于 store，其余明确为派生视图。
4. **N4 usage 兜底语义**：内核用 `output_tokens or completion_tokens`（0 也回落）与 `isinstance(int)` 过滤；spec 写“缺省时”。建议实现照抄内核真值/取整规则，避免未来异构日志零误差失守。
5. **N5 主题判据**：`tasks.md:45` 的“组件快照/类名断言”钉的是形状且难验证对比度。建议断言 `getComputedStyle` 下的根变量/背景色值，对比度留给 R2-3 人跑。
6. **N6 判据自指**：“条数 = `shadowed_range` 覆盖条数”“分子 = 四桶和”“线位置 = reserve/window”是定义复述。建议给字面数（如 `start=10,end=19 → 10 条`、`window=128000,reserve=8192 → 6.4%`），并补 `80%/95%` 边界不触发、两个不同 topic 计 2、`window<=0` 不画条。
7. **N7 回放计时器**：design §6 要求切换会话/关闭先停回放，但 tasks 5.3/契约没有对应用例。建议用假时钟断言“切换会话/卸载后无待触发 tick”，并明确 chunk 帧每个占一步在 1x 下可能极长（考虑按 step 合并或跳过 chunk）。
8. **N8 宿主状态**：`approval_timeout_seconds` 的 `0` 表示无限（OQ18），面板应显示“无限”而不是 `0`；补一条断言。
9. **N9 记忆同 scope 重发去重**：压缩后同一 scope 会有两条 `memory/loaded`；若按记录平铺计数会翻倍。与 B7 的修法一起，明确“每 scope 取最新”。
10. **N10 `window` 标识符会触发壳门禁**：`scripts/shell-gates.sh:26/31` 在 `core/` 禁 `window` 后跟空白/点。design `:36` 的“`window <= 0`”若照抄进 `core/` 会 FAIL；建议命名 `windowTokens`/`contextWindow`。回放在 `runtime/` 用 `setInterval` 合法。
11. **N11 压缩行与轮末折叠的交互**：若压缩行被计入 `processRows`，`turn/end` 时会随过程区折叠而消失；delta 未写。建议明确“压缩行是 checkpoint 行，不随轮末折叠”。
12. **N12 `followBottom` 无语义**：设置形状与面板列出该键，但 Requirement/Scenario/tasks 均未定义其行为。建议补语义或从本 change 移除。

## 六、最终判决

**Block**：B1–B7 未修前不得进入 apply。其中 B1（形状）、B2（fixture）、B3（规格冲突）、B7（记忆语义）是正确性缺陷；B4/B5/B6 是范围与对齐结论缺陷，需补条款或人裁并落 ADR。修完上述阻断项、按 N1–N12 收敛表述后，可转 allow apply。

## 第二轮复核（e38040a）

- 复核对象：`e38040a` 相对 `2b76157` 的 diff + 当前 proposal / design / tasks / verification-contract / spec delta / ADR-0063
- 方法：逐条核对 B1–B7 的修法与内核事实；`openspec validate shell-s3-finish --strict`；对真值会话实跑 CLI
- 实测：`uv run minihns usage 521de06915d24c328d5083829b749b3b` → `total={input_uncached:28644, cache_read:382144, cache_write:0, output:53212}`、24 个 step（`t1`–`t24`），与 tasks/契约的字面值一致；该日志另有 8 个 `turn/start`、35 条 `tool/call`、24 条 `model/response`。`openspec validate shell-s3-finish --strict` 返回 `Change 'shell-s3-finish' is valid`

### B1–B7 关闭情况

| # | 状态 | 证据 / 残留 |
|---|---|---|
| B1 `shadowed_range` 形状 | **已关闭** | spec:43 与 design:38/107、契约:41/43 统一为 `{start:int,end:int}` 闭区间；契约给 `{10,19}→10 条`、`1000→220 token`；非法区间不可展开；`compaction` 行不随轮折叠已写进 spec:43 与 MODIFIED 折叠 Requirement:184 |
| B2 真值 fixture 空转 | **已关闭** | tasks:11 改用 `521de…jsonl`（8 轮/24 响应/35 工具调用），CLI 字面四桶与 24 个 step 已实测吻合；契约:14 记录坏法“用不含 usage 的旧 fixture” |
| B3 自动折叠与已归档规格冲突 | **已关闭** | spec delta 新增 `MODIFIED Requirement: 事件时间线最小版`（:161）与 `MODIFIED Requirement: 过程状态行与轮完成折叠`（:180），折叠改为“自动折叠开启时”，并保留手动展开语义；`validate --strict` 通过 |
| B4 F13 角色着色 | **已关闭（措辞待修）** | spec:82 与 Scenario:91-94、design:56、tasks 5.1/7.1、契约:51、UAT U5 均覆盖 SYSTEM/CONTEXT/USER/ASSISTANT/TOOL；残留见 N13 |
| B5 DSH 标注 overstated | **已关闭（一处混写）** | proposal:39-41 只保留三项 aligned，选中记录/压缩行/设置注册移入 simplified；design:117-127 与之一致；theme 行仍写“aligned（token 表简化为 CSS 变量）”，属混写但不影响结论 |
| B6 F12 流速简化未裁 | **已关闭** | ADR-0063（Status: accepted）记录三项取舍与代价；proposal:56 记人裁“PRD P0 的 3s 平滑明确不实现”；spec:43 与 design:37 统一为步末精确速率、流式中 `…` |
| B7 记忆“当前轮”口径 | **已关闭** | spec:5、design:43-46、proposal:11、契约:29-31 均改为“每 scope 取最新 `memory/loaded`，`removed` 移除，压缩后重发替换”；Scenario“每 scope 取最新”与“第 2 轮徽标仍显示”已纠正原虚构场景 |

### 仍存的非阻断问题（apply 期间顺手修）

1. **tasks 与 spec 的 followBottom 矛盾**：`tasks.md:39` 仍要求回落 `followBottom=true`，而 design:76、spec:123、proposal:25 已把它 deferred。apply 前删掉该键与对应实现。
2. **tasks 残留旧口径**：`tasks.md:57` 变异项仍写“记忆当前轮”，应为“记忆每 scope 最新”；`tasks.md:7` 的 `prompt_tokens - cache_read` 未写 `max(...,0)`，与 spec/design 不一致。
3. **design 残留旧文字**：`design.md:101` 仍指向 `s2-goal-real.jsonl`（或“新捕获 S3 会话”），与 tasks:11/契约:14 的 `usage-real.jsonl` 不一致；`design.md:97` 的“compaction 请求归入 Between turns（或同轮）”与 spec“不新增 Step、无 Between turns 分区”冲突；`design.md:108-109` 重复同一条回放计时器边界。
4. **记忆非索引文件名**：`design.md:45` 写“`MEMORY.md` / `USER.md` 类”，但用户记忆是 `$MINIHNS_HOME/MEMORY.md`（显示 `~/.mini-harness/MEMORY.md`），`USER.md` 属契约层；建议只写“按 scope 显示 `path` 的文件名”。
5. **角色映射措辞**：spec:82 把 `memory/loaded` 归入“注入类用户消息”，但它是独立 durable 事件类型，不是 `user/message.source`；`workspace-instructions` / `skill-catalog` 才是 source。实现须按事件类型映射 `memory/loaded → CONTEXT`（Scenario:91 已钉住行为）。同时“每条记录 SHALL 带角色标签”未覆盖 `turn/start`、`model/request`、`step/end`、`context/assembled`、`todo/updated`、`goal/updated`、`present/artifact`、`session/end`、`error/*`；建议把句子收窄为“每条可见行”或给出控制事件的兜底标签。
6. **压缩条数在分页窗口下的口径**：spec/契约只给“区间内 durable 记录条数”。seq 稠密时等于 `end-start+1`；若 `projection.records` 因轮对齐分页丢弃了区间内旧记录，按“已加载记录数”会偏小。建议直接定义 `end-start+1`（闭区间且 seq 稠密），并说明分页不影响计数；或明确“只数已加载记录”。
7. **CI fixture 覆盖仍不全**：`usage-real.jsonl` 不含 `memory/loaded`、`compaction/summary`、compaction `model/response`、`assistant/chunk`。契约:12 的“含 compaction 的日志与 CLI 逐桶相等”与 tasks 7.2 的“真实会话 durable 帧断言记忆最新值”需要另补一份真实或合成日志（合成日志同样可跑 `minihns usage`）；UAT U1/U4 只覆盖人工场次。
8. **fixture 必须入库**：`sessions/521de…jsonl` 被 `.gitignore` 忽略且约 1.2 MB；tasks 1.5 复制出的 `shell/tests/fixtures/usage-real.jsonl` 与 `usage-expected.json` 必须提交，否则 CI/后续 agent 无法复现。建议在 tasks 1.5 写明“复制后提交”，并记录生成 `usage-expected.json` 的命令。
9. **design 内部签名不一致**：`design.md:18` 的 `startReplay({total, speed, onTick, onDone})` 不含 seq 列表/跳过谓词，而 `design.md:62` 要求 `advanceTo(nextNonChunkSeq)`；补上参数形状（如 `{records, speed, onTick, onDone}`），避免实现层再发明一套。
10. **契约主题行未跟上 N5**：`verification-contract.md:64` 仍只断言根 `data-theme` 变化，未写 `getComputedStyle` 的中性色值；tasks 6.7 已按 computed style，建议同步契约，避免测试落点漂移。

### 第二轮判决

**Allow apply**。B1–B7 均已实质关闭，规格结构 `validate --strict` 通过，真值四桶经 CLI 实测吻合；上列 1–10 是文档一致性与 fixture 覆盖的收尾项，不改变已裁的规格语义，在 apply 期间一并修正即可。
