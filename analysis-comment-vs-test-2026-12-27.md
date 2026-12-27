# 注释与测试的分工：出处核实、仓库实测与 mini-harness 注释规范

**日期**：2026-12-27　**性质**：只读调研（不改仓库代码、不 push）  
**对象**：`exp/agent-team-0.1.5` @ `360780c2e3af5ebcdee3dfd3df676c59ce50e963`  
**证据口径**：文中「实测」均给出命令或脚本；外部来源区分「一手」与「二手转述」。

---

## 0. 结论先行

1. **方法论出处可查，但用户给的句子不是原话。** 可追溯到 Lauren Tan（@poteto，SpaceXSI / Grok Bot 团队）2026-11-11 在 AI Engineer Code Summit 2026 的演讲《All Code Is Slop (Except Mine)》，以及她开源的 pstack 里的 `/no-comments` + Comment Sicko。她的实际主张是：**Grok Bot 团队禁掉约 99% 的注释；每次纠正 agent 时，把纠正变成 deterministic check（lint 规则、类型、API 设计、测试）或代码结构，然后再删注释**；并非「一律不写注释」或「全部转成测试」。公共 API 契约 docstring、外部平台/依赖强制的非显然行为、issue/RFC 链接等仍在保留清单里。
2. **仓库现状是「docstring 为主、行内注释少而集中」**：`src/` 62 个文件、20,076 物理行；行内 `#` 注释 779 行（3.88%，其中独占行 751 行 = 3.74%，行尾 28 行）；docstring 1,457 行（7.26%）；两者合计占物理行 11.00%。模块 docstring 62/62（100%），顶层公开函数 docstring 175/194（90.2%），公开方法 63/242（26.0%）。`TODO/FIXME/XXX/HACK` 0 条；`# type: ignore` 3 条（均带错误码）；`# pragma: no cover` 21 条（20 条带平台说明）。仓库没有成体系的注释规范：只有 `AGENTS.md:26` 一句「为什么不得只活在注释里」和 `pyproject.toml:43-49` 的中文全角标点约定；没选 ruff `D`（pydocstyle），无 CONTRIBUTING，无 TODO lint。
3. **案例回放先纠一个事实前提**：在 `360780c2` 上，`src/mini_harness/session/host.py:518-522` 位于 `register_child_started` 的 docstring 尾部/函数体开头，不是 `team_idle_seconds` 的注释；`host.py` 里根本没有 `team_idle_seconds` 这个词。对应语义在 `loop/turn_loop.py:2027-2047`，原文是「`0` 或负数关闭、与加这个上限之前逐点等价」，问题在「关闭」没有宾语（关闭的是上限，不是等待）。行为与测试一致：默认 `0` 永久等待，已有测试 `test_the_default_zero_keeps_the_member_idle` 钉住；实测把实现改成 `timeout <= 0` 立即返回 `None` 后，该测试变红（1 failed / 8 passed）。**所以默认 0 这一条属于「注释措辞歧义/跟不上实现」，不是「没有可断言的契约」。** 但**排队消息在预算熔断、取消、异常提前收尾时会被 `drop_child` 静默丢掉**，这三条路径没有测试钉住——这是真实的契约缺口；此时「删注释、靠测试」不会暴露问题，因为测试根本没断言它。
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

## 3. 案例回放：那条注释、默认 0、三条丢消息路径

### 3.1 先核实引用位置（题面与仓库不一致）

在 `360780c2` 上实测：

```bash
git show 360780c2:src/mini_harness/session/host.py | nl -ba | sed -n '515,523p'
# 517  `name` / `preset` 非空时这条是成员（C-06）：`roster_root` 取父会话 id。同一 roster
# 518  内重名不登记、返回 `False`（查重与写入在同一次同步调用里，没有两个同名都成功的
# 519  窗口）；结果词由调用方给，宿主不持词表（C-06 design F3）。
# 520  """
# 521  session_id = env.log.session_id
# 522  roster_root = env.settings.parent_session_id if name is not None else None
grep -n "team_idle" src/mini_harness/session/host.py   # 无输出
```

- `host.py:518-522` 是 `register_child_started` 的 docstring 结尾和函数体开头，不是 `team_idle_seconds` 的注释。
- `host.py` 全文没有 `team_idle_seconds`；该字段只存在于：
  - `loop/settings.py:156`：`team_idle_seconds: float = 0.0`
  - `loop/turn_loop.py:2094`：调用 `wait_team_message(env, cancel, env.settings.team_idle_seconds)`
  - `session/assembly.py:558`、`config/assembly.py:627`、`tests/test_team_idle_reclaim.py`
- 语义附近的两条注释原文是：
  - `loop/turn_loop.py:2035-2037`（`wait_team_message` docstring）：「`timeout`（BL-03）是空闲上限的秒数：`0` 或负数关闭、与加这个上限之前逐点等价；正数时按**单调时钟**的死线判定，到点返回 `None`……取件先于死线、取消先于两者。」
  - `loop/turn_loop.py:2093`（调用点）：「成员在轮边界阻塞等消息（C-10）：这就是可观察的 `idle`；上限默认 0（关闭）。」

**所以题面那句「只有 `team_idle_seconds > 0` 时才等待」不是仓库里的原句**；它更像是把「关闭」读成「关闭等待」后的转述。仓库原文的毛病是**省略了宾语**：关闭的是「空闲上限/死线」，不是「等待」。下文按这个真实位置分析，并保留题面的判断问题。

### 3.2 实际语义（`turn_loop.py:2039-2047`）

```python
deadline = None if timeout <= 0 else time.monotonic() + timeout
while not cancel.is_set():
    message = take_team_message(env)
    if message is not None:
        return message
    if deadline is not None and time.monotonic() >= deadline:
        return None
    await asyncio.sleep(MEMBER_POLL_SECONDS)
return None
```

| 输入/状态 | 实际行为 |
|---|---|
| `timeout <= 0`（含默认 `0.0`、负数） | `deadline = None`：**无死线**，循环直到取到消息或 `cancel` 置位；即「永久等待（可被取消/消息打断）」，不是「不等待」 |
| `timeout > 0` | 单调时钟死线，到点返回 `None`，调用点 `break` → `session/end`，终态词沿用最后一轮 `stop_reason` |
| `cancel` 已置位 | `while not cancel.is_set()` 不进入，立刻返回 `None`（取消优先于消息） |
| 消息在死线前入队 | 每次循环先 `take_team_message`，取件优先于死线；由于取件与死线判断之间没有 `await`，单事件循环下不存在「取件后、判死线前」被其他协程插入的窗口 |
| 非成员（`team_member_name is None`） | 调用点不进 `wait_team_message`（`turn_loop.py:2092`），行为不变 |

### 3.3 现有测试钉住了什么

| 行为 | 测试 | 行号 | 断言 |
|---|---|---|---|
| `timeout > 0` 到点回收 | `test_the_idle_timeout_reclaims_the_member_and_returns_the_quota` | `tests/test_team_idle_reclaim.py:155-184` | 到点后 `session/end`、`/sessions` 为 `ended`、活表/额度收敛、完成通知 1 条 |
| 默认 `0` 保持空闲（不结束） | `test_the_default_zero_keeps_the_member_idle` | `:190-210` | 3 s 静默窗口内 `last_seq` 不变、无 `session/end`、日志字节全等、条目仍在 |
| 死线前消息唤醒新轮 | `test_a_message_before_the_deadline_opens_a_new_turn` | `:215-235` | `turn/start` +1、尚未 `session/end` |
| 取消优先、只收尾一次、词沿用 | `test_cancelling_an_idle_member_around_the_deadline_ends_it_once` 等两条 | `:271-315` | 只有一条 `session/end`、`stop_reason` 等于最后 `turn/end`、5 s 死线不等到头 |
| 配置取值域 `0/负数/NaN/Inf/错拼键` | `test_the_idle_timeout_config_domain` 等 | `:323-358` | `None/{}` → 0.0；负数/非有限值 → `CONFIG_INVALID_VALUE`/`INVALID_ARGUMENT` |

**实测变异**（在 `/tmp` 副本中改，不改工作区；改完已还原）：

```text
基线：9 passed in 5.13s
变异：wait_team_message 中 `timeout <= 0` 改为立即 `return None`（模拟「只有 >0 才等待」）
结果：1 failed, 8 passed in 1.54s
      FAILED tests/test_team_idle_reclaim.py::test_the_default_zero_keeps_the_member_idle
      KeyError: '...'（_wait_until 等成员停在 idle 时，成员已被提前收尾摘除）
```

### 3.4 三条静默丢消息路径（源码核对）

`deliver_to_session`（`session/host.py:470-498`）的 docstring 说「队列满时显式失败，不静默丢、不覆盖已有消息」——这只保证**入队瞬间**；成员结束时 `drop_child` 会把整个 Inbox 丢掉（`host.py:556-562`：「它的 Inbox 一起丢掉（C-07）」）。从 `run_session_env` 到 `drop_child` 的路径里，有 **3 类触发原因、4 个提前退出分支**会把已入队的消息静默丢弃（接收方日志里没有 `user/message`，发送方已收到 `OK`）：

| # | 触发 | 代码位置 | 消息去哪了 |
|---|---|---|---|
| 1 | **预算熔断**：`member and turn.stop_reason == STOP_TEAM_BUDGET_EXCEEDED` | `loop/turn_loop.py:2086-2088` `break`，跳过 `take_team_message` | 队列留在 `state.inboxes`；`_run_member` finally → `child_finished` → `drop_child`（`host.py:609`，`556-562`）清空 Inbox |
| 2 | **取消/停止**：`cancel.is_set()` 时 `message = None`，随后 `wait_team_message` 因取消立刻返回 `None` | `loop/turn_loop.py:2091`、`2095-2098`；`2039-2047` | 同上：未取的消息随 `drop_child` 丢弃 |
| 3 | **异常提前收尾**：`turn.stop_reason not in STOP_REASONS` 直接 `return`；或 `settle_turn` 返回 `failure` 直接 `return` | `loop/turn_loop.py:2075-2077`、`2082-2083` | 未到取件分支就退出，`_run_member` finally 仍执行 `drop_child`，Inbox 静默丢弃 |

> 说明：正常超时路径（`timeout > 0` 到点）**不会**丢当时队列里已有的消息，因为每轮循环先取件、后判死线，且两者之间无 `await`；这条不变量是 `wait_team_message` 成立的关键。  
> 现有测试覆盖：`tests/test_team_messaging.py:493-512` 只钉了「第 65 条拒绝且队列不变」（显式 `TEAM_QUEUE_FULL`）；`tests/test_team_idle_reclaim.py` 的取消用例都从空 Inbox 开始。**没有任何测试断言上述 3 条路径下排队消息应被投递、应被退回、还是允许丢弃**。

### 3.5 判断：注释跟不上实现，还是实现没有可断言的契约？

**分两层回答：**

1. **对「默认 0 也永久等待」这一句：是注释措辞歧义/跟不上实现，不是没有可断言的契约。**
   - 实现行为是确定的、可观察的（成员停在 idle，不写 `session/end`，日志字节不变），并且已被 `test_the_default_zero_keeps_the_member_idle` 钉住。
   - 如果按「不写注释、把注释里的断言写进测试」做：把错误说法「`timeout <= 0` 不等待」写成测试（例如断言成员立刻结束），它会与现有 I2 冲突并变红；把正确契约写成测试，它现在通过，且实测能杀死「`<=0` 立即返回」的变异。所以**这类错误会被测试抓住**——前提是你真的把句子编码成断言，而不是只删注释。删除注释本身不会让任何测试变红，因为测试从不读注释。
   - 真正要改的是措辞：把「`0` 或负数关闭」改成带宾语的**可观察真值表**（见 §4.5 模板），并把边界值测试名写进 docstring 或紧邻测试。

2. **对「丢消息路径三条」：这是真实的契约缺口，删注释靠测试不会自动抓住。**
   - 现有测试没有断言成员在预算熔断/取消/异常收尾时 Inbox 里消息的归属；`drop_child` 有意清空 Inbox，注释只说「不可寻址后不留孤儿消息」，没有说明「已接受但未取的消息算不算丢失、要不要先通知发送方/写事件」。
   - 这不是「实现没有可断言的契约」的绝对说法——行为完全可以断言（例如：成员收尾前必须把 Inbox 中可投递消息落成 `user/message`，或 `send_message` 在目标进入收尾后必须返回显式失败码，或允许丢弃但必须在成员日志/发送方结果里记一条 `TEAM_TARGET_UNKNOWN`/新结果词）。问题是**当前没有选定契约、没有测试、注释也没把它讲清**。在这种地方，「不写注释、靠测试」反而危险：删掉提醒后三条路径继续静默丢，测试仍然全绿。
   - 正确做法：先由人裁决三条路径的期望语义（投递优先 / 显式失败 / 明确允许丢弃并记录），补至少三条判据（外加一条正常超时不丢消息的判据），再让注释退化为一句指向 spec/测试的短句。

**一句话**：该案例一半是「注释措辞不清」（默认 0），可用测试与类型钉死；一半是「契约未被选定、也未被测试覆盖」（三条丢消息路径），这正是注释与测试都必须服务的东西，不能靠删注释解决。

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
