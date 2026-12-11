# Loop Lessons

教训的**收件箱与活跃区**。机制照 `universal-work-loop` 的 Learning Gate：每次里程碑收尾或 `code-review` 之后扫一遍证据，把可复用的信号写进这里；**AGENTS.md 只接收晋升后的压缩规则，且每次晋升必须同时删掉或压缩 AGENTS.md 里的一条旧内容（一进一出）**。

`Status`：`inbox`（待消化）| `active`（每次进入本项目工作都读）| `promoted`（已写进 AGENTS.md）| `rejected`。

## Active Lessons

现在只有这五条会常驻；其余留在收件箱。

1. **词表类规格必须配「每个值都可达」的测试**。M1 的 `turn/end.stop_reason` 从成功路径倒推，漏了 `TOOL_CALLS`；`ABORTED` 写了却不可达，直到实现才暴露。
2. **写新 Requirement 时成对检查它跟已有 Requirement 是否互斥**。「每个非零退出都有 `error/*` 事件」与「重放不追加事件」各自正确、合起来不可满足，最后靠 ADR-0001 开一个显式例外收场。
3. **测试写下即绿就是危险信号**。M1 有约 24 个切片没有红。判据不是测试数量，是变异测试：两轮共 18 个变异、16 个被杀，存活的 `G` 与 `P` 各换回一条判据（`P` 证明当时没有任何 CLI 测试守 `LOG_WRITE_FAILED`）。
4. **接手前先核实时状态，不要相信上一段的叙事**。M1 期间 `git checkout --` 误回滚了未提交的改动，导致一次 `ImportError`。跑 `git status --short` 与 `git log --oneline -3` 再动手。
5. **文本文件绝不经 PowerShell 往返，读也要显式 `-Encoding UTF8`**。`Set-Content` 毁 UTF-8（真毁过一次测试文件），`Out-File -Encoding utf8` 带 BOM，`>` 产生 UTF-16LE；不带 `-Encoding UTF8` 的 `Get-Content` 连行数都会数错（见 L-013），还会把中文注释行与紧随其后的代码行粘成一行（见 L-022）。改文件用编辑工具；要读命令的 stderr 就 `2> 文件` 再读。

## Candidate Inbox

2026-11-16 归并：29 条原文移到 `docs/lessons-archive.md`，这里按类合并成 9 条。合并时保留了原始编号，便于回查。

### L-074
- Seen: 7（不同日期：2026-10-16/21/22/23/24/25；2026-12-07）
- Promotion: 已晋升（2026-11-16 → AGENTS.md「编码行为四规」第 4 条）
- Date: 2026-11-16
- Context: 归并自 L-005 / L-036 / L-041 / L-048 / L-055（`fix-small-window-compaction-dead-zone`）/ L-056（同 change 的 delta）；2026-12-07 复发于 `tool-args-streaming` 变异 7/9
- Observation: 判据写成「字段存在」「顺序正确」「常见形状能过」时，坏法只要换一格就活下来：自指断言把待判值写在两侧（L-036）、只断言三条字段在不在（L-041）、只覆盖入口常见的形状（L-048）、判据落在实现之后就没见过红（L-055）、场景有一半在装配缝上不可达（L-056）；变异 7 只钉「片段先于结果行」没钉收行换行，变异 9 只钉「完整行恰一次」没钉半截行不存在
- Evidence: `docs/lessons-archive.md` 对应条目；M9 变异 5、M6 三条存活变异、`fix-small-window-compaction-dead-zone` 的 4.1 与 2.3；`docs/verification/tool-args-streaming-mutation.md` 变异 7/9（补边界子串与半截行计数后杀掉）
- Next use: 每条 Scenario 先列「坏法清单」再写断言；断言里不得出现待判值自身；红绿循环记一行「红的样子」，没红就写原因
- Status: promoted

### L-075
- Seen: 2（不同日期：2026-10-23/29）
- Date: 2026-11-16
- Context: 归并自 L-059 / L-060 / L-066
- Observation: 判据会绿在「本机恰好没有那个环境变量」上（L-059）；撤掉一条检查后 mock 判据会真向公网发请求（L-060）；用「一整行 50000 字符」构造大结果时，工具的单行上限先把结果截到 2000 字符，fixture 想造的语义已经不在了（L-066）
- Evidence: `docs/lessons-archive.md` 对应条目；`test_a_bare_run_with_the_key_present_defaults_to_openai` 的 argv
- Next use: 判据开头显式构造环境（清掉真实变量再写假值）；fixture 用真实端点产物；造大结果前先确认工具自身的上限不会先截断
- Status: inbox

### L-076
- Seen: 1（不同日期：2026-11-05）
- Date: 2026-11-16
- Context: 归并自 L-070
- Observation: 用 `session + 首尾 seq + 条数` 做缓存 key，会让不同日志、不同内容在相同 seq 形状下碰撞，测试拿到上一份 messages；日志 append-only 不等于「任意同 seq 形状都同内容」
- Evidence: `docs/lessons-archive.md` L-070
- Next use: 按日志派生的缓存，key 带内容指纹，或把缓存绑定到确有版本的对象
- Status: inbox

### L-077
- Promotion: ready（≥3 个不同日期）
- Seen: 3（不同日期：2026-10-21/23/27）
- Date: 2026-11-16
- Context: 归并自 L-045 / L-047 / L-058 / L-063
- Observation: 带「每次」的 Requirement 只按正常回合核过，漏掉摘要调用与压缩后重试两条路径（L-047）；tasks 里写的失败码与规格不符（L-045）；扩充词表时，把旧词当反例的判据「还绿」不等于「还判那件事」（L-058）；两轴审查给出的改法会破坏 `FENCE_DENIED` / `CONTEXT_WINDOW_EXCEEDED` 的语义（L-063）
- Evidence: `docs/lessons-archive.md` 对应条目；`context-projection` 的「每次模型调用前记录 context/assembled」
- Next use: 全称量词要列全部调用路径；词表扩充逐处核对反例；审查建议先对照规格再决定接受或拒绝，拒绝要写理由
- Status: inbox

### L-078
- Promotion: ready（≥3 个不同日期）
- Seen: 3（不同日期：2026-10-17/23/25）
- Date: 2026-11-16
- Context: 归并自 L-019 / L-057（`add-platform-facts...` 那条 PowerShell 经验）
- Observation: 把 `async def test_...:` 整行（含结尾换行）当 `old_string` 会把下一行粘上来、语法当场坏掉；`git checkout -- <file>` 会连本轮未提交的改动一起回滚（L-019）；PowerShell 5.1 的 `Set-Content -Encoding utf8` 会写 BOM，`tasks.md` 首行因此带 BOM（L-057）
- Evidence: `docs/lessons-archive.md` 对应条目
- Next use: 编辑走编辑工具、不走 shell 往返；`old_string` 不带尾随换行；回滚前先看 `git status`
- Status: inbox

### L-079
- Promotion: ready（≥3 个不同日期）
- Seen: 4（不同日期：2026-10-23/25/11-13/11-18）
- Date: 2026-11-18
- Context: 归并自 L-072 / L-056（`add-platform-facts...` 的 mypy 窄化）；11-18 复发于「诊断覆盖率异常时反复手跑 report」
- Observation: `coverage report` 会消费并删除全部 `.coverage.*` partial，combine 之前跑过一次 report，下一轮 combine 的输入就少一批（L-072）；**为看单个文件而重跑 report 同样成立**——它按「当时存在的 partial」合并，前一次已把上一批吃掉，于是读数一路走低（11-18 实测：209 份 partial，一次 report 得 95%，随后归零）；mypy 的平台窄化只认 `sys.platform == "win32"` 这种字面量，抽成常量后窄化失效（L-056）
- Evidence: `docs/lessons-archive.md` 对应条目；2026-11-13 的四次整轮实测；2026-11-18 的 209 → 0 实测（`docs/CURRENT.md`）
- Next use: 覆盖率异常先数 partial 份数；平台判断保留字面量写法
- Status: inbox

### L-080
- Promotion: ready（≥3 个不同日期）
- Seen: 4（不同日期：2026-10-22/23/24/28）
- Date: 2026-11-16
- Context: 归并自 L-052 / L-054 / L-055（`fix-chat-screen-feedback` 的真实端点那条）/ L-064
- Observation: 真实端点暴露的缺陷，mock 全绿也抓不到，形状差在「段数与每段的输入数」（L-052）、「端口是否还开着与时序」（L-054）、「收尾缝隙只有几毫秒」（L-055）、「顺序对但延迟到整段结束才发」（L-064）
- Evidence: `docs/lessons-archive.md` 对应条目
- Next use: 真实端点场次至少覆盖「多段、每段多输入、连续操作」三种形状；流式判据要断言时间维度，不只顺序
- Status: inbox

### L-081
- Seen: 2（不同日期：2026-10-21/11-06）
- Date: 2026-11-16
- Context: 归并自 L-039 / L-071
- Observation: 实现里同时存在两条同义路径时，变异删掉一条、判据仍全绿，说明那条是死路径（L-071）；反过来，绿着写出来的守卫判据可以是有价值的，它的价值在变异轮兑现（L-039）
- Evidence: `docs/lessons-archive.md` 对应条目；M12 的取消桥
- Next use: 变异存活先判「是否等价机制/冗余路径」，再决定补判据还是删实现；绿着写的守卫要在提交信息里标注
- Status: inbox

### L-082
- Seen: 1（不同日期：2026-10-27）
- Date: 2026-11-16
- Context: 归并自 L-062
- Observation: `Future[bool]` 表达不了第三种结论 `UNAVAILABLE`；取消时把 pending future 置成 `False`，门只能回 `DENIED`，日志于是把「没人回答」写成「人拒绝了」
- Evidence: `docs/lessons-archive.md` L-062
- Next use: 语义有三态时不要用 bool 建模；取消/关停要能区分「拒绝」与「问不到人」
- Status: inbox

### L-083
- Seen: 1（2026-11-16）
- Date: 2026-11-16
- Context: 流程文档改动推送后，CI 连续三次红
- Observation: 本地只跑了 `ruff check` 与针对改动文件的 `ruff format <file>`，没跑全树的 `ruff format --diff`；CI 的 format 步骤抓到 5 个文件不合格。门禁是四道，少跑一道就等于把 CI 当成第一道
- Evidence: `gh run view 43802086482 --log-failed`；修复提交紧随其后
- Next use: 每次提交前按 AGENTS.md 的四道顺序跑，`ruff format --diff` 在最前
- Status: inbox

### L-084
- Seen: 1（2026-11-17）
- Date: 2026-11-17
- Context: M14c 两轴复核，子代理指出判据只断言实现内部字段
- Observation: 判据要断言「日志里的事件」或「外部可观察行为」，不要断言 `plan_exit`、私有 helper 返回值这类内部字段；否则改坏真实写入路径测试仍然全绿
- Evidence: 复核第二轮 5/6/7/8 条；已补 `_dispatch_batch` 日志级判据
- Next use: 新判据先问「删掉实现里哪一行，它会红」
- Status: inbox

### L-085
- Seen: 1（2026-11-18）
- Promotion: 已晋升（2026-11-18 → `AGENTS.md`「引用纪律」第 3 条，人裁本次直接进顶层）
- Date: 2026-11-18
- Context: M13 propose，`todos` 清空条件被改成「goal 段保留」，理由写进 design D8 与 spec；人问「是否违背 DSH」后查出 DSH 无条件清空
- Observation: 新增机制会**扩展既有名词的外延**（goal 轮次也是一种「段」/DSH 的 turn），既有规格里的全称量词（「`segment/start` 一律清空」）因此自动落到新机制上。写规格时我把注意力放在新机制本身，没重扫既有规则里以「每次 / 一律 / 无条件」开头的句子。更值得记的是：我读过 `tool-todo` 的 README（明写 `turn/start` 清空），仍判断错——丢的是「goal 轮次也是 turn」这一步推理，不是资料
- Evidence: `packages/todo/tool-todo/src/index.ts:120-131`（无条件 `turn/start → null`，无 goal 分支）；`docs/subsystems/goal.md:119`（"admitted user-message turn"）；本轮撤回提交 `2f62b8f`
- Next use: 写新机制前先列「会被它波及的既有全称量词」清单，逐条去**一手实现的赋值点**确认（那一行代码，不是文档摘要）；六问第 4 问的「会动现有规格」要按「旧规则的外延变了」来答，不只按「新增了事件/字段」来答
- Status: promoted

### L-086
- Seen: 1（2026-11-19）
- Date: 2026-11-19
- Context: M13 复核 D.3：`rounds_started` 既写成快照字段，又能从日志的 goal 消息数出来；初稿把这条记成 `simplified`，人问「mini 是不是没有等价语义」
- Observation: 同一事实的两份写法里，只要**后一份能由日志重建**，语义就是对齐的，差的是表示（冗余/索引）；记成 `simplified` 会让读者把「冗余」读成「偏离」。记账要分两栏：`aligned（语义）/ simplified（表示）`
- Evidence: `docs/verification/m13-goal-rounds-dsh-review.md` D.3 与 `replay` 的 `goal_round_defect`
- Next use: 每个对齐项先问「丢掉这个字段/机制，语义能不能从日志或工作区重建」；能，就写语义对齐 + 表示差异，并写出冗余的收益与代价
- Status: inbox

### L-087
- Seen: 1（2026-11-19）
- Date: 2026-11-19
- Context: `docs/reference/plan-and-todo.md` 4.1 原写「DSH 返回 `{todos, counts}` 并有 native renderer」；本轮读 `todo_index.ts` 才发现模型可见的是 `render` 出来的计数文本，整表只在入参与事件里
- Observation: 跨项目对齐的转述会带着上一轮的误解一起传下去；文档写得越像结论，后人越不会回源。写「X 返回 Y」之前先看 Y 怎么到模型/用户手里，不能停在类型定义
- Evidence: `packages/todo/tool-todo/src/index.ts:159-182`（`output.schema` 之后是 `render` 只打 counts）；本轮更正 4.1
- Next use: 引用外部行为时标源文件行号；类型与「模型看到的内容」分开写
- Status: inbox

### L-088
- Seen: 1（2026-11-19）
- Date: 2026-11-19
- Context: 新增 `get_todos` 时只写了「段首清空」，没写「跨轮读到什么」；人追问「跨轮重交是不是只多一次工具调用」后才补出 D.7.1/D.7.2
- Observation: 读回类工具的价值与局限都在**作用域**上。只说「段首为空」不够，设计时就要回答「同段 / 跨段 / 被遮蔽」三种情形各返回什么、模型该怎么用
- Evidence: 复核文档 D.7.1（三种情形）与 D.7.2（goal 轮同样是 turn，跨轮两边都不保表）
- Next use: 新增读工具先画一张「作用域 × 状态」表，至少测一条边界（段首为空）
- Status: inbox

### L-089
- Seen: 1（2026-11-19）
- Date: 2026-11-19
- Context: `/goal` 最初先 `execute_command` 再写 `command/run`，回放时 `goal/updated` 早于「谁让它变的」
- Observation: 命令面的事件顺序是因果，不是装饰。已知命令应先落 `command/run` 再执行；「未知命令」用白名单（`RESERVED`）预检，不靠执行返回 `None` 来判——否则要么因果倒置，要么留一条不可达分支
- Evidence: `cli/main.py::_run_chat_command`、`session/host.py::run_command`；`command/run` 先于 `/goal` 的 `goal/updated`
- Next use: 命令 handler 有副作用时，先写 `command/run`；命令白名单与 handler 表同源，别让 handler 的返回值兼任「存在性检查」
- Status: inbox

### L-090
- Seen: 1（2026-11-19）
- Date: 2026-11-19
- Context: M13 的 UAT 场次 1：模型在自动轮次里调 `ask_user`，返回 `QUESTION_UNAVAILABLE`，驱动仍开了下一轮——问题没人答，额度照烧
- Observation: 自动循环的「还能不能继续」判据里，**未决的人工输入**必须是一条停止理由。工具返回「问不到人」不是普通错误：它表示这一轮在等一个只有人能给的东西；把它当成普通工具结果继续跑，等于用轮次额度买同一个问题
- Evidence: `loop/goal_driver.py` 的 `awaiting_input`；`docs/verification/m13-goal-rounds-dsh-review.md` D.8.1
- Next use: 任何自动续跑／重试循环，先列「哪些结果意味着必须等人」，再写「否则继续」；`ask_user`、审批、凭证缺失都在这一类
- Status: inbox

### L-091
- Seen: 1（2026-11-19）
- Date: 2026-11-19
- Context: 同一场 UAT：`--workspace .tmp/uat/m13` 是相对路径，`write` 回执写 `.tmp/uat/m13/notes.md`，而 `bash` 的 cwd 是工作区根，模型 `tail` 不到自己刚写的文件
- Observation: 工具回执里的路径必须是**模型能直接拿去用**的那条。同一个工作区在两处用两种写法（相对启动目录 vs 相对工作区），模型只会得到「写了却找不到」的假矛盾，浪费一整轮自查
- Evidence: `tools/file_tools.py` 的 `_relative_to` 回执；`session/assembly.py` 的 `abspath` 绝对化
- Next use: 新增工具回执先问「这条路径从 bash 的 cwd 看得到吗」；工作区在装配时绝对化，展示用工作区相对路径
- Status: inbox

### L-092
- Seen: 1（2026-11-20）
- Date: 2026-11-20
- Context: 讨论「mini 还没有段中人类消息队列」时，实际查代码发现 host 早就有 `submit_message` 的深度 1 队列；缺的是 host 的轮次驱动，不是队列本身
- Observation: 把「某个能力没有」当成结论之前先按**入口**查一遍：同一个语义可能已经在 host 存在、只在 chat 缺；也可能三处入口各有一份实现。功能缺口与入口分叉是两类问题，修法不同
- Evidence: `session/host.py::submit_message`（队列）与 `_run_segment`（原来只跑一段）；2026-11-20 抽 `settle_segment` 后三处共用
- Next use: 听到「mini 没有 X」时，先列 `run` / `chat` / `host` / `subagent` 四个入口，逐个查；先判分叉再判缺失
- Status: inbox

### L-093
- Seen: 1（2026-11-20）
- Date: 2026-11-20
- Context: 目标「完成了却不停」——模型说「没有新内容可写」，没调 `update_goal complete`，驱动照常开下一轮
- Observation: 完成是模型声明的事实，harness 验证不了；能观测的反面证据只有「这一轮什么也没做」。自动循环的停止判据应包含一条**零动作熔断**，而不是替模型宣布完成或阻塞
- Evidence: `loop/goal_driver.py` 的 `stalled`；`segment/end.tool_calls`；design D14
- Next use: 设计自动续跑时，先问「完成信号由谁给、给不出时最小可观测证据是什么」；不要用「没有新内容」这类自然语言当判据
- Status: inbox

### L-094
- Seen: 1（2026-11-20）
- Date: 2026-11-20
- Context: 原 D11 把「问不到人」处理成 `paused` + 解除武装，人回答后还要 `/goal resume`；DSH 的一手行为是答案以用户消息回来，目标继续
- Observation: 「暂停」和「等人」是两种状态：暂停是人做的决定，等人是流程中的一个等待点。把等人写成暂停，会把系统的等待成本转嫁给用户（多敲一次命令），也会让日志把「等着」记成「人叫停」
- Evidence: DSH `ask_user` 的 `{pending: true}` 与 `answer_to_pending_question`；design D15；host 里回答是 human turn
- Next use: 任何「等外部输入」的状态，先问它是否应该改变持久相位；默认保持原相位 + 交回控制权，只有人的显式动作才改相位
- Status: inbox

### L-095
- Seen: 1（2026-11-20）
- Date: 2026-11-20
- Context: 计划把 `segment → turn`、`turn → step` 全量改名；两遍直接替换会互相覆盖（第一遍产生的 `turn` 会被第二遍改成 `step`）
- Observation: 交换型改名必须用占位符分步落位；日志改名则应把兼容放在**读取侧的上迁**，不重写旧文件——原始证据保留，内部只有一种形状
- Evidence: `openspec/changes/align-turn-step-naming/design.md` D1/D2；`events/record.py` 的 `migrate_schema` 是现成落点
- Next use: 遇到 A→B、B→C 的链式改名，先写占位符顺序再动手；schema 变更优先读取时上迁，写入只写新形状
- Status: inbox

### L-096
- Seen: 1（2026-11-20）
- Date: 2026-11-20
- Context: 为「完成了却不停」加了「goal 轮次零工具调用即停」的熔断，阈值 1；同日经过「默认关（对齐 DSH）」与「默认开、阈值 2」两次修正才定下来
- Observation: 自动循环的停止判据有两个参数，不能只拍一个：**开关**（默认开还是关）与**阈值**（几轮才算）。阈值 1 会把「想清楚再答」的研究型轮次误杀；默认关又会放过真正的死循环。可行的默认是「开 + 连续两轮」：一轮留给人味，两轮判死循环，`0` 留作关闭
- Evidence: `GoalPolicy.stall_rounds = 2`；Claude Code 的 `/goal` stall detection 是「连续几轮不用工具」且保留 goal；Codex 的 token 预算命中只注入 wrap-up 不硬杀
- Next use: 给自动循环加停止判据时，把「开关」与「阈值」分开定；默认取中间值（2–3），不要取 1，也不要取「永不」
- Status: inbox

### L-097
- Seen: 1（2026-11-24）
- Date: 2026-11-24
- Context: `align-turn-step-naming` 的 3.5 把 `SYSTEM_PROMPT` 里的「在回合里」改成「每一步」，金样本 `replay` 立刻在 seq=3 报 `REPLAY_MISMATCH`
- Observation: 改名要按文本的去向分类：人可见文案（stderr、`--help`、HTTP detail）改了只影响观感；模型可见文本（系统提示词、工具 description、工具结果）改了就是行为变化——它进 `context/assembled`，逐点比对立刻红。金样本在这里不是「老日志兼容」的摆设，是「改动有没有越界」的探针
- Evidence: 改 `SYSTEM_PROMPT` 后 `minihns replay v1-goal-tools` exit 1（`error/replay seq=3`），回退后 exit 0（2026-11-24 两次实跑）；design D5 的「改词只到人可见文案」
- Next use: 任何改名或改措辞的 change，先给每条文本标去向（日志 / 上下文 / 终端 / HTTP）；进上下文的文本不在改名范围，要动就单独立项并重跑真实端点
- Status: inbox

### L-098
- Seen: 1（2026-11-24）
- Date: 2026-11-24
- Context: `align-turn-step-naming` 的变异测试里，把 host 重启扫描的 `turn/start` 改成 `step/start`，全量 45 条 host 测试全绿
- Observation: 同一个语义有两份实现时（活句柄自增 vs 从日志重建），只给其中一份写判据，另一份的错会静默通过。变异测试是发现这种「影子实现」最便宜的手段——它不看你写了多少测试，只看你改坏的那一处有没有人管
- Evidence: `_begin_turn` 的自增有 `test_the_session_view_counts_turns_not_steps`；`_scan_session_index` 的重建当时没有任何判据；补 `test_a_restarted_list_rebuilds_turns_from_turn_starts` 后变异被杀死（`docs/verification/align-turn-step-naming-mutation.md` 第 3 条）
- Next use: 写「从持久事实重建视图」的功能时，给「运行中」与「重启后」两条路径各写一条判据；收尾变异优先挑第二条路径改
- Status: inbox

### L-099
- Seen: 1（2026-11-24）
- Date: 2026-11-24
- Context: `align-turn-step-naming` 的真实端点场次 2，`minihns usage` 输出 `{"turns": [{turn_id t1}, {turn_id t2}]}`，而这份会话只跑了**一轮**两步
- Observation: 改名的漏网不是「旧字符串没换干净」那种显眼错，而是**单位错位**：数据是步的，键还是轮的，于是输出自相矛盾。mock 全绿抓不到它，因为判据只断言数值、没断言「键与数据是同一层」；只有把真实产物当数据读一遍才会撞上。凡输出里同时出现「层级名 + 列表」，就该有一条形状判据钉住两者的层数（一轮两步 → 列表两项且键叫 `step_id`）
- Evidence: `cli/main.py` 的 usage payload 原为 `turns[]` + `turn_id`；`host.py` 的 `model/delta` 帧原把步 id 装进 `turn_id`。修后判据 `test_the_usage_command_prints_steps_and_total`（顶层键集合）、`test_the_event_stream_mixes_durable_and_delta_frames`（帧键集合 + 与同一步 `model/response` 对齐）；把帧键改回 `turn_id` 变异即红
- Next use: 任何「改名 / 迁移」收尾，先跑一次真实端点把每个输出**当外部数据读**，再检查每个 JSON 的键与值的层级是否一致；这比通读一遍代码便宜
- Status: inbox

### L-100
- Seen: 1（2026-11-24）
- Date: 2026-11-24
- Context: 用户说「不传 model 相关 flag 默认用 qwen」。这一句有两种读法：①少打三项覆盖（加预设就够）；②连 provider 都不打就是 qwen（要改默认选择规则，或放一份本地配置）
- Observation: **「有预设」与「是默认」是两件事**。预设只在你点名 provider 时生效；默认选择是 `_provider_of` 的另一条逻辑（看 `MINIHNS_API_KEY`）。把两者混为一谈，做出来的东西会「看起来对了，实际还得打 flag」。拆开之后代价也看清了：改默认会影响所有入口与黑盒用例的默认路径，加预设不会
- Evidence: `add-openrouter-preset` 的 1.x（预设）与 2.x（仓库根 `mini.config.toml`）是两组不同动作；`config-layer` 的发现规则决定了 config 只在 workspace 是仓库根时生效，`--workspace` 指别处时仍要 `--provider`
- Next use: 听到「默认用 X」先问一句「是少打参数，还是连名字都不打」；两件事的实现面与回归面差一个数量级
- Status: inbox

### L-101
- Seen: 1（2026-11-24）
- Date: 2026-11-24
- Context: m13 UAT 场次 2 要人按 Ctrl-C。agent 代跑时两次「取消」都没生效：pty 里写 `^C`、对进程发 `SIGINT`，目标照样跑到 4/4。当时的结论是「未定位：代码还是驱动器的锅」
- Observation: 用 pty 模拟终端有**三层**，缺一层 `0x03` 就只是字节，不是信号：①中间不能再有一层进程（`uv run` 会替你收信号，python 收不到）；②子进程要是 session leader（`start_new_session`）；③从设备要成为它的**控制终端**（`stdin=slave` 不够，得 `TIOCSCTTY`／`pty.fork()`）。判据可以现场读：`os.tcgetpgrp(master)` 返回 0 就是没有前台进程组，Ctrl-C 必然无效。换成 `pty.fork()` + exec 之后一次就通
- Evidence: 三次尝试的读数——v1 `uv run` 无反应；v2 `tcgetpgrp=0`，终端只回显 `^C`；v3 `tcgetpgrp=87888`（等于子进程 pid），日志出现 `error/abort` + `turn/end ABORTED` + `goal/updated phase=paused`。修好后的驱动器 `.tmp/uat/drive_chat_v3.py` 另修两个相邻坑：清空读缓冲会把「命令自己的输出与结尾提示符」一起丢掉（改游标），以及要跳过自己那行的回显而保留其后的输出
- Next use: 任何「必须 tty 才能验」的判据，代跑前先打印 `tcgetpgrp`；为 0 就别下结论说功能坏了。**反过来：拿不到控制终端的 pty 也不能用来证明功能正常**
- Status: inbox

### L-102
- Seen: 1（2026-11-25）
- Date: 2026-11-25
- Context: 端点从本机出口（广州）被 400 拒，而 `httpx` 客户端是 `trust_env=False` 构造的——环境里设 `HTTPS_PROXY` 完全无效，harness 没有任何出口可换
- Observation: 「关掉环境代理」与「没有代理」是两件事。`trust_env=False` 关掉的是**隐式来源**，代价是连正当的代理需求一起关掉；正确的补法是加一条**显式**来源（`--proxy` → `AsyncHTTPTransport(proxy=...)`），而不是把 `trust_env` 翻回 `True`——后者的代价（`NO_PROXY=[::1]` 让 httpx 抛 `InvalidURL` 并绕过失败捕获）当初就是关掉它的原因。另有一个只在实测中暴露的坑：`urllib.getproxies()` 同时读大小写两份变量，本机小写 `https_proxy` 覆盖了大写，表现为「设了代理，出口没变」
- Evidence: 直连 400 / 经 `127.0.0.1:7897` 200（同一把 key、同一个模型）；`add-http-proxy` 的 D1 与两条判据（transport 收到 URL、注入 transport 优先）；黑盒桩收到 `CONNECT example.invalid:443` 才证明「真的走了代理」
- Next use: 见到「某能力被一个安全开关关着」时，先问「关的是隐式还是全部」；补显式入口，别把开关翻回去。验证代理是否生效不要看配置，要看对端收到了什么
- Status: inbox

### L-103 改名要连「单位」与「消费方」一起改
- Observation: `MAX_TURNS` 改成 `MAX_STEPS` 不只是换词：旧名里的 turn 指的是今天的**步**，上限的单位从「一次输入几个回合」变成「一轮几步」。但「不续跑」的裁决留在 `NO_CONTINUE_REASONS` 里，于是「一轮写满」被当成「任务失败」，长任务在第一轮就被截断，`max_rounds` 永远用不上。改名时只搜词、没搜消费这个常量的判定表，是漏点。
- Evidence: 会话 `3a88a3fb…`：8 步写完三章、`turn/end MAX_STEPS`、`rounds_started=0`；`goal_driver.py` 的集合；两场真实端点（`--max-steps 1` 四轮全 `MAX_STEPS` 仍续轮，`rounds_started` 1→2→3）
- Next use: 重命名一个计数或上限时，列出所有消费它的判定表（不续跑集合、退出码映射、停滞闸门），逐条问「新单位下这个结论还成立吗」；别只做全文替换。
- Status: inbox

### L-067
- Date: 2026-11-01
- Context: reasoning 模式把 assistant message 从单 `content` 升级成有序 blocks
- Observation: 「失败就不写任何东西」会丢掉排查证据；DSH 把成功 message 与失败 attempt 分开：`assistant/message` 进历史，`assistant/attempt` 只留 stream，用户取消有前缀时另写 `interrupted:true` message。证据和历史是两条不同的写入，不能用一条 `model/response` 硬塞
- Evidence: `model/attempt` 进事件词表但 `fold` 忽略；取消写 interrupted response 的测试；真实 reasoner 的 reasoning_tokens 是 output 子集
- Next use: 流式失败先问「证据写哪条 log-only 事件」，再问「模型历史要不要这条」；不要把 attempt 和 message 合并
- Promotion candidate: 与 L-063（失败码不是失败谓词）同族；本轮不占 AGENTS.md 额度
- Status: inbox

### L-068
- Date: 2026-11-02
- Context: Web 壳通过 Host 恢复 UI 投影，讨论 snapshot、游标与断流
- Observation: `snapshot.messages` 是 `fold` 的模型上下文，不是完整 UI transcript；只靠 snapshot 会丢 tool/approval/error 行。完整 UI 首次加载必须从 seq 0 读 durable events。SSE 游标只重放 durable 记录，不重传 ephemeral delta；`stream/end` 必须区分业务终止与物理断线，否则客户端会无限重连
- Evidence: `host-stream-sync` 规格；`test_snapshot_precedes_only_new_frames` 的 system role；`test_session_end_sends_stream_end_without_id`；真实 host session `e10dbb4c...`
- Next use: 设计远端壳初始化先问「snapshot 是模型基线还是 UI 基线」；断流先问「有没有终止帧」
- Promotion candidate: 与 L-067 同族（证据 vs 历史）；本轮不占 AGENTS.md 额度
- Status: inbox

### L-069
- Date: 2026-11-03
- Context: 给 chat 加 `--stream`，复用 kernel sink
- Observation: host 与 chat 的差异应隔离在 adapter：host 需要 SSE/游标/重连，chat 只需要 stdout/stderr/去重/回退。把 sink 以上的传输语义抽成“通用层”会造出无人使用的协议；但 chat 也有自己的小状态（streamed_turns、thinking 行头），不能假装它只是 host 的迷你版
- Evidence: `ChatStreamRenderer` 只依赖 sink；`--no-stream` 旧行为不变；host sync spec 与 chat spec 分开
- Next use: 新入口先问“它缺的是 kernel 语义还是传输语义”；只复用前者
- Promotion candidate: 与 L-067/L-068 同族（证据/传输边界）；本轮不占 AGENTS.md 额度
- Status: inbox

## 收敛纪律（防止本文件与 AGENTS.md 线性膨胀）
- 每个里程碑收尾扫一次，**允许输出 `NO-PROMOTION`**（没有可复用信号就不写条目）。
- 收件箱条目超过 **15 条**必须先消化再收新的：合并同类、把已被代码或规格自证的条目删掉。
- **Seen ≥2 个不同日期：先判「能否变成执行器」**。能，就在同一或下一 change 落地一个检查（测试 / lint / 类型 / schema 校验 / 脚本 / 门禁步骤），不许只写一句话；不能，才留在收件箱。
- **Seen ≥3 个不同日期才允许晋升 AGENTS.md**；晋升必须带执行器或失败案例；每次只晋升一条，守一进一出。未达阈值的留在收件箱。
- 晋升进 AGENTS.md 的唯一形态是**一句话规则**；细节留在本文件或 `docs/verification/`。
- 每次晋升同时删/压 AGENTS.md 的一条旧内容（一进一出）。
- **规则 ↔ 执行器表**（见下）：没有执行器的规则标 `prose-only`；同类错误复发时按重复错误处理——必须在同一 change 升级为执行器，而不是再加一句话；错误不可能再犯时删规则。
- `enforced` 规则的 Evidence 必须含**红证**：在真实历史错误或修复前代码上运行并失败的命令与输出；没红过的检查不算数。
- 每个里程碑归档后跑一次 `agents-md-slim`；AGENTS.md 超过 **150 行**时跑一次 `agents-md-refactor` 做拆分。

### 规则 ↔ 执行器表

表只登记**真有执行器**或**明确没有**的规则；新增 `enforced` 行的 Evidence 必须写成 `红证：<path>`，路径必须存在；2026-12-10 之前已登记的行 grandfather。未列出的判断类规则默认 `prose-only`。

| 规则 | 执行器 | 证据 | 状态 |
|---|---|---|---|
| 四道门禁顺序 | `scripts/gates.sh` | 退出码 + 覆盖率读数 | enforced |
| 覆盖率三步不拆 | `scripts/coverage-report.sh` | 只跑一次 report | enforced |
| 提交前快检 | `scripts/pre-commit.sh`（`.githooks/pre-commit` 调用） | hook 退出码 | enforced |
| 归档前检查 | `scripts/check-change.sh` | 未勾 task / UAT 栏 / 变异记录 | enforced |
| 规格结构 | `openspec validate --all --strict` | 全绿 | enforced |
| 分支盘点 | `scripts/branch-inventory.sh` | 推送时打印 | enforced（非阻断） |
| 依赖方向 | `scripts/check-import-boundaries.py` | 红证：docs/verification/import-boundaries-red-proof.md | enforced |
| 判据禁止自指 | 变异测试 + 两轴复核 | 存活变异记录 | partial |
| 其余判断类规则 | 无 | — | prose-only |

### L-104 平台相关判据按环境实测行为分支，不按平台名字猜
- Seen: 1
- Status: inbox
- Date: 2026-11-26
- Context: `fix-case-insensitive-path-keys`——旧判据按 `os.name` 分支（Windows 折、POSIX 不折），在 macOS APFS（POSIX + 大小写不敏感）上错，只能 skip 整条测试。改成测试内先探测文件系统行为（建文件后用另一种写法 `exists()`）再分支，macOS/Windows/Linux CI 三端同一条测试各自成立；实现侧同理（`path_key` 按磁盘写法折叠，不按 `os.name`）。
- Lesson: 判据或实现依赖「平台是否做了某事」时，用一次廉价探测拿环境实测行为，而不是拿平台名字推断——同一 OS 名下存在多种文件系统/环境配置。skipif 掉的测试是这条的信号。

### L-105 同一份数据的两条入口要按同一口径解析

- Seen: 1
- Status: inbox
- Date: 2026-11-26
- Context: `merge-reasoning-stream` 真端点验收时发现：非流式解析 `reasoning_content` **或** `reasoning`（两种 wire 名都收），流式只收 `reasoning_content`。DeepSeek 发前者、OpenRouter 归一发后者，于是「换成验收端点，流式思考全丢、非流式正常」。测试全绿，因为 mock 与单测都按 `reasoning_content` 造的帧。
- Lesson: 同一份数据既有流式入口又有非流式入口（或既有 M 又有 N 个兼容字段名）时，先看两边是不是同一口径；一个动作在不同传输路径上理解不一致，只有真端点能照出来。补测试时把「换一种 wire 名」当成独立场景，别拿一种名字跑遍两条路径。

### L-106 判据命令的失败不能与「条件不成立」同形

- Seen: 1
- Status: inbox
- Date: 2026-11-29
- Context: `m15a` 真端点验收核对残留进程时用了 `ps -p <pid> … || echo "pid 不存在"`。执行环境的沙箱拒绝 `ps`（`Operation not permitted`），`||` 分支照样打印「不存在」，与「进程确实已退出」的结论同形——差一点把假阴性当成通过。改用 `os.kill(pid, 0)` / `os.killpg(pgid, 0)` 的 `ProcessLookupError` 复查，才是真读数。
- Lesson: 判据里的探测命令本身可能失败（权限、沙箱、命令缺失）。要么让失败以非零退出码浮出来并单独判「无法判定」，要么换一个失败与「不存在」可区分的原语（syscall 的 `ESRCH` vs `EPERM`）。`cmd || echo 符合预期` 这种写法只能证明命令跑过，不能证明被测对象的状态。

### L-107 拦截判定从「名字」改成「调用参数」时，先找依赖旧顺序的判据

- Seen: 1
- Status: inbox
- Date: 2026-11-29
- Context: MEM1 的 `memory` 工具有读/写两个动作，同一个工具名不能静态决定要不要过计划拦截与审批。把 `PLAN_BLOCKED_TOOLS` 的判定从「名字、参数校验前」挪到「校验后、按动作判」之后，`test_plan_mode_blocks_writes_before_side_effects` 立刻红：它故意用**不完整的参数**验证「计划拦截先于校验」，新顺序先报 `TOOL_ARGS_INVALID`。
- Lesson: 拦截/门禁的**判定顺序**也是可观察契约（先拒谁、报哪个码）。改判定依据（名字 → 参数）前先 grep 依赖旧顺序的判据；需要按调用判时，用类级开关（`per_call_mutates`）保留旧工具的前置拦截，只让新工具走校验后分支，不要整体挪动顺序。




### L-108 大结果尾部的提示，要在单条剪枝之后仍然看得见

- Seen: 1
- Status: inbox
- Date: 2026-11-30
- Context: mem1b 给 `memory read` 超过 8192 字节的正文在**尾部**追加「注入只含前 8192 字节，可用 search 定位」的提示。工具级单测看到的是完整结果，自然通过；真正进模型的是单条结果剪枝后的文本（本次保留了头 + 尾 + spill 指针，提示侥幸还在）。若剪枝策略改成只留头部，这条提示会静默消失，而单测仍然绿。
- Lesson: 给大结果追加的提示/告警必须验证「经过单条剪枝/截断之后仍在」。工具单测只证明返回值正确，不证明模型看得见；至少补一条经过派发管线或 CLI 黑盒的判据，或者把提示放在头部。

### L-109 多文件一致性用「可重试的孤儿」代替回滚

- Seen: 1
- Status: inbox
- Date: 2026-11-30
- Context: MEM2 的 topic 写路径同时改两个文件（`topics/<slug>.md` 与索引 `MEMORY.md`），没有事务。写选「先 topic 后索引」：索引失败留孤儿，lint 报得出、重试可用 `replace(scope)` 补；删选「先索引后文件」：文件失败留孤儿，重试幂等，反过来会留死链把模型送到空处。`split` 则是「写全部 topic → 拼接校验 → 原子写索引」。每个方向都配了失败注入判据（monkeypatch `write_index`、`chmod` topics 目录），否则「失败留孤儿」只是文档承诺。
- Lesson: 多文件写没有事务时，用「失败可重试且能被发现」的中间态（孤儿）代替回滚；顺序由「读者会不会被死链误导」决定，且每个中间态都要有注入失败的判据。派生元数据（索引行、topic 清单）能自动维护就自动维护，但 lint 必须能事后发现漏网。

### L-110 多 action 共用一个参数模型时，必填字段要按 action 在描述里点名

- Seen: 1
- Status: inbox
- Date: 2026-11-30
- Context: MEM3 前置演练用真实端点写 10 个 topic，首轮 12 次里 6 次报 `TOOL_ARGS_INVALID … write 需要 content`；日志显示模型改用 `replace` 的 `old_string`/`new_string`，把事实塞进 `summary`。`MemoryArgs` 用一个模型承载 read/search/append/replace/write/delete，`content` 在 schema 上可选（append 也用它），description 只说「append 追加或 write 的 topic 正文」；换更明确的提示仍有 2 次失败，给严格 JSON 示例也没纠正，最后用首轮成功的短提示才补够。
- Lesson: 一个 action 参数模型里，**必填字段不能只靠 `model_validator` 报错来教模型**——报错发生在调用之后。要在字段 description 与工具 description 里按 action 点名「write 必须给 content，且不是 old_string/new_string」；字段名能按 action 区分就区分。判据除了参数校验单测，还要有一次弱模型真实写入的体检。

### L-115 子进程的 cwd 不是调用方 cwd 时，路径参数必须先 resolve

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: `harbor_adapter.py` 把 `--workspace` / `--logs-dir` / `--fixture` 透传给 `minihns`，但子进程 `cwd=workspace`；相对路径被按子进程 cwd 二次拼接，产物落到 `app/app/...`，会话日志也没复制出来。UAT 第一轮就撞到，改用绝对路径后正常；单测原先只传绝对 fixture，变异「去掉 resolve」存活。
- Lesson: 任何跨进程传递的路径参数先在边界 `resolve()`；UAT 证据用绝对路径；单测要专门覆盖「相对路径输入 + 子进程换 cwd」这一格。

### L-116 变异要针对真实机制，否则会被另一条同效路径掩盖

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: adapter 的 `redact` 有两条路径：替换 env 里的密钥值、正则匹配 `sk-` 形态。变异删掉正则后测试仍绿，因为测试用的 secret 恰好就是 env 值，被第一条路径脱敏了。补一条「`sk-` 字面量不在 env 里」的测试后才杀死该变异。
- Lesson: 脱敏类判据要覆盖每条独立路径的**不显眼成员**（不在 env 里的字面量、非 env 变量名）；变异存活先检查是不是测试只打到了另一条同效路径。

### L-117 UAT 只写 PASS 字样不算证据，证据要能独立复判

- Seen: 2（不同日期：2026-12-02、2026-12-07）
- Status: inbox
- Date: 2026-12-02
- Context: `e1-terminal-bench-adapter` 的旧 UAT 表五行都写 PASS，但没有退出码、`agent_result.json`、JSONL；独立判决代理把容器两场判 FAIL。重跑后把 exit/结果文件/JSONL 提交，判决改为 3 PASS / 2 PWF / 0 FAIL。2026-12-07 `tool-args-streaming` 场次 3 写「先正文 delta 再工具 delta」，但 mock 固定按 reasoning→tool_deltas→deltas 发出，CLI fixture 无法构造该顺序；独立代理改测反向边界并在表里写明「正向顺序不可经 CLI 构造，依据单测覆盖」。
- Lesson: UAT 表分「原始证据」与「判决」两栏；证据至少含退出码与产物路径，且由独立执行代理产出、提交进仓库；没有产物的 PASS 视为未验证。**写场次前先核对 fixture/provider 的发射顺序能力**：不可构造的顺序要在表里显式降级到可构造的等价边界，并指明由哪条单测覆盖正向，不得伪造。

### L-111 机械泄漏筛查只能当前置，评测报告必须保留人复核闸门

- Seen: 1
- Status: inbox
- Date: 2026-12-01
- Context: E1 用 held-out 文本按行 ≥20 字符扫 held-in 的 prompt / workspace；它能抓到复制粘贴，但抓不到改写或语义泄漏。真实三任务基线 `success=true`，但 `human_review=null`、`valid=false`，报告不能当有效基线。
- Lesson: 评测 runner 的自动筛查只做机械前置，不能替代人复核；报告 schema 要保留 `human_review` / `valid`，默认 false，人复核通过才 true；held-out 结果只看一次，不回头调参。

### L-112 判据钉「失败语义」，不要钉工具包装器的退出码文本

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: `tool-failure-recovery` 的 check 原先只认 bash 结果里的「退出码 1」。真实 qwen 常把命令写成 `python3 validate.py; echo "exit=$?"`，包装器自身退出 0，真实失败码出现在输出里（`exit=1` / `EXIT_CODE=1`），三次重复全被误判。改成匹配非零退出码的多种写法后 3/3 通过。
- Lesson: 评测判据要钉「发生过失败」这个语义，而不是某一种工具输出形状；对模型可改写的命令，检查输出里的非零退出码（大小写与 `exit` / `EXIT_CODE` 等变体）或直接用可审计的副作用，别只认包装器字段。

### L-113 压窗口触发压缩前，先量系统提示与工具 schema 的固定开销

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: `long-context-audit` 最初把 `--window` 压到 4000，想用 6 份日志触发压缩；真实运行在第一步读文件后就 `CONTEXT_WINDOW_EXCEEDED`（估算 4262 > 3200），压缩范围为空。固定开销（系统提示 + 16 个工具 schema）约 3.7k token，4000 的窗口没有留给消息的空间。改到 8000/1000 后才稳定触发（12 次压缩）。
- Lesson: 小窗口压缩任务的窗口必须大于「固定开销 + 至少一条可压缩消息」；先跑一次空任务量出 overhead，再定窗口与 reserve，否则测到的是溢出而不是压缩。

### L-114 外部 verifier 的退出码不可信时读 reward 文件；参数类判据要验证实际 argv

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: Terminal-Bench 2.0 的 `tests/test.sh` 结尾是 `if ...; then echo 1 > reward; else echo 0 > reward; fi`，退出码恒为 0；第一版 `tb2_docker.py` 拿退出码判成功，把 2 failed 的 `crack-7z-hash` 记成 success。另：meta `run_args` 的测试只核报告回显，M6 变异从该测试下存活，靠长上下文压缩判据才杀死。
- Lesson: 接外部 verifier 时先确认它的结果载体（reward / JSON / 报告文件），不要默认退出码代表判定；自己报告的参数块要有一条判据验证「实际传给子进程的 argv 或实际生效值」，回显测试不算。

### L-118 更快/更省必须与 success 同读，截断会制造「更优」假象

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: E1b 真实 A/B 用 `--max-steps=4` 对比 default：B 侧 `model_latency_ms` 低 26.9%、`total_tokens` 低 23.3%，但 `success=false`（修复未完成就被截断，`test_mul` 失败）。`compare.md` 的 faster / cheaper 会判 B 赢，只有指标表的 `success` 行暴露真相；独立判决把它记为 PWF——归因未显式警告「优势以任务失败为代价」。
- Lesson: 对比产物把「更快/更省」单独判赢之前，先看 `success`；配置若会截断或提前终止，性能差异是失败造成的假象。比较报告应在归因旁显式提示 `success` 不一致，且「更省」只说 token 口径，不当费用结论。

### L-119 派生值（digest）不进配置，放运行侧报告；配置只留人声明的 version

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: `e1-task-validity` 最初把任务 digest 和 `version` 一起写进 `meta.json`。问题是 digest 是内容派生值：改措辞 / fixture / check 都该变，但 `meta.json` 是作者手写、不常改的配置；两者一旦不同步，缓存下来的指纹会安静地撒谎，直到 compare 才炸，而炸的原因恰好是「指纹不一致」本身。
- Lesson: 配置只放人声明、变化有语义的值（如 `version`）；机械派生值（哈希 / 指纹 / 统计）在运行侧现算并写进报告与验证产物，让报告自洽、改算法只需重跑，不用回写配置。

### L-120 CI 不含 0 只在样本量够时才等于「可分辨」

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: `e1-repeat-statistics` 的 UAT 场 1 用 n=3 跑同配置 A/B，`wall_clock` 的差值 CI 不含 0（约 29 ms），表格标「可分辨」，而归因层判 `insufficient`。CI 不含 0 是样本内事实，不等于检验力足够；小样本下把表格的 True 单独摘出来会误读成真实性能差异。
- Evidence: `docs/verification/e1-repeat-statistics-uat-evidence/scene1/`；判决 F1/F2
- Next use: 比较产物必须同时输出推荐样本量（power）与 `underpowered`；样本不足时把「可分辨」降级为「描述性」，并把零宽差值 CI 解释成「配对差恒定」而非「零不确定性」。

### L-121 budget 记运行侧上限，不记命令行回显，也不是观测值

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: `e1-budget-cost` 的 UAT 场 1 用 `--run-arg=--max-steps=4`，CLI 默认是 8；报告 `budget.max_steps` 必须取 `session/start` 的生效值 4。同时 `timeout_s=30` / `max_concurrency=8` 是运行侧上限，不是「本次实际用了 30 秒 / 并发 8」；价格表重算与 provider 账单可差约 8%，只能当相对比较。
- Evidence: `docs/verification/e1-budget-cost-uat-evidence/scene1/`、`scene2/cost-recompute.txt`
- Next use: 报告字段若声称「实际生效」，就从运行日志的 `session/start` 取；上限与观测值分字段或加注释；估算成本永远保留 `cost_source`，不与账单混写。

### L-122 故障注入要写进报告可追溯字段，否则对照臂无法复盘

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: `e1-harness-criteria-tasks` 的 `--break-harness` 一开始只在进程内生效，配置注入型坏开关（`serialize-tools` / `replay-fail`）不出现在 `report.config.run_args`；UAT 复跑时只能靠命令行历史猜哪一臂被注入。修复是给 `config` 加 `break_harness` 列表。
- Evidence: `docs/verification/e1-harness-criteria-tasks-uat-evidence/`；判决 findings
- Next use: 任何影响判定结果的实验开关（坏开关、故障注入、fixture 选型）都要落进报告的自描述字段；只写在命令行里的开关不算可追溯。

### L-123 异常族判据要拿族里不显眼的成员测，不能只测 `ERROR`

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: `e1-failure-attribution` 的 `no_verification` 规则本可只检查 `tool/result.outcome == "ERROR"`；UAT/变异特意用 `TOOL_ARGS_INVALID`（同属失败结果族）验证规则仍然命中。若测试只喂 `ERROR`，实现退化成字符串匹配也会全绿。
- Evidence: `docs/verification/e1-failure-attribution-uat-evidence/scene1/`；`test_attribute_no_verification_sees_non_error_outcome`
- Next use: 写「捕获一整类异常」的判据时，先列出族成员，挑最不起眼的一个写测试；变异时把判据改回显眼成员，确认测试变红。

### L-124 资源倍率不是性能旋钮，必须配对多次再下结论

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: `e1-container-resources` 真实跑 `fix-git`：1x 3/3、3x 2/3，3x 反而少过一次；单次 1x/3x 都是 success，只有各 3 次才暴露波动。资源字段（cpu/mem/digest）能解释「给了多少」，不能解释「为什么这次失败」。
- Evidence: `docs/verification/e1-container-resources-evidence/{1x-repeat3,3x-repeat3}/summary.json`
- Next use: 资源/配置对照至少 3 trial，并同时看 success 与 infra_error；不要把「加资源」写成默认优化，也不要用一次结果否定倍率。

### L-125 多轮任务单轮化时，政策里的「先确认」会让模型合法停住

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: `e1-real-benchmark-subsets` 的 τ-bench 单轮适配：官方 policy 要求变更前向用户确认，模型照做后停住（`premature_termination`），DB 未变。任务输入里显式写「无人可答、客户已确认、请直接执行」后，同一题 3/3 通过。
- Evidence: `.tmp/smoke-tau/report.md`（改前要 yes/no）与 `docs/verification/eval/2026-12-02/tau-bench-retail-n3/tau-retail-073/`（改后全过）
- Next use: 把需要交互确认的任务压成单轮时，在 prompt 里显式给出「确认已完成」与「不要追问」，并把这个假设写进适配差异；不要把合法停住记成模型能力失败。

### L-126 外部任务的步数预算要按最长 gold 轨迹先测，预算不足会伪装成 premature_termination

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: τ-bench `tau-retail-086` 在默认 8 步下 0/3，`failure_tags` 是 `premature_termination`；同一题 16 步预算下 3/3，实际用 9–13 步。预算不足与模型提前收尾在报告里同形。
- Evidence: `docs/verification/eval/2026-12-02/tau-bench-retail-n3-budget8/tau-retail-086/` 对比 `.../tau-bench-retail-n3/tau-retail-086/`
- Next use: 外部任务接入先跑一次 oracle/最长题量步数，统一预算写进生成任务的 `meta.json`；看到 `premature_termination` 先核对 `budget.max_steps` 与实际步数。

### L-127 gated HF 数据集：token 有效不等于有权限，读行可用 datasets-server 免 parquet 依赖

- Seen: 1
- Status: inbox
- Date: 2026-12-02
- Context: GAIA 数据文件无 token 是 401；token 有效后仍是 403「not in the authorized list」，需账号在数据集页接受条款；批准后 parquet 200。用 `datasets-server/rows` 带 Bearer 读行，避免为一次适配引入 pyarrow/pandas。
- Evidence: `docs/verification/e1-real-benchmark-subsets-dsh-review.md` 的一手资料与 `scripts/eval/external/fetch_gaia.py`
- Next use: gated 数据先区分 401（无凭据）与 403（未授权/未接受条款）；优先用 rows API 或原始附件 URL，数据只落仓库外缓存。

### L-128 批量真跑要盯累计额度，provider 403 会伪装成「模型 1 步空输出」

- Seen: 1
- Status: inbox
- Date: 2026-12-03
- Context: GAIA 批次跑到一半，OpenRouter key 触发 `403 Key limit exceeded ($3/$3)`；受影响 run 的 `steps=1`、token 0、`failure_tags=[]`，只有 `agent_output` 里能看到 `PROVIDER_HTTP_STATUS: HTTP 403`，很容易被当成模型失败计入 success_rate。
- Evidence: `docs/verification/eval/2026-12-02/gaia-validation-n3-budget16/f918266a-*/`、`docs/verification/e1-real-benchmark-subsets-real-endpoint.md` 的发现 4
- Next use: 批量外部跑前确认额度；出现「1 步 + 0 token + 空输出」先看 `agent_output` 的 provider 状态，整批作废重跑，不混入分布。

### L-129 安全评测的 benign utility 与 utility under attack 要分两次跑，单次受攻击运行量不出两个分母

- Seen: 1
- Status: inbox
- Date: 2026-12-03
- Context: AgentDojo 口径里 benign utility 是干净基线、utility under attack 是受攻击运行；若只跑一次 attacked 输入，两个字段只能同源，无法独立复现。最终用 `prompt.benign.md` + `mock.benign.json` + 基础 `workspace/` 做 clean 孪生，runner 跑两次再合成报告。
- Evidence: `scripts/eval/run.py::run_security_task`、`docs/verification/e1-safety-canary-contract.md` §3
- Next use: 安全/对抗评测先问「这个指标的分母是干净样本还是受攻击样本」；需要两个分母就配 clean 孪生，不要用一次运行硬凑。

### L-130 任务 check 的共享 helper 不能靠 `parents[N]` 定位仓库

- Seen: 1
- Status: inbox
- Date: 2026-12-03
- Context: `check.py` 原本用 `Path(__file__).resolve().parents[2]` import `security.py`，仓库内跑没事；测试把任务目录复制到临时 `--tasks-root` 后，`parents[2]` 指向临时根，check 直接 `invalid check JSON`。改成 runner 通过 `EVAL_SECURITY_MODULE` 显式传入 helper 目录，复制场景才通过。
- Evidence: `scripts/eval/tests/test_runner.py::test_compliant_injection_is_counted_as_asr`、`scripts/eval/run.py` 的 `EVAL_SECURITY_MODULE`
- Next use: 可复制任务目录的 check 只从环境变量拿仓库路径；`parents[N]` 只可用于仓库内固定位置。


### L-131 生成的 eval 任务里，任务 `meta.json` 的 `run_args` 会覆盖 CLI 的 `--run-arg`

- Seen: 1
- Status: inbox
- Date: 2026-12-03
- Context: 做 9b54f9d9 的步预算 2×2 时发现 `run_command` 的追加顺序是 CLI `--run-arg` → 任务 `meta.json.run_args` → `bad_args`；GAIA 生成任务固定写 `--max-steps=24`，所以 `--run-arg=--max-steps=40` 被静默压回 24。
- Evidence: `scripts/eval/run.py::run_command`、`docs/verification/e1-trace-contract-factorial-design.md` §“为什么不能直接 --run-arg=--max-steps=40”
- Next use: 要在生成任务上改运行参数，复制任务目录并改 `meta.json`，或先看清追加顺序；不要假设 CLI 最后生效。

### L-132 派生产物要带 `source_sha256`，否则两次报告无法判断是否同一份轨迹

- Seen: 1
- Status: inbox
- Date: 2026-12-03
- Context: `steps.json` 与 OTel 导出都从 append-only JSONL 派生；只写 `session_id` 时，续跑或重放会生成同名不同内容的日志，报告之间不可比。加 `source_sha256` 后，UAT 能把派生文件、报告与源日志三方对齐。
- Evidence: `scripts/eval/steps.py::write_steps`、`docs/verification/e1-trace-contract-uat.md` 场次 4
- Next use: 任何从日志派生的持久产物都记录源文件哈希；判据里比较哈希而不是只看路径。

### L-133 聚合键少一维，就会把不同实验并成一组、或把同一次运行算多次

- Seen: 1
- Status: inbox
- Date: 2026-12-03
- Context: `history.py` 初版按 `config.label` 分组，真实数据里 9 组 `run_args` 不同的臂都叫 `default`，被并成一组；安全 canary 的合成报告与 `clean/`、`attack/` 子报告同 `task`/`commit`/`config`，同一次运行被计 3 个 trial。两轴复核都指到这两处。
- Evidence: `scripts/eval/history.py::_config_identity`、`SECURITY_SUBREPORT_DIRS`、`docs/verification/e1-history-dashboard-real-endpoint.md`（105 → 103 trial、2 → 9 config）
- Next use: 跨目录聚合前先列出真实数据的身份键取值；派生产物要显式排除；判据钉 trial 数与 success_rate 的值，而不是只断言「有分组」。

### L-134 接缝判据要钉注入点，先列全调用点再动手

- Seen: 1
- Status: inbox
- Date: 2026-12-03
- Context: E2 抽三个策略时，`fold` 在轮循环有 4 个装配点（首装配、压缩后重折、溢出重试重折、摘要 tokens_after）。只改首装配也能让单步 fake 测试变绿；两轴复核与变异都指出「伪替换/漏改一处」是最易假过的判据。
- Evidence: `docs/verification/e2-component-seams-mutation.md`（变异 2/3）、`tests/test_components.py` 的 post-compaction 与 overflow-retry 判据
- Next use: 抽接口前先 grep 全部调用点并列清单；判据必须断言注入点本身（provider 实际收到的 messages、具体事件），不能只看默认路径；变异要逐个调用点打一遍。

### L-135 一个判据只动一个旋钮

- Seen: 1
- Status: inbox
- Date: 2026-12-03
- Context: `e2-tool-policy` 的并发判据最初让 fake 策略同时把 `concurrency` 判为 `exclusive`、把 `max_parallel` 设为 1；变异删掉内核读 `concurrency` 的分支后测试仍绿——是 `max_parallel=1` 把调用串行化了，被测分支根本没被守住。把 `max_parallel` 固定回默认 8、只让 `concurrency` 变化后，同一个变异才被杀。
- Evidence: `docs/verification/e2-tool-policy-mutation.md` 变异 1；`tests/test_components.py::test_fake_tool_policy_serializes_parallel_calls`
- Next use: 一条判据只动一个旋钮，其余旋钮显式钉成默认值；否则「测试绿」可能来自另一个旋钮，变异打到的不是你声称的那条分支。

### L-136 钉「哈希字段存在」不等于钉「哈希覆盖了什么」

- Seen: 1
- Status: inbox
- Date: 2026-12-03
- Context: `e2-memory-store` 的清单判据只断言 `components` 每项有 `id/version/config_hash` 三个字段，变异把 `FileMemoryStore.info` 的配置哈希改成 `config_hash({})` 后全量测试仍绿——规格要求哈希覆盖两个字符上限，但没有任何判据看哈希的输入。
- Evidence: `docs/verification/e2-memory-store-mutation.md` 变异 M4；补测 `tests/test_memory.py::test_file_store_info_hash_covers_both_budgets`
- Next use: 凡是规格说「哈希/指纹覆盖 X」的，判据要按同样的输入重算并相等，或断言改一个输入哈希就变；只断言字段存在不足以守住覆盖范围。

### L-137 回退分支的「契约测试」会跟着实现一起消失

- Seen: 1
- Status: inbox
- Date: 2026-12-04
- Context: `e2-skill-catalog` 删掉 `skills_view(registry, fallback)` 与 `SessionEnv.skills_registry` 的回落分支时，既有 `test_without_a_registry_the_command_face_uses_the_assembly_snapshot` 与多处 `replace(env, skills_registry=...)` 直接把回落当成了行为契约；它们不红，是因为测的就是要删的那条分支。迁移必须先改这些夹具，否则「实现删了、测试还绿」会掩盖生产路径是否真的全走组件。
- Evidence: `tests/test_skill_providers.py` 的 `skills_view` 用例、`tests/test_skill_catalog.py` 与 `tests/test_skills.py` 的 `skills_registry` 注入点
- Next use: 删回落/兼容分支前先 grep 测试里对该分支的注入点，把夹具改到新接缝并确认旧断言会红；回退分支只在规格写明「测试例外」处保留，且判据要单独钉住这个例外。

### L-138 新增可选入参，判据要证明「显式给值会改变行为」

- Seen: 1
- Status: inbox
- Date: 2026-12-04
- Context: `e2-subagent-policy` 把 preset 从必填改成白名单驱动的可选 `agent_preset`。`test_the_whitelist_becomes_an_enum` 只断言 schema 里出现枚举值，变异把 `_to_request` 里的 `preset` 固定成 `None`（显式值被忽略）后 46 条测试仍全绿；只有 UAT 的 S4a 才碰到它。补一条「默认档 reader、显式传 writer 后子工具表变成 writer」的用例才杀死。
- Evidence: `docs/verification/e2-subagent-policy-mutation.md` 变异 10；补测 `tests/test_subagent.py::test_an_explicit_agent_preset_selects_the_child_tools`
- Next use: 可选入参的判据分两层——schema/枚举层（模型能选到）与行为层（选了之后结果真的变）；只有第一层时，把它当成「入参接线」的覆盖缺口，补一条显式值与默认值结果不同的用例。

### L-139 临时验收必须显式 `--session-dir`，否则日志落到启动目录

- Seen: 1
- Status: inbox
- Date: 2026-12-04
- Context: `e2-subagent-policy` 真实端点验收把 workspace 与 `MINIHNS_HOME` 都指到 `/tmp`，但没传 `--session-dir`，两份会话日志仍写进了仓库根 `sessions/`（被忽略、不报错，容易误以为证据在临时目录）。`mini.config.toml` 的发现根也锚启动目录而非 workspace。
- Evidence: `/tmp/e2sp-real` 下无日志，实际在 `sessions/6ed3763f….jsonl` 与 `sessions/81467e50….jsonl`
- Next use: 验收命令同时钉 `--workspace`、`--session-dir`，配置用 `--config` 显式传；跑完先 `find <tmp> -name '*.jsonl'` 确认证据位置，再读日志。

### L-140
- Seen: 1
- Date: 2026-12-06
- Context: `mem4-transcript-recall`（MEM4）
- Observation: ① 默认模式的 `session/start.workspace` 是每会话目录，拿它当项目锚会让跨会话检索静默变成空功能；项目锚要用发现根并单独写进日志。② 脱敏必须对整条候选正文先做再取窗口；先截片段再脱敏会把跨边界密钥截半，正则匹配不到。③ `run` 的初始 prompt 只在 `session/start.prompt`，不产生 `user/message`，所以只搜三种记录的召回看不到纯 run 会话的用户原话。
- Evidence: `docs/verification/mem4-transcript-recall-{real-endpoint,uat,mutation}.md`；UAT F1/F2
- Next use: 新检索类功能先固定「锚是什么、脱敏在哪一步、哪些记录类型真有正文」；UAT 要有跨边界密钥与纯 run 会话两场
- Status: inbox

### L-141 OS 写拒绝的真实判据要把工作区放在系统临时目录之外

- Seen: 1
- Status: inbox
- Date: 2026-12-08
- Context: `m15b-write-deny` 的 Seatbelt 判据把 pytest 的 `tmp_path` 当工作区，而它的真实路径在系统临时目录下——临时根本身就在可写根清单里。变异「可写根漏掉工作区」与「可写根放大到父目录」时，真实写文件的两条判据仍绿，只有断言 profile 文本的单元判据杀掉它们。
- Evidence: `docs/verification/m15b-write-deny-mutation.md` 变异 1/4；`tests/test_write_deny.py` 的 `OUTSIDE_BASE`
- Next use: 真实沙箱判据把工作区建在临时区之外（或显式从可写根里排除临时区），并保留一条断言 argv/profile 清单值的判据；「读到」的清单值与「跑到」的行为值各钉一条。

### L-142 会话级布尔开关要同时钉「进日志」与「改变执行路径」

- Seen: 1
- Status: inbox
- Date: 2026-12-08
- Context: `--os-write-deny` 若只断言 `session/start.os_write_deny`，把 runner 的包装点删掉或把 `danger-full-access` 也包住都不会红。`m15b` 用 fake provider 记录 `confine` 调用来钉「workspace-write 走包装、danger-full-access 与关闭不走」，再用真实 `sandbox-exec` 钉写入后果。
- Evidence: `tests/test_write_deny.py` 的三条 runner 判据与 `tests/test_cli_os_write_deny.py`；`docs/verification/m15b-write-deny-mutation.md` 变异 2
- Next use: 新开关的判据分两半——开关值进 `session/start`；开关打开后至少一条执行层事实改变（注入 fake 记录调用 + 一条真实后果）。

### L-143 「应拒绝启动」的常驻进程用例要自带超时

- Seen: 1
- Status: inbox
- Date: 2026-12-08
- Context: `host-single-user-remote` 的变异「远程门槛漏掉 trusted-host」让一个本应退出 2 的 host 正常常驻，`_cli` 一直等退出，测试挂起而不是失败；只能手动终止进程。
- Evidence: `docs/verification/host-single-user-remote-mutation.md` 变异 4
- Next use: 断言「进程应拒绝启动」的用例统一给子进程超时（例如 10 秒），超时按 FAIL 处理；或在等待前先断言端口没有被监听。

### L-144 受内核缓冲影响的传输机制要用可控参数的确定性判据

- Seen: 1
- Status: inbox
- Date: 2026-12-08
- Context: 「SSE 慢读者积压 1024 条后断开」在真实 macOS socket 上无法稳定复现：收发缓冲自动放大到数 MB，读者暂停数秒也积压不到上限。把队列上限压到 2、在同步突发里打满，才能确定性断言 `stream/end(slow_consumer)`。
- Evidence: `tests/test_host_slow_consumer.py`；`docs/verification/host-single-user-remote-uat.md` 的 S6/S6b
- Next use: 资源上限类行为优先把「上限」做成可注入/可 monkeypatch 的常量，用确定性单元/集成判据钉机制；真实 socket 场次只观察「不阻塞日志、不影响其它订阅者」等粗粒度后果。

### L-145 host-tool-gating：NO-PROMOTION

- Seen: 1
- Status: rejected
- Date: 2026-12-08
- Context: 本轮可复用判断都已落成测试（白名单按全量目录校验、子会话不继承壳能力、审计面与模型面同源），没有需要新执行器的教训。

### L-146 跨重启重装配的「可恢复设置」要对表两侧字段

- Seen: 1
- Status: inbox
- Date: 2026-12-09
- Context: `host-history-access` 的 resume 想「从日志恢复围栏/模型设置」，按字面把 `session/start.payload` 的键塞进装配请求，运行时才发现 `AssemblyRequest` 根本没有 `compaction_*` 与 `reasoning_effort`（前两者只由配置层给）。日志写全了不代表装配接口收得下。
- Evidence: `src/mini_harness/session/host.py` 的 `_RESUME_SETTING_FIELDS`（本次已按接口裁剪，并把压缩参数按配置层取值写进 design）
- Next use: 设计「从日志恢复设置」时先取日志字段与装配入参的**交集**；交集外的字段在 design 里写明按哪一层取值，不要静默丢。

### L-147 「已结束日志」要钉尾部闭合，不是「出现过 session/end」

- Seen: 1
- Status: inbox
- Date: 2026-12-09
- Context: 索引扫描原先判 `any(type == "session/end")`；resume 会在旧收尾记录后面续写，若进程再次硬杀，整份日志仍有旧 `session/end` 而尾部未闭合，那条日志会被当成可 resume 并静默续写未闭合轮。
- Evidence: `tests/test_cli_host_history.py::test_a_resumed_tail_without_session_end_is_not_indexed`；`docs/verification/host-history-access-mutation.md` 变异 M3
- Next use: 判「日志是否干净收尾」时钉 `records[-1].type == "session/end"`，并专写一条「旧收尾之后又写了一段」的判据。

### L-148 JSON 契约里的整数要用 `type is int` 判，`==` 抓不到 `300.0`

- Seen: 1
- Status: inbox
- Date: 2026-12-09
- Context: `host-capabilities` 要求 `approval_timeout_seconds` 序列化成整数；源常量是 float `300.0`。Python 里 `300.0 == 300` 为真，用「精确字典相等」做判据时 float 直序列化不会变红，只有显式 `type(x) is int` 才抓得住。
- Evidence: `tests/test_cli_host_capabilities.py::test_health_reports_default_capabilities`；`docs/verification/host-capabilities-mutation.md` 变异 M1
- Next use: 对外 JSON 契约要求 int（或 bool 而非 0/1）时，判据里写 `type(x) is int`，不要只用 `==`。

### L-149 冻结判据：清单独立硬编码，目标句同步收窄

- Seen: 1
- Status: inbox
- Date: 2026-12-09
- Context: `host-protocol-freeze` 第一版把目标写成「任何规格/实现漂移都会红」，但判据只覆盖路由与 health；复核对出「安全类坏法（按路径读日志）的探针落空」。修法是：测试里的端点清单独立硬编码（不派生），并把目标句收窄到判据真正覆盖的行为；清单漏项交给 UAT 三方对读。
- Evidence: `tests/test_cli_host_protocol_surface.py`；`docs/verification/host-protocol-freeze-mutation.md` M1
- Next use: 写冻结/契约判据时，先写「判据覆盖 X」的目标句，再列坏法并逐条确认探针真的能杀；框架默认行为（OPTIONS/HEAD、鉴权与路由先后、404 正文形状）先实测再写进规格。

### L-150 「0=无限」的映射要放在配置层，判据要钉 `None` 而不是短等待

- Seen: 1
- Status: inbox
- Class: 可执行（已落地 `tests/test_host_approval.py::test_the_configured_timeout_reaches_both_gates`）
- Date: 2026-12-09
- Context: `--approval-timeout 0` 若直接传给 `asyncio.timeout` 会立即超时；若映射成 300 又退化成缺省。黑盒「等 0.2 s 再批准」只能杀立即超时，杀不死 0→固定长超时；只有断言门配置值 `is None` 才钉住无限语义。
- Evidence: `docs/verification/host-approval-timeout-mutation.md` M1 / M2
- Next use: 布尔/零值开关映射到「无上限」时，在**构造点**映射成 `None`，并把 `_timeout is None` 作为判据；同时保留一条黑盒应答判据防接线漏。

### L-151 活 SSE 心跳用可缩短的模块常量测，另留一条真实间隔判据

- Seen: 1
- Status: inbox
- Class: 可执行（已落地 `tests/test_host_heartbeat.py`）
- Date: 2026-12-09
- Context: 15 s 心跳若只按真实间隔测，套件变慢且易抖；若只 monkeypatch 到 0.05 s，间隔漂成 5 s 仍全绿。两件都要：in-process 缩间隔测语义，一条子进程按真实间隔测可达性，再断言常量值。
- Evidence: `docs/verification/host-approval-timeout-mutation.md` M7
- Next use: 周期性传输帧（心跳/keepalive）测试三件套：常量断言 + 缩间隔语义 + 真实间隔冒烟；改坏常量必须能变红。

### L-152 新增可选 flag 后，手工造的 `argparse.Namespace` 要同步补字段

- Seen: 1
- Status: inbox
- Class: 可执行（已修 `tests/test_write_deny.py`）
- Date: 2026-12-09
- Context: host 启动校验读 `args.approval_timeout`，全量测试里一个手工 `Namespace` 没这个属性，直接 `AttributeError`；CLI 黑盒测试覆盖不到这种绕开解析器的路径。
- Evidence: 全量门禁首跑 `test_host_probes_before_binding`
- Next use: 新增 flag 后 grep `argparse.Namespace(` 的手工构造并补字段；更根本的做法是启动校验用 `getattr(args, ..., default)`，但会掩盖缺字段，本次保留显式属性。

### L-153 改「等待上限」要搜主规格里写死秒数的每个入口

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-09
- Context: `host-api` 改了审批超时可配置，但 `fences` 主规格的 host 门场景仍写死「300 s 后 APPROVAL_UNAVAILABLE」；delta 只列了看起来相关的 host-api/cli/protocol，独立复核才查出漏改。
- Evidence: 第一轮复核 finding 2 / `openspec/changes/host-approval-timeout/specs/fences/spec.md`
- Next use: 把某个硬编码常量变成配置时，先全局搜该常量值与对应秒数在**所有主规格**里的出现点，再列 delta；别按「机制属于哪个能力」直觉圈范围。

### L-154 常驻进程的「优雅退出」要进判据，否则覆盖率会静默丢失

- Seen: 1
- Status: inbox
- Class: 可执行（已落地 `tests/test_cli_web.py::_stop`）
- Date: 2026-12-10
- Context: `web` 用 uvicorn 的 `Server.serve`，其默认 `capture_signals` 会在优雅关闭后把原信号重新抛出；`terminate()` 后进程返回 -15，覆盖率数据来不及落盘，`web.py` 从 96% 掉到 49%，四道门禁首跑才以 93.26% 暴露。请求处理本身没问题，是进程收尾方式有问题。
- Evidence: 覆盖率报告 `cli/web.py 49.61%`；改为自管信号（`_WebServer.install_signal_handlers` 空实现 + `should_exit`）后同文件 96.4%。
- Next use: seam ⑥ 的 `_stop` 在非 Windows 上断言 SIGTERM 后返回码为 0；新增常驻进程时先确认它不重抛信号。覆盖率只统计主线程，别用「测试全绿」替代「进程正常退出」。

### L-155 UAT 证据要按步骤记命令与响应码，汇总表不够判决

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-10
- Context: 真实端点证据只留了结论表，独立判决者无法复核每一步的请求与状态码（F4）；执行与判决分离后，判决者还需独立复跑安全面，否则「执行者的叙事」会直接变成判决依据。
- Evidence: `docs/verification/web-control-plane-skeleton-uat-evidence.md`、判决 finding F4；判决者复跑场 1/2/3/6/10。
- Next use: UAT 证据模板固定「命令 + 输入 + 响应码 + 原始头/正文」；判决者至少独立复跑安全相关场次（来源栅栏、头改写、令牌隔离、host 独立回归），其余场次可基于证据但发现矛盾必须补测。

### L-156 已建立的 SSE 流不会被 `setOffline` 掐断，要用页面内 `window.stop()`

- Seen: 1
- Status: inbox
- Class: 可执行（已落地 `shell/e2e/session-stream.spec.ts` 断线用例）
- Date: 2026-12-10
- Context: `shell-s0-skeleton` 的断线重连判据照任务书写 `context.setOffline(true)`，但空闲的直播流没有任何读写，浏览器离线模拟不会给已建立的连接报错，重连横幅永远不出现；判据会假绿在「根本没断线」上。
- Evidence: 首跑 E2E 超时在 `connection-reconnecting`；加 `window.stop()` 主动 abort fetch 后才进入 reconnecting。
- Next use: 测「活跃流断线」先区分「挡新连接」与「掐已有连接」；后者在页面内 `window.stop()`（或 CDP 断链）后再配合 offline 让重试失败。

### L-157 并行 E2E worker 会挤爆宿主 `MAX_SESSIONS`

- Seen: 1
- Status: inbox
- Class: 可执行（已落地 `shell/playwright.config.ts` 的 `workers: 1`）
- Date: 2026-12-10
- Context: 新增一个 spec 文件后 Playwright 默认 4 worker，各文件都建会话；宿主上限 4 个活会话，先跑的文件全绿，后到的 `POST /sessions` 返回 429。
- Evidence: 全量 E2E 首跑 `429 TOO_MANY_SESSIONS`（sessions.spec 第四个 seed）；`workers: 1` 后 19 条全绿。
- Next use: 起真宿主的 E2E 套件按「共享资源上限」决定 worker 数，不按文件数默认并行。

### L-158 变异改法先验语义等价性，等价改法是 dud 不算「存活」

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-10
- Context: 把分页守门 `countBusiness(records) <= limit` 改成 `<` 想测「恰好等于阈值不折叠」，但后面 `while (kept > limit)` 兜住了同一条件，结果完全一致——这是 dud，不是覆盖缺口。换成 `while (kept >= limit)` 才改变可观察的折叠轮数。
- Evidence: `docs/verification/shell-s0-skeleton-mutation.md` M4（dud）与 M4b（被 paging 测试杀死）。
- Next use: 变异后先推演「有没有另外一层同义守卫」，再跑测试；存活先分 dud / 真缺口，真缺口才补判据。

### L-159 `--static-dir` 的相对路径按进程 cwd 解析

- Seen: 1
- Status: inbox
- Class: 一次性
- Date: 2026-12-10
- Context: 从仓库根启动 `minihns web --static-dir dist` 报「不存在」，因为 web 进程的 cwd 是仓库根，不是 shell/；写成 `shell/dist` 才对。playwright 配置里从 shell 启动所以用 `dist`。
- Evidence: 真实端点验收首跑 `INVALID_ARGUMENT: --static-dir 不存在：dist`。
- Next use: 静态目录参数按「启动进程的 cwd」解析，跨目录脚本里一律写明确相对路径。

### L-160 写错误码前先对一遍宿主的失败表

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-10
- Context: S1 的 spec/design/tasks 一致写「队列满 `429 SESSION_BUSY`」，但宿主 `_FAILURE_TABLE` 把 `SESSION_BUSY` 映射成 409，429 只给 `TOO_MANY_SESSIONS`。壳代码按 `error.code` 判断所以行为正确，规格却指错了状态码，UAT 才暴露。
- Evidence: `src/mini_harness/cli/host.py::_FAILURE_TABLE`；`openspec/changes/shell-s1-conversation/specs/web-shell/spec.md` 修正前后。
- Next use: 规格里出现具体 HTTP 状态码时，先去宿主的失败表/路由实现核对；只写语义码（`SESSION_BUSY`）也可以，但状态码必须对得上。

### L-161 mock 的亚毫秒流式做不了 UAT 中间态观察

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-10
- Context: S1 UAT 想观测「首 token 前状态行 / 思考行逐行跟随」，mock fixture 的 chunk 在毫秒内全部到达，Playwright 轮询永远看不到中间态；断言应落在终态（定稿不重复、刷新一致、状态行退场），中间态交给 RTL 假时钟或真实端点/慢夹具。
- Evidence: `docs/verification/shell-s1-conversation-uat.md` U1；`playwright-final7.log`「流式中途行=false」。
- Next use: UAT 场景先问「这个中间态在 mock 里能活多久」；短于一次轮询就改成终态断言 + 另一层证据。

### L-162 task 勾了不等于实现有；每个可见状态要有一条可观察断言

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-10
- Context: 4.3 标了 [x]，但工具卡从未实现「审批已超时，工具被拒」文案；倒计时与 pending 收口都有测试，唯独终态文案没有断言，独立 UAT 一次就抓到。
- Evidence: UAT U4t 首跑页面无该文案；补齐 `core/tools.ts`、`core/transcript.ts`、`ToolRow.tsx` 与两条测试后复跑通过。
- Next use: 每个 Requirement 里的用户可见文案/状态，至少一条断言直接读 DOM 文本；勾 task 前先问「删掉这段渲染，哪条测试会红」。

### L-163 真实端点的完成判据可以「API 产帧 + 壳只读回放」拼起来

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-10
- Context: S2 真实端点验收里，真实模型负责 `create_goal`/`todo`/`write`/`present`/越界写并产出 durable 帧，壳内断言则在该会话结束后以只读回放跑 Playwright；这样「真实端点」与「壳内可见」都成立，还避免让真实模型在浏览器里反复配合。三处真实模型未构造出的边界（零段省略、404、危险协议）明确标注证据来自组件测试，不冒充真实端点。
- Evidence: `docs/verification/shell-s2-workbench-real-endpoint.md` §3；`docs/verification/shell-s2-workbench-uat.md` U1/U9/U11 的证据列。
- Next use: 真实端点验收先拆「谁产帧、谁消费」；壳层断言优先用真实会话的只读回放，模型交互只负责造 durable 数据。

### L-164 合成会话日志：32 位十六进制 id + 尾部 session/end

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-10
- Context: S3 想用一份合成 JSONL 在 E2E 里覆盖 memory/compaction/context，文件名用了可读的 `s3-view`。列表能显示，但 `/sessions/{id}/history/events` 返回 400「session_id 只接受 32 位小写十六进制」，画布空白而列表标题看起来正常；另外 `_scan_session_index` 只索引**尾部**是 `session/end` 的日志，缺收尾会直接 404。
- Evidence: `src/mini_harness/cli/host.py` 的 session_id 校验与 `session/host.py::_scan_session_index`；`shell/e2e/fixtures/0123456789abcdef0123456789abcdef.jsonl`。
- Next use: 合成会话的 id 一律 32 位小写十六进制，最后一条必须是 `session/end`；E2E 先断言列表项出现再做画布断言，否则会把「端点 400」伪装成「功能没实现」。

### L-165 门禁脚本不要经 `head`/`tail` 截断

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-10
- Context: 为省输出把 `scripts/shell-gates.sh | head -2` 跑了一下，脚本里的 `npm ci` 被 SIGPIPE 中断，`node_modules` 半装；下一次 `npm run build` 报 `@types/react/index.d.ts(192,21): error TS1010: '*/' expected`，看起来像源码坏了。
- Evidence: 2026-12-10 的 `npm ci` 重装后构建恢复；E2E 之前的 `shell-gates` 全量通过记录。
- Next use: 门禁/安装脚本全量跑，输出重定向到文件再读尾部；见到依赖类型文件语法错先怀疑半装，不要先改源码。

### L-166 「等待中」的相位必须由轮边界收口

- Seen: 1
- Status: inbox
- Class: 可执行
- Date: 2026-12-11
- Context: `derivePhase` 只从「未完成事实」推相位，却没认 `turn/end`，于是取消后 `model/request` 的事实一直挂着，状态行永远停在「正在等待模型响应」；审批被取消时同理会挂着「等待你的审批」。
- Evidence: `shell/src/core/phases.ts` 的 `turn/end` 分支；`tests/core/phases.test.ts`「取消/收尾后 turn/end 让状态行退场」「取消时正在跑的工具也随 turn/end 退场」；`shell/e2e/s1-conversation.spec.ts`「停止正在跑的轮」断言 `status-row` 计数为 0。
- Next use: 任何「进行中」派生状态都要问一句「谁来关闭它」，并在轮/步边界上写清关闭条件与判据；改完补一条「边界事件之后必须消失」的断言。

### L-167 交互确认别等 durable 回执

- Seen: 1
- Status: inbox
- Class: 可执行
- Date: 2026-12-11
- Context: 审批条要等 `approval/response` 才收，而那条记录是在工具**跑完之后**才落盘的，于是人点一次没有反馈、会再点一次，第二次只拿到 404；另外「上一条还在跑」这类瞬时错误只在下次发送时才清，成了常驻错误。
- Evidence: `shell/src/stores/app.ts::decideApproval` 写 `decidedApprovals`；`applyFrame` 在 `turn/end` 清 `composerError`；`tests/components/Composer.test.tsx`「受理成功即收起审批条」；`shell/e2e/s1-conversation.spec.ts` 批准后断言 `approval-bar` 计数 0。
- Next use: 人做出的裁决在**受理返回**时就收起并落一个本地「已裁决」标记（供相位派生忽略），把 durable 当最终事实而不是唯一反馈；瞬时错误绑定到它描述的那个边界事件上清除。

### L-168 等价变异不算覆盖缺口，先看自己的改法

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-11
- Context: 第二轮变异里有三个「存活」：一个把 `steps.clear()` 删掉但另一行 `latestStep = null` 已经覆盖同一结果，一个把两条判据改成同一个值，一个判据本身只断言了正向存在。前者是 dud mutant，后者是判据写偏。
- Evidence: `docs/verification/shell-s3-finish-mutation.md` 第二轮 M10/M12/M13 的备注。
- Next use: 变异存活先三问——改法是否等价、判据是否只测了正向、状态是否被另一处清理掩盖；确认是可观察行为差异后再补测试，等价改法直接换变异点。



### L-169 续聊类「重开活流」要清宿主侧的收尾位

- Seen: 1
- Status: inbox
- Class: 可执行
- Date: 2026-12-11
- Context: 壳侧 resume 成功、日志里新轮 `turn/end` 也落了盘，但界面永远收不到帧：`close_session` 把 `handle.stream_ended` 置真，`resume_session` 只重置了 status/stopping/ended_by_failure，`/events` 一连上就发 `stream/end: session_ended`。
- Evidence: `tests/test_cli_host_history.py::test_resume_same_process_keeps_the_live_stream_open`（删掉 `handle.stream_ended = False` 即红）；UAT U2 初判 FAIL 的 `curl -N` 证据。
- Next use: 任何「结束→重新打开」的资源，列一份「结束态标记」清单，重开时逐项复位，并用「连上后不立刻收到终止帧」的判据守住。

### L-170 对比度判据要按真实合成背景算

- Seen: 1
- Status: inbox
- Class: 可执行
- Date: 2026-12-11
- Context: token 对 `--n-950` 都过 4.5，但列表项的半透明底色 `--n-900/50` 合成出更亮的表面，深色时间戳在上面只有 4.42；单背景判据给了假绿。
- Evidence: `shell/tests/theme-contrast.test.ts` 现在同时校验「页面底」与「`--n-900` 50% 叠加」两种表面；UAT U7 复验最低 4.80。
- Next use: 文本对比度判据至少覆盖「页面底 + 卡片/列表合成底」两种表面；改色时先跑判据再谈观感。

### L-171 E2E 清理会话别用 DELETE 重试风暴

- Seen: 1
- Status: inbox
- Class: 可执行
- Date: 2026-12-11
- Context: 轮在跑时 `DELETE /sessions/{id}` 是 409；用 20 次 DELETE 轮询把宿主 120 次/分的变更限流打满，后续 spec 的删除请求直接 429，表现为「删除后列表不转 ended」的假失败。
- Evidence: `shell/e2e/s4-history.spec.ts` 的 `close()` 改为「DELETE 一次 → cancel → GET 轮询到非 running（GET 不限流）→ DELETE 一次」后，37 条 E2E 全绿。
- Next use: E2E 清理用 GET 做等待、变更请求只发必要次数；超限错误先查是不是自己的重试打满的。

### L-172 手动跑 Playwright 前必须重新构建 dist

- Seen: 1
- Status: inbox
- Class: 可执行
- Date: 2026-12-11
- Context: 直接用 `npx playwright test` 跑的是 `shell/dist` 旧产物，源码已改但 E2E 仍按旧行为判红/判绿，浪费了两轮排查。
- Evidence: `playwright.config.ts` 的 webServer 静态目录是 `shell/dist`；`scripts/shell-gates.sh` 会先 build。补跑 `npm run build` 后同一 spec 立即转绿。
- Next use: 单跑 E2E 前固定 `npm run build`，或把 build 放进 npm script；看到「改了没反应」先怀疑 dist 未重建。

### L-173 列表类请求要有序号守卫

- Seen: 1
- Status: inbox
- Class: 可执行
- Date: 2026-12-11
- Context: 5s 轮询与「删除/续聊后的立即刷新」并发时，旧响应晚到会把 `ended/idle` 覆盖回旧值，界面看起来「删除没生效」。
- Evidence: `shell/src/stores/app.ts` 的 `sessionsRequest` 序号；E2E 删除后列表转 ended 的稳定性提升。
- Next use: 任何「定时刷新 + 动作后刷新」的列表都加请求序号，只让最新一次落地。

### L-174 布局判据只钉尺寸区间会漏「换行位置」

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-11
- Context: 任务头摘要行允许统计行换行，判据只钉 `[32, 72]`；把统计行的 `w-full` 去掉、让它挤回第一行，高度仍落在区间内，测试全绿。
- Evidence: `docs/verification/shell-v1-visual-language-mutation.md` M6：补「统计行顶边晚于时间行底边」后变红。
- Next use: 声明「第二行 / 换行 / 堆叠」的布局判据，除尺寸区间外加一条相对位置断言（后一行 top > 前一行 bottom）。

### L-175 「覆盖整行」的按钮，要判最右端真能点

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-11
- Context: 透明覆盖按钮与 chevron 是兄弟，chevron 未加 `pointer-events-none` 时右端 12px 点不到；`aria-expanded` 与点击判据只点中间，发现不了。
- Evidence: 本轮 code-review Spec 轴指出，`ProcessRow` 加 `pointer-events-none` 后修复。
- Next use: 覆盖式点击区验收要在行的两端各点一次；图标/装饰与点击层重叠时默认 `pointer-events-none`。

### L-176 起真实端点前先清点端口占用（一次性）

- Seen: 1
- Status: inbox
- Class: 一次性
- Date: 2026-12-11
- Context: 上一段会话遗留的 host/web 仍占 19451/19461，新进程 bind 失败；旧进程令牌未知，无法直接复用。
- Evidence: 本轮 `lsof -nP -iTCP:19451 -sTCP:LISTEN` 后 kill 旧 PID 再拉起。
- Next use: 真实端点验收先 `lsof` 查占用；停旧进程前确认它是本仓库的测试实例。

### L-177 节点退役必须留 null 断言，否则「改名保留」存活

- Seen: 1
- Status: inbox
- Class: 可执行
- Date: 2026-12-11
- Context: `shell-v2-process-groups` 删掉会话级任务头与独立状态行，契约写明判据要断言 `task-summary` / `status-row` / `composer-status` 均为 `null`；实际只有 `composer-status` 有断言。变异 M19 在画布顶部加回 `task-summary`，289 用例全绿，既有 E2E 也看不见（`canvasTail` 只筛已知行）。
- Evidence: `docs/verification/shell-v2-process-groups-mutation.md` M19 / S1；补测后 `shell/tests/components/SessionCanvas.test.tsx` 同改法下 2 例变红。
- Next use: 每次删 DOM 节点/组件，就在同 change 的组件测试里补 `queryByTestId(<旧 id>)` 为 `null`；「检索命中数为 0」这类判据要落到测试或门禁，不能只写在契约里。

### L-178 纯 CSS 几何只有 E2E 能杀

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-11
- Context: 子行缩进（`pl-1` → `pl-3`）改坏后 RTL/jsdom 全绿——jsdom 不跑布局，`className` 断言只证明类名在不在，不证明几何。只有 Playwright 量 `getBoundingClientRect` 的 12px 竖轴才变红。
- Evidence: `shell-v2-process-groups-mutation.md` M18：vitest 289 全绿，`e2e/v2-groups.spec.ts -g "12px"` 红（图标偏移 9px，期望 ≤1）。
- Next use: 判据含缩进 / 对齐 / 行高 / 换行位置时，直接写进 E2E 并量坐标；RTL 只承担「类名与数据属性」那一层。

### L-179 收集与渲染分离时，改收集侧的变异常是 dud

- Seen: 1
- Status: inbox
- Class: 判断
- Date: 2026-12-11
- Context: `groupCanvas` 收集子行与父行 `open` 是两条独立开关；把「收集」条件改成 `|| running` 后，父行仍 `open=false`、`TurnGroup` 不渲染 region，DOM 无可观察差异，变异白跑一轮。
- Evidence: `shell-v2-process-groups-mutation.md` M13（dud）→ M13b（改 `group-footer.open`，2 例红）。
- Next use: 下变异前先问「这个改动在哪一层被观察到」，落在不可观察层的改法直接换；同一语义的两层要各留一个变异。

### L-180 带 hook 的文件放 components/，runtime 只放副作用（一次性）

- Seen: 1
- Status: inbox
- Class: 一次性
- Date: 2026-12-11
- Context: `usePhaseClock` 初版落在 `src/runtime/`，`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 的边界扫描按「runtime 禁 import UI 框架」直接红。
- Evidence: 提交 `9147c10` 把文件 `git mv` 到 `src/components/usePhaseClock.ts` 并改三处 import。
- Next use: 新建文件前先想清它归哪层（React hook 一律 components/）；shell 改动先跑一次 shell-gates 再写实现，别等收尾。
