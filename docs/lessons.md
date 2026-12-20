# Lessons

教训的**收件箱与活跃区**。机制照 `universal-work-loop` 的 Learning Gate：每次里程碑收尾或 `code-review` 之后扫一遍证据，把可复用的信号写进这里；**AGENTS.md 只接收晋升后的压缩规则，且每次晋升必须同时删掉或压缩 AGENTS.md 里的一条旧内容（一进一出）**。

`Status`：`inbox`（待消化）| `active`（每次进入本项目工作都读）| `promoted`（已写进 AGENTS.md）| `rejected`。

**2026-12-12 消化**：收件箱 107 条合并为 12 条（L-181–L-192），原文整段移进 `docs/lessons-archive.md`；条目结构、15 条上限、`可执行` 必须带存在的执行器，都由 `scripts/check-lessons.py` 在归档前静态校验（见下「规则 ↔ 执行器表」）。

## Active Lessons

现在只有这五条会常驻；其余留在收件箱。

1. **词表类规格必须配「每个值都可达」的测试**。M1 的 `turn/end.stop_reason` 从成功路径倒推，漏了 `TOOL_CALLS`；`ABORTED` 写了却不可达，直到实现才暴露。
2. **写新 Requirement 时成对检查它跟已有 Requirement 是否互斥**。「每个非零退出都有 `error/*` 事件」与「重放不追加事件」各自正确、合起来不可满足，最后靠 ADR-0001 开一个显式例外收场。
3. **测试写下即绿就是危险信号**。M1 有约 24 个切片没有红。判据不是测试数量，是变异测试：两轮共 18 个变异、16 个被杀，存活的 `G` 与 `P` 各换回一条判据（`P` 证明当时没有任何 CLI 测试守 `LOG_WRITE_FAILED`）。
4. **接手前先核实时状态，不要相信上一段的叙事**。M1 期间 `git checkout --` 误回滚了未提交的改动，导致一次 `ImportError`。跑 `git status --short` 与 `git log --oneline -3` 再动手。
5. **文本文件绝不经 PowerShell 往返，读也要显式 `-Encoding UTF8`**。`Set-Content` 毁 UTF-8（真毁过一次测试文件），`Out-File -Encoding utf8` 带 BOM，`>` 产生 UTF-16LE；不带 `-Encoding UTF8` 的 `Get-Content` 连行数都会数错（见 L-013），还会把中文注释行与紧随其后的代码行粘成一行（见 L-022）。改文件用编辑工具；要读命令的 stderr 就 `2> 文件` 再读。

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

### L-183 变异先判语义等价；几何与布局判据只有 E2E 能杀

- Seen: 合并自 5 条（2026-12-11 – 2026-12-12）
- Status: inbox
- Class: 可执行
- Date: 2026-12-12
- LastSeen: 2026-12-12
- Context: 归并自 L-158 / L-168 / L-178 / L-179 / L-193（等价改法先证伪）；`shell-v2-process-groups` 变异 M13（dud）、M18（仅 E2E 杀）、M19（补 null 断言后杀）
- Observation: 改在不可观察层（收集子行但不渲染）的变异是 dud，不算存活；只追加列表里 `index` 与「源文本偏移」是恒等映射，换 key 不重挂载，也是 dud；`pl-1 → pl-3` 这类缩进/对齐/换行，jsdom 全绿而只有 Playwright 量 `getBoundingClientRect` 才变红；布局判据除尺寸区间还要一条相对位置断言。
- Evidence: 原文见 `docs/lessons-archive.md`；`docs/verification/shell-v2-process-groups-mutation.md` M13 / M18 / M19
- Executor: `shell/e2e/v2-groups.spec.ts`
- Next use: 下变异前先问「改动在哪一层被观察到」，答不上就换一条并记 dud；顺序挪动要可观察；几何/对齐走 E2E；同一处有两条独立守卫时改一条也是 dud——要各改一次（C-08：`enabled` 守卫与「0 是假值」各判一回）

### L-184 测试与验收环境要显式构造，不靠本机默认

- Seen: 合并自 11 条（2026-10-23 – 2026-12-13）
- Status: inbox
- Class: 判断
- Date: 2026-12-12
- LastSeen: 2026-12-14
- Context: 归并自 L-075 / L-079 / L-083 / L-101 / L-113 / L-139 / L-143 / L-144 / L-165 / L-171 / L-172 / L-176
- Observation: 判据会绿在「本机恰好没有那个环境变量」上；覆盖率读数会毁在 combine 前跑 report；小窗口压缩任务不先量固定开销就只测到溢出；「应拒绝启动」的用例没超时就会挂住；pty 缺控制终端（`tcgetpgrp == 0`）时 Ctrl-C 只是字节；`--session-dir` 不显式给，日志落回仓库根；手动 Playwright 前不重建 `dist`，测的是旧产物；**E2E 共享宿主的变更限流（120 次/60s）也是环境预算，新增用例先数 POST/DELETE；预算被主套件挤满时给新 spec 独立配置 + 独立端口（`playwright.p15.config.ts`），由门禁串行跑第二遍**。
- Evidence: 原文见 `docs/lessons-archive.md`；`scripts/gates.sh` 的每次新 basetemp、`scripts/coverage-report.sh`
- Reconfirmed: `docs/verification/shell-s5-accounting-mutation.md`、`docs/verification/shell-s6-session-mgmt-uat.md`、`docs/verification/shell-p15-notifications-mutation.md`、`docs/verification/shell-v5-permission-and-layout-mutation.md`（需要 `--allow-danger-full-access` 的 E2E 进独立配置，主配置 `testIgnore`）、`docs/verification/agent-team-budget-and-limits-real-endpoint.md`（**真实端点必须显式 `--proxy`**：harness 按 ADR-0006 不读环境 `HTTP(S)_PROXY`，不传就 120s `PROVIDER_TIMEOUT`，会被误读成端点故障）
- Why not executable: 依赖真实进程、pty、Playwright 与覆盖率工具链，静态脚本不能代跑这些环境。
- Next use: 判据开头显式构造环境（清真实变量、钉 `--workspace` / `--session-dir`、给子进程超时）；资源上限做成可注入常量再用确定性判据钉机制；门禁输出不要经 `head` / `tail` 截断

### L-185 真实端点与 UAT 的证据形态

- Seen: 合并自 7 条（2026-10-22 – 2026-12-11）
- Status: inbox
- Class: 判断
- Date: 2026-12-12
- LastSeen: 2026-12-14
- Context: 归并自 L-080 / L-117 / L-155 / L-161 / L-163 / L-167 / L-172
- Observation: mock 全绿抓不到「段数 / 每段输入数 / 端口时序 / 收尾缝隙 / 延迟到整段结束才发」这些形状；UAT 只写 PASS 没有退出码与产物等于未验证；写场次前要先核对 fixture 能否构造该顺序，不可构造就显式降级并指明由哪条单测覆盖正向；亚毫秒流式在 mock 里无法观察中间态；**Playwright 的 Chromium 恒报 `visible`/`focused`，「页面在后台」只能注入只读替身模拟；系统通知外观/锁屏/同 tag 替换不可读回，只能断言构造参数与权限状态，观感一律 PWF**。
- Evidence: 原文见 `docs/lessons-archive.md`；`docs/verification/e1-terminal-bench-adapter-uat.md`、`docs/verification/tool-args-streaming-uat.md`、`docs/verification/shell-p15-notifications-uat.md`
- Reconfirmed: `docs/verification/shell-p15-notifications-uat.md`
- Why not executable: 证据质量取决于真实端点与 UAT 场次，无法用静态检查判定。
- Next use: UAT 表分「原始证据（命令 + 退出码 + 产物路径）」与「判决」两栏，证据由独立代理产出并提交；真实端点场次至少覆盖「多段、每段多输入、连续操作」三种形状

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

### L-192 改动卫生：编辑走工具、回滚前看 status、删回落先改夹具

- Seen: 合并自 5 条（2026-10-17 – 2026-12-12）；2026-12-17 并入 `app-auto-update` 的 feed 过滤缺口
- Status: inbox
- Class: 可执行
- Date: 2026-12-12
- LastSeen: 2026-12-17
- Context: 归并自 L-078 / L-137 / L-152 / L-177 / L-180；`app-auto-update` feed 残留旧版本包（详见 Evidence）
- Observation: `old_string` 带尾随换行会把下一行粘上来；`git checkout --` 会连本轮未提交改动一起回滚；删回落/兼容分支前要先 grep 测试里对该分支的注入点，否则「实现删了、测试还绿」；新增可选 flag 后手工造的 `argparse.Namespace` 要同步补字段；删 DOM 节点不补 `queryByTestId(...)` 为 `null` 的断言，「改名保留」的回归只能靠人眼；带 React hook 的文件只能放 `components/`（`runtime` 禁 UI 框架，shell-gates 会红）；**产物目录会跨版本残留：feed/清单生成器必须只收当前版本（文件名含 `-${version}-`），否则 updater 会选到旧文件名并 404。**
- Evidence: 原文见 `docs/lessons-archive.md`；`docs/verification/shell-v2-process-groups-mutation.md` S1、`tests/test_write_deny.py`、`docs/verification/app-auto-update/linux-feed.txt`
- Executor: `shell/tests/components/SessionCanvas.test.tsx`、`desktop/test/build-feed.test.mjs`
- Next use: 退役节点在同 change 的组件测试里补 null 断言；删兼容分支先确认旧断言会红；回滚前先 `git status --short`；本地真跑多版本构建前先清产物目录，或让生成器按当前版本过滤并加一条残留旧包的测试
- Reconfirmed: `docs/verification/app-auto-update/linux-feed.txt`（产物目录残留 0.1.0 与 0.1.1，feed 两个都列、updater 选旧包 404）
### L-194 UAT 场次与运行环境都必须落在代理能力内，环境类场次提前分流

- Seen: 2 条（2026-12-12 `shell-v3-message-render`；2026-12-13 `shell-v4-workspaces`）
- Status: inbox
- Class: 可执行
- Date: 2026-12-12
- LastSeen: 2026-12-13
- Context: V3 的流式取样/媒体模拟/焦点环无法由代理复现；V4 的 hover/aria 改用计算样式后可量化，但 mock host `--fixture` 路径写错让零表单创建全 400
- Observation: 场次排队前先问「代理有没有同等的观察通道」——hover 用 `getComputedStyle`/`boundingBox`、可访问名用 `aria-label` 都能代跑；媒体模拟、亚秒取样、精确手势仍要人跑。**环境没预检比场次排错更贵**：host 的 `--fixture` 按 host cwd 解析，路径错时表现成产品 400，代理会把环境缺陷判成产品缺陷。
- Evidence: `docs/verification/shell-v3-message-render-uat.md` 的 U3.1/U5.2/U7.1 未判定行；`docs/verification/shell-v4-workspaces-uat.md`（D1/D2 复验与 fixture 修正记录）
- Executor: `shell/playwright.config.ts`
- Reconfirmed: `docs/verification/shell-v4-workspaces-uat.md`、`docs/verification/shell-v5-permission-and-layout-uat.md`（初判两项 FAIL 都是观察方式错：在无按钮的「未分组」组头找菜单、没展开收起的轮就找围栏卡——手册要写前置与展开动作；`docs/verification/shell-v6-visual-alignment-uat.md`（首轮 3 FAIL 均为独立代理实测抓到的实现缺陷——遮罩关闭回焦、chip 全名 title、嵌套子行 Esc 冒泡，修后各落组件/E2E 判据）
- Next use: propose 时给每个 UAT 场次标执行者；跑之前先自测一条「零表单新建」的 201，再开始计判决；手册把「先建分组 / 先展开本轮过程」写成可机械执行的步骤。

### L-196 折叠列表会让旧会话从 E2E 视野里消失，定位旧会话前必须先展开

- Seen: 1 条（2026-12-13，`shell-v4-workspaces`）
- Status: inbox
- Class: 可执行
- Date: 2026-12-13
- LastSeen: 2026-12-13
- Context: 侧栏「每组首屏 5 条 + 显示更多」上线后，沿用 fixture 的旧会话在「未分组」里被挤出首屏，s3/v1/v2 三条 E2E 同时等不到 `session-item-<id>`
- Observation: 只要列表有折叠语义，E2E 里「按 id 找旧条目」就不再是稳定前提；判据应把「展开到目标可见」写成可复用步骤。同理，主套件所有 spec 共用一个 host 时共享 `MUTATING_RATE_LIMIT=120/60s` 与 `MAX_SESSIONS=4` 两个环境预算：新增切换/提交类 E2E 会把变更窗口打满，现象是「创建会话 429 但没有任何活跃会话」；**自动恢复把 DELETE 关闭过的会话重新注册成活句柄**，收尾若把它从 active 集合去掉，现象变成「没有活会话却 429 TOO_MANY_SESSIONS」——此时都应挪进独立 host 配置（并让真实 resume 的会话留在收尾 DELETE 里），而不是调大上限。
- Evidence: `shell/e2e/reveal.ts`；`shell/playwright.p15.config.ts`、`shell/playwright.resume.config.ts`；`session-model-switch` 主套件 4 条 429；`shell-resume-on-open` 的 s2-workbench 收尾泄漏与 sessions.spec 429（`docs/verification/shell-resume-on-open-real-endpoint.md`）
- Executor: `shell/e2e/reveal.ts`、`scripts/shell-gates.sh`；Reconfirmed: `docs/verification/shell-resume-on-open-mutation.md`
- Next use: 新增任何首屏截断/折叠的列表后，同步给 E2E 加展开步骤；新增变更密集 E2E 默认进独立配置。

### L-197 取消/幂等类判据钉状态转移与记录数，不钉同一状态码

- Seen: 1 条（2026-12-20，`subagent-live-control` 全量门禁）
- Status: inbox
- Class: 可执行
- Date: 2026-12-20
- LastSeen: 2026-12-20
- Context: `POST /sessions/{id}/cancel` 的幂等判据先写成「连发两次都 202」；全量跑里第二次落在子会话已收尾之后，按三态口径合法地回了 `200 {"cancelled": false}`
- Observation: 取消只是置位同一个事件，子会话收尾在毫秒级完成，「两次都 202」依赖测试控制不了的时序；判据该钉「首答 202 + 子日志恰一条 `error/abort` 与 `session/end`」，第二个请求 202/200 都算合法——幂等的可观察事实是「不多写记录」，不是状态码相同。
- Evidence: `tests/test_cli_subagent.py::test_cancelling_a_running_child_aborts_only_that_child`（首版红在 `assert 200 == 202`）；同轮 `docs/verification/subagent-live-control-mutation.md`
- Executor: `tests/test_cli_subagent.py`
- Next use: 写「重复操作仍返回同一码」的判据前，先问该状态是否由另一条异步路径收尾；是就改钉记录数与状态转移，并在测试注释里写明两种码都合法的理由。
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
