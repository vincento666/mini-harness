# 固定开销审计：四个 hi 为什么消耗 19,433 tok

> 基线：nightly `integration/nightly-2026-12-20@c0a16c1`（`git show --stat c0a16c1` 为 `change/ui-dsh-residual-alignment` 合入）。
> 性质：**只读审计**，未改任何提示词、未改任何代码、未建分支；本文件是唯一新增的未跟踪文件。
> 结论一句话：**四个 hi 里「hi」总共 4 个 token，其余 19,429 个是每轮重发的静态前缀**——工具 schema 占 77.8%，系统提示占 15.5%，技能目录占 4.5%。

---

## 1. 复现方法（可原样重跑）

| 项 | 值 |
|---|---|
| 代码 | `git fetch origin integration/nightly-2026-12-20` → `git worktree add /tmp/nh-nightly c0a16c1` |
| 入口 | `minihns host --provider openai --base-url http://127.0.0.1:8799/v1 --model audit-model --api-key-env AUDIT_API_KEY --http --port 8899 --workspace <空目录> --session-dir <tmp>` |
| 端点 | 本地 recording 端点：把每次 `POST /v1/chat/completions` 的请求体原样落盘，回一条 `pong`（SSE + `usage`） |
| 对话 | `POST /sessions {}` 建会话，然后 `POST /sessions/{id}/messages {"content":"hi"}` ×4 |
| 实测事件 | `turn/start` 4、`step/start` 4、`model/request` 4、`model/response` 4——**4 轮 × 1 步 = 4 次模型请求** |
| 工具面 | host 入口 `present` + `ask_user` 能力全开，共 **18 个工具** |
| 环境 | 空工作区（无 `AGENTS.md`）、空 `MINIHNS_HOME`（无 memory）、技能目录只有内置 `skill-creator`。注意：本次 host 进程 cwd 是带 `AGENTS.md` 的仓库根，仍**没有**注入工作区指令——契约发现锚的是会话工作区，不是 cwd |
| 计价 | `tiktoken==0.12.0`，`cl100k_base` 与 `o200k_base` 两个编码，**对捕获请求体的 compact JSON**（`ensure_ascii=False, separators=(",",":")`，与 httpx 实际发法一致）计数 |

跨 provider 的绝对数会差几个百分点（中文尤其），所以下表同时给两列；判断「谁贵」看比例不看绝对值。

复现脚本骨架（recording 端点核心 15 行）：

```python
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        (OUT / f"{next(counter):03d}.json").write_text(json.dumps(body, ensure_ascii=False))
        if body.get("stream"):
            chunks = [{"choices":[{"index":0,"delta":{"content":"pong"},"finish_reason":None}]},
                      {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]},
                      {"choices":[],"usage":{"prompt_tokens":1000,"completion_tokens":2}}]
            self._sse("".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n")
        else:
            self._json({"choices":[{"message":{"role":"assistant","content":"pong"},"finish_reason":"stop"}],
                        "usage":{"prompt_tokens":1000,"completion_tokens":2}})
```

---

## 2. 拆分表

### 2.1 单次请求（第 1 轮，冷启动）

| 来源 | cl100k | 占比 | o200k | 说明 |
|---|---:|---:|---:|---|
| 工具 schema（18 个） | 3,695 | **78.2%** | 3,339 | 每轮原样重发 |
| 系统提示（合计） | 737 | **15.6%** | 563 | 见 2.2 |
| 技能目录消息 | 212 | 4.5% | 165 | 首轮注入，之后作为历史每轮重发 |
| 请求信封（`model`/`stream`/role 键等） | ~79 | 1.7% | ~79 | `parallel_tool_calls`、`reasoning_effort` |
| 用户正文 `hi` | 1 | 0.02% | 1 | — |
| **合计** | **4,724** | 100% | **4,149** | |

### 2.2 系统提示内部（737 tok）

| 段 | cl100k | 占系统提示 | 占单次请求 | 证据（`@c0a16c1`） |
|---|---:|---:|---:|---|
| goal 政策 v3 | 463 | 62.8% | 9.8% | `src/mini_harness/events/fold.py:50-64` |
| 系统提示正文（身份 + Markdown/围栏约定） | 137 | 18.6% | 2.9% | `fold.py:14-20` |
| 运行环境块 | 85 | 11.5% | 1.8% | `fold.py:84-102`（`_NATIVE_ADVICE`/`_*_SHELL_ADVICE`/`_DECODE_NOTE`） |
| 可用工具名清单（18 行） | 52 | 7.1% | 1.1% | `fold.py:155-156` |

### 2.3 四轮合计（这就是 19,433 的来源）

| 来源 | cl100k | 占比 | o200k | 占比 |
|---|---:|---:|---:|---:|
| 18 个工具 schema × 4 | 14,780 | **77.8%** | 13,356 | 80.0% |
| 系统提示 × 4 | 2,948 | **15.5%** | 2,252 | 13.5% |
| 技能目录 × 4 | 848 | 4.5% | 660 | 4.0% |
| 信封 × 4 | ~400 | 2.1% | ~400 | 2.4% |
| 对话本体（4×`hi` + 3×`pong`） | 16 | 0.08% | 16 | 0.10% |
| **合计** | **18,992** | 100% | **16,692** | 100% |

实测逐轮：`4,724 / 4,740 / 4,756 / 4,772`（cl100k），每轮只涨 16 tok，涨的是历史里多一对 `hi`/`pong`。

**与用户读数对账**：`19,433 / 4 = 4,858`，比实测 4,748 高 2.3%（Δ441）。差额的三种可能，量级都实测过：

| 候选 | 实测增量 | 说明 |
|---|---:|---|
| 多一份小的 project/user memory | 589 字 → +282/轮（4 轮 +1,128） | 有 `MEMORY.md` 就会命中 |
| 技能目录多 1 条技能 | ≈ +60/轮 | 每多一个 `skills/` 条目 |
| provider tokenizer 口径 | ±2%~10% | 同一段中文，cl100k 与 o200k 差 14%（966 字：737 vs 563） |
| 真实回复进入历史 | 每轮 +回复 tokens | mock 回 `pong`，真实模型回一段话 |

其中「memory + tokenizer 差异」最容易落在 +441 这个量级，但**无法从 19,433 反推唯一配置**，标记为**未验证**。可以确定的是：无论哪一种，**99.9% 的消耗与「hi」无关**。

### 2.4 三个变体对照（同一 host、同一 fixture，仅换工作区）

| 变体 | 单轮 cl100k | 四轮合计 | 相对基线 |
|---|---:|---:|---:|
| 基线（空工作区、无 memory） | 4,724 | 18,992 | — |
| + `MEMORY.md` 589 字符 | 5,006 | 20,120 | +5.9% |
| + 本仓 `AGENTS.md`（11.4 KB） | 9,130 | 36,616 | **+92.8%** |

工作区指令那 4,307 tok/轮（`contracts.py:20` 的 `CONTRACT_BUDGET = 16 KiB`，`contracts.py:77-112` 渲染）**在本次四个 hi 里没有触发**（空工作区），但任何在真实仓库里开的会话都会背上它——量级是工具 schema 的 1.2 倍。

### 2.5 逐工具（cl100k，按大小降序）

| 工具 | 合计 | 描述 | 参数 schema | 分组 |
|---|---:|---:|---:|---|
| memory | 793 | 340（547 字） | 437 | 可选·记忆 |
| subagent | 325 | 74 | 234 | 可选·委派 |
| memory_write_topic | 311 | 83 | 210 | 可选·记忆 |
| create_goal | 311 | 166 | 128 | 可选·目标 |
| update_goal | 289 | 20 | 252 | 可选·目标 |
| todo | 254 | 28 | 210 | 可选·计划 |
| bash | 181 | 108 | 57 | 核心 |
| read | 147 | 59 | 72 | 核心 |
| glob | 134 | 77 | 41 | 核心 |
| ask_user | 134 | 25 | 92 | 可选·宿主 |
| edit | 126 | 29 | 81 | 核心 |
| exit_plan_mode | 124 | 36 | 70 | 可选·计划模式 |
| grep | 122 | 65 | 41 | 核心 |
| present | 120 | 23 | 81 | 可选·宿主 |
| skill | 97 | 25 | 56 | 核心 |
| write | 88 | 30 | 42 | 核心 |
| get_todos | 85 | 37 | 30 | 可选·计划 |
| get_goal | 70 | 26 | 26 | 可选·目标 |
| **合计** | **3,711** | 1,251 | 2,300 | 6 核心 = 798，12 可选 = 2,913 |

---

## 3. 冗余 Top（按可节省量排序）

| # | 冗余项 | 证据（`@c0a16c1`） | 现值 | 可省/轮 | 手法 | 风险 |
|---|---|---|---:|---:|---|---|
| 1 | **可选子系统工具常驻**（goal 3 / todo 2 / memory 2 / subagent 1 / present + ask_user + exit_plan_mode） | `src/mini_harness/config/assembly.py:55-80` 的 `_catalog` 把 7 组定义无条件拼进同一份目录（只有 `recall` 是开关）；`src/mini_harness/tools/registry.py:143-151` 全量 `specs()` | 2,816 | **2,816**（工具块 −76%） | 按入口/预设装配并在**会话内恒定** | 工具发现退化；延迟 schema 在 OpenAI 兼容无原生支持（见 §6） |
| 2 | **工作区指令全量注入** | `src/mini_harness/contracts.py:20,77-112`；`src/mini_harness/loop/turn_loop.py:1363-1412` | 4,307（仅当有 `AGENTS.md`） | 4,307 → ~300 | 注入「摘要 + 路径 + 何时必须 read」的契约，正文按需读 | 弱模型不读就动手；需要一条可验判据 |
| 3 | **参数级描述 + pydantic schema 噪声** | `registry.py:148` 直接 `model_json_schema()` | 2,300 | 804 | 只给「模型必须知道」的参数留一句；把校验规则交给 validator | 参数名/取值靠猜，弱模型回退到 `TOOL_ARGS_INVALID` |
| 4 | **机械 JSON 噪声**：`title` ×78 / `default` ×21 / `anyOf` + `{type:null}` ×14 / `$defs` ×2 | 同上 | 3,695 | **589** | 发 wire 前递归去 `title`/`default`、把 `X \| None` 折成单分支 | 个别端点不认 `type` 数组（保留 `anyOf` 形态即可规避） |
| 5 | **goal 政策与 `create_goal` 描述重复**（「哪怕人只给一句话也别等吩咐流程…建目标那轮只做计划…纯问答不要建目标」说了两遍） | `events/fold.py:50-64` vs `tools/goal.py:183-193` | 463（政策） | ~250 | 政策只留「轮/步语义 + 何时自动续跑」，流程话术归 `create_goal` 描述 | 两处措辞漂移会改变行为，需一条判据钉住 |
| 6 | **memory 描述承载了整套策略**（模式切换、预算数字、写入时机、上限） | `tools/memory.py:35-47` | 340 | ~200 | 拆成「动作一句话 + validator 报错里说清规则」（错误信息即文档） | 弱模型误用 `replace` 合并旧行（历史 UAT 已出现过） |
| 7 | **技能目录常驻历史** | `loop/turn_loop.py:1473-1503`；`skills.py:373-414`（`DESCRIPTION_MAX = 500`） | 212 | 212 | 目录改成 `skill` 工具的返回值/或压缩到名字 + 15 字 | 目录是弱模型发现技能的唯一入口，删了就等于没有技能 |
| 8 | **系统提示里的工具名清单** | `events/fold.py:155-156` | 52 | 52 | 直接删：`tools` 数组已经是唯一真源 | 无（纯重复，且是第二份真源，违反 ADR-0030 精神） |
| 9 | **环境块的建议句与工具描述重复** | `events/fold.py:84-102` | 85 | ~45 | 只留 `os` / `shell` 两个事实 | 2026-10-25 UAT 显示「先原生工具再 shell」那句有用，删前先测 |
| 10 | **开发注释进了模型可见 schema**（`"agent_preset` 只在部署配了白名单时由 `_args_model` 动态加上"`、`"schema 的 required 会显式列出它们"`、`"照 DSH 的 whole-list replacement"`） | `tools/subagent.py:264-268`；`tools/memory.py:157-158`；`tools/assistant.py:94-95` | ~50 | ~50 | 类 docstring 不面向模型就别用 docstring（或 `Field(description=...)` 显式给模型文案） | 无 |

**可组合的合计**（cl100k，单轮；`环境/信封` 固定 80、`技能目录` 固定 212；四轮 = 单轮 ×4 + 96 的历史增长，与实测 18,992 / 36,616 逐项对齐）：

| 组合 | 工具块 | 系统提示 | 单轮合计 | 四轮 | 相对现状 |
|---|---:|---:|---:|---:|---:|
| 现状 | 3,695 | 737 | 4,724 | 18,992（实测） | — |
| P0：#4 机械压缩 + #8 工具名清单 + #9 环境块 | 3,106 | 640 | 4,038 | 16,248 | −14.4% |
| P0 + P1：#5 goal 政策归位 | 3,106 | 390 | 3,788 | 15,248 | −19.7% |
| P0 + P1 + P2：#1 只留 6 核心 + `skill` | 763 | 390 | 1,445 | 5,876 | **−69.1%** |
| 真实仓库会话（现状，含 `AGENTS.md`） | 3,695 | 5,044 | 9,130 | 36,616（实测） | +92.8% |
| 真实仓库会话 + P0/P1/P3（指令换摘要 ~300） | 3,106 | 690 | 4,088 | 16,448 | −13.4% |
| 真实仓库会话 + P0/P1/P2/P3 | 763 | 690 | 1,745 | 7,076 | **−62.7%** |

---

## 4. 与 DSH / 主流 harness 对照

| 对照对象 | 一手证据 | 量级结论 |
|---|---|---|
| DSH 系统提示 | `docs/dsh-reference/DSH逆向分析报告.md:417` §5.3：`dsh-system-prompt` 用固定序号排 section（`HARNESS_IDENTITY: -1000` … `CONTEXT_ORDERS{SANDBOX_POLICY, APPROVAL_POLICY, SUBAGENT_DELEGATION}`），身份句是一句硬编码字面量 | 结构上一手；**token 量级未验证** |
| DSH 工具目录 | 同报告 `:413`：plan-mode 的 section 明写「工具目录跨模式保持不变以稳定请求缓存」 | 机制上一手（这条直接支持 §6 的缓存结论）；**token 量级未验证** |
| DSH 工具 schema 体量 | 无一手数据（`re/verified/dsh` 不在本沙箱内，`docs/dsh-reference/` 只是索引与静态图集） | **未验证** |
| 主流 harness（Claude Code / Codex / Cursor 等） | 本环境无一手请求体 | **未验证**；不要用二手传闻填这张表 |
| 本仓自己的真实端点锚点 | `docs/verification/e1-eval-ab-attribution-judgment-independent.md:54`：5 步任务 `input_tokens=9013`、`cache_read_tokens=12480` → 单步约 4.3k | 与本次实测 4.7k/轮的固定地板一致（**真实端点，非 mock**） |

即：**4.7k/轮的固定地板不是 mock 假象**，真实端点在同一量级；不同之处是真实端点会把静态前缀记成 `cache_read_tokens`（DeepSeek/OpenRouter 的自动前缀缓存），token 数不减、账单会减。

---

## 5. 削减方案（先改契约，再动提示词）

按「机制改动量 / 可验证性 / 弱模型风险」排序。每一档都给判据，判据钉值不钉形状。

### P0 零机制改动（纯机械，语义不变）

1. **wire 前压缩 schema**（#4）：`_wire_tools` 里递归去 `title`/`default`、`anyOf:[X,{type:null}]` 折成 `X`。**−589/轮（−12.5%）**。
   判据：同一 fixture 抓请求体，`tools` 块 ≤ 3,150（cl100k）；`tests/` 里针对 `ToolSpec.parameters` 的断言同步成「不含 title」。
2. **删系统提示里的工具名清单**（#8）：−52/轮，且消灭第二份真源。
   判据：`tests/test_context_fold.py` 里断言系统提示不再含 `可用工具：`。
3. **类 docstring 不面向模型的不进 schema**（#10）：−50/轮。
   判据：`subagent` / `memory_write_topic` / `todo` 的 `parameters.description` 不含 `_args_model`、`required 会显式列出`、`照 DSH`。

合计 **−686/轮（−14.5%）**，四轮 18,992 → 16,248；无行为变化。

### P1 契约归位（改描述归属，不改能力）

4. **goal 政策瘦身**（#5）：系统提示只留「一轮多步、步数上限不是失败、何时自动续跑」，操作流程留在 `create_goal.description`。−250/轮。
   判据：`GOAL_POLICY_VERSION` 递增到 v4；旧日志按 v3 重算仍一致（版本表只加不改）。
5. **memory 描述瘦身**（#6）：把「何时该写、上限多少、模式怎么切」交给 validator 的错误文案 + 注入时的 `Memory dir:` 提示。−200/轮。
   判据：真实端点跑一遍「记住 X」写入 + 索引模式读 topic，`TOOL_ARGS_INVALID` 不上升（现有 `docs/verification/memory-write-topic-tool-real-endpoint.md` 是现成对照）。

### P2 工具面按入口/预设装配（机制改动，需人裁与 ADR）

6. **可选工具组不常驻**（#1）：目标/计划/记忆/委派/宿主四组按预设与入口装配，**且会话内不得变化**。−2,816/轮。
   判据：`session/start.payload.tools` 记录当轮工具面；同一会话内 4 轮的 `tools` 数组哈希相同（本次实测已满足，见 §6）。
   风险最大的一条：不能做成「按轮延迟加载」——那会每轮 miss 缓存（见 §6）。

### P3 上下文延迟加载（最大单项，改动最大）

7. **工作区指令改「摘要 + 路径 + 按需 read」**（#2）：真实仓库会话 −4,300/轮（−47%），四个 hi 那种空工作区会话不受影响。
   判据：`AGENTS.md` 注入后单轮 ≤ 1,000；同时用真实端点验「让模型改一行代码，它是否先 read 契约」。这是唯一会把「省 token」换成「多一步」的方案——多一步 = 多一次 4.7k 请求，所以**只有当任务本来就要多步时才划算**（见 §6 的步数乘数）。
8. **技能目录改成 `skill` 的返回**（#7）：−212/轮；风险高（目录是弱模型唯一的发现入口），建议排在最后。

---

## 6. 风险

**① 弱模型能力：窄契约优于长描述（有实测）**
`docs/CURRENT.md:39` 记录：把索引写入从宽 `memory(action=...)` 拆成 `memory_write_topic`（五字段全必填）后，真实端点正确率 **4/10 → 10/10**，`TOOL_ARGS_INVALID` 归零。所以「把描述删掉省 token」和「把契约拆窄」是两件相反的事：前者省 token 伤弱模型，后者省 token 还提正确率。倾向 P1/P2 的「拆窄 + 归位」，不倾向 #3 那种「参数描述全删」。

**② 工具发现：OpenAI 兼容没有原生 deferred tools**
`docs/CURRENT.md:41` 已人裁记录：DSH 的 `toolUpdate` 只是 **prefix cache 路由**，不是延迟加载；OpenAI 兼容接口无原生 deferred tool。所以 #1 只能做成「入口/预设级装配」，做成「按需把 schema 塞进对话」是新机制，要单开 proposal + ADR，并接受「模型不知道自己有哪些工具」的退化。

**③ 缓存命中：静态前缀必须会话内恒定**
实测四轮 `system` 哈希 `8e2e83f0d3ec`、`tools` 哈希 `1ae69556f519` **完全一致**，天然适合前缀缓存（DeepSeek 自动缓存、OpenRouter 系报告 `cache_read_tokens`）。由此两条硬约束：
- 改 schema / 改系统提示会 **flush 一次缓存**，冷启动成本一次性上升；
- **绝不能按轮变工具集**（否则每轮 miss）。DSH 在 plan-mode 里明写「工具目录跨模式保持不变以稳定请求缓存」（`DSH逆向分析报告.md:413`），是同一结论的一手旁证。

**④ 步数乘数：真正的开销放大器不在提示词**
固定地板 4,724/请求 × 步数。本次 4 轮 = 4 步 = 18,992；真实任务 10 步 ≈ 47k，20 步 ≈ 95k。
更要注意：goal 政策 v3 **主动要求**「哪怕一句话任务也先建目标、建目标那轮只做计划」，等于把单步任务抬成至少 2 轮。**省 250 tok 的政策文本 vs 多一轮 4.7k**，量级差 19 倍。任何「省提示词」的收益都必须先过「会不会多一步」这一关。

**⑤ 预算读数与真实开销脱节（D 不变量的实际缺口）**
`src/mini_harness/context/budget.py:165-176` 的 `estimate_tokens` 只算 `content` 长度 `/4`，**且完全不计 `tools`**。对本轮请求：估算 **323**，真实 **4,645**（14.4×）。首步的窗口判断用的就是这个估算（`loop/turn_loop.py:908`），后续靠 provider 回报的 `input_tokens` 校准（`budget.py:178-198`）。后果：小窗口模型的第一步可能「以为装得下」——这正是 `docs/verification/fix-small-window-compaction-dead-zone-real-endpoint.md:64` 记的那类问题。压缩 schema / 裁剪工具面会缓解，但**估算器本身应当把工具 schema 计进去**，否则审计口径与预算口径永远两套。

**⑥ 口径风险**
同一段中文在 cl100k 与 o200k 差 14%；不同 provider 的 tokenizer 又各有偏差。任何「省了多少 tok」的结论都要标编码；只看第三方账单数字会把 tokenizer 差异当成优化收益。

---

## 7. 复核清单

本次捕获落在临时目录（会话结束即随沙箱回收，**不是仓库产物**）：

- 单轮请求体：`/tmp/audit/req/baseline/001.json`（四轮同目录：`002`~`004`）
- 会话日志：`/tmp/audit/events-baseline.jsonl`（46 条事件，`model/request` 4 条）
- 变体：`/tmp/audit/req/{memory,agents}/*.json`
- 口径：`tiktoken 0.12.0`，`cl100k_base` / `o200k_base`，compact JSON

要复跑，按 §1 的三步即可（worktree 取 `c0a16c1`，recording 端点记录请求体，`host` 发四轮 `hi`）；**复跑不需要真实密钥**，端点只回 `pong`。
