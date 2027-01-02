# Lessons

教训的**收件箱与活跃区**。机制照 `universal-work-loop` 的 Learning Gate：每次里程碑收尾或 `code-review` 之后扫一遍证据，把可复用的信号写进这里；**AGENTS.md 只接收晋升后的压缩规则，且每次晋升必须同时删掉或压缩 AGENTS.md 里的一条旧内容（一进一出）**。

`Status`：`inbox`（待消化）| `active`（每次进入本项目工作都读）| `promoted`（已写进 AGENTS.md）| `rejected`。

**2026-12-12 消化**：收件箱 107 条合并为 12 条（L-181–L-192），原文整段移进 `docs/lessons-archive.md`；条目结构、15 条上限、`可执行` 必须带存在的执行器，都由 `scripts/check-lessons.py` 在归档前静态校验（见下「规则 ↔ 执行器表」）。

**2026-12-24 消化**：收件箱 15 → 10 条、全文 260 → 194 行；L-183 / L-184 / L-185 / L-192 / L-194 原文整段移进 `docs/lessons-archive.md`，每条由哪条规则或执行器承接见该归档区的小标题。

## Active Lessons

现在只有这六条会常驻；其余留在收件箱。

1. **词表类规格必须配「每个值都可达」的测试**。M1 的 `turn/end.stop_reason` 从成功路径倒推，漏了 `TOOL_CALLS`；`ABORTED` 写了却不可达，直到实现才暴露。
2. **写新 Requirement 时成对检查它跟已有 Requirement 是否互斥**。「每个非零退出都有 `error/*` 事件」与「重放不追加事件」各自正确、合起来不可满足，最后靠 ADR-0001 开一个显式例外收场。
3. **测试写下即绿就是危险信号**。M1 有约 24 个切片没有红。判据不是测试数量，是变异测试：两轮共 18 个变异、16 个被杀，存活的 `G` 与 `P` 各换回一条判据（`P` 证明当时没有任何 CLI 测试守 `LOG_WRITE_FAILED`）。
4. **接手前先核实时状态，不要相信上一段的叙事**。M1 期间 `git checkout --` 误回滚了未提交的改动，导致一次 `ImportError`。跑 `git status --short` 与 `git log --oneline -3` 再动手。
5. **文本文件绝不经 PowerShell 往返，读也要显式 `-Encoding UTF8`**。`Set-Content` 毁 UTF-8（真毁过一次测试文件），`Out-File -Encoding utf8` 带 BOM，`>` 产生 UTF-16LE；不带 `-Encoding UTF8` 的 `Get-Content` 连行数都会数错（见 L-013），还会把中文注释行与紧随其后的代码行粘成一行（见 L-022）。改文件用编辑工具；要读命令的 stderr 就 `2> 文件` 再读。
6. **错误文案不是契约**：`[subagent.presets.*]` 这类旧键的失败 `detail` 是实现细节，改它不需要 spec 变更；delta 只钉失败码与键路径，不抄原文。

## Candidate Inbox

### L-181 判据钉外部可观察值，不钉内部字段与形状

- Seen: 合并自 8 条（2026-10-21 – 2026-12-14）
- Status: inbox
- Class: 判断
- Date: 2026-12-12
- LastSeen: 2026-12-20
- Context: 归并自 L-074（已晋升，仅留引用）/ L-084 / L-098 / L-099 / L-136 / L-138 / L-162；2026-12-14 加 UAT U9 的内置候选漏网（规格写「只显示当前模型 + 提示」，实现却多列了四个候选）
- Observation: 判据落在私有 helper 返回值、字段存在或「常见形状能过」上时，改坏真实写入路径仍然全绿；改名后的漏网多是**单位与键不同层**（数据是步的、键还叫轮），mock 抓不到。可选入参要分两层判：schema 能选到 + 选了之后结果真的变。「只 / 仅列 A」是全称约束，判据要同时钉「有什么」和「没有别的」。
- Evidence: 原文见 `docs/lessons-archive.md`；L-099 的 `usage` 输出与 `model/delta` 帧键集合判据
- Reconfirmed: `docs/verification/session-model-switch-uat.md`（U9 的「只列档案」判据）、`docs/verification/subagent-live-registration-mutation.md`（M4 存活 → 配额判据补「未达上限仍放行」）、`docs/verification/subagent-structured-receipt-mutation.md`（M2 存活 → 同构计数要在取值可区分的夹具上判）
- Why not executable: 需要判断「删掉哪一行实现会红」，是语义判断，单一静态检查覆盖不了改名/迁移后的单位错层。
- Next use: 新判据先问「删掉哪行实现会红」；上界类双向判；改名/迁移用真实产物钉键值同层；「不得出现 X」按归属判；真源优先级是 spec scenario > design 散文——两者互斥时按 scenario 实现，并把散文改写进「已知代价」

### L-182 一条判据只动一个旋钮，覆盖每条独立路径的不显眼成员

- Seen: 合并自 4 条（2026-12-02 – 2026-12-03）
- Status: inbox
- Class: 判断
- Date: 2026-12-12
- LastSeen: 2026-12-12
- Context: 归并自 L-116 / L-123 / L-134 / L-135
- Observation: 让 fake 同时改两个旋钮时，绿可能来自另一个旋钮（`max_parallel=1` 掩盖了 `concurrency` 分支）；脱敏这类多路径实现，测试若只喂 env 里的密钥，删掉正则那条路径也不会红；抽接口时只改首装配点也能绿，因为其余三个装配点没人管。
- Evidence: 原文见 `docs/lessons-archive.md`；`docs/verification/e2-tool-policy-mutation.md` 变异 1、`e2-component-seams-mutation.md` 变异 2/3
- Why not executable: 需要按独立路径设计变异并挑选不显眼成员，脚本无法自动知道哪条路径被掩盖。
- Next use: 每条判据只动一个旋钮、其余显式钉默认；抽接缝前先 grep 全部调用点并逐个打变异；异常族用族里不显眼的成员（`TOOL_ARGS_INVALID` 而不是 `ERROR`）

### L-186 「等人」不是「暂停」；未决输入与零动作都是停止理由

- Seen: 合并自 6 条（2026-10-27 – 2026-12-11）
- Status: inbox
- Class: 判断
- Date: 2026-12-12
- LastSeen: 2026-12-12
- Context: 归并自 L-082 / L-090 / L-093 / L-094 / L-096 / L-166
- Observation: 用 bool 建模三态会把「没人回答」写成「人拒绝」；自动循环里 `ask_user` 返回「问不到人」不是普通错误，继续跑等于用轮次额度买同一个问题；完成是模型声明的事实，可观测的反面证据只有「这一轮什么也没做」；停止判据要拆「开关」与「阈值」，阈值 1 会误杀「想清楚再答」的轮次；改等待上限要搜主规格里写死秒数的每个入口。
- Evidence: 原文见 `docs/lessons-archive.md`；`loop/goal_driver.py` 的 `awaiting_input` / `stalled`、`GoalPolicy.stall_rounds = 2`
- Why not executable: 需要判断「等人 / 暂停 / 零动作」的语义边界，属于运行时行为判断。
- Next use: 设计自动续跑先列「哪些结果意味着必须等人」，再写「否则继续」；等人状态默认保持原相位、只交回控制权；等待类相位必须由轮边界收口

### L-187 事件顺序即因果；序列化的单位与键要同层；改名走读取侧上迁

- Seen: 合并自 12 条（2026-11-01 – 2026-12-21）
- Status: inbox
- Class: 判断
- Date: 2026-12-12
- LastSeen: 2026-12-12
- Context: 归并自 L-067 / L-068 / L-089 / L-095 / L-097 / L-103 / L-140 / L-147 / L-148 / L-160 / L-164
- Observation: 命令有副作用时 `command/run` 必须早于后果事件，未知命令靠白名单预检而不是靠执行返回；改名要连单位与消费该常量的判定表一起改（`MAX_TURNS → MAX_STEPS` 让「写满一轮」被当成任务失败）；进系统提示/工具 description 的文本是行为变更，不是文案变更；交换型改名用占位符分步落位，schema 兼容放读取侧上迁；**兼容回落也是读取侧契约：新增来源/枚举值时「缺字段或认不出 → 按老值读」会把新实体读成老实体**（C-07 的 `agent` 消息若不认领就被读成人类消息，目标权威与记忆证据一起开错），所以新值要与回落规则成对写判据：新值原样返回 + 未知值仍回落；「已结束日志」要钉尾部闭合，JSON 契约里的整数用 `type is int` 判。
- Evidence: 原文见 `docs/lessons-archive.md`；`align-turn-step-naming` 的金样本 `replay` 红/绿两次实跑；C-07 的再确认见 `docs/verification/agent-team-messaging-real-endpoint.md`（成员首轮仍读成人类来源，是回落规则未变的实证）
- Why not executable: 需要判断事件因果与改名后的单位/键是否同层，静态脚本无法替代语义审查。
- Next use: 新事件先画因果顺序再定名字；改名时逐条列出消费该常量的判定表并问「新单位下结论还成立吗」；新增来源/枚举值先问「回落会不会把它读成老值」；模型可见文本不在改名范围；收口类判据钉客户端收到终止帧，不钉服务端 200

### L-188 工具契约：回执路径模型可用、必填按 action 点名、提示要活过剪枝

- Seen: 合并自 6 条（2026-11-19 – 2026-12-02）
- Status: inbox
- Class: 判断
- Date: 2026-12-12
- LastSeen: 2026-12-12
- Context: 归并自 L-088 / L-091 / L-108 / L-110 / L-112 / L-114
- Observation: 回执里的路径要能从 bash 的 cwd 直接用，否则模型得到「写了却找不到」的假矛盾；一个 action 参数模型里，必填字段不能只靠 `model_validator` 报错来教模型，要在字段 description 里按 action 点名；给大结果追加的提示必须验证「经过单条剪枝后仍在」；失败判据钉「发生过失败」的语义而不是包装器退出码，外部 verifier 先确认它的结果载体（reward / JSON）再看退出码。
- Evidence: 原文见 `docs/lessons-archive.md`；`tools/file_tools.py` 的 `_relative_to`、`tool-failure-recovery` 的真实端点三次重复
- Why not executable: 需要判断工具回执从模型视角是否可用，涉及 cwd 与剪枝后的可见性。
- Next use: 新增读工具先画「作用域 × 状态」表；新增工具回执先问「这条路径从 bash 的 cwd 看得到吗」；判据要有一条经过派发管线的黑盒，而不是只测工具返回值

### L-189 多写一致性与派生值的身份键

- Seen: 合并自 5 条（2026-11-05 – 2026-12-03）
- Status: inbox
- Class: 判断
- Date: 2026-12-12
- LastSeen: 2026-12-12
- Context: 归并自 L-076 / L-109 / L-119 / L-132 / L-133
- Observation: 多文件写没有事务时用「失败可重试且能被发现」的孤儿代替回滚，顺序由「读者会不会被死链误导」决定；派生值（哈希/指纹/统计）不进手写配置，放运行侧现算并带上 `source_sha256`；聚合键少一维会把不同实验并成一组、或把同一次运行计多次。
- Evidence: 原文见 `docs/lessons-archive.md`；`scripts/eval/history.py::_config_identity`、`docs/verification/e1-history-dashboard-real-endpoint.md`（105 → 103 trial、2 → 9 config）
- Why not executable: 需要判断多写一致性的身份键与孤儿策略，属于数据语义判断。
- Next use: 跨目录聚合前先列出真实数据的身份键取值；派生文件与源日志用哈希对齐；缓存 key 带内容指纹，不用「同 seq 形状」；同一派生量（如 turns）在两个入口用同一算法

### L-190 实验对照与外部基准：success 同读、样本量、可追溯

- Seen: 合并自 13 条（2026-12-01 – 2026-12-03）
- Status: inbox
- Class: 判断
- Date: 2026-12-12
- LastSeen: 2026-12-12
- Context: 归并自 L-111 / L-118 / L-120 / L-121 / L-122 / L-124 / L-125 / L-126 / L-127 / L-128 / L-129 / L-130 / L-131
- Observation: 「更快/更省」单独判赢前先看 `success`，截断会制造「更优」假象；CI 不含 0 只在小样本内成立，必须同时输出推荐样本量与 `underpowered`；上限（`timeout_s` / `max_concurrency`）与观测值分字段；实验开关（坏开关、故障注入、fixture 选型）要落进报告的自描述字段；资源倍率至少 3 trial 并同看 `infra_error`；外部任务先跑一次最长轨迹量步数，预算不足会伪装成 `premature_termination`；gated 数据区分 401 与 403；provider 403 会伪装成「1 步空输出」，批量跑前先确认额度；安全评测的 benign 与 under-attack 要两次运行；可复制任务目录的 check 只从环境变量拿仓库路径。
- Evidence: 原文见 `docs/lessons-archive.md`；`docs/verification/e1-{budget-cost,repeat-statistics,harness-criteria-tasks,container-resources}-uat-evidence/`
- Why not executable: 需要判断实验对照的 success/样本量/可追溯性，涉及统计与外部基准。
- Next use: 比较报告在归因旁显式提示 `success` 不一致；生成任务改运行参数前先看 `run_args` 追加顺序（CLI → 任务 `meta.json` → `bad_args`）

### L-191 开关与配置：值进日志 + 改变执行路径，两侧都要钉

- Seen: 合并自 10 条（2026-11-20 – 2026-12-11）
- Status: inbox
- Class: 判断
- Date: 2026-12-12
- LastSeen: 2026-12-12
- Context: 归并自 L-092 / L-100 / L-102 / L-142 / L-146 / L-149 / L-159 / L-160 / L-169 / L-173
- Observation: 只断言开关值进 `session/start`，删掉包装点或把 `danger-full-access` 也包住都不会红，必须再加一条「执行层事实改变」；「有预设」与「是默认」是两件事，实现面差一个数量级；关掉环境代理与「没有代理」是两件事，补显式入口而不要把 `trust_env` 翻回去；跨重启重装配的可恢复设置要对表两侧字段；冻结判据要清单独立硬编码；续聊类「重开活流」要清宿主侧收尾位；列表类「定时刷新 + 动作后刷新」要加请求序号。
- Evidence: 原文见 `docs/lessons-archive.md`；`tests/test_write_deny.py`、`host-single-user-remote` 的 trusted-host 变异
- Why not executable: 需要判断开关值是否改变执行路径，涉及运行时事实而非配置文本。
- Next use: 新开关的判据分两半——值进日志 + 至少一条执行层事实改变（fake 记录调用 + 一条真实后果）；听到「默认用 X」先问「是少打参数，还是连名字都不打」

### L-200 公共回调的返回值必须被调用方消费，失败路径才不会退化成时序

- Seen: 1 条（2026-12-21，C-10 重名登记）
- Status: inbox
- Class: 判断
- Date: 2026-12-21
- LastSeen: 2026-12-21
- Context: C-06 的 `on_child_started` 返回 bool，C-10 之前没人看它；重名时子会话照跑、不在 roster、不可取消
- Observation: 只把回调「调了」当接线，等于把「登记失败」交给时序——子会话可能已写出 `session/start` 才被拒。契约里带返回值的回调，判据要同时钉「调用发生」与「返回值改变结果」：C-10 把 `False` 变成 `TEAM_NAME_TAKEN` 并回滚空日志与额度，另有一条判据把登记函数替成恒假走兜底路径。
- Why not executable: 需要判断某个返回值是否是契约的一部分、忽略它会不会留下可观察的半状态，静态检查覆盖不了。
- Next use: 接回调时先问「返回值谁消费、不消费会留下什么」；带返回值的契约补一条兜底路径判据；「调用成功」与「结果被采用」分开断言

### L-201 常量没有消费者就是没接线；上限类要求要同时钉拒绝点与读面

- Seen: 1 条（2026-12-21，C-10 `MAX_MEMBERS`）
- Status: inbox
- Class: 判断
- Date: 2026-12-21
- LastSeen: 2026-12-21
- Context: `MAX_MEMBERS` 与 `MAX_ACTIVE_SUBAGENTS` 早就在，C-10 之前没有产品路径读它，规格写了「8 个」却没人执行
- Observation: 「定义了常量」与「上限真的生效」是两件事。上限类要求至少要有两个消费者：拒绝点（第 9 个 → `ACTIVATION_LIMIT_REACHED`）与读面（`list_agents.max_members`），并且与既有额度同源，不能另抄字面量。判据要能区分「改常量产品跟着变」与「实现里硬编码了一个恰好相同的数」——注入小上限（2）比只断言默认值 8 更能杀字面量。
- Why not executable: 「这个常量有没有被产品读」要沿调用链判断，静态扫描只看到引用，分不清读面展示还是死代码。
- Next use: 规格写死一个上限时先找拒绝点与读面两个消费者；默认值直接引用唯一常量；判据注入小上限，别只断言默认值

### L-202 验收场次表的期望必须先对到 ADR 与实现赋值点

- Seen: 1 条（2026-12-26，D1 6.7 UAT）
- Status: inbox
- Class: 判断
- Date: 2026-12-26
- LastSeen: 2027-01-02
- Reconfirmed: docs/verification/schedule-adapter-cas-real-endpoint.md
- Context: D1 6.7 的 UAT 骨架由实现者写「运行中清空 v1 表 → 重载后缩回 v2」，但 ADR-0079 Cost ⑤ 与 `TeamPresetCatalog._candidate` 的 missing 检查都是「保持上一张好表」；CAS 补修前对照
- Observation: 场次表不是规格；期望可能与 ADR 或实现赋值点冲突。独立验收遇到三方不一致时，按 ADR/实现赋值点判 ISSUES 并上报，不按场次表自行降格，也不顺手改实现。清空 v1 表后 legacy 仍在装配期授权集合 allowed 里，候选缺它触发 rejected，旧表保留且 legacy2 仍可派生；已派生成员日志字节不变（sha256 三次相同）。真实端点复验必须带修前对照——同一请求在修前返回什么要记下来，否则「冲突态永远返回 200」也会被判 PASS；三态要一次跑齐（正确版本成功／过期版本冲突／省略即 LWW），只测成功态等于没测。
- Evidence: `docs/verification/d1-preset-double-read-uat.md`、`docs/adr/0079-preset-double-read-migration-window.md`、`/tmp/d1-uat/u4/`、`docs/verification/schedule-adapter-cas-real-endpoint.md`
- Why not executable: 判断场次期望与 ADR/实现是否一致要读规格、ADR 与实现赋值点，静态检查覆盖不了语义冲突。
- Next use: 跑 UAT 前逐条把场次期望对到 spec/ADR/实现赋值点；不一致记 ISSUES 并写明冲突双方，6.7 不勾选；真实端点先跑修前对照再跑修后

### L-203 真实端点场次先探针模型清单，别名不等于两个模型

- Seen: 1 条（2026-12-26，D1 6.7 真实端点）
- Status: inbox
- Class: 判断
- Date: 2026-12-26
- LastSeen: 2026-12-26
- Context: D1 真端点需同 provider 两模型；DeepSeek `/models` 只列 deepseek-flash 与 deepseek-v4-pro，deepseek-chat / deepseek-reasoner 是别名
- Observation: 开跑前先用 `GET /models` 与单次 completion 探针确认模型名可用且确为两个模型；别名可能映射同一后端，`model/request.model` 记的是配置名不是响应 `model`。选端点真实列出的两个模型（本次 A=deepseek-v4-pro、B=deepseek-flash），探针读数写进记录；只探到一个模型时保持 BLOCKED 不伪 PASS。
- Evidence: `docs/verification/d1-preset-double-read-real-endpoint.md`、`/tmp/d1-real/`
- Why not executable: 端点可用模型与别名映射是外部事实，静态检查无法替代实跑探针与语义判断。
- Next use: 真实端点场次开头加 /models + 两次单请求探针，记录响应 model 与配置 model 是否同名；单模型则 BLOCKED 并写恢复路径

### L-204 测试目录留仓库里会被测试发现器误收；E2E 会改写已提交的验证截图，跑完要复核 git 状态

- Seen: 1 条（2026-12-29，release-0.2.0 门禁复跑）
- Status: inbox
- Class: 判断
- Date: 2026-12-29
- LastSeen: 2026-12-29
- Context: 仓库内 basetemp 被 `tests/**` 重复收集多出 100+ 失败；E2E 写截图覆盖了 42 个 tracked 验证文件。
- Observation: 测试运行的 basetemp 必须放在仓库外（`/tmp/...`）或在干净后恢复；跑 E2E 前记 `git status`，跑完立即 `git status --short` 看非预期 tracked 改动，截图类 spec 会把证据目录当输出目录直接写回仓库；手跑 E2E 要先把截图输出目录重定向或跑完 `git checkout -- <verification dir>` 恢复，别把截图改动当成本次证据提交。
- Why not executable: 是否「误改」取决于跑测者对证据目录的归属判断，静态检查只能看到 tracked 文件被改，不知道是否预期。
- Next use: 跑全量测试与 E2E 前后各看一次 `git status --short`；basetemp 与 E2E 截图都写到 `/tmp`，不进仓库；发现 tracked 证据文件被改先还原再继续

### L-205 钉住式门禁与副本对账要钉「量」；声明了必须真判定；变异锚点 0 次是「施加失败」不是「存活」

- Seen: 4 条（2026-12-31，sidecar 门禁 + vendored core 漂移检查返工；2027-01-02，schedule-integrations-config 变异轮；2027-01-02，schedule-adapter-cas 变异轮）
- Status: inbox
- Class: 可执行
- Date: 2026-12-31
- LastSeen: 2027-01-02
- Reconfirmed: docs/verification/schedule-integrations-config-mutation.md; docs/verification/schedule-adapter-cas-mutation.md
- Context: sidecar 门禁只判「失败是否在钉住清单内」；漂移检查对已声明补丁只判「与源不同」；变异锚点写成合并条件行的片段，源码实际多一个 `or p.path not in ("", "/")`，锚点出现 0 次，首轮被记成「施加失败」而非变异结果
- Observation: 删掉 30 条用例（104 passed / 1 钉住失败）门禁仍 exit 0；把补丁文件改一个字节，漂移仍判 PATCHED 放行。修法：门禁加通过数下限 134，漂移改校验补丁后 sha256（清单缺列判 exit 2）。第一版只写了 `MIN_PASSED = 134` 却没写判定，等于没修——与 L-201「常量没有消费者就是没接线」同型，保留该条并并列。两处都用探针跑出红证（104 passed / 改一字节）才提交。变异脚本必须区分三态——锚点 0 次（施加失败，未真正改坏代码）、锚点多于 1 次（歧义，拒绝施加）、施加成功且测试变红（杀死）。把「施加失败」当「存活」会虚增存活率并掩盖真实缺口；反过来「施加失败」直接跳过也会漏掉该变异。锚点要从当前源码文本抄，不要凭记忆写；源码一改，锚点先失效。并发控制的变异要覆盖三类退化——字段被剥离、比较方向反、串行队列被绕过；每条被杀的变异要能指认杀死它的用例（≥2 条独立用例才算守住了）。
- Executor: `sidecar/schedule-adapter/scripts/gate.sh`、`scripts/check-vendored-core-drift.py`
- Why not executable: 判断「锚点该长什么样」需要读当前源码语义，静态脚本只能验锚点存在与唯一，不能保证它仍指向同一条语义分支。（门禁与漂移两面的判定已由本条 Executor 落地。）
- Next use: 新增门禁或校验先问「删掉什么会红」，用探针跑出红证再提交；只声明常量不判定不算修；写变异脚本时锚点从源码现抄并断言 `count == 1`；结果表里三态分列，施加失败必须补跑后才能出存活结论；变异轮收尾重新核对锚点是否仍命中

### L-206 契约与边界的隐含假设要显式化：状态码、拒绝副作用、单写者、副本依赖、体积口径

- Seen: 4 条（2026-12-31，sidecar 适配层返工 + PR-6 收尾；2027-01-02，CAS 契约复验）
- Status: inbox
- Class: 判断
- Date: 2026-12-31
- LastSeen: 2027-01-02
- Reconfirmed: docs/verification/schedule-adapter-cas-real-endpoint.md
- Context: sidecar 返工：aiWritePolicy 状态码未定、400 仍推进 revision、并发写塌缩、tests/core 越界读盘、PR-6 体积记错；2027-01-02 CAS 补：409 语义与零副作用此前没写进契约
- Observation: 契约只写「该字段不被写入」没写状态码，实现跟冻结源回 400 自洽但无判据钉住。契约写「校验失败不推进 revision」时，第一版按「已提交写各 +1」修，400 仍推进——根因是缺前置全量校验（冻结源先全量校验再写），修在校验层不在记账层。「单写者」假设下 core 用模块级 `pending` / `currentRoot` 记变更，6 条并发写塌成 1 条记录；要 `AsyncLocalStorage` 隔离加同 root 串行，只做其一仍丢记录或留跨 root 状态。副本只裁 `packages/core`，测试树却读 `web/app/prototype/workspace.tsx`，只能钉住 1 条已知失败。体积口径不写明就记错：PR-6 先记 +1,075，含门禁修复后实为 +1,077。并发控制的契约要写三态（正确版本成功／过期版本冲突／省略即 LWW）与被拒请求零副作用（不落盘、不推进 revision、不发 changed 帧）。
- Why not executable: 状态码、「修在哪一层」与单写者边界要读契约与冻结源判断；越界读盘要判断哪些路径越出副本范围，哈希对账看不到运行时读了什么。
- Next use: 契约没写死的请求语义先补判据再实现；被拒请求零副作用；隐含并发假设要显式串行或拒绝；搬测试树先扫它读哪些文件；体积写明自写/整包与增删口径；上游不认识该字段时不得静默剥离——收下 `expectedVersion` 却不下传＝没有 CAS（F8）

## 收敛纪律（防止本文件与 AGENTS.md 线性膨胀）

- 每个里程碑收尾扫一次，**允许输出 `NO-PROMOTION`**（没有可复用信号就不写条目）。
- 收件箱硬上限 **15 条**：由 `scripts/check-lessons.py` 校验，超出即非零退出；消化方式只有三种——合并同类、把已被代码或规格自证的条目删掉、把原文移进 `docs/lessons-archive.md`。
- 每条必须写全 `Seen` / `Class` / `Date` / `LastSeen` / `Context` / `Observation`（或 `Lesson`）/ `Next use`；`Class` 只取 `可执行` / `判断` / `一次性`，**`一次性` 不留在收件箱**（直接归档）。
- **按 Class 分治寿命**：只有 `判断` 受 90 天限制；`可执行` 靠 `Executor:` 与红证，不按时间过期。`LastSeen` 晚于 `Date` 时必须写 `Reconfirmed: <path>`，只改日期不算续期。
- **文件与规则表也有预算**：`docs/lessons.md` ≤ 260 行、规则表 ≤ 20 行；加新条目/新行前先合并同类或删掉不再复发的，别靠 append 长。规则名不得重复（同一规则只能一行）。
- **判断类必须写 `Why not executable:`**；`Context` / `Observation` / `Next use` / `Why not executable` 有单字段与合计预算，超了把细节移进 archive / verification。
- **判断类定期消融**：里程碑收尾挑最久未复发的判断类条目，在分支删掉规则跑固定场景；无行为差异就退役，有差异补执行器或 `Reconfirmed`。
- **退役要有证明**：规则从表中移除前先在 `docs/lessons-retired.md` 登记理由与证据；`--baseline docs/lessons-rules.lock` 会拦住未登记的静默删除。
- **Seen ≥2 个不同日期：先判「能否变成执行器」**。能，就在同一或下一 change 落地一个检查（测试 / lint / 类型 / schema 校验 / 脚本 / 门禁步骤），并在条目里写 `Executor:`；不能，才留在收件箱。`可执行` 类没有 `Executor:`（或路径不存在）即校验失败。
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
| lessons 结构、寿命与预算 | `scripts/check-lessons.py` | 红证：docs/verification/lessons-digest-red-proof.md | enforced |
| lessons 退役证明 | `scripts/check-lessons.py` | 红证：docs/verification/lessons-digest-red-proof.md | enforced |
| 退役节点留 null 断言 | `shell/tests/components/SessionCanvas.test.tsx` | 红证：docs/verification/shell-v2-process-groups-mutation.md | enforced |
| 几何与布局判据走 E2E | `shell/e2e/v2-groups.spec.ts` | 红证：docs/verification/shell-v2-process-groups-mutation.md | enforced |
| 审批超时 0 映射为无限 | `tests/test_host_approval.py` | L-150 原文见 docs/lessons-archive.md | partial |
| 活 SSE 心跳用可缩短常量 | `tests/test_host_heartbeat.py` | L-151 原文见 docs/lessons-archive.md | partial |
| 常驻进程优雅退出进判据 | `tests/test_cli_web.py` | L-154 原文见 docs/lessons-archive.md | partial |
| 新增 flag 后同步手工 Namespace | `tests/test_write_deny.py` | L-152 原文见 docs/lessons-archive.md | partial |
| E2E 串行 worker | `shell/playwright.config.ts` | L-157 原文见 docs/lessons-archive.md | partial |
| 判据禁止自指 | 变异测试 + 两轴复核 | 存活变异记录 | partial |
| 其余判断类规则 | 无 | — | prose-only |
