# Loop Lessons 归档（2026-11-16 归并前）

本文件保存 2026-11-16 归并前的 29 条收件箱原文，供追溯；活跃规则与归并后的条目在 `docs/lessons.md`。

## 归并前的收件箱（原文）

条目格式：

```text
Date / Context / Observation / Evidence / Next use / Promotion candidate / Status
```

### L-001
- Date: 2026-10-15
- Context: M1 `tasks.md` 1.2「验证工具链可用」
- Observation: 把「0 个测试时 pytest 退出码 0」写成了任务，pytest 实际返回 5，任务不可能成立
- Evidence: 规格返工提交 `73069a6` 前后；tasks 1.2 措辞改写
- Next use: 写「验证类」任务时先跑一次真实命令拿退出码，再写判据
- Promotion candidate: AGENTS.md（已并入 Active 1 的同类）
- Status: merged into L-014

### L-002
- Date: 2026-10-15
- Context: 事件词表与停止原因的规格
- Observation: 从「成功跑完」倒推词表，漏掉「回合结束但会话继续」这一整类状态
- Evidence: 新增第五个值 `TOOL_CALLS`（提交 `73069a6`）
- Next use: M2 写工具事件词表时先穷举「回合结束 / 会话结束 / 失败」三态
- Promotion candidate: solution document（M2 design.md）
- Status: closed（M2 的 14.1 已把「每个取值都可达」做成判据）

### L-003
- Date: 2026-10-15
- Context: cli 规格的两条 Requirement
- Observation: 各自正确、合起来不可满足；`openspec validate --strict` 只查结构，查不出这种矛盾
- Evidence: ADR-0001 里 `error/replay` 只走 stderr 的显式例外
- Next use: 每写一条新 Requirement，列出它可能撞上哪条已有的，写进 design.md
- Promotion candidate: AGENTS.md（Active 2）
- Status: active

### L-004
- Date: 2026-10-16
- Context: 变异测试第 10、11 轮
- Observation: 变异必须改变**可观察行为**，否则是 dud mutant（`elif not x:` → `elif False:` 语义等价，41 个测试全绿）；重命名内部函数导致 5 个 collection error，属于无效变异
- Evidence: `docs/verification/m1-mutation.md` 的方法论注记
- Next use: 变异前先想「哪条断言会因此变红」，想不出就别做
- Promotion candidate: AGENTS.md 流程节（变异段）
- Status: promoted

### L-005
- Date: 2026-10-16
- Context: 第 11 轮变异 `P`
- Observation: 删掉 `_run` 的内核失败映射分支后仍 exit 1（KeyError 兜底），59 个测试全绿 —— 存活原因是**没有 CLI 黑盒测试覆盖 `LOG_WRITE_FAILED`**，而规格里它有两条 Scenario
- Evidence: `docs/verification/m1-mutation.md`；补测试提交 `1a7c912`（抽出 `exit_code_for`）
- Next use: 规格里每条失败路径 Scenario 都要能指到一条测试；指不到就是缺口。同族的两条已并进来：L-017（一条规则有多个输入维度时按维度逐个变异）、L-028（规格里写死的数值与边界）
- Promotion candidate: verifier/eval
- Status: inbox（家族头：L-005 失败路径 / L-017 维度 / L-028 数值与边界 / L-038 单位与边界。M6 的三条存活变异全在这一族里：窗口校验 `<= 0` 的「恰为 0」那一格、`session/end.turns` 的「减不减一都一样」、stdout 的 `purpose` 过滤「这个入口里从没发生过压缩」。见 `docs/verification/m6-chat-repl-mutation.md`）

### L-006
- Date: 2026-10-16
- Context: 手动黑盒跑 M1 CLI
- Observation: 两个缺陷 `code-review` 两个轴都没发现：带 UTF-8 BOM 的 fixture 读不了（`FIXTURE_INVALID: Unexpected UTF-8 BOM`）、日志不可写时的退出码路径无覆盖
- Evidence: 修提交 `6ad6256`；黑盒九发的结果记录
- Next use: 里程碑收尾除了自动门禁，手动跑一遍真实命令（含畸形输入）
- Promotion candidate: AGENTS.md 流程节
- Status: closed（AGENTS.md 流程节已把「人手验收」写成每个里程碑的固定完成判据，M4 的 `docs/verification/m4-real-provider-manual.md` 是它的产物）

### L-007
- Date: 2026-10-16
- Context: 子进程覆盖率记账
- Observation: seam ⑥ 的 CLI 测试跑在子进程里，默认不计覆盖率；要记账必须 `coverage run -p` + `COVERAGE_FILE` 指回仓库根 + 显式 `--rcfile`（测试的 `cwd` 是 tmp_path）
- Evidence: 提交 `0a9745e`；`cli/main.py` 36% → 96%
- Next use: 任何「黑盒 + 记账」需求直接照这套
- Promotion candidate: solution document
- Status: closed（AGENTS.md 命令段与覆盖率纪律段已把这套三步走写死，M2/M4 每轮门禁都在跑）

### L-008
- Date: 2026-10-16
- Context: 覆盖率门禁本身
- Observation: `coverage combine` 只认文件内容不认新旧，上一轮残留的 partial 会被混进这一轮，且**看不出来**（连跑两轮不 erase，第二轮仍报 96%）
- Evidence: 提交 `f0e063b`（AGENTS.md 加 `coverage erase` 为第 0 步）
- Next use: 任何「合并式」记账都先清场再测
- Promotion candidate: AGENTS.md（已并入覆盖率段）
- Status: active

### L-009
- Date: 2026-10-16
- Context: `uv add --dev ruff pytest-cov`
- Observation: uv 缓存（C:）与仓库（S:）跨文件系统，hardlink 建不了 → 退化成复制，一条命令跑了约 17 分钟
- Evidence: 实现会话的回报；缓存随后搬到 `S:\AppData\uv\cache`
- Next use: 跨盘项目设 `UV_LINK_MODE=copy` 或让缓存与仓库同盘
- Promotion candidate: 无需进 AGENTS.md（环境事实，非项目规则）
- Status: merged into L-012

### L-010
- Date: 2026-10-16
- Context: 提交粒度
- Observation: 「一个红绿循环一次提交」在实现中被打包成 4 个多任务提交，最狠的一个打包 14 个任务，出问题不好二分
- Evidence: `8320f1e`（tasks 7.1–9.4）
- Next use: 规则已收紧（AGENTS.md 流程节）：一个提交最多覆盖同一 seam 相邻 3 个 task
- Promotion candidate: AGENTS.md（已写）
- Status: promoted

### L-011
- Date: 2026-10-16
- Context: 规格与实现的偏差记录方式
- Observation: 简化不写 ADR 就会被后人当缺陷修掉；ADR 只在「难回退 + 无上下文会困惑 + 真实取舍」三条同时成立时才写
- Evidence: `docs/adr/0001`、`docs/adr/0002`
- Next use: 沿用 `domain-modeling` 的 ADR-FORMAT
- Promotion candidate: 已在 AGENTS.md 引用纪律
- Status: promoted

### L-012
- Date: 2026-10-17
- Context: 把 uv 缓存从 C: 搬到 S:
- Observation: 同盘时 uv 用 hardlink 把缓存文件接进 venv，**字节是共享的**；搬走缓存只回收「没有被任何 venv 引用」的那部分。实测搬走 5.338 GB 只让 C: 多出 0.4 GB，因为其中约 4.91 GB 与三个 uv 建的 venv 共享（`.unsloth` 4.11 / hermes-agent 0.61 / uv tools 0.19）
- Evidence: `fsutil hardlink list …\cryptography\hazmat\bindings\_rust.pyd` 列出三个 venv 路径；robocopy 日志 `5.338 g copied / 0 failed`；三个 `pyvenv.cfg` 都写着 `uv = 0.12.5`
- Next use: 估算「搬缓存能腾出多少」之前先数谁在共享它；跨盘搬缓存会让总占用上升
- Promotion candidate: 无需进 AGENTS.md（环境事实，非项目规则）
- Status: closed（环境事实已处置：缓存在 S: 与仓库同盘，本项目不再涉及）

### L-013
- Date: 2026-10-17
- Context: 复核「AGENTS.md 压缩了多少」
- Observation: PowerShell 5.1 的 `Get-Content` 不带 `-Encoding UTF8` 时按 ANSI 解码 UTF-8 中文，**行数会数错、控制台全是乱码**：同一份文件报 99 个 LF / 8062 字符，真实是 138 行 / 6892 字符。我据此向用户报了「135 → 100 行」的错误结论
- Evidence: `Get-Content -Raw` 99 LF vs `Get-Content -Raw -Encoding UTF8` 138 LF；`git cat-file -s` 11,815 B；`git diff --stat 8298373 060c067 -- AGENTS.md` = +27 / −19
- Next use: 行数与字数统计一律 `-Encoding UTF8`，或用 `git cat-file -s` 的字节数；跨工具核对以 git 与文件读取工具为准
- Promotion candidate: 已并入 Active Lessons 第 5 条
- Status: active

### L-014
- Date: 2026-10-17
- Context: 复核 AGENTS.md 命令段
- Observation: 我写进 AGENTS.md 的判据「`ruff format --diff` 空输出 = 干净」是凭印象写的。实测干净时它**退出码 0 且往 stderr 打 `27 files already formatted`**，不是空输出。同一文件里还抓到过一处过时的「全量测试 9 秒」
- Evidence: `uv run ruff format --diff src tests` → exit 0 + stderr「27 files already formatted」
- Next use: 写进 AGENTS.md 的每一条判据都要当场跑一次并记下真实输出；判据优先写成「退出码」而不是「输出长什么样」
- Promotion candidate: 无需进 AGENTS.md（判据本身已改对）
- Status: closed（2026-10-20 M5 开工前消化：AGENTS.md 命令段的判据已按实测写死成「退出码」，M4 之后每轮门禁都在跑，没有待办）

### L-015
- Date: 2026-10-17
- Context: 决定坏味道账本与 ADR 编号规则
- Observation: 技能已有官方格式时我另立规矩：发明了「ADR 一个里程碑一份」「命名 `NNNN-<milestone>-<slug>.md`」「允许原地更新」，被用户纠正。`ADR-FORMAT.md` 里只有：顺序编号 `NNNN-slug.md`、编号扫现有最大号 +1、目录用到时才建、正文 1–3 句、三条判据同时成立才写、可选 `Status` 与 `superseded by ADR-NNNN`
- Evidence: `C:\Users\vincento\.agents\skills\domain-modeling\ADR-FORMAT.md` 第 3、5、15、21、27、29-37 行
- Next use: 用任何技能之前先读它的 SKILL/FORMAT 文件并按官方规则写；要偏离就在 ADR 里写明偏离与理由，不要在 AGENTS.md 里另立一套
- Promotion candidate: AGENTS.md 引用纪律已改为「照 ADR-FORMAT」；教训本身留本文件
- Status: closed（AGENTS.md 引用纪律已写死照 ADR-FORMAT；M4 的 ADR-0006 按它写）

### L-016
- Date: 2026-10-17
- Context: M2 收尾变异轮（tasks 15.1）
- Observation: 三种「看起来在变异」其实全绿的改法，都不是变异：① 删掉 `path_key` 里的 `os.path.normcase` —— 本机 `os.path.realpath` 走 `GetFinalPathNameByHandleW`，已经把**存在**的路径折叠成磁盘上的大小写，语义等价；② 把围栏的档位段与边界段互换 —— 两段各自带互斥的 `context.sandbox` 前置条件，不可能同时命中，顺序不可观察；③ 把 `judge_fence` 调用挪到参数校验之前、但 `DENIED` 的返回留在原位 —— 可观察顺序没变
- Evidence: `docs/verification/m2-file-tools-and-fences-mutation.md` 的 dud 一节（G / I / J′ 三行）；①的大小写实测记在同文档
- Next use: 做「顺序类」变异之前先确认那两段可能同时命中；否则先把前置条件一起去掉（那是另一条变异，本轮的 H）
- Promotion candidate: 无需进 AGENTS.md（L-004 已晋升的那句「变异必须改变可观察行为」已覆盖原则）
- Status: merged into L-004

### L-017
- Date: 2026-10-17
- Context: M2 收尾变异轮，`reads_from_records` 连中两条存活（M、N）
- Observation: 同一个函数被改坏两次都全绿：「后来的成功读不覆盖先前的」与「一次 `write` 也算读过」。当时的判据只有「读过 / 没读过」两个端点，没有「读的顺序」和「什么算读过」这两个维度。补完两条后端点从 2 个变 4 个
- Evidence: 存活与补测记录 `a146f8c`；变异下的红：`assert ['OK', 'OK', ... 'STALE_EDIT'] == ['OK', 'OK', 'OK', 'OK']`、`assert ['OK', 'STALE_EDIT'] == ['OK', 'WRITE_WITHOUT_READ']`
- Next use: 一条规则有多个输入维度时，变异按维度逐个做；同一函数连续两条存活就是「只测了端点」的信号
- Promotion candidate: AGENTS.md 流程节的变异段（若要晋升就与「一次只改一处」那句合并，不新增句子）
- Status: merged into L-005（2026-10-20 M5 开工前消化：同一件事——规格里的事实要有判据钉住，这条是它的「输入维度」版）

### L-018
- Date: 2026-10-17
- Context: M2 13.7 的真实 tty approval smoke
- Observation: 本机 `subprocess.DEVNULL` 的 stdin 是 NUL 设备，`isatty()` 报 **True**，所以「没有人类可问」不能用 DEVNULL 表达，EOF 才是 `UNAVAILABLE` 的判据。ConPTY 路线在本机 `UpdateProcThreadAttribute` 恒返回 87；可用的路线是 `CREATE_NEW_CONSOLE` + `AttachConsole(child pid)` + `CONIN$` + `WriteConsoleInputW` 投 KEY_EVENT
- Evidence: `docs/verification/m2-file-tools-and-fences-approval-smoke.md` 与同目录 `-approval-smoke-harness.py`（`y` → 0、`n` → 3）；13.3 第一次红的记录
- Next use: M3 要真实 tty 的黑盒（Ctrl-C、交互式 approval）直接复用那份 harness，别再试 ConPTY
- Promotion candidate: 无需进 AGENTS.md（环境事实，非项目规则）
- Status: closed（M3 裁决 Windows 真实 Ctrl-C 黑盒不在该 change 范围，缺口记进 `docs/verification/m3-bash-concurrency-timeout-manual.md`；harness 本身仍可用）

### L-019
- Date: 2026-10-17
- Context: M2 变异轮里补测试
- Observation: 编辑工具的两个坑各咬过一次：把 `async def test_...:` 整行（含结尾换行）当 `old_string` 会把下一行粘到 def 行上、语法当场坏掉；`git checkout -- <file>` 之后直接 edit 会报「file changed since it was read」，必须先重读那一小段
- Evidence: 本轮 `tests/test_tool_registry.py` 的 def 行被粘坏过一次；`dispatch.py` / `fences.py` / `file_tools.py` 各撞过一次「file changed since it was read」；M3 变异轮每次 `git checkout --` 之后重读，三次先 edit 后报错
- Next use: 锚点选正文里唯一的两行组合，不选 def 行；每次 `git checkout --` 之后先 read 再 edit
- Promotion candidate: 无需进 AGENTS.md（工具用法，不是项目规则）
- Status: inbox（家族头：L-019 重读与 def 行 / L-044 追加锚点。M6 又踩两次：一次 `ruff format` 之后 edit 报「file changed since it was read」，一次把 `old_string` 与 `new_string` 写反、报「old_string was not found」。2026-10-24 又踩一次反向错误，并补上这一族的新格：**改源文件的脚手架一律按字节读写**——变异轮用 `read_text` / `write_text` 改 `src/mini_harness/cli/main.py`，Windows 的文本模式把 LF 换成 CRLF，还原检查当场报「还原失败」，工作树里那一整份文件的行尾都被改（`git diff` 只剩 CRLF 警告、内容一行没动）；改成 `read_bytes` / `write_bytes` 并在还原后比对字节才干净）

### L-020
- Date: 2026-10-17
- Context: M2 12.3「不写 `tool/cancelled` / `model/retry`」
- Observation: 往 `closing_events` 里塞 `tool/cancelled` 并不会写出那个类型——`EventLog.append` 把词表外的类型塌成 `error/internal` 并在 payload 里记 `unrecognized_type`。只断言「日志里没有那个类型」会绿在错误的原因上
- Evidence: tasks 12.3 的变异记录；`docs/verification/m2-file-tools-and-fences-mutation.md` 方法论注 3
- Next use: 断言「某事件类型不该出现」时同时断言 `payload["unrecognized_type"]` 里没有那个词
- Promotion candidate: 无需进 AGENTS.md（本仓 `EventLog` 的具体行为，规格与测试已自证）
- Status: closed（`EventLog` 的词表外塌缩有判据钉着，M4 的 `model/retry` 进词表时也复用了同一条断言形状）

### L-021
- Date: 2026-10-18
- Context: 写 M1–M2 的 CLI 手测清单（`docs/verification/m1-m2-manual-smoke.md`）
- Observation: 手测脚手架有三条硬要求，缺一条就得到假结果：① **每个场景一个干净工作区**——上一轮把 `TODO: one` 改成 `DONE: one`，下一轮的 `old_string` 就变成 `EDIT_TARGET_NOT_FOUND`，看起来像 CAS 坏了；② **带工具调用的 fixture 必须有收尾回合**——只有一条 `finish_reason: tool_calls` 的条目会让下一跳 `generate` 撞上 `PROVIDER_EXHAUSTED`，本该 0 的场景报 1；③ **判据写成「退出码 + 日志里的词」两列并当场对照**，只写「应该成功」的清单会在第一次跑时就分不清是谁的错
- Evidence: 同一份脚手架三次返工：共用工作区时 `stale-edit` 报 `EDIT_TARGET_NOT_FOUND, EDIT_TARGET_NOT_FOUND`；缺收尾回合时 `io-failure` 报 exit 1；修完 11 个场景 `mismatches=0`
- Next use: M3 的手测清单直接沿用这份的形状（场景表 + 一键脚本 + `mismatches=0`），别新写一套
- Promotion candidate: 无需进 AGENTS.md（写验证文档的做法，细节已在 `docs/verification/`）
- Status: closed（2026-10-20 M5 开工前消化：那三条已在 `docs/verification/m1-m2-manual-smoke.md` 与 M8 的 `-manual.md` 里成型，M5 的 8.1 直接照现有形状写，不需要这条常驻）

### L-022
- Date: 2026-10-18
- Context: 从 markdown 里抠出代码块逐字执行，用来证明文档里的脚本真能跑
- Observation: 不带 `-Encoding utf8` 的 `Get-Content` 按本机 ANSI 代码页解码 UTF-8 中文，**行尾字节会被并入前一个多字节字符**——中文注释行与紧随其后的代码行粘成一行，脚本当场语法错误。症状看起来像「文档里的脚本是坏的」，实际是读取端的解码问题
- Evidence: 第一次抽取报「位置 行:13 字符:1 意外的标记 `}`」；加 `-Encoding utf8` 后同一份脚本 11 个场景全对
- Next use: 任何「读文件内容再执行/计数」的 PowerShell 都显式 `-Encoding utf8`（Active 5 的加强版：不只是行数数错，还会粘行）
- Promotion candidate: 已并入 Active 5 的证据，不占 AGENTS.md 额度
- Status: merged into Active 5

### M2 收尾轮的消化记录（2026-10-17，tasks 15.2）

收新条目之前先消化：L-001 并入 L-014（同一件事——判据要当场跑一次并记下真实输出）、L-009 并入 L-012（同一件事——uv 缓存与跨盘）、L-002 关闭（M2 的 14.1 已经把「词表每个取值都可达」做成判据）。收件箱从 9 条变成 6 条旧 + 5 条新 = 11 条，仍在 15 条以内。

**AGENTS.md 本轮不晋升**：M2 的可复用信号要么已被 Active Lessons 覆盖（第 3 条「测试写下即绿就是危险信号」、第 4 条「接手前先核实时状态」），要么是环境事实或工具用法（L-018 / L-019 / L-020），没有值得占 AGENTS.md 额度的一句话新规则。

### L-023
- Date: 2026-10-18
- Context: M4 收尾变异轮 E2（`except httpx.HTTPError` → `except httpx.ConnectError`）
- Observation: 变异存活。补的第一条判据用 `ConnectError` 也杀不死它——**最常见的失败恰好还在收窄后的捕获里**；真正杀死它的是同族里不显眼的 `ReadError`。同一时刻规格里 `PROVIDER_TRANSPORT` 有 Scenario，却没有任何判据经过那条捕获（覆盖率印证：`openai_compat.py` 的 85–86 行未覆盖）
- Evidence: `docs/verification/m4-real-provider-mutation.md` 的 E2 行与「存活的那一条」节；补测提交 `e1e951a`；`openai_compat.py` 87% → 89%
- Next use: 任何 `except <基类>` 的代码，判据至少覆盖族里两个成员，其中一个不是最显眼的那个
- Promotion candidate: AGENTS.md 流程节的变异段（本轮晋升，一进一出换掉「做法与判据见 `docs/verification/` 下的记录」）
- Status: promoted

### L-024
- Date: 2026-10-18
- Context: M4 6.x，CLI 子进程打本地 `http://127.0.0.1:8300/v1`
- Observation: httpx 默认 `trust_env=True` 会解析本机 `NO_PROXY=localhost,127.0.0.1,::1,[::1]` 并抛 `httpx.InvalidURL: Invalid port: ':1]'`；它不是 `httpx.HTTPError` 的子类，于是绕过适配器对传输层失败的捕获，直接给用户一个未捕获 traceback（违反不变量 B 与 F）。症状是「端点明明活着，请求却炸在客户端构造时」，第一反应会去查端点
- Evidence: `.tmp/dbg_proxy.py` 三情形实测（默认 → InvalidURL；`trust_env=False` → 正常；删掉 `NO_PROXY` → 正常）；provider delta 新增「适配器不继承代理环境变量」；ADR-0006 第 2 条记代价
- Next use: 接任何第三方网络库先问「它默认读哪些环境变量与配置文件」，并把「哪些异常类不在你的捕获族里」当成捕获契约的一部分检查
- Promotion candidate: 无需进 AGENTS.md（已由 ADR-0006 与那条 Requirement 承载）
- Status: closed（2026-10-20 M5 开工前消化：`trust_env` 那条已由 ADR-0006 与「适配器不继承代理环境变量」承载；M5 只改这个适配器的失败分类，不接新库）

### L-025
- Date: 2026-10-18
- Context: M4 7.1 / 7.2 两个端点跑同一条任务
- Observation: 同一条 prompt、同一份工作区形状：8300 五个回合、多一次没必要的 `glob`、四个 `tool_calls` 回合 `content` 全空；`deepseek-chat` 三个回合、会叙述、把每条的 `TODO ` 前缀去掉了还在末回合自己说明这处偏离。而日志形状、工具派发、退出码、一轮两个调用完全一致——**差异全在模型行为层，harness 层没有一处 provider 分支**。且「有没有照吩咐做」这一层 harness 看不见：日志只记录它做了什么
- Evidence: `docs/verification/m4-real-provider-manual.md` 的差异表与两个 session id
- Next use: M5 之后的人手验收记录固定分两栏：harness 层（必须一致，出现差异就是缺陷）与模型层（允许不同，只观察不修）
- Promotion candidate: AGENTS.md 完成判据那句（本轮不晋升，先看 M3 的验收是否也需要这个分栏）
- Status: closed（2026-10-22 `fix-compaction-and-context-overflow` 收尾消化已关闭：两栏记录——harness 层必须一致、模型层只观察——已在三份 manual 成型，真实那一半由 agent 跑完并已成为完成判据，不再是「等人跑」的那一半。Status 行当时没跟着改，2026-10-24 补齐）

### L-026
- Date: 2026-10-18
- Context: 用 PowerShell 把 DeepSeek 会话日志摘要成逐回合表
- Observation: `switch ($_.type)` 的分支里 `$_` 换成了 switch 的主语（那个类型字符串），于是 `$_.payload` 与 `$_.seq` 全空，输出 13 行全空白——症状与「日志里没有内容」完全同形，差点误报成产品缺陷
- Evidence: 第一次摘要 13 行全空；改成 `foreach ($r in $recs) { $p = $r.payload; switch ($r.type) { … } }` 后同一份日志 13 行全对
- Next use: 在 `switch` 里访问原对象一律先赋给命名变量；与 Active 5 同族——读取端把真相弄错，不是被读的东西坏了
- Promotion candidate: 无需进 AGENTS.md（工具用法，不是项目规则）
- Status: merged into Active 5（2026-10-20 M5 开工前消化：与 L-022 同法并入，Active 5 已写「读也要显式 `-Encoding UTF8`」）

### M4 收尾轮的消化记录（2026-10-18，tasks 8.3）

先消化再收新条目：关闭 L-006（人手验收已是 AGENTS.md 的固定完成判据）、L-007（覆盖率三步走已写死在命令段）、L-012（环境事实已处置）、L-015（引用纪律已写死照 ADR-FORMAT）、L-020（`EventLog` 词表外塌缩有判据自证）；合并 L-016 → L-004、L-022 → Active 5。收件箱从 13 条降到 6 条（L-005 / L-014 / L-017 / L-018 / L-019 / L-021），收进 L-023 至 L-026 后是 10 条，仍在 15 条以内。

**AGENTS.md 本轮晋升一条**：L-023 的「捕获一整个异常类族的代码，判据要用族里不显眼的那个成员」进流程节的变异段；换掉的那条是变异段末尾的「做法与判据见 `docs/verification/` 下的记录」（同一句里已经写了记录去哪儿）。另有一处**事实修正**不算晋升：技术选型段的密钥那句改成「只走环境变量（默认 `DEEPSEEK_API_KEY`，`--api-key-env` 指定变量名）」——`--api-key-env` 是 M4 新加的 CLI 参数。

### L-027
- Date: 2026-10-19
- Context: M3 收尾变异轮 X1（`except OSError` 排在 `except TimeoutError` 之前）
- Observation: 定向跑 `tests/test_bash_tool.py tests/test_turn_cancel.py` 15 条全绿，看着像存活；跑全量才红。原因是 `bash` 自己把超时塌成结果词，dispatch 那条捕获只有 seam ② 的桩判据（`test_vocabulary_reachability.py`）经过——**判据在另一个 seam 上，定向跑看不见它**
- Evidence: `docs/verification/m3-bash-concurrency-timeout-mutation.md` 的「工具坑」一节；X1 行（全量杀 2 条）
- Next use: 变异一律跑全量；定向跑只用来定位哪条红。AGENTS.md 变异段本来就写着「跑全量测试」，这条是执行纪律，不是新规则
- Promotion candidate: 无需晋升（AGENTS.md 已写「跑全量测试」，本轮是没照自己写的做）
- Status: rejected（2026-10-20 M8 收尾消化：AGENTS.md 变异段本来就写着，M8 八条变异全部跑全量，没有新规则）

### L-028
- Date: 2026-10-19
- Context: M3 变异轮 T1（`DEFAULT_TIMEOUT_SECONDS = 30` → 45）与 O1（`<=` → `<`）
- Observation: 两条存活，形状不同但同源：规格里写死的**数值**没有判据钉着。T1 是默认值（上限有 `timeout_seconds: 601` 钉，默认值没人钉）；O1 是边界（已有判据只判「超限会被截」，等于上限被截它抓不到）。补完两条后端点从 2 个变 4 个：等于上限、多一字节、默认值、省略入参时实际拿到的值
- Evidence: 变异下的红：`assert 45 == 30`、`assert 16401 == 16384`（16384 + 17 字节的标记）；补测提交 `e4b03ea`
- Next use: 规格里出现数值（默认值、上限、超时、预算）就问一句「哪条判据会因为改这个数而红」；指不到就是缺口。与 L-017 同族：一条规则有多个输入维度时按维度逐个变异
- Promotion candidate: 与 L-005 同族（「规格里每条失败路径 Scenario 都要能指到一条测试」的数值版）；本轮不占 AGENTS.md 额度
- Status: merged into L-005（2026-10-20 M5 开工前消化：同一件事的「数值与边界」版。M5 的触发线 54272、尾部保留 16%、8192 预留都是规格里写死的数值，判据照 L-005 这一族写）

### L-029
- Date: 2026-10-19
- Context: M3 变异轮 P1（Windows 的 `taskkill /T /F /PID` → `process.kill()`）
- Observation: 超时那半边红（后代继续往工作区写），取消那半边是**挂住**：后代握着 stdout/stderr 的管道句柄，`await process.wait()` 永不返回，整条 session 卡在执行段里，全量跑不结束。「取消塌成结果词」隐含一个前提——**执行段一定会返回**，而返回取决于管道句柄全部关闭，不只取决于那个进程死没死
- Evidence: `docs/verification/m3-bash-concurrency-timeout-mutation.md` 的 P1 行与「P1 的附带事实」一节；两次全量跑被手动终止
- Next use: 任何 `asyncio` 子进程 + PIPE 的代码，收尾都要问「谁还握着这两个管道」；只杀父进程不等于执行段会返回
- Promotion candidate: 无需进 AGENTS.md（本仓 `bash` 工具与 asyncio 的具体行为，已由 ADR-0009 与那两条判据承载）
- Status: closed（2026-10-20 M5 开工前消化：已由 ADR-0009 与两条判据承载；「谁还握着管道」到 M10 补协作式取消时再查那份 ADR，不常驻收件箱）

### L-030
- Date: 2026-10-19
- Context: M3 6.4 往 `tests/test_cli_run.py` 插新测试
- Observation: 把新函数插在 `@pytest.mark.skipif(...)` 与它装饰的 `def` 之间，装饰器就挂到了新测试上：Linux-only 的 SIGINT 黑盒失去 skip、新写的 Windows 判据反而被 skip。两边都表现为「跑过了」——一条 deselected、一条 skipped，全量仍然绿
- Evidence: `-rs` 的 skip 摘要指向 `tests\test_cli_run.py:307`（新测试的 def 行）；修法是装饰器紧贴它装饰的那个 `def`
- Next use: 在带装饰器的测试之间插函数，锚点选装饰器**之前**那两行；新加 skip 类测试后跑一次 `-rs` 看 skip 落在谁身上
- Promotion candidate: 无需进 AGENTS.md（工具用法，不是项目规则）
- Status: rejected（2026-10-20 M8 收尾消化：本轮往 `tests/test_cli_run.py` 插两条 seam ⑥ 测试时照这条锚点纪律做了，没有新信号）

### M3 收尾轮的消化记录（2026-10-19，tasks 9.2）

先消化再收新条目：关闭 L-018（M3 裁决 Windows 真实 Ctrl-C 黑盒不在本 change 范围，缺口记进 `docs/verification/m3-bash-concurrency-timeout-manual.md`；那份 ConPTY 之外的 harness 仍然可用，但「M3 要用它」这条 next use 作废）；L-019 补一条同型证据（本轮 `git checkout --` 之后 edit 又报「file changed since it was read」三次，先 read 再 edit 才成）；L-005 与 L-017 保持收件箱，L-028 是它们的数值/边界版同族证据。

**AGENTS.md 本轮不晋升**：本轮最值钱的三条信号里，「变异必须跑全量」AGENTS.md 变异段本来就写着（L-027 是执行纪律，不是新规则）；「规格里的数值要有判据钉住」与 L-005 / L-017 同族，晋升要占一进一出的额度而额度现在没有空闲；「dud 判定」的 `started` 链那条（`_append_all` 是同步函数，所以「等前一个开始」不可观察）已被 L-004 晋升的那句「变异必须改变可观察行为」覆盖。

收件箱：12 条（L-005 / L-014 / L-017 / L-019 / L-021 / L-024 / L-025 / L-026 / L-027 / L-028 / L-029 / L-030），仍在 15 条以内。

### L-031
- Date: 2026-10-20
- Context: M8 tasks 2.1 → 5.5（`test_every_tool_outcome_is_reachable` 从词表加值那一刻起就红，要等 seam ① 的取消批次与 seam ④ 的折叠都落地才可能绿）
- Observation: 词表守卫判据的红是**结构性**的，不是实现写错了。硬按「一次一个红绿循环」走就会逼出一个假绿（先给 seam ② 造一个假生产者）。裁决是让它红着穿过四个任务组，代价是每个中间提交都必须自己说清楚：哪条判据红着、哪个 task 让它绿
- Evidence: `openspec/changes/m8-runtime-semantics-alignment/design.md` 的 D6 与 Migration Plan 第 5 步；提交 `ff0937a` / `7953165` / `39eed49` 的信息里各有一段写明这条红；5.5 的提交 `7336791` 让它转绿
- Next use: 守卫判据预计要跨任务组才转绿时，先把它写成裁决记进 design，再在每个中间提交的信息里复述「哪条红 / 谁让它绿」；不要为了门禁当场造一个假生产者
- Promotion candidate: 与 Active Lesson 1 同族（词表可达性）；本轮不占 AGENTS.md 额度
- Status: closed（2026-10-21 M5 收尾轮的消化记录已关闭它——它的预测兑现了：词表守卫确实红着穿过 1 到 5 组，每个中间提交都写明了谁让它绿。Status 行当时没跟着改，2026-10-24 补齐）

### L-032
- Date: 2026-10-20
- Context: M8 变异轮 D（`fold()` 的 `pending` 从局部列表换成模块级 `_PENDING`，折叠结束不清）
- Observation: 全量 **232 passed / 0 failed**——「同一份日志折叠两次逐字段相等」这条判据抓不到进程内残留。原因是它只喂一份输入，而那份输入里未配对的调用后面还跟着一条会产出消息的事件，折叠在中途就把 pending 冲掉并 `clear()`：**残留唯一显形的路径（只能靠收尾清掉的那条）没有被喂进去**
- Evidence: `docs/verification/m8-runtime-semantics-alignment-mutation.md` 的 D 一节；补法是把同一条判据改成判两份形状（`_half_log_events()` 与 `[:-1]`），变异下 `assert ['tool','assistant'] == ['assistant','tool','assistant']`
- Next use: 判「无状态 / 确定性」时至少两份输入：状态在中途被清掉的那份，和只能靠收尾清掉的那份
- Promotion candidate: 测试设计规则，与 Active Lesson 3（写下即绿就是危险信号）同族；本轮不占额度
- Status: closed（2026-10-21 M5 收尾轮的消化记录已关闭它：4.7 的确定性判据确实喂了两份输入，代码就是它的形状。Status 行当时没跟着改，2026-10-24 补齐）

### L-033
- Date: 2026-10-20
- Context: M8 变异轮 G（内核替未配对的 `tool/call` 在日志里编一条 `tool/result(TOOL_OUTCOME_UNKNOWN)`）
- Observation: 施加变异前先补判据，因为这条约束在旧判据集里**没有可观察落点**：run 正常跑完的批次里不存在未配对的调用（取消路径下未派发的有配对结果，围栏与写日志失败的路径下 `tool/call` 根本没写），唯一在 run 里留下未配对调用的形状是执行段逃出来的异常，而既有判据只判它不被改名成 `TOOL_CANCELLED`。证据是变异下全量跑到第 208 条才红、**前 207 条全绿**
- Evidence: `docs/verification/m8-runtime-semantics-alignment-mutation.md` 的 G 一节；新判据 `test_an_escaped_exception_leaves_the_call_unpaired_and_fold_closes_it`（seam ①）
- Next use: 写「MUST NOT 产生 X」这类否定式约束时先问「哪个 run 形状会让它被违反」；指不到就把判据写在读方（折叠 / replay）而不是内核，或者补一个能跑出那个形状的场景
- Promotion candidate: 与 Active Lesson 1 / 3 同族（可达性、写下即绿）；本轮不占额度
- Status: closed（2026-10-21 M5 收尾轮的消化记录已关闭它：M5 的三条否定式约束都先找到了能违反它的 run 形状。Status 行当时没跟着改，2026-10-24 补齐）

### L-034
- Date: 2026-10-20
- Context: M8 tasks 6.1 写 seam ⑥ 的硬杀判据
- Observation: 硬杀判据有三条形状约束，缺一条就会变成不可靠或留孤儿：杀点**由日志定位**（轮询到那条挂着的调用的 `tool/call` 落盘才杀，它出现时命令一定在跑），断言**只挑与杀点无关的性质**（每行独立可解析、文件以换行结尾、落了的记录字段齐全），挂着的命令**自己会在有限时间后结束**（`for _ in range(100): time.sleep(0.1)`），否则硬杀之后它是永远不回的孤儿
- Evidence: `tests/test_cli_run.py` 的 `_hard_kill_a_run()`；变异 F（结果回到批次末缓冲）正是被这条判据杀死
- Next use: M15（OS 级拦截）与任何要判「进程被硬杀之后日志什么形状」的判据都照这三条写
- Promotion candidate: 无需进 AGENTS.md（判据写法，不是项目规则）
- Status: closed（2026-10-20 M5 开工前消化：那三条形状约束已在 `tests/test_cli_run.py` 的 `_hard_kill_a_run()` 里成型，M15 直接照代码写，不需要这条常驻）

### L-035
- Date: 2026-10-20
- Context: M8 tasks 7.2 跑 `openspec validate --all --strict`
- Observation: `uv run openspec ...` 报 `error: Failed to spawn: openspec` / `Caused by: program not found`——`openspec` 是全局 CLI，不在本项目的 uv 依赖里。AGENTS.md 的命令块只列了四道门禁（都走 `uv run`），OpenSpec 那几条命令要直接跑全局命令
- Evidence: 本轮 tasks 7.2 的记录；`openspec validate --all --strict` 直接跑是 `Totals: 9 passed, 0 failed (9 items)`
- Next use: OpenSpec 系列命令不加 `uv run` 前缀
- Promotion candidate: 无需进 AGENTS.md（工具用法）
- Status: closed（2026-10-20 M5 开工前消化：M8 之后每轮都直接跑全局 `openspec`，M5 的 propose 轮再次确认没有再踩；AGENTS.md 命令段只列四道门禁，不占额度）

### M8 收尾轮的消化记录（2026-10-20，tasks 8.3）

先消化再收：L-027 关闭为 `rejected`（AGENTS.md 变异段本来就写着「跑全量测试」，本轮变异八条全部跑全量，没有新规则）；L-030 关闭为 `rejected`（在带装饰器的测试之间插函数的锚点纪律，本轮新增两条 seam ⑥ 测试时照做了，没有新信号）。L-028 与 L-005 / L-017 同族保持收件箱；本轮 L-032 与 L-033 是它们在读方与否定式约束上的同族证据。

**AGENTS.md 本轮不晋升**：一进一出的额度没有空闲，而本轮三条最值钱的信号里，「守卫判据可以红着穿过中间任务」与 Active Lesson 1 同族、「确定性判据要判到清理的那条路径」与 Active Lesson 3 同族、「否定式约束要先找到能违反它的 run 形状」是 L-005 那条已晋升规则的镜像面——三条都不够新到值得挤掉现有五条里的任何一条。

收件箱：15 条（L-005 / L-014 / L-017 / L-019 / L-021 / L-024 / L-025 / L-026 / L-028 / L-029 / L-031 / L-032 / L-033 / L-034 / L-035），到 15 条上限；下一个 change 收尾先消化再收。本轮关闭两条：L-027、L-030。

### M5 开工前的收件箱消化（2026-10-21，apply 之前）

收件箱 15 条已到上限，按收敛纪律先消化再收。本轮不是里程碑收尾：只消化，不收新条目。

**合并三条**：L-017 与 L-028 并入 L-005——同一件事的三个面（失败路径 / 输入维度 / 数值与边界），L-005 做家族头；L-026 并入 Active Lesson 5（与 L-022 同法）。

**关闭六条**（已被代码、规格或 ADR 自证）：L-014（AGENTS.md 命令段的判据已按实测写成退出码）、L-021（手测脚手架的三条形状已在 `docs/verification/` 成型）、L-024（ADR-0006 与「适配器不继承代理环境变量」承载）、L-029（ADR-0009 与两条判据承载，M10 补协作式取消时再查）、L-034（`tests/test_cli_run.py` 的 `_hard_kill_a_run()` 就是它的代码形状）、L-035（全局 `openspec` 已成习惯，M5 的 propose 轮确认）。

**AGENTS.md 本轮不晋升（NO-PROMOTION）**：一进一出的额度没有空闲，而本轮没有新信号。L-025 的「人手验收记录分 harness 层与模型层两栏」要等 M5 的 8.1 真跑过一次真实模型再决定——凭 M4 一次观察就晋升，正是 Active Lesson 3 警告的那种「写下即绿」。

留存的 6 条对 M5 直接有用，实现时照它们做：

- **L-005（家族头）**：触发线 54272、尾部保留 16%、`reserve` 8192、`--window` 默认 128000 都是规格里写死的数值，每条都要指到一条「改这个数就红」的判据。
- **L-019**：变异轮每次 `git checkout --` 之后先 read 再 edit。
- **L-025**：8.1 的验收记录分两栏（harness 层必须一致，模型层只观察不修）。
- **L-031**：1.1 的词表守卫判据预计红着穿过 1 到 5 组（`CONTEXT_WINDOW_EXCEEDED` 要等 5.5 才可达），每个中间提交写明哪条红、谁让它绿。
- **L-032**：4.7 的确定性判据至少喂两份输入，其中一份的遮蔽只能靠收尾那条记录清掉。
- **L-033**：M5 有一批否定式约束（「MUST NOT 写 `compaction/summary`」「MUST NOT 覆盖 `session/start`」「MUST NOT 拆散配对」），先找出能违反它的那个 run 形状再写判据。

收件箱：6 条（L-005 / L-019 / L-025 / L-031 / L-032 / L-033），额度回到 9 条空闲。

### L-036
- Date: 2026-10-21
- Context: M5 组 5 写 `test_overflow_when_nothing_can_be_shadowed` 里 `error/context` 的 detail 断言，8.1 人手验收时暴露
- Observation: 那条断言写成 `assert error.payload == {"turn_id": "t1", "code": ..., "detail": error.payload["detail"]}`——待判的值同时写在两侧，恒真。人手验收读 stderr 时才看见真正的缺陷：没有发生压缩的回合，stderr 写的是「压缩之后预算读数 …」
- Evidence: 换成两条判前缀的断言（「无可遮蔽的内容」/「压缩之后」），先红后绿；`docs/verification/m5-context-budget-compaction-manual.md` 的「这一栏里发现的一处缺陷」
- Next use: 断言的一侧必须是常量或另一个来源的值；user-visible 文案的判据判「措辞与日志事实一致」
- Promotion candidate: 是四规 #4「把任务写成可验证的判据」的收紧，本轮不占额度
- Status: closed（2026-10-24 `fix-chat-screen-feedback` 收尾消化：那条纪律已是 seam ⑥ 写判据的默认形状——本轮补强的四条判据都从日志记录里取值再判屏幕上的那一行（1.3 取 `error/context` 的 `detail`、围栏那条取 `error/fence` 的 `code`、1.8 判 `[降不下去]` 不在日志里、serve 那条比对 `splitlines()`），没有再出现「待判的值写在两侧」。承载它的是判据本身，不需要常驻收件箱）
- Status: inbox（家族头：L-036 断言两侧不同源 / L-041 判值不判在 / L-053 投影两半都要判）

### L-037
- Date: 2026-10-21
- Context: M5 变异轮准备阶段读到 `shadowed_range` 的尾部累加器
- Observation: 把一处实现改对（`total = _record_chars(last)` → `total = _tokens(_record_chars(last))`）之后跑全量测试**283 条全绿**——没有任何判据注意到这个差别。这与 L-033 那条「变异下前 207 条全绿」是同一个信号的另一面：不只变异存活是缺口，**修复不引起任何红也是缺口**
- Evidence: `docs/verification/m5-context-budget-compaction-mutation.md` 的「一处存活的变异变成一处真 bug」；补的判据放回变异下确认它红，再还原
- Next use: 任何时候「修完 bug 全量全绿」都当覆盖缺口处理，补一条能区分对错的判据并确认它在旧实现下红
- Promotion candidate: 与 AGENTS.md 变异段「存活的算覆盖缺口」同族，本轮不占额度
- Status: merged into L-039（2026-10-23 消化：「修完全绿」与「绿着到的守卫」是同一族的两个面）
- Status: merged into L-039（2026-10-23 `add-key-driven-default-provider` 收尾消化：「修完 bug 全量全绿」与「绿着到的守卫」是同一族的两个面，都要在提交信息里如实标注它不是红绿对）

### L-038
- Date: 2026-10-21
- Context: 同 L-037，`context/budget.py` 里 `_record_chars` 与 `_tokens` 的交界处
- Observation: 同一个累加器里混字符与 token，mypy strict 抓不到（两边都是 `int`），测试也抓不到（结果只是「遮蔽得多了一点」）。名字带单位是唯一防线，混用点必须有判据钉住
- Evidence: `src/mini_harness/context/budget.py` 的 `total = _tokens(_record_chars(candidates[-1]))`；判据 `test_the_tail_budget_is_counted_in_tokens_not_characters`（窗口 9375 → 保留预算 1500 token，尾部 4000 字符 + 100 字符 = 1025 token 装得下 → 无可遮蔽）
- Next use: 任何「按 token 计」的预算代码都让单位出现在名字里，并在边界值上写判据
- Promotion candidate: 与 L-005 家族（数值与边界）同族
- Status: merged into L-005（2026-10-22 M6 收尾消化：M6 没再动 `budget.py` 的字符 / token 交界，那条判据 `test_the_tail_budget_is_counted_in_tokens_not_characters` 仍在门禁里钉着；剩下的「边界值上写判据」就是 L-005 这一族）

### L-039
- Date: 2026-10-21
- Context: M5 组 6 / 组 7 里那批「写出来就是绿的」守卫判据（400 的另两种形状、发生过压缩的日志逐点重放、新事件类型的词表可达）
- Observation: 变异 6（任何 400 都算上下文超限）被三条测试杀死，其中两条正是那批绿着写出来的守卫——它们的价值到变异轮才兑现。与 L-031（守卫红着穿过中间任务）是同一件事的两面：红着写与绿着写都算数，前提是在提交信息里如实标注它不是红绿对
- Evidence: `docs/verification/m5-context-budget-compaction-mutation.md` 变异 6；`test_a_400_with_any_other_error_code_is_still_an_http_status_result`、`test_a_400_with_an_unreadable_body_is_still_an_http_status_result`
- Next use: 既有行为的守卫照写，提交信息里写明「这条写出来就是绿的，它是防下一步把分类改宽的守卫」
- Promotion candidate: 与 L-031 同族，本轮不占额度
- Status: inbox（家族头：L-039 绿着到的守卫 / L-037 修完 bug 全量全绿当缺口 / L-031 跨任务组的红）

### L-040
- Date: 2026-10-21
- Context: M5 task 8.1 搭人手验收的工作区
- Observation: harness 的 pwsh 子进程里，命令行上写中文路径会被编码掉：`Get-Content -Raw -Encoding UTF8 "docs\DSH逆向分析报告.md"` 报「找不到路径」，而同一个文件用 `Get-ChildItem docs -Filter 'DSH*.md'` 或内置 read / glob 工具都正常
- Evidence: 本轮搭 `.tmp/m5-manual/ws` 时的第一次尝试
- Next use: 命令行上不写非 ASCII 路径；要读非 ASCII 文件名就走内置工具或 ASCII 通配符
- Promotion candidate: 工具用法，无需进 AGENTS.md
- Status: merged into L-049（2026-10-22 M7 收尾消化：同一族——命令行与环境层的工具坑。M7 在同一族里又踩三处，合成一条 L-049；「命令行上不写非 ASCII 路径」这一格由 L-049 的 Next use 承载）

### M5 收尾轮的消化记录（2026-10-21，tasks 8.3）

**关闭三条**：L-031（它的预测兑现了——词表守卫确实红着穿过 1 到 5 组，每个中间提交都写明了谁让它绿，M5 的提交信息就是承载）、L-032（4.7 的确定性判据确实喂了两份输入，代码就是它的形状）、L-033（M5 的三条否定式约束都先找到了能违反它的 run 形状：溢出回合没有 `model/request`、遮蔽范围不覆盖 `session/start`、切点落组内时整组一起遮蔽）。

**留存三条**：L-005（家族头，M5 的数值判据都挂在它下面）、L-019（本轮变异轮又踩到「file changed since it was read」，规则仍然在起作用）、L-025（两栏记录已成型，但模型层那一半要等人类跑完才能判断它是否值得晋升）。

**新收五条**：L-036 到 L-040。

**AGENTS.md 本轮不晋升（NO-PROMOTION）**：本轮最值钱的三条（L-036 断言两侧不能同源、L-037 修复不引起红也是缺口、L-039 绿着写出来的守卫照写）都是四规 #4 与变异段现有句子的收紧，不是新规则；一进一出的额度要留给真正独立的内容。

收件箱：8 条（L-005 / L-019 / L-025 / L-036 / L-037 / L-038 / L-039 / L-040），额度空闲 7 条。

### L-041
- Date: 2026-10-21
- Context: M9 变异轮，编号 5「payload 里的 `model` 取 provider 名」
- Observation: 存在性断言与值断言是两种判据。`test_the_endpoint_fields_are_in_the_payload` 只断言三条字段在不在，「值取错了」这一类坏法它杀不掉（该变异下它存活）；同族里判值的两条把它补上了。只写前者等于把「取错值」这一整类坏法放行
- Evidence: `docs/verification/m9-assembly-and-config-layering-mutation.md` 变异 5（三条红、4.2 存活）；`test_openai_run_records_base_url_model_and_the_key_variable_name` 判值
- Next use: 写「字段在不在」的判据时同时问一句「值错了这条还红吗」；不红就补判值的断言，或确认同族已有判值的判据
- Promotion candidate: 与 L-036（断言两侧不能同源）同族
- Status: inbox（家族头：L-041 判值不判在 / L-053 投影规则的另一半。2026-10-24 收 L-053 进来）
- Status: merged into L-036（2026-10-23 消化：「值错了这条还红吗」与「断言两侧不能同源」是同一条）
- Status: merged into L-036（2026-10-23 `add-key-driven-default-provider` 收尾消化：与 L-053 一起并入——「值错了这条还红吗」与「投影规则的两半都要判」判的是同一件事）

### L-042
- Date: 2026-10-21
- Context: M9 变异轮，同一个变异（白名单被忽略）先跑定向、后跑全量
- Observation: 定向轮杀七条、全量轮杀九条，多出来的两条在别的 seam（① 的「白名单空表时工具调用是 UNKNOWN_TOOL」、④ 的「无工具折叠与 replay 相符」）。跨 seam 的判据在定向轮里看不见——「收尾跑全量」的收益是可测量的，不是仪式
- Evidence: 同上文档变异 3（定向）与变异 11（全量）
- Next use: 中途的定向轮只用来确认「这条判据不是空的」，里程碑收尾必须全量重跑一遍并记下差多少条
- Promotion candidate: AGENTS.md 变异段本来就写着「跑全量测试」，本轮不占额度
- Status: rejected（2026-10-22 `fix-compaction-and-context-overflow` 收尾消化已关闭为 rejected：AGENTS.md 变异段本来就写着。Status 行当时没跟着改，2026-10-24 补齐；本轮变异轮照 L-027 / L-042 这条改跑全量，见「本轮没照自己写的做」那条）

### L-043
- Date: 2026-10-21
- Context: M9 人手验收第一次写 `mini.config.toml`
- Observation: PowerShell 5.1 的 `Set-Content -Encoding UTF8` 写出的 UTF-8 带 BOM，`tomllib` 不吃，报错是「Invalid statement (at line 1, column 1)」——把人指向语法而不是编码。Windows 上记事本与 PowerShell 5.1 的默认 UTF-8 都带 BOM，所以「手写一份配置」这条路第一次是断的
- Evidence: `docs/verification/m9-assembly-and-config-layering-manual.md` 别扭第 1 条；`docs/adr/0018-config-is-three-layer-override.md` 的 Consequences
- Next use: 读用户会手写的文本输入（配置、导入文件）时，先确认它实际会遇到的编码方言；报错文案要指认编码而不是只抄解析器的话
- Promotion candidate: 与 L-011 家族（错误消息要指认原因）同族
- Status: rejected（2026-10-23 关闭：它是 Active Lesson 5「文本文件绝不经 PowerShell 往返」的一个实例；BOM 那一半从 M5 挂到现在没有新证据，要动它得先有人裁决配置文件编码方言）
- Status: closed（2026-10-23 `add-key-driven-default-provider` 收尾消化：它是 Active Lesson 5 的一个实例；配置文件 BOM 那一半从 M5 挂到现在没有新证据，要动它得先有人裁决编码方言，那笔账挂在 ADR-0018 的 Consequences 里）

### L-044
- Date: 2026-10-21
- Context: M9 组 5 与组 6 往测试文件尾部追加判据时
- Observation: `edit` 的 `old_string` 以「下一条语句的开头那行」作结尾、`new_string` 里没把它补回，就把那条语句的正文粘到了上一条之后（语法错误或直接少一个 `def`）。M9 内踩到三次，两次要靠重读区间补回 `def` 行。追加式编辑的正确锚点是「上一条的结尾」，不是「下一条的开头」
- Evidence: 本轮 `tests/test_cli_provider.py` 与 `tests/test_turn_loop.py` 的两次返工（`test_a_dead_endpoint_collapses_into_a_transport_result` 的正文一度孤儿化）
- Next use: 用 `edit` 插入内容时，锚点选上一段的末行；若必须以下一段作锚，就把那一行原样写进 `new_string`
- Promotion candidate: 工具用法，无需进 AGENTS.md
- Status: merged into L-019（2026-10-22 M6 收尾消化：同一件事——`edit` 的锚点纪律。M6 往 `tests/test_cli_chat.py` 与 `tests/test_cli_run.py` 插判据时照「上一条末行作锚、必要时把下一行原样写回」做了，没再踩；本轮另记一次反向错误进 L-019）

### L-045
- Date: 2026-10-21
- Context: M9 task 6.3 与 6.5 的前置条件
- Observation: 两处计划里的事实与规格 / 环境不符：tasks.md 写了第七个失败码 `MISSING_API_KEY`，规格定的是 stderr 含 `INVALID_ARGUMENT`（密钥判据是 CLI 层参数错误，不是 `ConfigFailure` 的一员）；人手验收要造「密钥设为空串」，PowerShell 5.1 里 `$env:X = ""` 是**删除**变量，那个形状在 shell 里造不出来。判据的前置条件要在写判据之前核实，不是写完再发现
- Evidence: `openspec/changes/m9-assembly-and-config-layering/tasks.md` 6.3 的改判行；manual 文档「设为空串那一半在 PowerShell 5.1 里造不出来」
- Next use: 计划里的枚举值先对齐规格再写判据；人手验收造不出来的形状，写明由哪条门禁判据代劳
- Promotion candidate: 与 L-004 家族（先确认它真的会坏 / 真的能造）同族
- Status: inbox（2026-10-24 补一条本轮证据：tasks 5.1 的前置条件写错一处——以为 `--window 3000 --reserve 100` 会跑出溢出，实际 `--window` 必须大于 `--reserve + 65536`，否则在 session 开始之前就是退出码 2（`INVALID_ARGUMENT: … 没有剩余压力预算`），scratch 那两条溢出判据因此「跑崩」成「日志里没有日志」。改成 `--window 70000 --reserve 100`（触发线 4364）加一条把预算读数推到 5027 的系统提示才可达。判据的前置条件在写之前先跑一次真实命令）

### L-046
- Date: 2026-10-21
- Context: M9 的 6.5 模型层那一半，人跑的第一场
- Observation: runbook 只写「工作区根一份配置」，没写这份配置该装什么、也没写跑下一场之前要把它换掉。于是场景 E 留下的 `tools = ["read", "web_search"]` 还在工作区根，模型层的第一场 run 在发出任何请求之前就以退出码 2 失败。跨 run 生效的工件（配置文件、fixture、工作区目录）在 runbook 里要逐场写明内容与场间重置方式，否则下一场撞的是上一场的失败
- Evidence: `docs/verification/m9-assembly-and-config-layering-manual.md`「第一次尝试的实际结果」与「别扭在哪」第 5 条
- Next use: 写多场手动验收的 runbook 时，每场给出工件内容与场间重置命令
- Promotion candidate: 与 L-045 同族（前置条件先核实）
- Status: closed（2026-10-22 `fix-compaction-and-context-overflow` 收尾消化已关闭：多场手动验收逐场写工件内容与场间重置的形状已在 M6 / M7 与那一轮的 manual 成型。Status 行当时没跟着改，2026-10-24 补齐。本轮的 UAT 手册照它写：三场各给一条可粘贴命令、`--session-dir` 与 `--window` 的具体数值、以及「窗口那一栏」那条前置条件）

### M9 收尾轮的消化记录（2026-10-21，tasks 7.2）

**关闭零条**：本轮没有自证的旧条目——L-036 / L-037 / L-038 是 M5 新收的，M9 没跑到它们的路径上；L-025（两栏记录）仍等人类跑完模型层那一半。

**留存八条**：L-005（家族头）、L-019（本轮又踩「file changed since it was read」两次，规则仍在起作用）、L-025（等人类）、L-036 / L-037 / L-038 / L-039 / L-040（M9 的 6.1–6.3 与 6.5 都按它们行事：6.1 的断言两侧不同源、变异 12 的失败输出照 L-037 记、配置文件的单位与编码按 L-038 / L-043 处理）。

**新收五条**：L-041 到 L-045。

**AGENTS.md 本轮不晋升（NO-PROMOTION）**：本轮最值钱的三条（L-041 存在性 vs 值、L-042 定向轮覆盖面、L-045 前置条件先核实）都是四规 #4 与变异段现有句子的收紧，不是新规则；L-043 与 L-044 分别是产品事实与工具用法，去处是 ADR 与本文件。

收件箱：13 条（L-005 / L-019 / L-025 / L-036 / L-037 / L-038 / L-039 / L-040 / L-041 / L-042 / L-043 / L-044 / L-045），额度空闲 2 条。

**归档后补记（2026-10-21，M9 的 6.5 模型层第一次尝试）**：新收一条 L-046（runbook 没写明跨 run 生效的工件与场间重置），收件箱 **14 条**、空闲 1 条；AGENTS.md 不晋升——这条的去处是 `docs/verification/` 的 runbook 写法，不是全局规则。

### L-047
- Date: 2026-10-21
- Context: M6 收尾 8.1 的 Spec 轴，主规格 context-projection 的「每次模型调用前记录 `context/assembled`」
- Observation: 带全称量词的 Requirement 只按「正常回合」那一条路径核对过，就漏掉两条不写快照的调用：带 `purpose` 的摘要调用（M5 起就没有快照）与请求级压缩之后的重试（M6 新加）。M5 的审查轴同样没抓到。核对的正确单位是**实现里那个动作的调用点清单**，不是规格里的 scenario 清单
- Evidence: `turn_loop.py` 里 `provider.generate` 三处调用，核对时逐点看「前面有没有快照」；补的 MODIFIED Requirement 与判据在提交 `013e469`，取舍记进 `docs/adr/0019-overflow-closes-the-turn-and-the-entry-decides-the-session.md` 的裁决段
- Next use: 写或审「每次 X 之前都写 Y」「所有 A 都 B」这类 Requirement 时，先 grep 出实现里那个动作的全部调用点，逐点问「这条路径写了吗」；没写的路径要么补写，要么在规格里写明它是「不写的那一个」
- Promotion candidate: 与 Active Lesson 2 不同族，是「规格 ↔ 实现怎么核对」的方法；本轮不占 AGENTS.md 额度
- Status: inbox

### L-048
- Date: 2026-10-22
- Context: M6 变异轮三条存活变异（stdout 的 `purpose` 过滤 / `session/end.turns` / 窗口校验 `<= 0`）
- Observation: 三条存活同形：既有判据覆盖的是**这个入口常见的形状**，缺口在「这个入口里从没发生过的那件事」与「边界那一格」。chat 的判据里从来没有一次真压缩，所以「摘要那条不打」在 seam ⑥ 上没人守；`turn_index - 1` 减不减所有断言都一样；三个测试窗口（32768 / 4096、70000 / 4096、66000 / 100）都不落在 0 上
- Evidence: `docs/verification/m6-chat-repl-mutation.md` 的变异 3 / 5 / 8 与「补的判据」一节（四条新判据，每条在变异下先确认红）
- Next use: 新入口（M7 的 `serve`、M10 的委派）落地后，把 run 与 chat 各自钉住的事件形状——压缩、溢出、取消、启动期失败——在新入口里各补一条判据；边界判据要含「恰为 0」与「恰为上限」
- Promotion candidate: 与 L-005 家族（数值与边界）同族，本轮不占额度
- Status: inbox（家族头：L-048 新入口各补判据 / L-052 跨段至少两条输入）

### M6 收尾轮的消化记录（2026-10-22，tasks 8.3）

**合并两条**：L-044 并入 L-019（同一件事——`edit` 的锚点纪律）、L-038 并入 L-005（「边界值上写判据」就是数值与边界那一族）。

**留存十二条**：L-005（家族头，M6 三条存活变异挂在它下面）、L-019（本轮又踩两次）、L-025（模型层那一半仍等人类跑完 runbook）、L-036（M6 两条 user-visible 文案判据都判前缀常量）、L-037（M6 没有「修完不引起红」的事件）、L-039（本轮两条 chat 守卫按它如实标注为守卫）、L-040（M6 的手动脚手架全程 ASCII 路径，没再踩）、L-041（M6 补的 `entry` 判据正是判值的断言）、L-042（本轮 12 个变异全部跑全量，没有定向轮）、L-043（配置文件的 BOM 仍未裁决，与 ADR-0018 的 Consequences 一起待办）、L-045（M6 的 tasks 6.3 一类前置条件都先对齐规格再写判据）、L-046（M6 的 manual 文档照它逐场写工件内容与场间重置）。

**Active Lesson 1 补一条证据**（不占收件箱额度）：M6 新增的 `session/start.payload.entry` 有两个取值，实现之后只有 `chat` 那一半有判据——变异「不写 `entry`」只让 chat 那条变红，`run` 那一半到变异轮才补上。「每个值可达」在新增的 payload 字段上同样成立，且**两个入口各要一条**。

**新收两条**：L-047、L-048。

**AGENTS.md 本轮不晋升（NO-PROMOTION）**：一进一出的额度只剩 1 条空闲，而本轮三条候选（L-047 全称量词按调用点核对、L-048 新入口要重跑旧入口的事件形状、`entry` 两个值各一条判据）分别是 Active Lesson 1 / 2 与 L-005 家族的收紧，不是独立的新规则。

**提交纪律的欠账记进 ADR-0002，不在这里立规则**：`cf1543d` / `0f49b39` 没有门禁行，`62ccd00` / `0afa628` / `ce87b9a` 只记了四道里的一到两道。AGENTS.md「一次提交算完成 = 四道全绿」本来就写着，本轮是没照自己写的做，属执行纪律不是新规则。

收件箱：14 条（L-005 / L-019 / L-025 / L-036 / L-037 / L-039 / L-040 / L-041 / L-042 / L-043 / L-045 / L-046 / L-047 / L-048），空闲 1 条。

### L-049
- Date: 2026-10-22
- Context: M7 组 9 人手验收的脚手架（`.tmp/m7_serve_demo.py` 驱动三个 `minihns serve` 子进程）与 seam ⑥ 那 23 条 httpx 判据
- Observation: 三处都不是代码缺陷，是本机环境，且每一处都先伪装成缺陷。① 驱动脚本起的孙进程继承 pwsh 的管道句柄时，外层 `… | Out-String` 永远等不到 EOF，第一次跑法在 240 s 超时里卡死；把孙进程的 stdout / stderr 重定向到文件、只把驱动自己的输出送进管道，才通。② 本机有 `HTTP_PROXY=http://127.0.0.1:7897` 与 `NO_PROXY=localhost,127.0.0.1,::1,[::1]`（大小写各一份，重复键连 `Get-ChildItem env:` 都报「已添加了具有相同键的项」），httpx 默认 `trust_env=True`，把 `[::1]` 当 host:port 解析，当场 `InvalidURL: Invalid port: ':1]'`——一整轮判据红在与 serve 无关的地方。③ 对一个还没开始监听的 loopback 端口发起 TCP connect，本机不是立刻被拒而是黑洞到超时：把 fixture 从 16 KB 放宽到 40 MB（会话日志全程 9 ms）都没救回「溢出那一场连上客户端」。④（2026-10-22 收尾轮补）密钥的作用域：人在自己的终端里 `$env:DEEPSEEK_API_KEY = …` 只影响那一个会话，agent 的子进程继承的是 harness 进程的环境块，`Process` 作用域里没有它——「agent 的子进程没有密钥」这句话因此把 M6 与 M7 的模型层 runbook 各压了一个里程碑。值在 `User` 作用域里时，每次调用前显式取一次 `$env:DEEPSEEK_API_KEY = [Environment]::GetEnvironmentVariable("DEEPSEEK_API_KEY", "User")` 就进得去
- Evidence: `.tmp/m7-manual/report.txt` 第 3 场记为「无客户端」；`docs/verification/m7-serve-http-sse-manual.md` 别扭第 1 与第 3 条、模型层那一节；`tests/test_cli_serve.py` 的 `_read_stream` 与 `_get` 里的 `trust_env=False`；缺口记进 `docs/adr/0002-deferred-refactors.md` 第 55 条。④ 的实测：`User` 作用域有值、`Process` 作用域没有，注入后 `https://api.deepseek.com/v1/models` 返回 200，M6 两场与 M7 一场模型层 runbook 跑通
- Next use: seam ⑥ 的 HTTP 客户端一律 `trust_env=False`；人手验收的驱动脚本把子进程输出重定向到文件、不接管道；写「会话进行中能连上」这类判据之前先在本机测一次 connect 行为，测出来是黑洞就不要写这条判据，改记缺口；跑模型层 runbook 之前先探密钥作用域与端点（`/v1/models` 只打状态码与模型 id），别照旧 runbook 里那个手上没有密钥的端点写
- Promotion candidate: 工具与环境事实，去处是 runbook 写法与 ADR，不是全局规则
- Status: inbox（收 L-040 进来：同一族，M7 又踩三处。2026-10-24 本轮再补三格，每一格都先伪装成产品缺陷：① `… | Out-String` 与 Python 把 stdout 重定向到文件时的块缓冲，都会把 scratch 脚本的进度憋到进程结束才出现，第一次以为脚本挂死；② 一边开着读流线程、一边 `Popen.communicate()`，两者抢同一根管道，stderr 被吃掉一半——`[段] ABORTED` 因此「看不见」，第一次把它当成实现没打；③ 提示符不再自带换行之后，任何 `readline()` 式同步永远等不到行尾（真实端点验收的第一版在 R5 上死锁 20 分钟，子进程 0 CPU 挂着）。干净形状：子进程输出重定向到文件、只有一根读流、同步一律用轮询而不是等行）

### L-050
- Date: 2026-10-22
- Context: M7 组 2 实现 `ServeServer.bind()`，task 2.5「端口被占」那条判据
- Observation: aiohttp 3.14 要求 `runner.setup()` 先于构造 `TCPSite`，顺序写错第一次跑就 `RuntimeError: Call runner.setup() before making a site`（`BaseSite.__init__` 在 `runner.server is None` 时抛）。2.5 的红不是断言不符而是 exit 1。这类错误在正常路径上看不见：绑定成功、会话跑完、事件流正常，只有失败路径才经过 `runner.cleanup()` 那一段。2.1 到 2.4 的实现照正常路径写完，一路绿到 2.5 才暴露
- Evidence: 提交 `b862ed2` 的提交信息（「2.5 的红不是断言不符而是 exit 1」）；`src/mini_harness/cli/serve.py` 的 `bind()` 把 `runner.setup()` 与 `site.start()` 一起包进 `try / except OSError`；判据 `test_an_occupied_port_fails_before_the_session_starts`
- Next use: 引入新库或新外部依赖时先写「它失败时怎样」的判据（端口被占、连接被拒、文件读不动），再写正常路径；失败路径没有判据，构造顺序与清理顺序的错误就一路绿到线上
- Promotion candidate: 与四规 #4「修 bug 先写能复现它的测试」同族，本轮不占 AGENTS.md 额度
- Status: closed（2026-10-24 `fix-chat-screen-feedback` 收尾消化：`bind()` 的构造与清理顺序已由 `src/mini_harness/cli/serve.py` 的实现与 `test_an_occupied_port_fails_before_the_session_starts` 承载；本 change 没引入新外部依赖，也没有新的失败路径缺口。规则本身是四规 #4，不占额度）
- Status: rejected（2026-10-23 关闭：规则在四规 #4 与 AGENTS.md 变异段里本来就写着；本轮没有新外部依赖、没有新证据）
- Status: closed（2026-10-23 `add-key-driven-default-provider` 收尾消化，关闭为 `rejected`：四规 #4 与流程节的变异段本来就写着「先写它失败时怎样」；本轮没动 `httpx` 也没动 `aiohttp`，没有新外部依赖、没有新证据）

### M7 收尾轮的消化记录（2026-10-22，tasks 10.3）

**合并一条**：L-040 并入 L-049（同一件事——命令行与环境层的工具坑；M7 在同一族里踩到三处，比 M5 那一处更值钱）。

**留存十三条**：L-005（家族头；M7 的 `--port` 上界与 `--host` 词表判据挂在它下面，变异 7 与 11 正是「改这个数就红」）、L-019（变异轮全程用 `edit` 还原、每次先 read 再 edit，没再踩也没省）、L-025（M7 的 manual 照它分 harness 层与「待人跑的那一半」，模型层仍等人类跑完 9.2）、L-036（10.1 加强的那条「游标超前」判据两侧不同源：一侧是 SSE 帧的 `id`，一侧是 `read_events` 读出的日志 `seq`）、L-037（M7 没有「修完不引起红」的事件；`9c226ee` 删的是不可达分支，全绿是应有结果）、L-039（M7 有八条绿着到的守卫，全部在提交信息里如实标注，变异 5 / 6 / 15 兑现了其中三条的价值）、L-041（M7 的 `entry` 与 `prompt` 判据是判值的断言，不是判存在的）、L-042（本轮 15 个变异里 14 个跑全量、1 个定点，定点那条在 mutation 文档里写明只跑 `tests/test_cli_serve.py` 与其代价）、L-043（配置文件的 BOM 仍未裁决，与 ADR-0018 的 Consequences 一起待办）、L-045（M7 的 4.4 与 10.1 两处「规格 ↔ 实现分叉」都是先对齐规格再改判据：游标允许 0、`--http` 保留但可选）、L-046（M7 第 2 场第一次跑红在 `log_records()` 断言「只有一份日志」——上一场的 stale log 没清；runbook 从此写明场间 `Remove-Item -Recurse -Force` 那一行）、L-047（M7 的 `tasks.md` 写「sync 六份 delta 主规格」，这个 change 实际只有四份 delta：`cli` / `turn-loop` / `bash-tool` / `event-stream`——全称量词与计数都要按工件清单核对）、L-048（**第二次复发**：`entry` 在 M7 只有 seam ① 的判据，变异 8 把 `ENTRY_SERVE` 换成 `ENTRY_RUN` 时 21 条 serve 判据一条都不红，10.1 才补上 seam ⑥ 那两条）。

**Active Lesson 1 补一条证据**（不占收件箱额度）：`SessionEntry` 加了第三个值 `serve`，seam ① 的「每个值可达」判据当场就写（1.2），但「这个值在 CLI 黑盒里长什么样」到 10.1 才补上——词表加一个值，seam ① 与 seam ⑥ 各欠一条判据，不是只欠一条。

**新收两条**：L-049、L-050。

**AGENTS.md 本轮不晋升（NO-PROMOTION）**：本轮三条候选都不是独立的新规则——L-050 是四规 #4 在「新外部依赖」上的收紧，L-049 是工具与环境事实（去处是 runbook 与 ADR-0002 第 55 条），L-048 是 Active Lesson 1 与 L-005 家族的收紧。**但 L-048 已复发两次**（M6 变异 10、M7 变异 8），若 M10 的委派入口再复发一次，它就是这个额度该给的那一条：规则草案「新入口的判据必须落在新入口自己的 seam 上，进程内直调不算」。

**提交纪律的欠账记进 ADR-0002，不在这里立规则**：规划提交 `8a5cb14` / `414ccf4` 没有门禁行；`fd1986a` 声明 6.1–6.3 却带着 6.4 的判据，紧随的 `3d85b11` 自述「与上一个提交同一份工作树」——一个红绿循环拆成两个提交、门禁只跑一次；`d5231b8` 跨 seam ② 与 ⑥ 加文档打包且没写理由。都在 `docs/adr/0002-deferred-refactors.md` 的「M7 的提交纪律欠账」一节。

收件箱：15 条（L-005 / L-019 / L-025 / L-036 / L-037 / L-039 / L-041 / L-042 / L-043 / L-045 / L-046 / L-047 / L-048 / L-049 / L-050），**到 15 条上限**：M10 收尾先消化再收新条目。

### L-051
- Date: 2026-10-22
- Context: `fix-compaction-and-context-overflow` 的 propose 与 task 5.4（真端点跑 `minihns chat`）
- Observation: 模型相关功能的失败形状只有真实端点会给，而 M5 之后每个里程碑的完成判据里都没有那一行。实测到的 400 是 `{"error": {"type": "invalid_request_error", "message": "prompt (222233 tokens) leaves no room to answer in the context (196608); requests are never truncated"}}`——**没有 `error.code`**，而 provider 主规格与那 400 条 mock 判据只认 `error.code == "context_length_exceeded"`。此前不是没跑过真实那一半：M5 量到估算偏小 2.24 倍、M6 场 2 两段都溢出、M7 的 C 场小窗口溢出客户端挤不进去——三条观察都记进了 `docs/verification/`，**没有一条回灌成判据**
- Evidence: `tests/fixtures/real_endpoint/context_overflow_400.json`（来源 session `92c155ba16fb4a4aa7bcbf931d5ba098`）与 `compaction_summary.json`（session `d31a7790e92c49fcb47d9a5dc8b25636`）；`docs/adr/0022-model-features-need-a-real-endpoint-gate.md`；`docs/verification/fix-compaction-and-context-overflow-manual.md`
- Next use: 依赖模型回复形状的里程碑，`tasks.md` 里要有一条「真实端点跑一次」的复选框（不进 CI，但不跑完这个 change 不算完成）；CI 层的判据读真实产物 fixture，不用手编桩数据猜形状
- Promotion candidate: AGENTS.md 完成判据那句（本轮晋升）
- Status: promoted

### L-052
- Date: 2026-10-22
- Context: 同一 change 的 task 5.2 与 5.4
- Observation: 「同一压缩记录在屏幕上报两遍」这个缺陷，400 条 mock 判据全绿抓不到，真端点那一跑第一次撞出来。形状差在**段数与每段的输入数**：那些 seam ⑥ 判据每段只喂一条输入、只有一段，而「每段重读整份日志、没卡游标」这种坏法只在「多段且某段有多条输入」时才显形
- Evidence: 修前那条判据红在 `assert 0 == 1`；变异「去掉 `event.seq <= through` 这条线」下红在 `assert 2 == 1`（`docs/verification/fix-compaction-and-context-overflow-mutation.md` 第 6 行）；真 run 的 stderr 里那一行原文出现两遍，记在 manual
- Next use: REPL 类入口（chat、M10 的委派）的 seam ⑥ 判据至少两条输入、跨两个段；任何「每段都重读全量状态」的实现，判据要能区分「重读」与「重报」
- Promotion candidate: 与 L-048 同族（入口常见的形状 ≠ 入口里从没发生过的那件事），本轮不占额度
- Status: inbox（2026-10-24 补一条本轮证据，方向相反但同源：**判据的形状比人做的事更狠**。1.6 那条判据为了撞进几毫秒的缝隙「一次 Ctrl-C 之后连送到进程退出为止」（40 次），mock 那一半 5/5 全绿；真实端点那一跑按同样形状 3/3 拿到 `0xC000013A`，而「人按一次 Ctrl-C」的形状 3/3 是退出码 0。连发越过了「会话收尾」这条边界、跑到解释器收尾里去了。真实那一半不只是补模型形状，也量出 mock 判据的形状偏离人的动作多远）
- Status: merged into L-048（2026-10-23 消化：跨段与跨回合是同一件事——新入口里那个从没发生过的形状）
- Status: merged into L-048（2026-10-23 `add-key-driven-default-provider` 收尾消化：跨段与跨入口是同一件事，都是「这个入口里从没发生过的那件事」）

### L-053
- Date: 2026-10-23
- Context: 同一 change 的 `code-review` Spec 轴与 task 8.4
- Observation: chat-repl 的 delta 从 propose 起就写着「遮蔽反馈不是日志的投影」，可判据只断言「这一行不在 stdout、不在日志」。投影规则的另一半——**同一份日志的 `minihns replay` 输出不因它改变**——没有任何判据；实现那一半本来就是对的，缺口只在判据侧，所以四道门禁全绿也查不出来
- Evidence: 补的判据 `test_a_chat_that_compacted_replays_the_same_log_unchanged`（seam ⑥：真跑一次 chat 让 `[遮蔽]` 出现在 stderr，再对同一份日志跑 `minihns replay`，判退出码 0、stdout 与 stderr 里没有那一行、没有 `REPLAY_MISMATCH`）；Spec 轴的报告写明那条场景没有判据
- Next use: 写「某一行只出现在屏幕上」这类判据时，把「日志的重放方与折叠方看不见它」一起写成断言；投影规则的两半都要有判据
- Promotion candidate: 与 L-041 同族（判据要判值对不对，不是判有没有一行），本轮不占额度
- Status: merged into L-041（2026-10-24 `fix-chat-screen-feedback` 收尾消化：同一件事——「有一行」与「重放方看不见它」都是「判据只判了一半」。本轮的两条 chat 判据把两半一起判（1.7 判 id 不在任何一条记录的 payload 里、1.8 判那句说明不在 stdout 也不在日志），没有新形状）
- Status: merged into L-036（2026-10-23 消化：投影规则的两半都要判，判的还是「这一行的值对不对」）
- Status: merged into L-036（2026-10-23 `add-key-driven-default-provider` 收尾消化：与 L-041 一起并入 L-036）

### `fix-compaction-and-context-overflow` 收尾轮的消化记录（2026-10-22，tasks 6.4 与 7.3）

**关闭三条**：L-042 关闭为 `rejected`（与 L-027 同一理由——AGENTS.md 变异段本来就写着「跑全量测试」；本轮 6 个变异里 2 条跑全量、4 条定点，差多少条已在 mutation 文档写明）；L-046 关闭（「多场手动验收逐场写工件内容与场间重置」的形状已在 M6 / M7 与本轮的 manual 里成型，本轮照它写 `.tmp/realchat/` 那一份）；L-025 关闭（两栏记录——harness 层必须一致、模型层只观察——已在三份 manual 成型，AGENTS.md 完成判据那句承载；它「等人类跑完模型层那一半」的前提也变了：本轮真实端点那一半由 agent 跑完、并且从此是完成判据，不再是等人跑的那一半）。

**留存十二条，各补一条本轮证据**：L-005（本轮两个写死的数值都有「改它就红」的判据：`summary_budget = window - reserve` 与 `_DETAIL_MAX_CHARS = 200`，变异 3 红在 `assert 1119 <= 200`）、L-019（又踩两次：一次 `old_string matched 4 times`——两条 chat 判据共用同一段 fixture 块；一次 `ruff format` 之后 edit 报 not found）、L-036（chat 遮蔽判据的 needle 四个数取自日志读出的那条记录，不是把常量抄进断言两侧）、L-037（「修完重复报两遍」之后全量全绿——正是它警告的那种缺口，补强判据后在变异下确认红）、L-039（4.2 的实现一次覆盖了三种收尾理由，4.3 的三条判据绿着到；tasks.md 与提交信息里如实写明红是怎么临时收窄 `_SEGMENT_NOTE_REASONS` 验出来的）、L-041（遮蔽判据判的是那四个值对不对，不是「stderr 里有没有一行」）、L-043（配置文件的 BOM 仍未裁决）、L-045（5.3 的字面措辞在实现里做不到——chat 判据读不到 fixture，改判成 seam ① 读 fixture，写明在 tasks.md 与提交信息里，没有含糊过去）、L-047（delta 写「三种收尾理由都看得见」，按实现里那个理由集合核对才发现真 run 撞出的第四种 `FENCE_DENIED` 不在其中）、L-048（本轮第一次让 chat 在 seam ⑥ 上真发生一次压缩，正是 M6 变异 10 那个缺口）、L-049（新实例：PowerShell 把子进程 stderr 包成 ErrorRecords、同一行显示两遍，第一次读真 run 时把它当成实现缺陷；干净流要 `cmd /c "… < in > out 2> err"`）、L-050（本轮没有新外部依赖，没有新证据）。

**AGENTS.md 本轮晋升一条**：L-051 的「依赖模型回复形状的功能，完成判据里要有一次真实端点实测」进流程节的完成判据那句。一进一出换掉的是 ruff 例外那句里的括号（「本项目的 docstring / 注释 / 用户可见字符串一律用中文全角标点」——仓库实况已经在这么做，「例外只有两处」那条规则本身留着）。

**本轮的提交纪律有欠账**（这一句 2026-10-23 更正过，原来写的是「没有欠账」）：`14a7b48` 与 `1bc5e94` 两个规划提交只有 `openspec validate` 那一行；`34dd4e8` 与 `c7df1d1` 完全没有门禁行，后者是实现提交；`e5ad72f` 打包 7.1–7.2 与 6.4 + 7.3 跨三个 seam 且没写打包理由；变异轮（7.2）与 Learning Gate（7.3）跑在 `code-review` 两轴之前。逐条记在 `docs/adr/0002` 的「`fix-compaction-and-context-overflow` 的提交纪律与流程欠账」一节。红绿循环本身没有违例：两处打包（5.1–5.2 与 5.3–5.5）按「同一 seam 相邻至多 3 个 task」拆开，跨 seam 那一处的理由写在提交信息里。

收件箱：13 条（L-005 / L-019 / L-036 / L-037 / L-039 / L-041 / L-043 / L-045 / L-047 / L-048 / L-049 / L-050 / L-052），空闲 2 条；L-051 已晋升、不占额度。

### `fix-compaction-and-context-overflow` 两轴之后的消化记录（2026-10-23，tasks 8.1–8.9）

**四条裁决都落成了判据**：8.1 的 `FENCE_DENIED` 段（seam ⑥，真红过——`assert len(notes) == 1` 实得 0 行）；8.2 的孤儿 `tool` 消息（seam ①，真红过——摘要请求里的角色序列是 `system / tool / assistant / tool / user`，那条 `tool` 没有请求它的 `assistant`）；8.3 的 500 与 429（seam ⑤，**绿着到的**：`openai_compat.py` 里重试耗尽那条早退本来就挡住了 5xx 与 429，`status >= 400` 那一处从来没有可达的 5xx——当场用一处变异确认它们不空转，两条都红在 `assert 'PROVIDER_CONTEXT_OVERFLOW' == 'PROVIDER_HTTP_STATUS'`）；8.4 的 chat 日志逐点重放（seam ⑥，补的是 propose 起就缺的那半条判据）。

**第二轮变异（tasks 8.7）跑全量**：十条变异全部被杀死、无存活、无 dud，基线 **408 passed / 5 skipped**。两条新判据各自杀掉打它的那条变异（8 号「把 `FENCE_DENIED` 也压掉」只红在 `test_a_fence_denied_segment_says_so_on_stderr`；9 号「裁剪改回逐条丢」只红在 `test_the_summary_trim_drops_whole_round_trips`）。上一轮定点跑的六条这一轮全部改跑全量——代价就是违「两轴在变异之前」的那笔账。

**新收一条**：L-053（屏幕上那一行的判据要连重放方一起判：「不在 stdout、不在日志」只判了投影规则的一半）。
**补证据五条**：L-047（本轮人裁决定把 delta 那句改成**反面集合**——「不以 `MODEL_COMPLETED` / `ABORTED` 收尾就打」；正面清单每加一种收尾理由就漏一种，`FENCE_DENIED` 就是这么漏的）；L-039（8.3 那两条绿着到，靠变异确认不空转，与 M6 / M7 那两节「绿着到的守卫」同一形状）；L-037（两轴查出的判据缺口全部补在实现之后，必须在变异下重跑一遍才算数——这就是 tasks 8.7 存在的原因）；L-048（本轮第二次让 chat 在 seam ⑥ 上真发生压缩，并第一次把那份日志交给 `minihns replay` 判）；L-052（8.4 那条判据只喂一条输入：它判的是「重放看不见」，不是「跨段重报」，所以不违这条）。
**更正一句**：上面那条「本轮的提交纪律没有欠账」写错了，五条欠账记进 `docs/adr/0002` 的本 change 两节；实质违例是变异轮与 Learning Gate 跑在两轴之前。

**AGENTS.md 本轮不晋升**：L-053 与 L-041 同族（判据要判对不对，不是判有没有），L-047 的反面集合那条要等它在下个 change 里真的省下一次漏判才值得占额度。

收件箱：14 条（L-005 / L-019 / L-036 / L-037 / L-039 / L-041 / L-043 / L-045 / L-047 / L-048 / L-049 / L-050 / L-052 / L-053），空闲 1 条。

### 判据加严与 M5 / M6 / M7 重新验收的消化记录（2026-10-23，ADR-0024）

**人裁决的原话**：「决策 21『mock 优先』，和 ADR-0005 里『mock 桩绿等于里程碑完成』的读法，合出来的效果就是：mock 桩数据通过 = 判据通过，真实那一半是可选动作。一定修正，钉死 mock+真实数据都要测试通过才算验收通过作为硬判据，mock 只是方便进行小单元测试和冒烟，整体验收测试还是需要真实数据。还有 M5-M6-M7 要重新验收」。落档 **ADR-0024**，AGENTS.md 完成判据那句重写为「两半」，`openspec/config.yaml` 的 `rules.tasks` 加一条「末尾固定三项收尾」，ADR-0022 末尾加指路标记。**这一笔不是 lesson 晋升**：它由人裁决驱动、加严的是既有那句规则，一进一出没有动用；本轮为容纳新增内容压缩了 AGENTS.md 两处（流程节的「变异测试一轮 + Learning Gate」改成「收尾三项（见下 Learning Gate）」，ADR-0022 那句压成 12 字），**95 行 / 4824 字 → 95 行 / 4795 字**。

**重新验收跑完三份**（`docs/verification/m5-context-budget-compaction-reacceptance.md`、`m6-chat-repl-reacceptance.md`、`m7-serve-http-sse-reacceptance.md`）：M5 四条判据全过、M7 两条全过、M6 除「Ctrl-C 取消一个回合」（等人）外全过。真实端点是本机 Strata（`http://127.0.0.1:8300/v1`，模型 `qwen3.8-flash-next-iq3_xxs`，`n_ctx` 196608），密钥逐条命令从用户作用域注入。

**这一跑查出的硬事实（比"通过"更值钱的部分）**：**「压缩发生了但仍然不够」这条分支在当前预算形状下不可达。** 三次溢出（session `70fa85600d484109b2f266506ee24c42` 读数 5933 / 触发线 4364、session `8de532bbf9d045d58ca3cf56cd55c7ad` 一次 `read` 得 424,641 字符 ≈ 106,161 估算 token / 触发线 34364，另加 2026-10-22 那次 4393）全部走「无可遮蔽」。机制在 `context/budget.py` 第 200 至 211 行：保留尾部从最后一条候选起算，`_round_end` 把切点推到整组工具往返之后，落点越过最后一条候选就返回 `None`。算术上一样：一次压缩成功后的表层不超过「头部 + 摘要 + `retain_line`」，`retain_line = 0.16 W`、预算 `W - reserve`，前者要超过后者需 `reserve > 0.84 W`，而那时 `trigger_line = max(0, W - reserve - 65536) = 0`，压缩不会开始。**M5 的完成判据写着「压缩仍不够」，它从来没有、也暂时不可能以字面形状被跑到**——这条判据的真实形状就是小窗口死区的落点，已作为那个 change 的第一条证据。判据的字面措辞与可达形状对不上，是判据侧的欠账，不是实现的。

**新收一条**：L-054（真实端点验收要故意把会话做长，否则「断线续读」这类判据是空跑）。
**补证据两条**：L-049（新实例：`uv run minihns serve … 1>… 2>…` 两次都让 pwsh 作业报 `[exit code: 1]`，而会话日志是 `MODEL_COMPLETED` 收尾、SSE 帧完整；换成 `cmd /c "… 1>… 2>…"` 同一会话报 **0**——判 CLI 退出码不能读 pwsh 包装层那一位）；L-048（第三次让 chat / serve 在 seam ⑥ 上真发生压缩与真事件流，第一次把它用于**重新验收已归档的里程碑**而不是新 change）。

**AGENTS.md 本轮不晋升 lesson**（理由见上：改的是人裁决加严的那句，不是新 lesson）。

**同日第二条裁决（ADR-0025）**：「UAT 验收应该成为门禁之一」。人手验收从 ADR-0005 的「另有一条…它不替代任何一条判据」升成**第五道门禁**，完成判据成三半；通过信号是 `docs/verification/<change-id>-uat.md` 的观察表填完，没填完不得归档、不得合入 `main`，tty 场次 agent 不得代跑；UAT 场次骨架在 propose 阶段立，让人与实现同步跑。**这一笔的教训形状**：一条规则写成「另有一条」就会被执行成可选动作——M5 / M6 / M7 的实现、门禁、真实端点判据全绿，而「等人跑」那一半里装着只有人能判的东西（Ctrl-C 取消一个回合、提示符退出、屏幕上那一行），拖了三条里程碑没落地。**规则要有通过信号与阻塞后果，否则它不是门禁。**

收件箱：15 条（L-005 / L-019 / L-036 / L-037 / L-039 / L-041 / L-043 / L-045 / L-047 / L-048 / L-049 / L-050 / L-052 / L-053 / L-054），空闲 0 条——**已到上限，下个 change 收新条之前先消化**。

### L-054
- Date: 2026-10-23
- Context: M7 `m7-serve-http-sse` 真实端点重新验收，断线续读那两条判据
- Observation: 第一次 serve 会话 8 秒内跑完（模型把「三次 read」合成一次调用），第二个客户端连上去时端口已关（`WinError 10061`），「读到 seq n 断开再带 `Last-Event-ID: n` 重连」这条判据在真实端点上**空跑**——不是失败，是根本没被执行到。把会话做长之后（一次 `read` 取 `big.md` 全 2,000 行，`tool/result` 259,136 字符，把第二个回合的模型调用拉长到几十秒）四条连接都在会话内完成，续读与 `?from` 覆盖都读到
- Evidence: `.tmp/reacc/m7_client2.py` 与 `.tmp/reacc/m7_client3.py` 两次对照：前者第一次 `second=0 frames` 报 10061，后者 `full=[0..15] cut=[0..6] resume=[7..15] override=[3..15]`、比对脚本 `problems=0`
- Next use: 真实端点验收里凡是要「在会话进行中」做的事（断线重连、中途读日志、并发连接），先估会话时长并把会话故意做长；会话太短造成的空跑要在记录里写明是空跑，不能记成通过
- Promotion candidate: 与「判据要能真的被执行到」同族（L-037 / L-039 那一族：绿着到不等于判据跑过），本轮不占 AGENTS.md 额度
- Status: inbox（2026-10-24 补一条本轮证据：真实端点验收的 R5 与 R9 都照它把会话做长——R5 用「不带 `--yes` 的批准请求」把段停在派发之前，R9 用 `--max-turns 1` 让会话自己收尾，两条都在会话进行中读到 `session/end`；R9 第一次跑成空跑，原因正是会话太短、Ctrl-C 落在它已经结束之后）

### L-055
- Date: 2026-10-24
- Context: `fix-chat-screen-feedback` 的 task 5.1 真实端点验收，判据 1.6（提示符上 Ctrl-C 不留 traceback）那一半
- Observation: **判据的形状比人做的事更狠，而只有真实那一半量得出来。** 1.6 在 seam ⑥ 的形状是「一次 Ctrl-C，之后连着送到进程自己退出为止」（收尾缝隙只有几毫秒，单次信号撞不稳）：mock 那一半 5/5 全绿、退出码 0。真实端点按同样形状跑 3/3 拿到 `0xC000013A`（STATUS_CONTROL_C_EXIT），而「人按一次 Ctrl-C、之后照常 EOF」的形状 3/3 是退出码 0。两种形状下日志都是 `session/start` → `session/end`、都没有 traceback、`session/end` 都是 `MODEL_COMPLETED`——差别只在最后那几毫秒里有没有 Python 层的 SIGINT 处理器在场（CPython 在解释器收尾中把 SIGINT 换回默认处置）。连发撞毫秒级缝隙会越过「会话收尾」这条边界，把解释器的边界算成产品的失败
- Evidence: `.tmp/real-endpoint/probe_r6.py` 的对照（burst=0 → 退出码 `[0, 0, 0]`；burst=40 → `[3221225786, 3221225786, 3221225786]`）与 `docs/verification/fix-chat-screen-feedback-real-endpoint.md` 的「R6 那一半」一节；判据本身 `test_ctrl_c_at_the_prompt_ends_the_session_without_traceback`
- Next use: 裁决（2026-10-24 人认可，落字进 `docs/adr/0002-deferred-refactors.md` 的「真实端点那一半的两条裁决」）：撞毫秒级缝隙的判据**按 seam 拆开**——seam ① 进程内用「已经是可等待事件」的 `signals.active` 钉住收尾形状、一个信号都不发，seam ⑥ 只留人的形状（一次 Ctrl-C、退出码 0、无 traceback）；在 seam ⑥ 上造锚点要往生产代码加只有测试会用的钩子，撞四规 #2，要 ADR。规则候选「撞时序缝隙先找可观察锚点，找不到就把判据挪到能判它的那个 seam」按一进一出不占 AGENTS.md 额度，等 M10 真的省下一次漏判再说。这类判据跑真实端点时把「单次」与「连发」两种形状都跑一遍、分开记，并写明哪一种对应人的动作
- Promotion candidate: 与 L-052 同族（判据的形状与人的动作之间的距离），本轮不占 AGENTS.md 额度
- Status: inbox

### L-056
- Date: 2026-10-25
- Context: `add-platform-facts-to-protected-header` 的 task 1.1，`tools/bash_tools.py` 第一次要把「用哪个 shell」变成一个可读的事实
- Observation: **mypy 的 platform 窄化只认 `sys.platform == "win32"` 这种字面量。** 三处平台判断抽成 `_IS_WINDOWS = sys.platform == "win32"` 之后，`else` 分支里的 `os.killpg` / `os.getpgid` / `signal.SIGKILL` 当场变成三个 `attr-defined` 错误——mypy 按 Windows 的 stub 去分析那个分支，因为它不再认识那个布尔量「在 POSIX 下才成立」。判据全绿、只有 mypy 红，这种红最容易被当成无害重构放过去
- Evidence: `mypy --strict src` 的 `L64: [attr-defined] Module has no attribute "killpg"`，与改回字面量之后的全绿；提交 `38ee5d0`
- Next use: 平台判断就留在分支处写字面量，事实（`shell_form()`）另行导出；真要把判断收成一处，mypy 与判据都得跟着走，别只动一处
- Promotion candidate: 可压成一句话（「平台窄化用字面量，事实单独导出」），但更适合住进 `bash_tools.py` 的 docstring——本轮已经写在那儿，不占 AGENTS.md 额度
- Status: inbox

### L-057
- Date: 2026-10-25
- Context: 勾 `tasks.md` 的复选框、批量改仓库里的文本文件时
- Observation: **这台机器的 PowerShell 5.1 写 UTF-8 会带 BOM。** `Set-Content -Encoding utf8` 加 `-replace` 把 BOM 写进了 `tasks.md` 第一行，`git diff` 里表现成首行多一个不可见字符；`-Encoding utf8NoBOM` 是 pwsh 7 的枚举，这台机器上直接报「无法转换为 FileSystemCmdletProviderEncoding」。另一件事：`git checkout -- <file>` 之后 `edit` 工具会以「file changed since it was read」拒绝写入，得先重新 `read`
- Evidence: 本轮 `git diff` 里 `-# Tasks` / `+# Tasks` 那一段；改用 `[System.IO.File]::WriteAllText(path, text, New-Object System.Text.UTF8Encoding($false))` 之后干净；提交 `e7b6c92` 前后的两次写入
- Next use: 改仓库文本就用 `edit` 工具；非要用 PowerShell 批量改，走 .NET 的 `WriteAllText` + `UTF8Encoding($false)`，改完 `git diff` 看首行有没有多出字符
- Promotion candidate: 与 L-019（按字节读写源文件）同族，是工具与环境事实——去处是这个家族头，不进 AGENTS.md
- Status: inbox

### `fix-chat-screen-feedback` 收尾轮的消化记录（2026-10-24，tasks 5.4）

**先消化再收**（上一轮写明「已到上限」）。关闭三条：L-036（断言两侧不同源已是 seam ⑥ 写判据的默认形状，本轮补强的判据都从日志记录里取值再判屏幕上那一行）、L-050（`bind()` 的构造与清理顺序由实现与 `test_an_occupied_port_fails_before_the_session_starts` 承载，本 change 没有新外部依赖）、L-053 并入 L-041（「有一行」与「重放方看不见它」是同一件事——判据只判了一半；L-041 作家族头）。**另补齐六条 Status 行**：L-025 / L-031 / L-032 / L-033 / L-042 / L-046 早在 2026-10-21 与 2026-10-22 的消化记录里就关闭了，条目自己的 Status 行没跟着改；本轮核对全表（54 条条目 / 54 行 Status）后补齐，收件箱的真实数字因此比上一轮记的 15 条少。

**新收一条**：L-055（判据的形状比人做的事更狠：连发 40 次 Ctrl-C 撞进毫秒级缝隙，真实那一跑 3/3 拿到 `0xC000013A`，而单次 Ctrl-C 3/3 是退出码 0）。

**补证据五条**：L-019（变异脚手架用 `read_text` / `write_text` 改源文件，Windows 文本模式把 LF 换成 CRLF，还原检查当场报「还原失败」——改按字节读写才干净）、L-045（tasks 5.1 的前置条件写错：`--window 3000` 在 session 开始之前就是退出码 2，`--window` 必须大于 `--reserve + 65536`）、L-049（三格脚手架坑，每一格都先伪装成产品缺陷：`Out-String` 与块缓冲把进度憋到进程结束、读流线程与 `communicate()` 抢同一根管道吃掉 stderr、提示符不带换行之后 `readline()` 永远等不到行尾）、L-052（本轮的方向相反但同源：mock 判据的形状比人的动作更狠）、L-054（R5 / R9 都靠把会话做长才撞进「会话进行中」，R9 第一次是空跑）。

**AGENTS.md 本轮不晋升（NO-PROMOTION）**：本轮三条候选都不是独立的新规则——L-055 与 L-052 同族（形状之间的距离），L-019 的「按字节读写源文件」与 L-049 的三格都是工具与环境事实（去处是 `docs/verification/` 与本文件的家族头，不是全局规则），变异轮「定向 14 条 + 三条跑全量、差 0 条」的测量正是 L-042 关闭时说的「AGENTS.md 变异段本来就写着」。一进一出的额度没有动用。

**本轮的流程记账两条**（如实写，不改写历史）：① 变异轮 14 条里 11 条只跑三条 CLI 判据文件，AGENTS.md 变异段写的是「跑全量测试」；三条代表性变异（M1 / M3 / M13）改跑全量对照，红数与定向轮相同、差 **0 条**，测量记进 `docs/verification/fix-chat-screen-feedback-mutation.md`。② `backup-before-split`（`cfe0a1f`）与 `7d8845d` 的逐行差异不止「重新打包」：一行重复的注释、`_overflow_entries` 的提取、一条 docstring 措辞——split 顺带收了 fixture 重复，这件事 `docs/adr/0002` 第 630–631 行已经记着，本轮核对后确认无误；备份分支留着不删，等人裁决。

**本轮没照自己写的做的一处**：5.2 的 UAT 手册立起来了、三场命令与观察表都在，但**表是空的**——那一半要人跑。按 ADR-0025，这张表没填完本 change 不得归档、不得合入 `main`；A（`30bb7cf`）、B（`96abe4a`）、D（`5910a5c`）三条也卡在同一张表上。

收件箱：13 条（L-005 / L-019 / L-037 / L-039 / L-041 / L-043 / L-045 / L-047 / L-048 / L-049 / L-052 / L-054 / L-055），空闲 2 条。

### `add-platform-facts-to-protected-header` 收尾轮的消化记录（2026-10-25，tasks 6.4）

**新收两条**：L-056（mypy 的平台窄化只认 `sys.platform` 字面量，抽成布尔常量会让 POSIX 分支被拿到 Windows 上算）、L-057（这台机器的 PowerShell 5.1 写 UTF-8 会带 BOM；`git checkout` 之后要重新 `read` 才能 `edit`）。

**补证据两条**：L-055（本轮全量跑里那条 Windows Ctrl-C 判据又偶发一次 `0xC000013A`，单独复跑 1 passed——同一个 L-055 家族，不是新条目）、L-019（变异脚手架继续按字节读写源文件，9 个变异、9 次还原，`git status` 每次都只剩那四个未跟踪的 `docs/tools/` 文件）。

**AGENTS.md 本轮不晋升（NO-PROMOTION）**：L-056 的规则已经住进 `bash_tools.py` 的 docstring，L-057 是工具坑（去处是本文件的家族头），L-055 的裁决 2026-10-24 就落了字。一进一出的额度没有动用。

**变异轮测量**：9 个变异全杀、0 存活，定向跑；还原之后另跑一次全量确认回到基线（430 passed / 5 skipped / 1 failed——那 1 条是 L-055 的已知偶发，单独复跑绿）。定向与全量在这一轮没有可比的红数差，因为定向跑的判据文件本来就覆盖了九条变异的全部被杀点。

收件箱：15 条（L-005 / L-019 / L-037 / L-039 / L-041 / L-043 / L-045 / L-047 / L-048 / L-049 / L-052 / L-054 / L-055 / L-056 / L-057），**到 15 条上限**：下个 change 收新条之前先消化。
### `fix-small-window-compaction-dead-zone` 收尾轮的消化记录（2026-10-23，tasks 9.1）

**先消化**（收件箱 15 条 = 上限，收新条之前）：

- **关闭两条**：L-050（规则在四规 #4 与 AGENTS.md 变异段里本来就写着，与 L-042 / L-027 同一理由；本轮没有新外部依赖、没有新证据）；L-043（它是 Active Lesson 5「文本文件绝不经 PowerShell 往返」的一个实例，BOM 那一半从 M5 挂到现在没有新证据，要动它得先有人裁决配置文件的编码方言）。
- **合并三组**：L-041 与 L-053 并进 L-036——「值错了这条还红吗」「投影规则的两半都要判」判的是同一件事；L-052 并进 L-048——跨段与跨回合是同一件事，都是「新入口里那个从没发生过的形状」；L-037 并进 L-039——「修完 bug 全量全绿」与「绿着到的守卫」是同一族的两个面。
- 消化后开放 9 条：L-005 / L-019 / L-036 / L-039 / L-045 / L-047 / L-048 / L-049 / L-054。

**补证据六条**：L-019（又踩一次：变异脚本 `git checkout --` 还原之后直接 edit 报「file has not been read」，先 read 才通）；L-039（4.1 与 2.3 两条判据的红不是当场踩的——4.1 把溢出判定临时改回 `reading > line` 才看到 `assert 4 == 0`，2.3 的红只在措辞那一半；两条都写明在 `tasks.md` 与提交信息里）；L-045（计划里三个数值在实现与工具上限下走不到：`--window 60000 --reserve 100` 被旧启动校验挡掉、`--window 100000` 读 `huge.md` 撞不到溢出、`-p` 传不进 24 万字符，逐条写明在 tasks 4.2 与 6.2，没有含糊过去）；L-047（delta 那条「一段都装不下时不发请求」有一半不可达，核对的是 `shadowed_range` 在装配缝上的可达路径清单）；L-049（新实例：venv 的 `minihns.exe` 启动器在 24000 个字符的参数下以 `0xC0000005` 崩、无输出无日志，同一参数走 `python.exe -m mini_harness.cli.main` 正常——判 CLI 行为不能读启动器那一位）；L-054（本轮真实端点三跑都是短会话，「会话进行中」类判据本轮没有，不算空跑也不算通过）。

**新收三条**：L-055（判据晚于实现落地时，用「临时改回旧实现 → 跑 → 确认红 → 还原 → 确认工作树干净」实证它红过）；L-056（写场景时先算每个断言在哪个 seam 上可达，走不到的那一半要么删掉要么在规格里写明「除非」）；L-057（真端点验收与 UAT runbook 的窗口数值按 provider 回报倒推、按 `read` 的行数上限算，撑上下文用「模型读一个大文件」不用巨型 `-p`）。

**AGENTS.md 本轮不晋升**：三条新收的分别与 L-039 家族、L-045、L-049 同族，都是既有家族的新一例，不占额度。

**本 change 的提交纪律欠账**：`cb18701`（task 4.1，**实现提交**）信息里没有门禁行——它跑了红绿循环，缺的是记录不是没跑；`bddd769` 的门禁行写着「这一轮覆盖 4.1 与本提交」，算把那一笔补了一半。`0e4c6bc`（5.2–5.3 + 6.1–6.4）与 `278685c`（5.1 + 8.1）两条没有门禁行，且前者打包六个 task 跨 seam ⑥ 与真实端点文档、没写打包理由。`d952115` 的门禁行记不全（只有 mypy 与 `test_context_budget.py` 20 条，没有覆盖率与 ruff）。另：`d952115`…`bb570ee` 这一串提交到本轮结束仍未推 `origin`。

**两轴之后又补的一轮（tasks 10.1–10.7）**：`code-review` 两轴跑在 `db61a20...HEAD` 之上，查出「两条触发路径共用 `_context_overflow`，可只有估算那一侧的 `detail` 给三个数」——delta 里写着 SHALL，实现只做到一半。10.1 那条判据**当场踩红**（`assert "压力预算 69900" in 'provider 报出上下文超限且无可遮蔽的内容：HTTP 400 上下文超限'`），是本轮唯一一次顺序正确的红，L-055 因此有了反例：判据写在实现之前就不需要「临时改回旧实现」那一套实证。补完 10.1–10.3 之后重跑变异：M2 从 12 红涨到 **28 红**（`trigger_line` 与 `summary_budget` 改调 `pressure_budget` 之后，写歪一处就打歪触发线两条判据与摘要请求预算那一族判据——「一处事实」不是口号，是变异半径），M3 从 3 红涨到 4 红，新增的 M6（provider 出口摘掉那三个数）被新判据一条杀掉，没有存活的变异。**流程欠账连续两轮是同一笔**：变异轮跑在两轴之前，代价连续两轮都是重跑，记在 `docs/adr/0002` 的本 change 两节。

收件箱：12 条（L-005 / L-019 / L-036 / L-039 / L-045 / L-047 / L-048 / L-049 / L-054 / L-055 / L-056 / L-057），空闲 3 条。

### L-055
- Date: 2026-10-23
- Context: change `fix-small-window-compaction-dead-zone` 的 tasks 4.1 与 2.3
- Observation: 判据写在实现之后，红就踩不到了，而「没有红」这件事本身要实证。4.1 那条 seam ⑥ 判据落在 2.2 的绿之后，2.3 的三条数值断言落在 2.1–2.2 之后。4.1 靠把 `turn_loop.py` 那一行临时改回 `if reading > line:` 才看到 `assert 4 == 0`；2.3 的红只有措辞那一半——两条溢出判据都红在 `assert "触发线 4364" in …`，实际 detail 里已经有压力预算那个数。
- Evidence: `openspec/changes/fix-small-window-compaction-dead-zone/tasks.md` 的 4.1 与 2.3 两条写明红是怎么来的；临时改动还原后 `git status --short -- src/mini_harness/loop/turn_loop.py` 为空。
- Next use: 判据晚于实现落地时，用「临时改回旧实现 → 跑 → 确认红 → 还原 → 确认工作树干净」实证它红过，并把这一句写进 tasks 与提交信息，不含糊过去。
- Promotion candidate: 与 L-039 家族（绿着到的守卫）同族，本轮不占 AGENTS.md 额度
- Status: inbox

### L-056
- Date: 2026-10-23
- Context: 同一 change 的 delta 里「一段都装不下时不发请求」那条场景
- Observation: 一条场景可能有一半走不到。「该回合照常装配」这一半在装配缝上不可达：摘要请求的预算就是压力预算，而被遮蔽的那一段是对话体的子集——那一段单独超过压力预算时，整份读数必然也超过。写判据时只断言了可达的那一半，不可达的那一半留在规格里。
- Evidence: delta 的措辞已加「除非预算读数本身超过压力预算」；`context/budget.py::shadowed_range` 在装配点上只有一条 `return None` 的可达路径（整段对话体装得进 `retain_line`）。
- Next use: 写场景时先算一遍它的每个断言在哪个 seam 上可达；走不到的那一半要么删掉，要么在规格里写明「除非」。
- Promotion candidate: 与 L-045（计划里的枚举值与数值先对齐规格与实现上限）同族，本轮不占额度
- Status: inbox

### L-057
- Date: 2026-10-23
- Context: 同一 change 的真实端点验收 tasks 6.2 与 6.3
- Observation: 真端点上的窗口数值要按 provider 回报算、按工具的上限算，不能按估算算。三件实测：`--window 4000 --reserve 100` 加 15400 个字符的追加系统提示，估算 3850、端点回报 8700，第一次装配就溢出（中文实测约 1.3 字符一个 token）；`--window 100000` 读一个 405949 字符的文件撞不到溢出，因为 `read` 默认只回 2000 行而那个文件有 3300 行；venv 的 `minihns.exe` 启动器在 24000 个字符的参数下以 `0xC0000005` 崩、无输出无 `session/start`，同一参数走 `python.exe -m mini_harness.cli.main` 正常。
- Evidence: `docs/verification/fix-small-window-compaction-dead-zone-real-endpoint.md`（会话 `00dfb231b9eb445e95d01be466d1d02a` / `bfe6d7ae75eb422fa370cf088b04c304` / `474d8e4c59b64f8ea97304cdfc0fba73`）。
- Next use: 真端点验收与 UAT runbook 里「把上下文撑大」一律用「模型读一个大文件」，先数文件行数与 `read` 的行数上限，不用巨型 `-p`；窗口数值按回报倒推，不按 `CHARS_PER_TOKEN = 4` 倒推。
- Promotion candidate: 与 L-049（工具与环境事实，去处是 runbook 写法与 ADR）同族，本轮不占额度
- Status: inbox

### `add-key-driven-default-provider` 收尾轮的消化记录（2026-10-23，tasks 9.1）

**先消化**（收件箱 15 条 = 上限，收新条之前）。并行分支 `fix-small-window-compaction-dead-zone` 同一轮做的是
同一批决定，合并时两节的消化记录要核对——两条分支都从 `01573b4` 分叉、都动这一节。

**关闭两条**：L-050 关闭为 `rejected`（四规 #4「修 bug 先写能复现它的测试」与流程节的变异段本来就写着「先写
它失败时怎样」；本轮没动 `httpx` 也没动 `aiohttp`，没有新外部依赖、没有新证据）；L-043 关闭（它是 Active
Lesson 5「文本文件绝不经 PowerShell 往返」的一个实例，配置文件 BOM 那一半从 M5 挂到现在没有新证据，要动它
得先有人裁决配置文件的编码方言——那笔账挂在 ADR-0018 的 Consequences 里，不是收件箱该常驻的事）。

**合并三组**：L-041 与 L-053 并入 L-036——「值错了这条还红吗」与「投影规则的两半都要判」判的是同一件事
（断言的一侧必须是另一个来源的值）；L-052 并入 L-048——跨段与跨入口是同一件事，都是「这个入口里从没发生过
的那件事」；L-037 并入 L-039——「修完 bug 全量全绿」与「绿着到的守卫」是同一族的两个面，都要在提交信息里
如实标注它不是红绿对。

**留存九条，各补一条本轮证据**：L-005（本轮两处词表都有「改它就红」的判据：`PROVIDER_NAMES` 与
`PROVIDER_PRESETS` 的 parity 判据、help 里那四个数值取自 `loop/settings.py` 的常量而不是 help 自己写一份）、
L-019（又踩一次：`edit` 的 `old_string` 以下一段的首行作锚，把紧随的 `def` 行吃掉，`test_cli_provider.py`
返工一次）、L-036（10.1 那条判据两侧不同源：一侧是 `--help` 的输出，一侧是模块常量本身）、L-039（10.3 的
parity 判据与 10.2 的 WHEN 补强都是**绿着到的**，提交信息里如实标注；10.3 那条的价值在「词表加名字而预设表
没跟上」时兑现）、L-045（10.5 那两条 scenario 的 THEN 写在 payload 上、mock 侧做不到，写明分工而不是含糊
过去；`MINIHNS_API_KEY` 在本机进程环境里不存在是实测过的前置条件）、L-047（delta 那句「设置类 flag 的说明
里写出该项当前的默认」是全称量词，两轴按 flag 清单逐处核对才发现 11 个 flag 一行说明都没有）、L-048（本轮
的「新入口」不是新命令而是**词表加一个合法名字**：`deepseek` 从非法变合法，旧判据里把它当反例的两处必须动
——这是「常见形状 vs 从没发生过的那件事」的另一型，新收的 L-058 是它的判据侧）、L-049（两条新实例：变异
M4 之下 mock 判据真去连 `https://api.openai.com/v1`、全量跑从 3 分 15 秒涨到 4 分 02 秒；变异 runner 解析
`FAILED` 行写成 `line.split(" ")[0]`，两轮计数逐条相同而第一轮只有计数没有判据名字，重跑一次 12 分钟）。
L-054 本轮没有新证据：两场真实端点判的都是装配与 payload，不需要「在会话进行中」做的事。

**新收三条**：L-058、L-059、L-060。**编号说明**：L-055 至 L-057 由并行分支
`fix-small-window-compaction-dead-zone` 占用（那条分支的 L-055 正是「红状态不可达时用临时改回旧实现那一套」）；
两条分支各自从 `01573b4` 分叉，`docs/lessons.md` 与 `docs/CURRENT.md` 预期冲突，**编号预留比事后重编号便宜**。

**AGENTS.md 一进一出（tasks 9.2）**：一进是技术选型那句「密钥只走环境变量（默认 `DEEPSEEK_API_KEY`，
`--api-key-env` 指定变量名）」——HEAD 上默认变量随 provider 而定，那句话与代码矛盾；一出是同文件「MVP 分两
阶段」一节里与文件开头完全重复的两处路径引用（`docs/CURRENT.md` 与 `docs/roadmap.md` 各留一处）。**这不是
lesson 晋升**：改的是与代码矛盾的一句既有事实。本轮不晋升 lesson——三条候选（L-058 / L-059 / L-060）分别挂在
Active Lesson 1、L-045、L-049 家族下面，都不够独立到值得挤掉现有五条里的任何一条。

**提交纪律的欠账记进 ADR-0002，不在这里立规则**：`5a17fa2` 打包 5.1–5.4 四个 task 没写理由；变异轮跑在两轴
之前（连续第三轮）；`settings.py` / `layering.py` / `cli/main.py` 的注释从 `7cc41cd` 起引用 ADR-0027，而那份
ADR 到 9.2 才提交；已提交的 `tasks.md` 三处引用本分支不存在的 L-055。都在 `docs/adr/0002` 的本 change 两节。

收件箱：15 条（L-005 / L-019 / L-036 / L-039 / L-045 / L-047 / L-048 / L-049 / L-054 / L-058 / L-059 / L-060 / L-061 / L-062 / L-063），**到 15 条上限**：下个 change 收新条之前先消化。

### L-058
- Date: 2026-10-23
- Context: `add-key-driven-default-provider` 组 3——`deepseek` 从「非法 provider 取值」变成合法名字
- Observation: 扩充一个词表时，既有判据里把这个词当**反例**的地方要逐处核对，而且「还绿」不等于「还判那件事」。本轮两处拿 `deepseek` 当未知 provider 的例子：`test_cli_run.py::test_unknown_provider_is_rejected` 红过一次（`assert 'UNKNOWN_PROVIDER' in 'INVALID_ARGUMENT: 环境变量 DEEPSEEK_API_KEY 未设置或为空…'`），`test_integration.py` 那一处**从来没红过**——它断言退出码 2 与 stderr 含某个词，`deepseek` 变合法之后它靠「缺密钥」拿到同样的退出码与同样的词，判的已经不是那件事了
- Evidence: 两处例子改成 `--provider claude`（提交 `0e16d66`）；`tests/test_cli_provider.py::test_unknown_provider_is_exit_2_and_creates_no_log` 加一条 `assert "deepseek" in result.stderr`，把新词表钉在反例判据里
- Next use: 词表加一个值时，grep 那个值在 `tests/` 里的每一处出现，逐处问一句「它现在判的还是那件事吗」；只红过的那处容易找，没红过的那处只能靠 grep
- Promotion candidate: 与 Active Lesson 1（每个值可达）与 L-047（全称量词按清单核对）同族，本轮不占 AGENTS.md 额度
- Status: inbox

### L-059
- Date: 2026-10-23
- Context: 同一 change 组 2「`MINIHNS_API_KEY` 在场决定默认 provider」的 seam ⑥ 判据
- Observation: 「环境决定默认值」这类判据不能依赖跑它的那个环境。本机进程环境里 `MINIHNS_API_KEY` 不存在（实测），所以「裸跑默认 mock」在裸 `os.environ` 下会绿——它绿的是本机恰好没有那个变量，不是规则。判据一律显式构造环境：先 `pop("MINIHNS_API_KEY")` 再写假值，本机两个真实变量都不继承
- Evidence: `tests/test_cli_provider.py` 的 `_env_without_default_key()`；seam ② 那三条直接传环境字典（`{}` / `{"MINIHNS_API_KEY": ""}` / `{"MINIHNS_API_KEY": "sk-…"}`），未设与空串是同一条判据的两半
- Next use: 任何「读环境」的默认值判据都要跑到「未设」「设为空串」「设为有值」三种环境，且不在判据里继承本机环境；写判据之前先实测本机环境里那个变量在不在
- Promotion candidate: 与 L-045（判据的前置条件先核实）同族，本轮不占 AGENTS.md 额度
- Status: inbox

### L-060
- Date: 2026-10-23
- Context: 同一 change 的变异轮 M4（把「缺 model 当场失败」那条检查撤掉）
- Observation: 变异会让 mock 判据真出网。`test_openai_without_a_base_url_does_not_run_on_the_deepseek_default` 与 `test_a_bare_run_with_the_key_present_defaults_to_openai` 的 argv 里没有 `--base-url`，而 openai 预设给的就是 `https://api.openai.com/v1`；撤掉那条检查之后这两条真向公网发请求（假密钥），全量跑从 3 分 15 秒涨到 4 分 02 秒。判据的形状只能这样立——它判的正是「没给 `--base-url` 时用的是 openai 预设的地址」
- Evidence: `docs/verification/add-key-driven-default-provider-mutation.md` 的代价一节；`.tmp/mutB/results2.json`
- Next use: 变异轮之前先扫一遍「哪些判据的 argv 里没有端点地址」，把出网代价写进 mutation 文档；CI 无网络时这类变异可能因连接超时而不是因断言失败被杀，那是假阳性，要在记录里写明它被杀的方式
- Promotion candidate: 与 L-049 家族（本机环境伪装成缺陷）同族，本轮不占 AGENTS.md 额度
- Status: inbox

### L-061
- Date: 2026-10-27
- Context: `h1-host-session-api` 两轴审查——SSE 的 CORS 头
- Observation: 中间件在 `await handler(request)` 返回之后才 `response.headers.update(...)`；`_events` 在 handler 内部就 `prepare` 并发流了，头早已发出去。带 `Origin: null` 的浏览器因此拿不到 `Access-Control-Allow-Origin`，而同一份中间件对普通 JSON 响应是对的。**流式响应必须在 `prepare` 之前自己把该加的头加好；中间件的事后处理只覆盖非流响应**
- Evidence: `cli/host.py::_events` 在 `prepare` 前 `_cors_headers`，中间件改成 `if origin is not None and not response.prepared`；判据 `test_the_event_stream_carries_cors_headers`；两轴审查的 Spec 轴原文
- Next use: 任何 SSE / 长连接端点，先列出「谁在什么时候发头」；跨域、缓存、内容类型这些头都在 prepare 前设置，不要留给中间件事后补
- Promotion candidate: 与「流式响应的生命周期」同族，等 H2 再判是否占 AGENTS.md 额度
- Status: inbox

### L-062
- Date: 2026-10-27
- Context: 同一 change 的「段等在审批上时取消」
- Observation: `Future[bool]` 表达不了第三种结论 `UNAVAILABLE`。取消时把 pending future `set_result(False)`，门只能回 `DENIED`，日志写 `approval/response(DENIED)`——把「没人回答」冒充成「人拒绝了」。改成 `Future[bool | None]`、`None` 表示不可问人，取消/关停都送 `None`，门再按 `stopping` 兜一层
- Evidence: `HostApprovalGate` / `cancel_session` / `shutdown`；判据 `test_cancel_while_waiting_for_approval_is_unavailable` 与 `tests/test_host_approval.py` 的超时/不读 stdin 两条；变异 M3（门立刻批准）红 5 条
- Next use: 只要接口的取值域里有「不可用/不知道」，就不要用 bool 或 `None` 兼表两种原因；先定三态，再写分支
- Promotion candidate: 与 L-052（`None` 兼表两种原因）同族，本轮不占 AGENTS.md 额度
- Status: inbox

### L-063
- Date: 2026-10-27
- Context: 同一 change 的 `_run_segment` 失败判定
- Observation: 两轴审查建议把 `failed = stop_reason not in STOP_REASONS` 改成 `failure_code is not None`，理由是 design D6 说「内核失败看 `failure_code`」。但 `FENCE_DENIED` / `CONTEXT_WINDOW_EXCEEDED` 也带 `failure_code`，它们只停段、会话仍然 `idle`；照审查改，审批被拒的会话会被标成 `ended`，`_wait_until_idle` 当场超时。内核失败的正确判据仍是停止理由词表，`failure_code` 只是「这个段带了失败细节」
- Evidence: `test_cancel_while_waiting_for_approval_is_unavailable` 在错误改法下超时；还原后 34 passed / 1 skipped
- Next use: 审查意见也要拿判据验；把可空字段当失败谓词之前，先找出它的每一个生产者（`_segment_failure` 会给围栏与溢出也写 `failure_code`）
- Promotion candidate: 与 L-045（判据的前置条件先核实）同族，本轮不占 AGENTS.md 额度
- Status: inbox

### L-064
- Date: 2026-10-28
- Context: H2 5.1 的 SSE 合流与 8.1 真实端点
- Observation: `test_the_event_stream_mixes_durable_and_delta_frames` 只断言了 delta 在 `model/request` 之后、`model/response` 之前，**顺序正确但延迟到整段结束**；host 只在遇到 `model/response` 时排空 delta 队列，真实端点首帧因此 1.2 s，直到 S1 计时才暴露。另一个无效变异（把 `model/delta` 写进日志）在 `/health` 前就起不来，杀它的是启动失败而不是判据
- Evidence: 修复提交 `f4b60a2`；真实端点修复前 `first_delta_s=1.219/1.078`，修复后 `0.734/0.406`；变异记录 `docs/verification/h2-streaming-and-event-echo-mutation.md`
- Next use: 流式判据要分开「顺序」与「到达时机」；排序测试全绿不代表没有缓冲。变异必须让目标行为在**运行中**可观察，启动期就崩的改法不算杀死
- Promotion candidate: 与 L-003（写下即绿是危险信号）同族，本轮不占 AGENTS.md 额度
- Status: inbox

### L-065
- Date: 2026-10-29
- Context: M10 `m10-compaction-parameters` 把比率从常量改成可配
- Observation: `int(window * ratio)` 不是 `floor(window × ratio)`：`0.7` 的二进制 double 略小于十进制真值，`int(1000 * 0.7)` 会得到 699 而不是 700。默认 `0.8` / `0.16` 恰好偏大，默认判据抓不到；Review 的 Spec 轴用任意比率才暴露
- Evidence: 修复为 `Decimal(str(ratio))` 后 `trigger_line(100, 0, threshold_ratio=0.7, headroom_tokens=0) == 70`、`retain_line(1000, retain_ratio=0.7) == 700`（`tests/test_context_budget.py::test_floors_a_decimal_ratio_without_binary_drift`）
- Next use: 可配比率进入公式时，不要用 `int()` 冒充 floor；先把十进制字面值固定成精确表示，再取 floor。默认值「碰巧对」不能当判据
- Promotion candidate: 与 L-016 的估算取舍同族；本轮不占 AGENTS.md 额度
- Status: inbox

### L-066
- Date: 2026-10-29
- Context: M10 给 `read` 加 50 KiB / 2000 字符单行 / 2000 行窗口
- Observation: 压缩测试用「一整行 50000 个中文字符」构造大工具结果；单行上限把结果截到 2000 字符，token 从 12500 掉到 500，压缩不再触发。判据红的是 fixture 形状，不是压缩逻辑
- Evidence: `test_cli_chat` / `test_cli_replay` / `test_vocabulary_reachability` 的 long.md 改成 500 行 × 100 ASCII 字符后恢复；`test_turn_compaction` 的 untrimmable 用 1000 行 × 100 字符并把窗口降到 10000
- Next use: 给读窗口加 cap 时，所有「靠超大工具结果触发预算」的测试都要检查是否被单行 cap 提前截断；用多行、接近真实文件形状的 fixture
- Promotion candidate: 与 L-016 的估算取舍同族；本轮不占 AGENTS.md 额度
- Status: inbox

### L-070
- Date: 2026-11-05
- Context: M11 给 fold 加前缀缓存
- Observation: 只用 `session + 首尾 seq + 条数` 做 cache key 会让不同日志/不同内容在同 seq 形状下碰撞，测试拿到上一份 messages。日志 append-only 不等于“任意同 seq 形状都同内容”；key 必须带内容指纹，或缓存绑定到确有版本的对象
- Evidence: `test_fold_cache_does_not_collide_on_same_seq_with_different_content`；M11 变异 M1
- Next use: 缓存 key 先问“它唯一识别输入吗”，不要拿“通常不会碰撞”的形状当身份
- Promotion candidate: 与 L-069（adapter 边界）同族；本轮不占 AGENTS.md 额度
- Status: inbox

### L-071
- Date: 2026-11-06
- Context: M12 委派工具的取消传播
- Observation: 实现里同时有两条「父取消 → 子取消」的路径：`_race_with_cancel` 会把工具任务 cancel 掉（到达执行器是 `CancelledError`），另外还起了一个监听父取消事件的桥。变异测试把桥删掉，全部判据仍绿——桥是死路径。存活变异不一定缺测试，也可能意味着实现里有一份同义的第二机制
- Evidence: `docs/verification/m12-subagent-delegation-mutation.md` 的 S1；处理是删桥 + 删 `DispatchContext.cancel`（提交 `7372e05`），不是补一条测试
- Next use: 写并发/取消这类「多条路径汇合」的代码前，先写清每条路径把事件送到**哪个形态**（异常、事件、返回值）；同一个事实只留一条送达路径，变异自然能杀死
- Promotion candidate: 与 L-003（写下即绿）同族；本轮不占 AGENTS.md 额度
- Status: inbox

### L-072
- Date: 2026-11-13
- Context: `skill-providers` 收尾的覆盖率门禁
- Observation: `coverage report` 会**消费（合并并删除）全部 `.coverage.*` partial**。只要在 `combine` 之前先跑过一次 `report`（哪怕只是想快速看一眼），下一轮 `combine` 的输入就少一批，报出假低覆盖率：233/282 份时 79%，282/282 份时 95%。`combine --keep` 只在 `report` 之前有效，门禁跑完文件已归零，「留着归档时清」不成立
- Evidence: 四次整轮实测 282 份 → Combined 170 / skipped 112 → 95%（3761/186）；`.coverage.probe` 跑一次 report 后消失；`ADR-0002` 的覆盖率条目与 `docs/CURRENT.md` 的门禁记录
- Next use: 覆盖率异常偏低时**先数 `.coverage.*` 的份数**（整轮约 282）再判断是不是真下降；不要为了「先看一眼」在 `combine` 前跑 `report`
- Promotion candidate: AGENTS.md「覆盖率纪律」段的一句话（「combine 前不得跑 report，异常先数 partial 份数」），需按一进一出处理；本轮先记 inbox
- Status: inbox

### L-073
- Date: 2026-11-13
- Context: M14a 工作区契约 propose 前的 DSH 调研
- Observation: 只查本地 `docs/dsh-reference/` 会把形状写错——那里关于 `agent-instructions` 只有一行配置（`maxBytes: 65536` 与候选文件名），看不出注入位置；查官方 README 才发现指令是**持久 user 消息** + `<system-reminder>` 框，还带着预算丢弃顺序、`Workspace instruction budget` notice 指名路径、无 watcher、`</system-reminder>` 转义等一整层语义。二手汇编能当索引，不能当依据
- Evidence: `docs/reference/workspace-contract.md` 的一手对照；proposal 的注入位置因此从 roadmap 的「受保护头部」改成持久 user 消息
- Next use: propose 前先搜上游仓库 / 包文档（引用带 URL 与 commit）；本地汇编只用来找锚点；两者冲突以一手为准
- Promotion candidate: AGENTS.md「引用纪律」（已就地改）
- Status: promoted



## 2026-12-12 归并前的收件箱原文（L-074–L-180）

2026-12-12 消化：107 条 inbox 合并为 12 条（见 `docs/lessons.md` L-181–L-192）；原文按编号顺序整段保留，供追溯。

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

### L-195 渲染能力依赖的输出格式，必须由系统提示词声明

- Seen: 2026-12-13（V3 UAT 复盘）
- Status: inbox
- Class: 可执行
- Date: 2026-12-13
- LastSeen: 2026-12-13
- Context: `shell-v3-message-render` 的 U3.1/U7.1 首轮判「无代码块」，查到真实端点 `model/response.content` 里只有 `python` / `typescript` 一行、零反引号
- Observation: 壳按 ``` 围栏渲染代码块，但 `SYSTEM_PROMPT` 从没规定过代码片段格式。查一手后：**DSH 根本没有格式条款**（靠客户端只渲染围栏、不修复、不重试），**Codex 只有一句话**（代码样本用围栏 + info string；命令/路径/标识符用行内反引号），也不做格式重试。照 Codex 补提示后，本机 `deepseek/deepseek-chat` 路由仍 0/3 出围栏——合规率由模型/路由决定，不是措辞；替代模型在本环境不可用（400/403）。教训：先查「人家到底靠哪一层」，别把模型侧问题当成提示词问题，也别在渲染层加启发式去替模型兜底。
- Evidence: `docs/verification/shell-v3-message-render-uat.md`、`openspec/changes/prompt-code-fences/proposal.md`、`docs/verification/prompt-code-fences-real-endpoint.md`
- Executor: `tests/test_context_fold.py::test_system_prompt_declares_the_code_fence_format`
- Next use: 新增任何「按格式渲染」的 UI 能力（表格、链接、任务列表）时，先在系统提示词里落一句格式契约并加断言，再写渲染器与 UAT 场次。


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

### L-199 变异轮逐条手动改、逐条还原（一次性）

- Seen: 1
- Status: inbox
- Class: 一次性
- Date: 2026-12-14
- Context: 把六个变异写成脚本「批量改源码 → 跑测试 → git checkout」被沙箱判为不可接受的源码篡改而拒绝；改为用户授权后一次一个 Edit、跑一条用例、立刻用 Edit 还原，并在每轮后核对 `git diff` 为空。
- Evidence: `docs/verification/session-model-switch-mutation.md`；本轮 6/6 被杀。
- Next use: 故意改坏生产源码前先拿明确授权；一次只改一处、还原确认后再进下一处，避免 `git checkout` 连带回滚未提交改动。

### 2026-12-15 合并进 L-184 / L-194 / 一次性丢弃（shell-v5-permission-and-layout）

- **需要额外启动开关的 E2E 必须移出主 Playwright 配置**（原拟 L-197，合并进 L-184）：`permission-switch.spec.ts` 需要宿主双开 `--allow-auto-approval` / `--allow-danger-full-access`；放进主配置会被禁用项挡住而误红。执行器：`shell/playwright.config.ts` 的 `testIgnore` + `playwright.p15.config.ts` 的 `testMatch`。
- **UAT 场次手册要写清前置与折叠态**（原拟 L-198，合并进 L-194）：初判两项 FAIL 都因手册没写「先新建分组」「围栏卡在收起的轮里」，复核 8/8 PASS，实现未改。
- **真实端点用小模型时按轮重试、只认本轮产物**（一次性，不留在收件箱）：OpenRouter `qwen/qwen4-35b-a3b` 偶尔只回文本不调工具；脚本改为标记本轮起点、只取本轮新出现的 `tool/result`，其余场次沿用同一写法。

### 2026-12-21 归档：L-196 / L-197 原文（C-10 Learning Gate 腾出收件箱位）

来源 `docs/lessons.md`；归档原因是收件箱恰满 15 条 / 全文 260 行，两条内容分别由 L-194（E2E 环境）与 L-181（判据钉可观察值）承接，原文留在这里备查。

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

### 2026-12-24 归档：L-183 / L-184 / L-185 / L-192 / L-194 原文（收件箱 15 → 10 条、260 → 197 行）

来源 `docs/lessons.md`；这五条的内容已分别由「规则 ↔ 执行器表」的 enforced / partial 行承接，原文整段留在这里备查：L-183 → `几何与布局判据走 E2E`；L-184 → `覆盖率三步不拆` 与 `E2E 串行 worker`（「真实端点必须显式 `--proxy`」的复现实证留在本条 Reconfirmed 里）；L-185 → `归档前检查`（`scripts/check-change.sh` 把 UAT 的「原始证据」栏与判决值变成结构门禁）；L-192 → `退役节点留 null 断言` 与 `新增 flag 后同步手工 Namespace`；L-194 → `E2E 串行 worker` 与新增用例进独立 Playwright 配置。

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
