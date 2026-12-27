# 注释与测试的分工：出处核实、仓库实测与 mini-harness 注释规范

**日期**：2026-12-27　**性质**：只读调研（不改仓库代码、不 push）  
**对象**：`exp/agent-team-0.1.5` @ `360780c2e3af5ebcdee3dfd3df676c59ce50e963`（§1–§2 统计基准）  
**案例复核**：`change/member-session-inbox` @ `e8bf0d9`（base `360780c2`）与测试支 `test/member-session-inbox-criteria` @ `7ab82c9`（§3 源码/测试/变异基准）  
**证据口径**：文中「实测」均给出命令或脚本；外部来源区分「一手」与「二手转述」。

---

## 0. 结论先行

1. **方法论出处可查，但用户给的句子不是原话。** 可追溯到 Lauren Tan（@poteto，SpaceXSI / Grok Bot 团队）2026-11-11 在 AI Engineer Code Summit 2026 的演讲《All Code Is Slop (Except Mine)》，以及她开源的 pstack 里的 `/no-comments` + Comment Sicko。她的实际主张是：**Grok Bot 团队禁掉约 99% 的注释；每次纠正 agent 时，把纠正变成 deterministic check（lint 规则、类型、API 设计、测试）或代码结构，然后再删注释**；并非「一律不写注释」或「全部转成测试」。公共 API 契约 docstring、外部平台/依赖强制的非显然行为、issue/RFC 链接等仍在保留清单里。
2. **仓库现状是「docstring 为主、行内注释少而集中」**：`src/` 62 个文件、20,076 物理行；行内 `#` 注释 779 行（3.88%，其中独占行 751 行 = 3.74%，行尾 28 行）；docstring 1,457 行（7.26%）；两者合计占物理行 11.00%。模块 docstring 62/62（100%），顶层公开函数 docstring 175/194（90.2%），公开方法 63/242（26.0%）。`TODO/FIXME/XXX/HACK` 0 条；`# type: ignore` 3 条（均带错误码）；`# pragma: no cover` 21 条（20 条带平台说明）。仓库没有成体系的注释规范：只有 `AGENTS.md:26` 一句「为什么不得只活在注释里」和 `pyproject.toml:43-49` 的中文全角标点约定；没选 ruff `D`（pydocstyle），无 CONTRIBUTING，无 TODO lint。
3. **案例回放（已按 PR 分支重做，§3 全部在 `e8bf0d9` / `7ab82c9` 上复核）**：`change/member-session-inbox` @ `e8bf0d9` 新增的 `session/host.py:515-524` `deliver_human_message` docstring 写的是「`team_idle_seconds` 默认 0 也是永久等」并列出三条丢消息路径——**与实现一致**，不是「只有 >0 才等待」；题面旧行号 `host.py:518-522` 在 base `360780c2` 上是另一个函数的 docstring（行号漂移），旧「关闭」歧义仍在未改的 `loop/turn_loop.py:2054`/`:2115`。默认 0 等待循环在 `e8bf0d9` 由基层 `test_the_default_zero_keeps_the_member_idle` 继续钉住（变异 `timeout<=0 → return None`：1 failed / 15 passed），但该测试不覆盖 `deliver_human_message` 新路径，`e8bf0d9` 的空闲唤醒用例用 `idle=30.0`；到测试支 `7ab82c9`，`test_every_member_turn_sends_its_own_receipt` 以默认 0 间接覆盖新路径（变异：2 failed / 20 passed）。三条静默丢弃路径（预算熔断、取消、`settle_turn` 失败）在 `e8bf0d9` 与 `7ab82c9` **均无「排队消息去向」断言**：预算只有「熔断不等下一条」测试（未入队消息），取消用例全是空 Inbox，`settle_turn` 失败无 Team 成员测试触达——docstring 与实现一致并承认丢弃，但该契约未被测试钉住。详见 §3。
4. **建议采用「可执行性分层 + 契约 docstring + 少量 why 注释」**，不照搬 Grok Bot 的 99% 禁注释：`类型`管形状，`测试`管可观察行为与边界，`lint/结构`管可机械检查的约束，`docstring`管公共 API 契约（调用者不读实现就能用对），`行内 why 注释`只留代码/类型/测试都表达不了的当前事实（外部平台约束、并发顺序、失败语义），`ADR/spec`管取舍与历史。凡是 docstring/注释里出现「只有 / 仅当 / 一律 / 总是 / 从不 / 默认 / 永久 / 先于」的句子，必须指向一条测试或一条 lint/类型规则；指不出就改写或补测试。交付清单见 §4.7。

---

## 1. 方法论核实：谁说的、原话是什么、主流怎么做

### 1.1 可查到的一手来源

| 项 | 内容 |
|---|---|
| 人物 | **Lauren Tan**，网名 **@poteto**（中文社区常称「土豆姐」）；演讲页面标注所属 **SpaceXSI**，在 **Grok Bot** 团队工作；此前在 Cursor、React Core Team，pstack 作者。 |
| 演讲 | **《All Code Is Slop (Except Mine)》**，AI Engineer Code Summit 2026（2026-11-10 至 11-12，旧金山），时长 17:31。官方演讲页有全文 transcript：[ai.engineer/talks/O_zcc6Xl12g-all-code-is-slop-except-mine](https://ai.engineer/talks/O_zcc6Xl12g-all-code-is-slop-except-mine)；官方视频：[YouTube O_zcc6Xl12g](https://www.youtube.com/watch?v=O_zcc6Xl12g)。 |
| 官方页面关于注释的原话/近原话 | ① "Agents sometimes used comments and Markdown to preserve their reasoning a little too well." ② "On Grok Bot, the team took the unusually strict position of banning what Tan describes as 99% of comments. Comments went stale, humans skipped them, and even a well-written warning had no way to stop the next change. Grok Bot and Dune put guidance in lint diagnostics, where the agent encounters it precisely when its code violates a rule. The message directs it back to the underlying problem. For each recurring correction, the team looks for a check it can enforce or an API change that removes the mistake altogether." ③ 另一处转述其原则："whenever you're correcting your agent, think about how you can make that a deterministic check instead of adding another line to your rules or your agents.md." |
| 另一份一手材料 | pstack 仓库（Cursor plugins）：[github.com/cursor/plugins/tree/main/pstack](https://github.com/cursor/plugins/tree/main/pstack)。`/no-comments` 技能（[SKILL.md](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/no-comments/SKILL.md)）第 5 步：对约束类注释（`do not remove` / `do not change wording` / `talk to X before changing`）"Offer the cheapest in-scope type, runtime, test, or CI lint... If approved, encode then delete. Otherwise delete, report the constraint open..."。Comment Sicko（[comment-sicko.md](https://raw.githubusercontent.com/cursor/plugins/main/pstack/agents/comment-sicko.md)）保留清单只有 5 类：法律/许可头；外部依赖、平台、供应商或协议强制的非显然行为；`// prettier-ignore`；定义公共 API 契约的 doc comments；解释代码无法表达的约束的 issue/RFC 链接。 |
| 二手转述（仅辅助，不作原话） | [teamday.ai 整理](https://www.teamday.ai/ai/lauren-tan-spacexsi-grok-bot-11000-agent-prs-lint-rules)；[Sulat 报道](https://news.sulat.com/2026/11/16/lauren-tan-ai-engineer-talk/)；[FalkorDB 峰会回顾](https://www.falkordb.com/blog/ai-engineer-code-summit-2026-recap/)。 |

### 1.2 对「不写注释，把注释要表达的东西转成测试」的核对结论

- **能确认的事实**：Grok Bot / Dune 确实把注释压到极少（Tan 口径约 99% 被禁）；确实主张把重复纠正转成可执行检查。
- **不能确认的事实**：没有找到哪篇文章或哪句原话是「不写注释，把注释要表达的东西转成测试」。官方网页文字与 pstack 技能显示，她优先说的是 **lint diagnostics + API change + deterministic check**，测试只是「type / runtime / test / CI lint」四种编码方式之一；pstack 也保留了公共 API 契约 docstring 等例外。把这句话压成「全部转成测试」会丢掉两层重要限定：① 能改 API/类型/lint 时优先改那些；② 公共契约 docstring 不是被清除的对象。
- **推断（明确标注）**：用户看到的说法很可能是对上述演讲/中文二手解读的二次压缩，不是可引用的原话。若需要精确引用，应引用 §1.1 的演讲页与 pstack 原文链接，不要引用「转成测试」这句话作为某人原话。

### 1.3 主流工程界对「注释 vs 测试」的几种立场

| 立场 | 代表来源 | 核心主张 | 对 mini-harness 的含义 |
|---|---|---|---|
| **解释 why 的注释** | Jeff Atwood《Code Tells You How, Comments Tell You Why》(2006)（[链接](https://blog.codinghorror.com/code-tells-you-how-comments-tell-you-why/)）；Ousterhout《A Philosophy of Software Design》第 12 章（社区摘录：[mattduck](https://www.mattduck.com/2021-04-a-philosophy-of-software-design.html)）；PEP 8（[Comments](https://peps.python.org/pep-0008/#comments)）：「与代码矛盾的注释比没有注释更糟」 | 代码只说明 how，注释说明 why；注释描述代码中不显然的东西，不重复代码；注释必须随代码更新 | 保留「为什么这样做/为什么不能那样做」；禁止逐行复述；改动必须同提交更新注释 |
| **Docstring 是 API 契约** | PEP 257（[链接](https://peps.python.org/pep-0257/)）：模块和导出的函数/类、公共方法应有 docstring；一行摘要说明效果，不复述签名；PEP 8（[Docstrings](https://peps.python.org/pep-0008/#documentation-strings)）；Google Python Style Guide §3.8（[链接](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings)）：docstring 应足以在不读实现的情况下写对调用，写调用语义与副作用，不写实现细节 | 公共接口必须有契约文档；私有实现不强制 docstring；docstring 不承担逐行解释 | 模块/公共 API 保留 docstring；写参数语义、默认值、单位、返回值/失败词、顺序、副作用、幂等/取消；不写实现步骤与类型签名复述 |
| **类型注解管形状，docstring 管意义** | PEP 484（[链接](https://peps.python.org/pep-0484/)）：注解是给静态检查器的，运行时不做检查；本项目 `mypy --strict` | 可静态表达的形状（可空、联合、Literal、容器元素）交给类型；单位、取值域、边界语义、失败词、顺序不变量、外部约束交给 docstring/测试 | 类型里能写的不写进 docstring；`None`/`0`/负数/空串这类「值有语义」的必须写清真值表，最好用类型/校验器收紧 |
| **可执行文档 / 测试即规格** | Python `doctest` 文档（[链接](https://docs.python.org/3/library/doctest.html)）明确把「带输入输出示例的文档」称作 literately testing / executable documentation；TDD 与本仓库 `AGENTS.md` 的判据要求 | 示例/断言可执行，才算不会腐烂的文档；doctest 把 docstring 示例当测试跑 | 适合把「小、确定、可比较」的示例放进测试；复杂交互/异步/事件日志用 pytest 判据，不硬塞 doctest |
| **少注释 / 注释是坏味道** | Kernighan & Plauger 被《Clean Code》第 4 章引用的 "Don't comment bad code—rewrite it."；Grok Bot/poteto 的 99% 禁注释与 Comment Sicko | 先用命名、结构、类型、lint 消除对注释的需求；注释会成为敷衍修复的辩解并传染给下一个 agent | 采纳「先重写再考虑注释」与「把约束编码后删注释」；但不采纳 99% 一刀切，因为本仓库大量 docstring 承载日志/协议/取消顺序等契约 |
| **本仓库既有立场** | `AGENTS.md:26`：「会被下一个 agent 照抄的『为什么』不得只活在注释里：能进 lint 错误信息就进 lint，否则进 spec/ADR。」 | why 不能只住注释；可执行/可追踪的优先 | 与 Grok Bot 的「把纠正变成 deterministic check」同向，但保留 docstring 契约与中文全角标点 |

**分工总结**：不是「注释 vs 测试」二选一，而是按「可执行性」排序：

```
命名/结构/API 设计  >  类型（mypy）  >  lint/CI 规则  >  测试  >  公共 API docstring  >  行内 why 注释  >  ADR/spec（历史与取舍）
```

越靠左越难绕过；注释只放前六层都放不下的**当前事实/契约**，且不得成为唯一真相。

---

## 2. 现状统计：`exp/agent-team-0.1.5` @ `360780c2`

### 2.1 取证方式

```bash
# 在 /tmp 拉取目标提交的独立只读副本，不碰工作区仓库
git fetch --depth=1 origin 360780c2e3af5ebcdee3dfd3df676c59ce50e963
git checkout FETCH_HEAD
# 统计脚本见附录 A；输出：
python3 /tmp/comment_stats.py /tmp/mh-360780c2
```

口径：`tokenize` 取真实 `COMMENT` token（区分独占行与行尾）；`ast` 取模块/类/函数/docstring 位置；物理行优先归入空白、独占注释、docstring、行尾注释、其余代码，互不重复计数。共 62 个 `.py`（与仓库 UAT 记录的 `mypy --strict`「62 source files」一致）。

### 2.2 总量

| 指标 | 数值 | 占比 |
|---|---:|---:|
| 物理行 | 20,076 | 100% |
| 空白行 | 2,663 | 13.26% |
| 代码行（不含注释/docstring/行尾注释行） | 15,177 | 75.60% |
| 行尾注释行（同时有代码） | 28 | 0.14% |
| 独占 `#` 注释行 | 751 | **3.74%** |
| 全部含 `#` 注释行（独占+行尾） | 779 | **3.88%** |
| docstring 行（模块+类+函数/方法） | 1,457 | **7.26%** |
| `#` 注释 + docstring 合计 | 2,208 | **11.00%** |
| docstring 节点数 | 676 | 模块 62 / 类 169 / 函数·方法 445 |

> 行内注释密度口径：`comment_only / total = 3.74%`；`comment_total / total = 3.88%`；`(comment_only + docstring_lines) / total = 11.00%`；`(comment_total + docstring_lines) / (code + comment_total + docstring_lines) = 12.84%`。  
> 作为对照，`tests/` 同类口径：110 文件、49,087 行；独占注释 554 行（1.13%），行尾 79 行，docstring 1,585 行（3.23%），合计 4.36%。测试的注释密度明显低于 `src/`。

### 2.3 按顶层模块

| 目录/模块 | 总行 | 代码行 | 独占 `#` | 行尾 `#` | docstring 行 | docstring 节点 | 注释+docstring 密度 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `cli` | 4,359 | 3,501 | 160 | 4 | 242 | 112 | 9.22% |
| `tools` | 4,277 | 3,176 | 117 | 22 | 276 | 146 | 9.19% |
| `session` | 2,921 | 2,167 | 152 | 1 | 274 | 107 | 14.58% |
| `loop` | 2,458 | 1,879 | 134 | 0 | 177 | 72 | 12.65% |
| `provider` | 1,185 | 928 | 32 | 0 | 83 | 39 | 9.70% |
| `config` | 1,040 | 780 | 50 | 0 | 101 | 30 | 14.52% |
| `events` | 839 | 591 | 37 | 0 | 68 | 43 | 12.51% |
| `components.py` | 557 | 378 | 16 | 1 | 33 | 17 | 8.80% |
| `goals.py` | 354 | 228 | 6 | 0 | 50 | 20 | 15.82% |
| `skills.py` | 320 | 240 | 9 | 0 | 24 | 18 | 10.31% |
| `verifier.py` | 294 | 257 | 0 | 0 | 6 | 3 | 2.04% |
| `recall.py` | 290 | 227 | 11 | 0 | 13 | 10 | 8.28% |
| `context` | 277 | 178 | 9 | 0 | 38 | 14 | 16.97% |
| `commands.py` | 248 | 186 | 7 | 0 | 21 | 9 | 11.29% |
| `memory.py` | 208 | 143 | 6 | 0 | 17 | 12 | 11.06% |
| `contracts.py` | 186 | 136 | 4 | 0 | 12 | 9 | 8.60% |
| `skill_providers.py` | 131 | 87 | 0 | 0 | 12 | 9 | 9.16% |
| `metering.py` | 127 | 93 | 1 | 0 | 9 | 5 | 7.87% |
| `__init__.py` | 5 | 2 | 0 | 0 | 1 | 1 | 20.00% |

注释最集中的文件：`session/host.py`（`#` 90 行 + docstring 205 行）、`loop/turn_loop.py`（94 + 151）、`cli/main.py`（89 + 107）、`config/assembly.py`（25 + 81）、`tools/subagent.py`（44 + 51）。17 个文件没有任何 `#` 注释，但全部 62 个文件都有模块 docstring。未发现注释掉的代码（唯一疑似 `provider/openai_compat.py:507` 实为解释 `trust_env=False` 的当前事实注释）。

### 2.4 docstring 覆盖

| 层级 | 有 docstring / 总数 | 覆盖率 |
|---|---:|---:|
| 模块 | 62 / 62 | **100.0%** |
| 顶层类（全部类 AST 节点 201、其中顶层 198） | 169 / 198（全量 169/201） | 85.4%（84.1%） |
| 全部函数/方法节点（含嵌套） | 445 / 866 | 51.4% |
| 顶层函数 | 351 / 475 | 73.9% |
| 其中公开顶层函数（非 `_` 开头） | 175 / 194 | **90.2%** |
| 顶层类中的方法 | 88 / 359 | 24.5% |
| 其中公开方法 | 63 / 242 | **26.0%** |

docstring 共 676 个，平均 2.16 行；其中 445 个函数/方法 docstring 里一行 287 个、多行 158 个；最长的是 `config/assembly.py:325 build_team_presets`（15 行 / 651 字符）、`loop/turn_loop.py:1270 run_turn`（13 行）、`session/host.py:1787 resume_session`（13 行）。116/676（17.2%）个 docstring、178/779（22.9%）条 `#` 注释带有 `ADR-` / `design` / `C-0x` / `§` / `spec` / `L-` / `BL-` 等追溯引用。

**解读**：这个仓库的实际风格是「模块 docstring 全覆盖 + 公开顶层函数重契约 + 核心 loop/session 用行内注释记边界与顺序」，不是「极少注释」。公开方法 docstring 只有 26% 是明显缺口（很多方法契约只写在类 docstring 或行内注释里）。

### 2.5 特殊标记

| 标记 | 数量 | 位置/说明 |
|---|---:|---|
| `TODO`（注释标记） | **0** | 正则误命中的两处是 `tools/fences.py:85,90` 里的小写 `todo` 工具名，不是 TODO 标记 |
| `FIXME` / `XXX` / `HACK` | **0** | — |
| `# type: ignore` | **3** | `cli/web.py:483`（`arg-type`）、`tools/subagent.py:226`（`assignment`）、`tools/subagent.py:506`（`valid-type`）；三条都带错误码，但都没有同行的「为什么」 |
| `# noqa` | **0** | — |
| `# pragma: no cover` | **21** | 20 条带平台说明（Windows/POSIX 专属），1 条仅写 `# pragma: no cover`（`tools/bash_tools.py:34`，紧邻 `if sys.platform == "win32":` 可从上下文看出） |

### 2.6 仓库已有注释约定盘点

| 来源 | 内容 | 缺口 |
|---|---|---|
| `AGENTS.md:26` | 「会被下一个 agent 照抄的『为什么』不得只活在注释里：能进 lint 错误信息就进 lint，否则进 spec/ADR。」 | 只约束「为什么」的归宿，不规定 docstring 写什么、不规定什么该删、不规定注释与测试的边界 |
| `pyproject.toml:43-49` | ruff `select = ["E","F","I","UP","B","SIM","C4","RUF"]`；中文全角标点；`allowed-confusables = ["：","，","；","（","）"]` | 没有 `D`（pydocstyle），没有注释/TODO 规则；`E501` 只约束行宽 ≤100 |
| `CONTRIBUTING*` / 风格指南 | **不存在**（`find . -maxdepth 2 -iname '*contributing*' -o -iname '*style*'` 为空；`docs/process/` 只有 devops-loop 两件，grep「注释/docstring/comment」为空） | 无成文注释规范 |
| `scripts/gates.sh:23-31` | 只跑 `ruff format --diff`、`ruff check`、`mypy --strict`、`coverage run -m pytest` | 对注释质量、docstring 缺省、歧义措辞均无门禁 |
| 代码实况 | 62/62 模块 docstring；中文行内注释大量引用 spec/ADR；`# type: ignore[code]` 全部带码 | 公共方法 docstring 覆盖低；存在把决策历史（日期、人裁）写进注释的例子；「关闭」这类省略宾语的措辞存在 |

**结论**：目前只有两条隐含规则（全角标点、why 不独占注释），没有任何机制阻止「注释写成第二份过期规格」。

---

## 3. 案例回放：`change/member-session-inbox` @ `e8bf0d9` + 测试支 `7ab82c9`

> **提交口径**：§1–§2 仍在 base `360780c2` 上统计；本节源码/测试/变异全部在 PR 分支 `change/member-session-inbox` @ `e8bf0d9`（`e8bf0d98ae6f9d085504075fed112a60187cd797`，父链回到 `360780c2`）与测试支 `test/member-session-inbox-criteria` @ `7ab82c9`（`7ab82c912512fb94b8c8b1345b24944c221fdc09`，父 `e8bf0d9`）上复核。`git diff --stat 360780c2 e8bf0d9` = 7 files changed, 395 insertions(+), 5 deletions(-)；`git diff --stat e8bf0d9 7ab82c9` = `tests/test_member_session_inbox.py` +220（250 → 470 行）。

### 3.1 注释位置与原文（`e8bf0d9`）

`e8bf0d9` 在 `session/host.py` 新增了 `HumanMessage`（`:501-512`）与 `deliver_human_message`（`:515-542`），docstring 位于 **`session/host.py:516-524`**；题面引用的 518-522 行正好落在「默认 0」与「三条丢弃路径」两句上：

```text
518  成员忙（这一轮还没收尾）→ 留队，等它本轮 `turn/end` 之后在轮边界按序取出；成员停在
519  轮边界等消息（`team_idle_seconds` 默认 0 也是永久等）→ 它自己的取件口在下一个轮询间隔
520  内取走并开新轮，两种情况都不碰进行中的模型请求或工具调用（只在轮边界注入）。入队不等于
521  一定取走：取消置位后跳过取件、`TEAM_BUDGET_EXCEEDED` 取件前 `break`、`settle_turn` 失败
522  提前返回，这三条路径收尾时随 Inbox 丢弃消息，不重投、不报错给投递方。根会话不走这里：
```

- 在 base `360780c2` 上，`host.py:518-522` 是 `register_child_started` 的 docstring 尾部/函数体开头（base 核对：`git show 360780c2:src/mini_harness/session/host.py | nl -ba | sed -n '515,523p'`）；PR 分支把新函数插在 `deliver_to_session` 之后，行号漂到 515-524。
- `e8bf0d9` 提交信息明确写了「修正轮末等消息注释：`team_idle_seconds` 默认 0 也是永久等待；并列出三条丢消息路径」。
- 同一分支里 **旧的歧义措辞并未同步修改**：`loop/turn_loop.py:2054` 仍写「`0` 或负数关闭、与加这个上限之前逐点等价」，调用点 `:2115` 仍写「上限默认 0（关闭）」（`e8bf0d9` 对 `turn_loop.py` 的 diff 只加了 `TurnReceiptChannel`/`emit_member_turn_receipt` 与调用，没有改这两句）。即：「关闭」的省略宾语问题在 `turn_loop.py` 仍在，但它 **不在 `deliver_human_message` 这条 docstring 里**。

### 3.2 第一问：这条注释到底错在哪

逐句对照 `e8bf0d9` 实现：

| docstring 句子（`:518-522`） | 实现/测试核对（`e8bf0d9`） | 判定 |
|---|---|---|
| 成员忙 → 留队，等本轮 `turn/end` 后在轮边界按序取出 | `deliver_human_message` 只 `inbox.append`（`:535`）；`run_session_env:2113` 在轮边界 `take_team_message`（deque `popleft`，FIFO）；`test_a_busy_member_queues_without_interrupting_the_turn` / `test_queued_messages_are_injected_in_order_at_turn_boundaries` 钉住 | 符合 |
| 成员停在轮边界等消息（`team_idle_seconds` 默认 0 也是永久等）→ 下一个轮询间隔内取走并开新轮 | `wait_team_message:2058`：`deadline = None if timeout <= 0 else ...`；`MEMBER_POLL_SECONDS = 0.02`，`while not cancel.is_set()` 内先 `take_team_message` | **符合**（默认 0 = 无死线，不是不等待） |
| 三条丢弃路径：取消置位后跳过取件、`TEAM_BUDGET_EXCEEDED` 取件前 `break`、`settle_turn` 失败提前返回 | `turn_loop.py:2113` 取消跳过取件；`:2108-2110` 预算 `break`；`:2100-2102` `settlement.failure` 提前 `return`；三条最终都经 `child_finished`（`host.py:653`）→ `drop_child`（`:600-606`）清空 Inbox | 三条均符合；但**「这三条」不穷尽**：`turn_loop.py:2094-2096` 的 `turn.stop_reason not in STOP_REASONS` 早退分支同样在取件前 `return`，最终也会被 `drop_child` 丢弃（属内核坏掉的异常路径）；若会话启动失败（`start_session` 返回失败）理论上也无人取件 |
| 不重投、不报错给投递方 | `deliver_human_message` 入队即返回 `OK`，HTTP 端点 `_post_member_message`（`cli/host.py:843-864`）回 202；之后无回调/无错误事件 | 符合（现状描述） |

**结论**：

- 在 `e8bf0d9` 上，`deliver_human_message` 这条 docstring **不是「只有 `team_idle_seconds > 0` 时才等待」**，也不是与之相反的错误；它明确写了默认 0 也永久等，**与实现一致**。如果问题指的是旧报告里那句「只有 >0 才等待」，那是 base/旧注释的转述问题；在 PR 分支的新 docstring 里已经改对。
- 如果一定要指出这条新 docstring 的毛病，只有两处小瑕疵，不是主结论：
  1. **「这三条路径」不穷尽**：漏了 `turn_loop.py:2094-2096`（内核坏 `stop_reason` 早退）这条同样丢弃 Inbox 的分支；严格说应写「至少包括」或把该分支并进去。
  2. 「永久等」没有显式补「可被消息/取消打断」，但前半句「等消息」与下一段已给出语境，歧义远小于旧的「关闭」。
- 真正仍带歧义的旧句在 `loop/turn_loop.py:2054` 与 `:2115`（「关闭」无宾语），本次 PR 没改；低成本的修法仍是把它改成「不设死线/无死线」。

### 3.3 第一问后半：默认 0 永久等待有没有测试钉住

**按提交分别看（不是同一结论）：**

| 提交 | 相关测试 | 用的 idle 值 | 是否覆盖「新路径 `deliver_human_message` → 默认 0 空闲成员」 | 证据 |
|---|---|---|---|---|
| `e8bf0d9` | `tests/test_team_idle_reclaim.py:195-215` `test_the_default_zero_keeps_the_member_idle`（base 已有；`e8bf0d9` 只改了同文件 `:177-186` 的完成通知计数，I2 未动） | `idle=None` → 0.0 | **否**：只 `_idle_member` 后观察 3 s 静默窗口（无 `session/end`、`last_seq`/字节不变），不调用 `deliver_human_message` | 钉住等待循环本身（默认 0 不结束） |
| `e8bf0d9` | `tests/test_member_session_inbox.py:171-183` `test_an_idle_member_starts_a_turn_when_a_message_arrives` | 显式 **`idle=30.0`**（`:175`） | **否**：覆盖了空闲唤醒新路径，但用的是正超时，不是默认 0 | 仅正超时路径 |
| `e8bf0d9` | `:112` 忙队列、`:153` 两条排队按序 | 默认 0.0 | **否**：消息在轮中已入队，轮边界由 `turn_loop.py:2113` 预取件 `take_team_message` 取走，不依赖 `wait_team_message` 的默认 0 行为 | 只测忙时排队 |
| `7ab82c9` | 新增后共 13 个用例；`test_every_member_turn_sends_its_own_receipt`（`tests/test_member_session_inbox.py:355-372`） | `_as_member(env)` 默认 **0.0**（`:358-359`） | **间接是**：第 1 轮 `turn/end` 后 `deliver_human_message` 第二件事，等第 2 轮 `turn/end`；若默认 0 不等待，成员收尾后不会开第 2 轮，测试超时失败 | 依赖默认 0 空闲等 + 人消息唤醒 |
| `7ab82c9` | `test_a_message_waiting_during_a_tool_call_lands_at_the_turn_boundary`（`:375-436`，默认 0） | 0.0 | **否**：消息在工具执行期入队，轮边界预取件取走 | 不经过等待循环 |

**实测变异（在 `/tmp` 副本改，工作区未动；改后已还原）**：

| 树 | 基线 | 变异：`wait_team_message` 中 `timeout <= 0` 立即 `return None` | 结果 |
|---|---|---|---|
| `e8bf0d9` | 未单独跑基线；同文件目标用例通过 | 1 failed, 15 passed | 只有 `test_the_default_zero_keeps_the_member_idle` 变红（KeyError 等成员停在 idle）；**新路径用例没有红** |
| `7ab82c9` | 22 passed in 5.92 s（13 inbox + 9 idle） | 2 failed, 20 passed | `test_the_default_zero_keeps_the_member_idle` 与 **`test_every_member_turn_sends_its_own_receipt`**（等下一轮回执超时）变红 |

**结论**：

- 默认 0 永久等待的**等待循环行为**：在 `e8bf0d9` 上仍由基层 `test_the_default_zero_keeps_the_member_idle` 钉住，且该测试能杀死「`<=0` 立即返回」的变异。
- 但基层 I2 **不覆盖新路径** `deliver_human_message`；`e8bf0d9` 自己的空闲唤醒用例用的是 `idle=30.0`，所以截止 `e8bf0d9`，「默认 0 + 新路径」没有直接断言。
- 到测试支 `7ab82c9`，`test_every_member_turn_sends_its_own_receipt` 用默认 0.0 在轮间投人消息并等下一轮，**间接**钉住了新路径（变异会红）；但它名义上测回执，失败信息是等回执超时，仍建议补一条显式名为「默认 0 空闲成员收到人消息后开新轮」的独立用例，把契约名钉清。

### 3.4 第二问：三条静默丢弃路径在 `e8bf0d9` + `7ab82c9` 的断言核查

代码行号在 `e8bf0d9` 与 `7ab82c9` 相同（两提交之间 `src/` 零改动）：

| # | 路径 | 代码位置（`turn_loop.py` / `host.py`） | `e8bf0d9` 测试里查到什么 | `7ab82c9` 新增测试里查到什么 | 有无「排队消息去向」断言 |
|---|---|---|---|---|---|
| 1 | **预算熔断** | `turn_loop.py:2108-2110` 取件前 `break`；收尾经 `host.py:653` → `:600-606` `drop_child` 清空 Inbox | `tests/test_team_policy_roster.py:237-273` `test_a_budget_cut_member_does_not_wait_for_more_messages`：`TeamBudget(max_tokens=50)` 的成员跑完一轮后断言 `stop_reason=TEAM_BUDGET_EXCEEDED`、`session/end`、`turn/start==1`。**全程没有 `deliver_human_message` / `team.deliver`，没有读 Inbox，只证明「熔断不等下一条」** | 无新增预算用例（`test_team_policy_roster` 仅 `:292-298` 等 Lead 收完回执，与丢弃无关） | **无**：未断言入队消息被丢弃、未断言投递方是否被告知 |
| 2 | **取消** | `turn_loop.py:2113` 取消时跳过取件；`:2115-2116` `wait_team_message` 因取消立刻 `None`；`:2117-2120` `break`；同走 `drop_child` | `tests/test_team_idle_reclaim.py:276-296`、`:300-321` 两条取消 idle 成员的用例：成员 Inbox 均为空；只断言单条 `session/end`、`stop_reason` 沿用、5 s 死线不等到头 | 新增 `test_an_aborted_member_turn_still_sends_a_receipt`（`tests/test_member_session_inbox.py:456-470`）：取消在途 provider，验 `stop_reason=ABORTED` 回执照发；**无排队消息**；`test_team_cancel_propagation.py` 无消息入队/inbox 断言 | **无**：没有「入队后取消」用例，也没断言取消优先时消息保留/丢弃/报错 |
| 3 | **异常提前收尾（`settle_turn` 失败）** | `turn_loop.py:2100-2102` `settlement.failure` 直接 `return`；`_run_member` finally → `child_finished` → `drop_child` | 现有成员/队列测试无一在「成员 + 排队消息」下触发 `settle_turn` 失败；`test_goal_commands.py` 只对普通会话 patch `log.append` 失败，不进 Team 收件箱 | 新增 6 用例（429、400、多轮回执、工具在途、回执唤醒 Lead、ABORTED 回执）均不触达 `settle_turn` 失败 | **无** |
| 附 | 入队即拒绝（非静默） | `deliver_human_message:529-533` 队列满返回 `TEAM_QUEUE_FULL`；端点 429 | base `test_team_messaging.py:493-512` 测过 Team 队列满不丢最旧 | 新增 `test_a_full_member_inbox_refuses_with_429`（`:308-328`）断言 429 `SESSION_BUSY`、队列长度不变、不落事件；`test_a_member_message_body_must_be_json_with_content`（`:331-352`）断言 400 不入队 | 仅覆盖「入队时显式失败」，不是三条静默丢弃路径 |

**结论**：

- **三条静默丢弃路径在 `e8bf0d9` 与测试支 `7ab82c9` 上都还没有断言**。
  - 最接近的是预算路径的 `test_a_budget_cut_member_does_not_wait_for_more_messages`，但它只断言「熔断后不再等」，没有先排一条消息再验证消息去向；
  - 取消路径只测了空 Inbox 的 idle 成员与在途 provider（7ab82c9 回执用例），没有「取消置位时 Inbox 里还有消息」的用例；
  - `settle_turn` 失败路径在 Team 成员场景完全没有测试触达。
- 因此「注释是否准确」与「契约是否有测试」要分开：`e8bf0d9` 的新 docstring 已把「三条路径丢弃、不重投、不报错」写成文档化行为（这部分与代码一致），但**测试没有钉住它**；若把 `drop_child` 改成不丢 Inbox、或改成重投/报错，现有测试静态检索下没有断言会红（未跑全量变异，只做了检索与定向运行）。若该行为是允许的已知限制，应补测试钉住「丢弃 + 不报错」，防止以后无意改成静默重投；若要提高可靠性，则先改契约再补测试。
- 另：`e8bf0d9` docstring 说「这三条路径」，但第 4 条 `turn_loop.py:2094-2096`（`turn.stop_reason not in STOP_REASONS` 早退）也会走 `drop_child` 清空 Inbox；补测试时建议一并明确它属于哪类契约（当前视为内核坏掉，不写 `session/end`）。

### 3.5 对原两问的直答

1. **这条注释到底错在哪**：在 `e8bf0d9` 上，`deliver_human_message` 的 docstring 已明确写「`team_idle_seconds` 默认 0 也是永久等」，与 `wait_team_message` 实现一致；它**不是与实现不符，也不是「只有 >0 才等待」的措辞歧义**。旧歧义仍在 `loop/turn_loop.py:2054`、`:2115` 的「关闭」（未随本 PR 改）；新 docstring 仅有两处小瑕疵（「三条路径」未穷尽 2094-2096 分支；「永久等」未补「可被消息/取消打断」）。
2. **默认 0 的测试钉住**：等待循环本身在 `e8bf0d9` 由 `test_the_default_zero_keeps_the_member_idle` 继续钉住（能杀「`<=0` 立即返回」变异）；但**该基层测试不覆盖 `deliver_human_message` 新路径**，`e8bf0d9` 的空闲唤醒用例用的是 `idle=30.0`。到 `7ab82c9`，`test_every_member_turn_sends_its_own_receipt` 以默认 0.0 间接覆盖了新路径（变异下同样变红），仍建议补一条显式的默认 0 空闲唤醒用例。
3. **三条静默丢弃路径**：在 `e8bf0d9` 与 `7ab82c9` **均无断言**。预算路径只有「熔断不等下一条」的测试（无消息入队）；取消路径全是空 Inbox 用例；`settle_turn` 失败路径无 Team 成员测试触达。`e8bf0d9` 的 docstring 与实现一致并明确承认丢弃，但测试尚未把这一行为钉住。

---

## 4. 给 mini-harness 的可执行注释规范（建议稿）

> 目标：保留本仓库已有的高价值 docstring/why 注释，删掉会腐烂的复述型注释，并让每条规范性句子都有执行器。以下内容可直接作为 `docs/reference/comment-style.md` 与 PR 自查清单；是否进 `AGENTS.md` 由人裁（`AGENTS.md` 有一进一出额度，建议只沉淀一句原则，细节放文档 + lint）。

### 4.1 四层分工：什么由什么负责

| 载体 | 负责 | 不负责 | 例子 |
|---|---|---|---|
| 代码结构 / 命名 / API | 让大多数错误难以表达 | 不承担外部事实与历史 | 用 `Literal`/枚举替代魔法字符串；重构掉需要注释的绕行 |
| 类型注解（`mypy --strict`） | 形状、可空、联合、容器元素、返回类型 | 单位、默认值语义、失败词、顺序、外部平台行为 | `timeout: float` 不说明 `0` 的含义 |
| lint / CI | 可机械判定的风格与禁令 | 语义取舍 | ruff `E/F/I/UP/B/SIM/C4/RUF`；未来可加 `PGH003` 等 |
| 测试（pytest） | **可观察行为的值与边界**；每个「只有/一律/从不/顺序」的判据 | why 的历史、外部约束来源 | `test_the_default_zero_keeps_the_member_idle` |
| 公共 API docstring | 调用者不读实现就能用对：做什么、参数语义/单位/默认值/取值域、返回/失败词、副作用、顺序/幂等/取消、相关 spec | 实现步骤流水账、类型签名复述、变更历史 | `wait_team_message` 的 docstring（需修措辞） |
| 行内 `#` 注释 | 当前代码里不显然的 why：外部平台/依赖约束、并发顺序、失败语义、为什么不能用更直观写法 | 逐行复述、注释掉的代码、日期叙事 | `host.py:559`「Inbox 一起丢掉（C-07）」 |
| ADR / spec / design | 取舍、代价、被否决方案、历史 | 当前调用契约的唯一副本 | `docs/adr/NNNN-*.md`、`openspec/...` |

**硬规则（可审查）**：

- **R1 规范性句子必须有执行器**：docstring/注释中出现「只有 / 仅当 / 一律 / 总是 / 从不 / 默认 / 永久 / 先于 / 后于 / 至多 / 幂等 / 不丢」等断言时，必须能指出一条测试（写测试名或路径）或一条类型/lint/CI 规则；指不出就补测试，或把句子降级为「外部事实 + 来源链接」。
- **R2 不写第二份规格**：同一行为的事实只在「测试/类型/lint/docstring/spec」中有一个权威位置；docstring 可摘要并指向 spec，但不得与测试冲突；改动行为先改测试，再改 docstring。
- **R3 省略宾语/含糊词禁用**：`关闭`、`开启`、`默认`、`支持`、`处理` 这类词单独出现不算语义；必须写「对什么输入、发生什么可观察结果」。例：禁「0 关闭」，写「`<= 0` 表示不设死线，等待直到收到消息或取消」。
- **R4 长度预算**：行内 why 注释 ≤ 2 行；函数内块注释 ≤ 4 行；超过 4 行的论证搬去 ADR/spec/design，注释只留一句现状 + 链接。docstring 不设硬行数上限，但只写契约，不写实现步骤。
- **R5 中文与标点**：沿用仓库规范——注释/docstring/用户可见字符串用中文全角标点（`：，；（）`），标识符与代码字面量保持原样；不因为 ruff RUF001 把标点改成半角。

### 4.2 必须写（Must）

1. **模块 docstring**：每个 `.py` 文件首行或首段说明模块职责/边界（现有 62/62 已做到，保持）。一句话职责 + 可选「不负责什么/依赖方向」。
2. **公共 API docstring**：
   - 顶层公开函数、公开类、公开方法（被其他模块/CLI/协议/工具调用者使用的）必须有 docstring。
   - 内容必须覆盖（有则写，无则省略，不要凑模板）：
     - 一句话效果（动词开头，句号结尾）；
     - 参数语义：单位、默认值、取值域、`None`/`0`/负数/空值的**可观察后果**；
     - 返回/失败结果词（如 `TEAM_QUEUE_FULL`、`CONFIG_INVALID_VALUE`）及触发条件；
     - 副作用与写面（写日志、发 SSE、改 `state.inboxes`、起后台任务）；
     - 顺序/并发不变量（取件先于死线、取消先于两者、单写者）；
     - 相关 spec/ADR（不带历史叙事，只写当前约束来源）。
   - 私有函数不强制 docstring，但若被多处调用且名字不足以说明契约，按公共 API 降低一档写简短契约。
3. **非显然的常量/字段语义**：模块级常量、`SessionSettings` 这类配置字段，若取值有边界语义，必须写**真值表**（哪个值 = 什么可观察结果），优先用类型/校验器/validator 收紧到不需要注释。
4. **代码与类型/测试都表达不了的当前 why**：
   - 外部平台/依赖/协议强制（Windows/POSIX 差异、SSE keepalive、trust_env=False、第三方库 quirk）；必须带来源链接或 ADR 号；
   - 并发/顺序/取消理由（为何先 take 后 deadline、为何取消优先）；
   - 有意违反直觉但与规格一致的行为（"这里不重试，因为 B 不变量要求失败也是结果"）。
5. **指令类注释必须可追踪**：
   - `# type: ignore[code]`：必须带错误码 + 一行理由（为什么无法用 cast/收窄/类型别名替代）；
   - `# pragma: no cover`：必须带不可达原因（如 `Windows 专属，POSIX 门禁机不可达`）；
   - `# TODO(...)` / `FIXME`：必须带负责人或 issue/task 编号与触发条件；无追踪号的 TODO 不允许进 `src/`；
   - 临时兼容分支：写清「删掉它的条件」与对应的 spec/ADR。

### 4.3 可以写（Should / Allowed）

- 复杂算法或非显然数据变换前的一段「做什么 + 为什么这个顺序」块注释（≤4 行）；
- 长 docstring 里的调用示例（要是可运行/可核对的；如果会腐烂就放到测试而非 docstring）；
- 引用规格编号的短注释（如 `# C-10`、`# ADR-0072`），但编号必须能定位到当前有效的 spec/ADR，不引用已归档/已推翻条目；
- 文件内的分区标题（如 `# --- I1：超时真的回收（主判据） ---`），仅在测试文件或超长文件中使用，不写空泛口号。

### 4.4 不要写（Must Not）

1. **逐行复述代码**：`# 读取文件`、`# 自增 i`、`# 返回结果`、把 `if` 条件翻译成中文。
2. **docstring 复述类型签名**：参数类型、可空性交给 `mypy`；docstring 只写类型表达不了的意义（单位、默认值语义、范围、顺序、失败词）。
3. **步骤流水账**：把函数体按行翻译成 1./2./3.；测试名和代码已说明的步骤不再复述。
4. **把约束只写在注释**：注释写「必须/只有/永远」，但代码没有断言、测试没有判据、lint 不检查——按 R1 处理。
5. **变更历史与日期叙事**：`# 2026-12-01 人裁……`、`# 以前是……现在改成……` 搬去 ADR/spec 或 commit message；注释只写当前事实。
6. **注释掉的代码**：直接删；需要保留历史用 git。
7. **含糊词/无宾语的真值表**：`0 关闭`、`默认开启`、`超时处理`；必须写可观察结果。
8. **无错误码的 `type: ignore`、无理由的 `pragma: no cover`、无追踪号的 `TODO/FIXME`**。
9. **把测试断言改写成散文放在 docstring 充当"文档测试"**：要多值/异步/日志断言就写 pytest；只有真正适合 doctest 的纯函数小例子才放 docstring 示例。
10. **大段解释「为什么不选另一个方案」**：取舍进 ADR；注释最多一句「见 ADR-XXXX」。

### 4.5 模板（直接抄）

**模块**

```python
"""<模块一句话职责>。

边界：<不负责什么 / 依赖方向 / 对外暴露面>。
"""
```

**公共函数 / 方法**

```python
async def wait_team_message(
    env: SessionEnv, cancel: asyncio.Event, timeout: float = 0.0
) -> AgentMessage | None:
    """成员在轮边界阻塞等一条团队消息；取消已置位时立刻返回 `None`。

    `timeout` 单位秒：`<= 0` 不设死线，循环到取到消息或取消（默认 `0.0` 即此行为）；
    `> 0` 按单调时钟设死线，到点返回 `None`，调用点据此按最后一轮 `stop_reason` 收尾。
    顺序不变量：先取件、后判死线；取消优先于两者。取件口只有 `take_team_message` 一个，
    消息由接收方自己开新轮并落账（ADR-0072）。

    判据：`tests/test_team_idle_reclaim.py::test_the_default_zero_keeps_the_member_idle`
    与 `::test_the_idle_timeout_reclaims_the_member_and_returns_the_quota`。
    """
```

> 与现文相比只做三件事：把「关闭」改成「不设死线」；写明默认 `0.0` 的可观察行为；把判据测试名挂上。**不写实现代码**（`deadline`/循环体自明）。

**常量 / 配置字段**

```python
# 成员空闲上限（秒）：`0.0` = 不设死线（永久等待，可被消息/取消打断）；`> 0` = 到点回收。
# 负数/非有限值在装配期拒绝（CONFIG_INVALID_VALUE）；见 team_idle_reclaim spec。
team_idle_seconds: float = 0.0
```

**Why 注释（≤4 行，带来源）**

```python
# 为什么先 take 再判死线：同一事件循环里两者之间没有 await；反过来会在死线瞬间
# 把已入队的消息留到下一次循环外，破坏"取件优先"（C-10）。
```

**指令类**

```python
# 上层的 validator 已把 sandbox 收紧到 Literal 值域；mypy 看不到跨函数收窄。
sandbox = request.sandbox  # type: ignore[assignment]

def _mute_console_cancel() -> None:  # pragma: no cover - Windows 专属，POSIX 门禁机不可达
```

### 4.6 「句子 → 执行器」转换表

| 注释里写了 | 优先执行器 | 若无法执行 |
|---|---|---|
| 「只有 X 时……」 | 测试：X 成立/不成立两侧各一条；或类型收敛 | 改写成当前可观察事实；不要把限制藏注释 |
| 「默认 0……」 | 测试：默认值行为的静默窗口或返回值；配置域测试 | 至少写清真值表 + 指测试名 |
| 「一律 / 从不 / 永远」 | 参数化测试 + 反例；或 `assert`/`raise` 在边界 | 删掉绝对词，写成实际覆盖范围 |
| 「先 A 后 B / 取消优先」 | 时序测试（I3/I5 模式）+ 变异能杀死顺序翻转 | 用状态机/结构消除歧义 |
| 「幂等 / 只写一次 / 不重复」 | 调用两次断言记录数与状态；见 S 单写者测试 | 写清幂等范围与竞争条件 |
| 「平台/依赖强制」 | 平台条件测试或 `pragma: no cover` + UAT/真实端点记录 | 注释带来源 URL/ADR + 不可达原因 |
| 「为什么不选 B」 | ADR 记录取舍；PR 说明 | 注释只留一句「见 ADR-XXXX」，不展开 |
| 「TODO 以后做」 | issue/task 编号 + owner；门禁可 grep | 不允许无编号 TODO 进 `src/` |

### 4.7 开发工程师交付自查清单（直接贴 PR 描述）

- [ ] **模块与公共面**：新增/修改的模块有 docstring；新增/修改的公开函数、公开类、公开方法有契约 docstring（做什么、参数语义/单位/默认值/边界、返回/失败词、副作用、顺序/取消、spec 引用）。
- [ ] **不重复类型**：docstring 没有复述 `mypy` 已知的类型签名/可空性；类型能表达的已写进注解。
- [ ] **规范句有执行器**：逐条搜自己新增/修改的注释与 docstring 中的「只有/仅当/一律/总是/从不/默认/永久/先于/后于/至多/幂等/不丢」，每条能指出测试名或 lint/类型规则；指不出的已补测试或改写。
- [ ] **边界值写真值表**：`0` / `None` / 负数 / 空串 / 空队列 / 满队列 / 超时 / 取消 / 重复调用，写成可观察结果，没有「关闭/开启/处理」这类无宾语词。
- [ ] **删糖**：没有逐行复述代码、步骤流水账、注释掉的代码、带日期的历史叙事、与测试重复的断言描述；块注释 ≤4 行、行内 why ≤2 行，超出已搬 ADR/spec。
- [ ] **指令合规**：新增 `# type: ignore[code]` 带码 + 理由；新增 `# pragma: no cover` 带不可达原因；新增 `TODO/FIXME` 带 issue/owner；未引入无码 ignore 或无追踪 TODO。
- [ ] **同步更新**：行为变更导致旧注释/docstring 失效的，同一提交内改掉（不是"下次顺手"）；改行为先有红灯测试，再改实现与 docstring。
- [ ] **测试覆盖到句子**：public 契约的默认值/边界/失败路径有测试；异步/时序类契约用轮询/静默窗口/变异验证，不用"看起来对"背书。
- [ ] **变异可杀**：把本次改动的关键分支改坏（包括 `<=0` 边界、`cancel` 优先、提前 `break/return`、队列清理），至少一条测试变红；存活的先补判据。
- [ ] **命令全绿**（照 `AGENTS.md`）：
  ```bash
  uv run ruff format --diff src tests
  uv run ruff check src tests
  uv run mypy --strict src
  uv run coverage erase
  uv run coverage run -m pytest -q
  uv run coverage combine
  uv run coverage report --fail-under=94 --show-missing
  ```
- [ ] **（若触碰成员消息/收尾）契约单列**：明确写下「成员结束（预算熔断/取消/异常）时 Inbox 中未取消息：投递 / 显式失败 / 允许丢弃并记录」三选一的决定与对应测试；未决定不合并。

### 4.8 对现有代码的落地建议（不改代码，仅优先级）

1. **先修措辞与真值表（低成本）**：`turn_loop.py:2035-2037` 与 `:2093` 把「关闭」改为「不设死线/无死线」，并挂上 I1/I2 测试名；`host.py:559` 的 Inbox 丢弃说明补一句边界：「已入队但未取的消息随条目清空，不写日志」。
2. **补契约测试（中成本，但最值得）**：三条丢消息路径 + 一条超时前不丢消息的正例；先由人裁定期望语义（投递优先 / 显式失败 / 允许丢弃并记录），再写红绿测试。建议直接作为独立 change，不混进注释清理。
3. **补齐公共方法 docstring**：当前公开方法 63/242（26.0%）；只补被跨模块/协议调用的方法（不是所有 `_` 方法），按 §4.5 模板写契约，不写实现。
4. **给指令加纪律**：现存 3 条 `# type: ignore` 加一行理由；`bash_tools.py:34` 的 `pragma` 补「Windows 专属」；未来在 CI 可考虑 ruff `PGH003`（要求 type ignore 带码）与自定义 grep（禁止无编号 TODO、禁止 `src/` 出现裸 `pragma: no cover`）。
5. **不要做的**：不要为了对齐 Grok Bot 去一刀切删掉 2,208 行 docstring/注释——本仓库的日志/协议/取消顺序契约很多无法用类型表达，删了会让 `loop/`、`session/` 的边界退回口口相传；也不要新增 `D`（pydocstyle）全量强制（现有私有函数覆盖低，会制造大量形式性 docstring）。先按 §4.2 的「公共 API 必须、私有按需」推进。

---

## 附录 A：统计脚本（可复现）

```python
# /tmp/comment_stats.py 的核心逻辑（在目标 checkout 根目录执行）
import ast, io, sys, tokenize
from collections import Counter
from pathlib import Path

root = Path(sys.argv[1]) / "src"
for path in sorted(root.rglob("*.py")):
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    tree = ast.parse(text)
    doc_ranges = set()
    def add_doc(node):
        b = getattr(node, "body", [])
        if b and isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) \
                and isinstance(b[0].value.value, str):
            d = b[0]
            doc_ranges.update(range(d.lineno, (d.end_lineno or d.lineno) + 1))
    add_doc(tree)
    for n in ast.walk(tree):
        if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            add_doc(n)
    comment_lines = {}
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.COMMENT:
            prefix = text.splitlines()[tok.start[0] - 1][:tok.start[1]]
            comment_lines[tok.start[0]] = (tok.string, prefix.strip() != "")
    blank = sum(1 for l in lines if not l.strip())
    comment_only = sum(1 for s, inline in comment_lines.values() if not inline)
    inline = sum(1 for s, inline in comment_lines.values() if inline)
    doc_lines = sum(1 for i in doc_ranges
                    if lines[i - 1].strip() and i not in comment_lines)
    code = sum(1 for i in range(1, len(lines) + 1)
               if lines[i - 1].strip() and i not in doc_ranges and i not in comment_lines)
    # 汇总：total=len(lines), blank, code, comment_only, inline, doc_lines
```

实际运行输出（摘要）：`files=62`；`total=20076`；`blank=2663`；`code=15177`；`comment_only=751`；`inline=28`；`comment_total=779`；`docstring_lines=1457`；`docstring_nodes=676`。

## 附录 B：证据命令清单

```bash
# 1) 目标提交与文件
git rev-parse 360780c2        # 360780c2e3af5ebcdee3dfd3df676c59ce50e963
# 2) 引用位置核对
git show 360780c2:src/mini_harness/session/host.py | nl -ba | sed -n '515,523p'
git show 360780c2:src/mini_harness/session/host.py | grep -n "team_idle"   # 无输出
git show 360780c2:src/mini_harness/loop/turn_loop.py | nl -ba | sed -n '2027,2047p;2072,2102p'
git show 360780c2:src/mini_harness/session/host.py | nl -ba | sed -n '470,498p;556,562p;599,610p'
# 3) 现有规范
git show 360780c2:AGENTS.md | nl -ba | sed -n '21,27p'
git show 360780c2:pyproject.toml | nl -ba | sed -n '38,56p'
git show 360780c2:scripts/gates.sh | nl -ba | sed -n '20,35p'
# 4) 测试与变异（在 /tmp 副本执行，不碰工作区）
cd /tmp/mh-360780c2
UV_FROZEN=1 uv run --frozen pytest tests/test_team_idle_reclaim.py -q
# 基线：9 passed；把 wait_team_message 的 `timeout <= 0` 改成 `return None` 后：
# 1 failed, 8 passed（test_the_default_zero_keeps_the_member_idle）
```

## 附录 C：局限与未验证项

- 工作区仓库为浅克隆（`main@dd45448`），目标提交另拉在 `/tmp/mh-360780c2`；未修改工作区跟踪文件、未 push、未跑全量测试（仅跑了 `tests/test_team_idle_reclaim.py` 与一次局部变异）。
- 未取得演讲视频逐字稿/字幕，引用的是官方演讲页转录文本与 pstack 原始 Markdown；「不写注释、把注释转成测试」未找到一字不差的原始出处，按 §1.2 标注为二手压缩。
- 三条丢消息路径为静态源码核对 + 现有测试检索结论；未为它们补跑新测试（调研不写代码）。是否构成 bug 取决于人裁定的消息可靠性契约。

---

## 外部来源（按引用顺序）

- [AI Engineer — All Code Is Slop (Except Mine) — Lauren Tan, SpaceXSI](https://ai.engineer/talks/O_zcc6Xl12g-all-code-is-slop-except-mine)
- [YouTube — O_zcc6Xl12g](https://www.youtube.com/watch?v=O_zcc6Xl12g)
- [pstack / no-comments SKILL.md](https://raw.githubusercontent.com/cursor/plugins/main/pstack/skills/no-comments/SKILL.md)
- [pstack / comment-sicko.md](https://raw.githubusercontent.com/cursor/plugins/main/pstack/agents/comment-sicko.md)
- [pstack README](https://github.com/cursor/plugins/tree/main/pstack)
- [Jeff Atwood — Code Tells You How, Comments Tell You Why](https://blog.codinghorror.com/code-tells-you-how-comments-tell-you-why/)
- [PEP 257 — Docstring Conventions](https://peps.python.org/pep-0257/)
- [PEP 8 — Comments / Docstrings](https://peps.python.org/pep-0008/#comments)
- [Google Python Style Guide — 3.8 Comments and Docstrings](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings)
- [PEP 484 — Type Hints](https://peps.python.org/pep-0484/)
- [Python docs — doctest](https://docs.python.org/3/library/doctest.html)
- [A Philosophy of Software Design 摘要（社区）](https://www.mattduck.com/2021-04-a-philosophy-of-software-design.html)
- [teamday 二手整理](https://www.teamday.ai/ai/lauren-tan-spacexsi-grok-bot-11000-agent-prs-lint-rules)
- [Sulat 二手报道](https://news.sulat.com/2026/11/16/lauren-tan-ai-engineer-talk/)
