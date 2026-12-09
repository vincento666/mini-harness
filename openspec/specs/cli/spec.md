# cli Specification

## Purpose

定义 M1 的命令行外部行为：`minihns run` 与 `minihns replay` 接受什么参数、产出什么可观察输出、失败时返回哪个退出码。
## Requirements
### Requirement: minihns run 一次性完成一个 session

`minihns run` SHALL 一次调用跑完一个 session；参数：`-p/--prompt`（必填、非空）、`--config`、`--workspace`（默认无——未给时会话工作区是会话专属目录，见「默认工作区是会话专属目录」）、`--session-dir`、`--provider`（默认 `mock`）、`--fixture`、`--base-url`（默认 `https://api.deepseek.com`）、`--model`（默认 `deepseek-chat`）、`--api-key-env`（默认 `DEEPSEEK_API_KEY`）、`--max-steps`、`--window`（默认 128000）、`--reserve`（默认 8192）、`--append-system-prompt`、`--events jsonl`、`--sandbox`（默认 `workspace-write`）、`--yes`。`--provider mock` 时 `--fixture` MUST 同时给出，`openai` 时 MUST NOT 被使用。成功时 stdout 打印 session id；会话工作区的绝对路径 SHALL 写 stderr，MUST NOT 写 stdout。

#### Scenario: 缺少 prompt

- **WHEN** 执行 `minihns run` 且不带 `-p`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，且没有创建 session 日志

#### Scenario: 空 prompt

- **WHEN** 执行 `minihns run -p ""`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`

#### Scenario: mock 缺 fixture

- **WHEN** 执行 `minihns run -p "任务" --provider mock` 且不带 `--fixture`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，且没有创建 session 日志

#### Scenario: 成功 run 打印 session id

- **WHEN** 用合法 fixture 执行 `minihns run -p "任务" --provider mock --fixture <f> --yes`
- **THEN** 退出码为 0，stdout 含该 session id，且 `sessions/<session-id>.jsonl` 存在

#### Scenario: openai 带 fixture 是参数错误

- **WHEN** 执行 `minihns run -p "任务" --provider openai --fixture <f>`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，且没有创建 session 日志

#### Scenario: 配置文件里的设置生效于一次 run

- **WHEN** 发现根有一份写满设置的 `mini.config.toml`，用 mock fixture 执行 `minihns run -p "任务" --provider mock --fixture <f> --yes`
- **THEN** 退出码为 0，且 `session/start` 的 payload 取自配置文件里的值而不是内置默认

#### Scenario: 未给 --workspace 时工作区路径在 stderr

- **WHEN** 在临时目录执行一次成功的 run，不传 `--workspace`
- **THEN** stderr 含该会话工作区的绝对路径（`$MINIHNS_HOME/workspaces/<session_id>` 形态），stdout 不含它

### Requirement: run 参数记录进 session/start

系统 SHALL 在 `session/start` 的 payload 里记录本次运行的**有效参数**（层叠之后的结果）：`entry`（`run`、`chat`、`serve`、`host` 或 `subagent`）、`workspace`（绝对路径，记录的是**会话工作区**——围栏根，不因默认值变化而记录启动目录）、`project_root`（绝对路径，记录的是**发现根**——项目锚；默认模式是启动目录，显式 `--workspace` 时是该目录）、`provider`、`max_steps`、`window`、`reserve`、`compaction_threshold_ratio`、`compaction_headroom_tokens`、`compaction_retain_ratio`、`compaction_retain_tokens`、`append_system_prompt`、`goal_policy`（内置 goal 政策段的版本，当前为 `"v3"`）、`sandbox`、`approval`（`ask` 或 `auto`）、`tools`（装配筛出来并送给模型的工具名列表），以及用户 prompt 原文——`entry` 为 `chat` 或 `host` 时 prompt MUST 是空串，人话住在 `user/message` 里。payload MUST NOT 重复携带 `schema_version`。

`project_root` MUST 在发现根存在时由所有入口与子会话写入，子会话 MUST 继承父会话的值；发现根不存在（只可能出现在手工构造设置的测试路径）时 MUST 省略该字段，MUST NOT 用 `workspace` 推导。它 MUST NOT 与 `workspace` 混同，也 MUST NOT 因默认工作区变化而变成会话目录。**本规格的「项目」就是发现根（默认模式的启动目录）**，不是 git root。它只作为项目锚供 `recall` 过滤与审计使用，折叠与 `replay` MUST NOT 读取它。

`goal_policy` MUST NOT 来自配置或 flag：它由内置常量决定，调用方不能关掉或改写政策段。

#### Scenario: payload 与命令行一致

- **WHEN** 执行 `minihns run -p "x" --max-steps 3 --workspace <dir> --sandbox read-only`
- **THEN** `session/start` 的 payload 里 `entry` 为 `run`、`max_steps` 为 3、`workspace` 为 `<dir>` 的绝对路径、`project_root` 也是 `<dir>` 的绝对路径、`sandbox` 为 `read-only`、`approval` 为 `ask`、`prompt` 为 `x`、`goal_policy` 为 `"v3"`

#### Scenario: 默认模式下 workspace 记会话目录

- **WHEN** 不传 `--workspace` 执行一次 run
- **THEN** `session/start` 的 payload 里 `workspace` 是 `$MINIHNS_HOME/workspaces/<session_id>` 的绝对路径，不是启动目录

#### Scenario: 默认模式下 project_root 记启动目录

- **WHEN** 在项目目录 `/p` 下不传 `--workspace` 执行一次 run
- **THEN** `workspace` 是 `$MINIHNS_HOME/workspaces/<session_id>`，`project_root` 是 `/p` 的绝对路径

#### Scenario: 子会话继承项目锚

- **WHEN** 父会话在 `/p` 下派生子代理
- **THEN** 子会话的 `session/start` 的 `project_root` 与父会话相同

#### Scenario: 四个入口写同一个项目锚

- **WHEN** 在 `/p` 下分别用 `run`、`chat`、`serve`、`host` 各开一个会话
- **THEN** 四个 `session/start` 的 `project_root` 都是 `/p` 的绝对路径，`workspace` 各自按默认值记会话目录

#### Scenario: 旧日志没有 project_root 仍可 replay

- **WHEN** 对一份没有 `project_root` 字段的旧日志执行 `replay`
- **THEN** 折叠结果与日志里的 `context/assembled` 逐点相等

#### Scenario: 政策版本不可由调用方覆盖

- **WHEN** 配置文件写 `goal_policy = "off"` 或命令行尝试给同名 flag
- **THEN** 配置键不存在（按未知键拒绝或忽略的既有规则）；`session/start.goal_policy` 仍是 `"v3"`

### Requirement: 端点与密钥事实记录进 session/start

`provider` 为 `openai` 时，`session/start` 的 payload 还 SHALL 记录 `base_url`、`model` 与 `api_key_env`（**环境变量的名字**，不是它的值）。payload MUST NOT 记录密钥的值或任何 Authorization 内容。

#### Scenario: openai 的端点、模型与密钥变量名进 payload
- **WHEN** 执行 `minihns run -p "x" --provider openai --base-url http://127.0.0.1:8300/v1 --model qwen3.8-flash-next-iq3_xxs --api-key-env MINIHNS_KEY`，且 `MINIHNS_KEY` 已设
- **THEN** `session/start` 的 payload 里 `provider` 为 `openai`、`base_url` 为所给地址、`model` 为 `qwen3.8-flash-next-iq3_xxs`、`api_key_env` 为 `MINIHNS_KEY`，且整份日志里找不到 `MINIHNS_KEY` 的值

### Requirement: --events jsonl 输出与日志逐行相同的事件流
系统 SHALL 在 `--events jsonl` 时把与日志文件内容逐行相同的事件 JSON 写到 stdout，使 CLI 输出本身可被重放；此时 stdout MUST NOT 额外打印 session id 行或其它非事件行（session id 由每条事件记录的 `session_id` 携带）。

#### Scenario: stdout 与日志逐行相等
- **WHEN** 一次成功的 run 带 `--events jsonl`
- **THEN** stdout 的行数与日志行数相同，且逐行解析后的对象相等

### Requirement: minihns replay 逐点重算折叠并断言相等
系统 SHALL 提供 `minihns replay <session-id>`：定位该 session 的日志，对日志里每一条 `context/assembled` 用它之前的日志前缀重算折叠结果，并与该记录的 payload 逐字段比对；重算的入参 MUST NOT 取自该点之后的事件，且 MUST 全部可从该前缀派生（含当时的工具名列表）。replay SHALL 打印逐步序列与最后一次装配的上下文；没有任何装配点时 SHALL 打印一行说明并以退出码 0 结束。replay MUST NOT 调用 Provider，MUST NOT 修改被重放的日志，也 MUST NOT 执行任何工具。重放不一致时 MUST NOT 往被重放的日志追加任何事件（含 `error/*`）：只往 stderr 写一行 `REPLAY_MISMATCH: <detail>` 并以退出码 1 结束。`error/replay` 不在事件词表里、从不进日志，是「每个非零退出都有 `error/*`」的例外之一（见 ADR-0001）。

#### Scenario: 每个装配点都重算相等
- **WHEN** 先跑一次带工具调用与审批记录的 run，再对同一 session id 执行 replay
- **THEN** 日志里每条 `context/assembled` 都与其前缀的重算结果逐字段相等，replay 以退出码 0 结束

#### Scenario: 装配点不一致是失败结果
- **WHEN** 被重放的日志里某条 `context/assembled` 与其前缀的重算结果不一致
- **THEN** replay 往 stderr 写一行 `REPLAY_MISMATCH: <detail>`（含该记录的 `seq`）并以退出码 1 结束；被重放的日志既不被改写、也不被追加

#### Scenario: replay 不重新调用模型
- **WHEN** 对一个用 mock fixture 跑出的 session 执行 replay
- **THEN** 过程中没有任何 Provider 调用发生，且工作区里没有任何文件被创建或修改（replay 也不执行工具）

#### Scenario: 没有装配点的日志不是重放不一致
- **WHEN** 被重放的日志里没有任何 `context/assembled`（第一次装配之前就溢出或取消收尾）
- **THEN** replay 打印逐步序列与一行「没有装配点」的说明、不打印最后一次装配的上下文，并以退出码 0 结束

### Requirement: 未知 session id 是参数错误
当 `minihns replay` 的 session id 在 session 目录里没有对应日志文件时，系统 SHALL 以退出码 2 结束并在 stderr 输出 `SESSION_NOT_FOUND` 与所查找的路径。

#### Scenario: session id 不存在
- **WHEN** 执行 `minihns replay does-not-exist`
- **THEN** 退出码为 2，stderr 含 `SESSION_NOT_FOUND`

### Requirement: 退出码只取自固定表
系统 SHALL 只用固定退出码：0 成功、1 模型或内部错误、2 参数错误、3 围栏拒绝或审批被拒、4 上下文预算溢出、5 用户取消。除参数错误（发生在 session 开始之前）、日志不可写、以及 replay 不一致这三种情况外，每个非零退出 SHALL 有对应的 `error/*` 事件。3 与 4 都是可达码：`stop_reason: FENCE_DENIED` 映射到 3，`stop_reason: CONTEXT_WINDOW_EXCEEDED` 映射到 4。一次性入口（`minihns run` 与 `minihns serve --http`）里会话收尾就是这次进程的退出码；`minihns chat` 里轮级收尾（`ABORTED`、`FENCE_DENIED`、`MAX_STEPS`、`CONTEXT_WINDOW_EXCEEDED`、`PROVIDER_ERROR`）MUST NOT 结束进程，会话收尾（EOF 或提示符上取消）的退出码 SHALL 是 0。

#### Scenario: 每个失败都落在表内
- **WHEN** M2 的任一失败场景发生
- **THEN** 退出码属于 {1,2,3,4,5}，且退出码非 2 时日志里有 `error/*` 记录

#### Scenario: 围栏拒绝映射到退出码 3
- **WHEN** 一次 run 以 `stop_reason: FENCE_DENIED` 结束
- **THEN** 退出码为 3，且日志里有 `error/fence` 记录

#### Scenario: 日志不可写时只有 stderr
- **WHEN** session 目录不可写导致日志无法创建
- **THEN** `minihns run` 以退出码 1 结束、stderr 含 `LOG_WRITE_FAILED` 与失败路径，且不要求存在 `error/*` 事件

#### Scenario: Ctrl-C 是取消结果
- **WHEN** `minihns run` 运行期间收到 Ctrl-C（SIGINT）
- **THEN** 取消信号被置位，日志以 `error/abort`、`step/end`（`stop_reason: ABORTED`）与 `session/end` 收尾，进程以退出码 5 结束且没有未捕获异常

#### Scenario: M1 不产生保留码
- **WHEN** 跑通 M1 的既有 mock 场景（不含会改动的工具）与既有失败场景
- **THEN** 没有任何 run 以 3 或 4 退出

#### Scenario: M2 不产生保留码 4
- **WHEN** 跑完 M2 新增的全部成功与失败场景
- **THEN** 只有围栏或审批被拒的场景以 3 退出，没有任何 run 以 4 退出

#### Scenario: 预算溢出映射到退出码 4
- **WHEN** 一次 run 以 `stop_reason: CONTEXT_WINDOW_EXCEEDED` 结束
- **THEN** 退出码为 4，且日志里有 `error/context` 记录

#### Scenario: chat 的正常收尾是 0
- **WHEN** 一次 `minihns chat` 以 EOF 结束，且其中某一轮以 `FENCE_DENIED` 收尾
- **THEN** 进程退出码为 0，日志里 `error/fence` 在盘上而 `session/end` 的 `stop_reason` 是 `MODEL_COMPLETED`

### Requirement: provider 选择与密钥是装配的必需项

系统 SHALL 接受 `mock`、`openai`、`deepseek`、`openrouter` 四个 provider 取值，其它取值 SHALL 以退出码 2 结束、stderr 含 `UNKNOWN_PROVIDER`，且 MUST NOT 创建 session 日志。密钥 SHALL 只从 `api_key_env` 指定的环境变量读取；该项未显式给出时默认变量名随预设而变（`openai` 是 `MINIHNS_API_KEY`、`deepseek` 是 `DEEPSEEK_API_KEY`、`openrouter` 是 `OPENROUTER_API_KEY`），未设或为空时 SHALL 以退出码 2 结束、stderr 含 `INVALID_ARGUMENT` 与该变量名，且 MUST NOT 创建 session 日志、MUST NOT 发出任何 HTTP 请求。密钥 MUST NOT 出现在命令行参数、stdout、stderr、session 日志或 `session/start` 的 payload 里。

#### Scenario: 未知 provider
- **WHEN** 执行 `minihns run -p "x" --provider claude`
- **THEN** 退出码为 2，stderr 含 `UNKNOWN_PROVIDER`，且没有 session 日志

#### Scenario: 密钥变量未设是参数错误
- **WHEN** `--api-key-env` 指向的环境变量未设，执行 `--provider openai` 的 run
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT` 与该变量名，没有 session 日志，也没有发出请求

#### Scenario: 密钥只进请求头
- **WHEN** `--api-key-env` 指向的变量已设，一次 openai run 跑完
- **THEN** 请求带上了该密钥，而 stdout、stderr 与该 session 的日志里都不含它

#### Scenario: deepseek 预设走自己的默认变量
- **WHEN** `MINIHNS_API_KEY` 未设、`DEEPSEEK_API_KEY` 已设，执行 `minihns run -p "x" --provider deepseek`
- **THEN** 装配成功，`session/start` 的 payload 里 `provider` 为 `deepseek`，且请求打到 `https://api.deepseek.com`

#### Scenario: openrouter 只要一个 flag
- **WHEN** `OPENROUTER_API_KEY` 已设，执行 `minihns run -p "x" --provider openrouter`，不给 `--base-url`、`--model`、`--api-key-env`
- **THEN** 装配成功，`session/start` 的 payload 里 `provider` 为 `openrouter`、`model` 为 `qwen/qwen3.8-27b`、`base_url` 为 `https://openrouter.ai/api/v1`，请求打到 OpenRouter

#### Scenario: openrouter 的默认模型可被覆盖
- **WHEN** `--provider openrouter --model 别的模型`
- **THEN** 生效的 `model` 是显式给的那个；`base_url` 与 `api_key_env` 仍由预设补齐

### Requirement: 配置层失败都在 session 开始之前
配置文件非法、`--config` 指向的路径不存在、工具白名单里的未知名、以及 openai 路径缺失密钥时，系统 SHALL 以退出码 2 结束、往 stderr 写 `INVALID_ARGUMENT`，且 MUST NOT 创建 session 日志、MUST NOT 追加任何事件。这一类失败与既有的参数错误同形，是「每个非零退出都有 `error/*`」的例外之一。

#### Scenario: 配置层失败没有日志
- **WHEN** 上述任一配置层失败发生
- **THEN** 退出码为 2、stderr 含 `INVALID_ARGUMENT`，且 session 目录里没有任何新文件

### Requirement: 非零退出在 stderr 说清楚
一次性入口（`minihns run` 与 `minihns serve --http`）以非 0 退出时，系统 SHALL 往 stderr 打印一行，含造成这次退出的失败码。当该失败结果带非空 `detail` 时那一行 SHALL 含那句 `detail`；当 `detail` 为空时那一行 MUST NOT 以冒号结尾、MUST NOT 带空说明（只有失败码本身）。这一行 MUST NOT 写进事件日志，也 MUST NOT 出现在 stdout。`minihns chat` 的轮级收尾不适用这一条（会话收尾退出码是 0，见 `chat-repl`）。

#### Scenario: 取消收尾的 serve 那一行不是悬空冒号
- **WHEN** `minihns serve --http` 的会话进行中收到取消信号，进程以退出码 5 结束
- **THEN** stderr 里有一行含 `ABORTED`，该行不以冒号结尾，日志以 `error/abort` 收尾

#### Scenario: 有 detail 时带上那句说明
- **WHEN** `minihns run` 以 `stop_reason: CONTEXT_WINDOW_EXCEEDED` 结束、造成它的失败结果带着「无可遮蔽的内容，预算读数 <n> 已超过触发线 <m>」
- **THEN** stderr 那一行含 `CONTEXT_WINDOW_EXCEEDED` 与那句非空 `detail`，退出码为 4

#### Scenario: 那一行不是日志的投影
- **WHEN** 一次性入口以非 0 退出
- **THEN** stdout 上没有那一行，该会话的日志里也没有为打印它而存在的记录

### Requirement: 运行平台事实记录进 session/start
系统 SHALL 在 `session/start` 的 payload 里记录本次运行的平台事实 `platform`：`os`（运行所在操作系统的名字）与 `shell`（`bash` 工具实际用来执行命令的 shell 形态）。`run`、`chat`、`serve` 三个入口 SHALL 都记录。`platform` MUST NOT 是命令行开关或配置文件里的键，也 MUST NOT 记录密钥、环境变量值或用户名。

#### Scenario: run 记下 os 与 shell
- **WHEN** 执行 `minihns run -p "x" --workspace <dir>`
- **THEN** `session/start` 的 payload 里 `platform` 含非空的 `os` 与 `shell`，且 `shell` 与这份日志里 `bash` 实际执行命令用的形态一致

#### Scenario: chat 与 serve 同样记录
- **WHEN** 分别跑一次 `chat`（EOF 退出）与一次 `serve`
- **THEN** 两份日志的 `session/start` payload 里都有 `platform`，且两处的 `os` 与 `shell` 相同

#### Scenario: 平台事实不来自可配置性
- **WHEN** 不给任何命令行开关、也不给配置文件
- **THEN** `session/start` 的 payload 里 `platform` 仍非空，且 `os` 与 `shell` 都有值

### Requirement: --help 写出设置类 flag 的默认值
`minihns run --help`、`minihns chat --help` 与 `minihns serve --help` SHALL 在设置类 flag 的说明里写出该项当前的默认，且 MUST NOT 写出任何密钥的值。`--provider` 那一行 SHALL 写明生效规则而不是一个固定词：未给 `--provider` 时按 `MINIHNS_API_KEY` 是否已设且非空选 `openai` 或 `mock`。`--api-key-env` 那一行 SHALL 写明默认变量名随预设而变。

#### Scenario: --provider 那行写着生效规则
- **WHEN** 执行 `minihns chat --help`
- **THEN** 输出里 `--provider` 的说明同时含 `mock`、`openai`、`deepseek` 与 `MINIHNS_API_KEY` 这四个词

#### Scenario: 默认值说明里没有密钥值
- **WHEN** `MINIHNS_API_KEY` 已设且执行任一 `--help`
- **THEN** 输出里不含该变量的值，只含变量名

#### Scenario: 数值与档位那几行写着内置默认
- **WHEN** 执行 `minihns run --help`
- **THEN** `max-steps`、`window`、`reserve`、`sandbox` 四行的说明里各写出该项的内置默认，且写出的值就是内置默认本身，不是 help 里另抄的一份数字

### Requirement: `/goal` 命令查看目标并做五个动作

`minihns chat` 与 host 的命令面 SHALL 支持 `/goal`、`/goal pause`、`/goal resume`、`/goal complete`、`/goal clear`、`/goal edit <新正文>`。会话内命令 MUST NOT 接受 `--flag` 形式的参数：带参数的定义编辑归 CLI 的 `minihns goal <session_id> edit [--max-rounds N] [正文]`（C 方案，2026-11-23）。

- `/goal` MUST 只读：打印当前目标的 `objective`、`phase`、`rounds_started/max_rounds`、`armed` 与阻塞原因，日志 MUST NOT 新增事件；
- `/goal pause` SHALL 写一条 `goal/updated`，`phase` 置 `paused`、`armed` 置假；
- `/goal resume` SHALL 写一条 `goal/updated`，`revision` 递增，`armed` 置真；对 `paused` 目标 SHALL 同时把 `phase` 置 `active`；
- `/goal complete` SHALL 写一条 `goal/updated`，`phase` 置 `complete`、`armed` 置假；已完成时打印原因、不写事件；
- `/goal edit <新正文>` SHALL 整段替换 `objective`、写一条 `goal/updated`、`revision` 递增；`phase` 与 `armed` MUST NOT 改变（改正文不等于重启目标）；不给正文 MUST 报用法，不写事件；
- 非动词的整段文本（`/goal <新正文>`）SHALL 等价于 `/goal edit <新正文>`（Codex 的形状）；
- `/goal clear` SHALL 写 `goal/updated {goal: null}`。

没有当前目标时，除 `/goal` 外的动作命令 MUST 打印提示并以 `0` 退出，MUST NOT 写 `goal/updated`；命令自己的 `command/run` / `command/done` 照常落（M14 的命令面规则：已知命令无论成败都留这一对）。

#### Scenario: 查看不写事件

- **WHEN** 用户输入 `/goal`
- **THEN** 终端打印目标摘要，日志里没有新增 `goal/updated`

#### Scenario: 暂停后再跑一轮不续跑

- **WHEN** 用户输入 `/goal pause`，随后发一句话开启新轮
- **THEN** 轮结束后没有新的 goal 来源 `user/message`

#### Scenario: 人工续跑

- **WHEN** 用户输入 `/goal resume`
- **THEN** 日志新增 `goal/updated`，`phase == "active"`、`revision` 比之前大一；命令返回后**立刻**出现 goal 来源的 `user/message` 与新一轮，不再等人另敲一行

#### Scenario: 无目标时的命令

- **WHEN** 会话里没有目标，用户输入 `/goal resume`
- **THEN** 打印「没有当前目标」，退出码 `0`，日志里没有新增 `goal/updated`

#### Scenario: 清除后读回为空

- **WHEN** 用户输入 `/goal clear`，随后输入 `/goal`
- **THEN** 后者打印「没有当前目标」，`get_goal()` 返回 `{"goal": null}`

#### Scenario: 改上限在 CLI，不在提示符

- **WHEN** 目标 `blocked{round-limit}`，用户退出会话后执行 `minihns goal <id> edit --max-rounds 8`，再 `minihns chat --resume <id>` 并输入 `/goal resume`
- **THEN** 第一条命令后日志里的 `max_rounds == 8`、`phase` 仍 `blocked`；第二条命令后 `phase == "active"`、`armed == true`，随后出现下一轮

#### Scenario: edit 不动相位

- **WHEN** 目标 `active` 且未武装，用户输入 `/goal edit 把测试修到全绿`
- **THEN** `objective` 改为新正文、`revision` 递增，`phase` 仍 `active`、`armed` 仍假

#### Scenario: 动词不吃 flag

- **WHEN** 用户输入 `/goal edit --max-rounds 8`
- **THEN** `objective` 变成字面量 `--max-rounds 8`（当正文处理），不是改上限；要改上限用 CLI 子命令

#### Scenario: 人工标完成

- **WHEN** 用户输入 `/goal complete`
- **THEN** 日志新增 `goal/updated`，`phase == "complete"`、`armed == false`，不再出现新的 goal 来源消息

#### Scenario: 已在自动推进时不另起一轮

- **WHEN** 目标 `active` 且已武装（例如未决问题刚把控制权交回人类），用户习惯性输入 `/goal resume`
- **THEN** 打印「已经在自动推进（无需 resume）」；不出现新的 goal 来源 `user/message`，`rounds_started` 不变

### Requirement: CLI 的 `goal` 子命令做离线定义编辑

`minihns goal <session_id> [--session-dir DIR] show|edit|clear` SHALL 读写该会话日志里的目标定义：`show` 打印快照、`edit` 至少给一个有效字段并写 `goal/updated`、`clear` 写 `goal: null`。它 MUST NOT 提供 `pause` / `resume` / `complete`——那三个是运行期控制，离线写会产生「没人按过」的动作。`edit` 的 `max_rounds` SHALL 以部署上限 `DEFAULT_MAX_ROUNDS` 为硬顶。日志不存在时 MUST 以退出码 1 报 `SESSION_NOT_FOUND`；参数缺失 MUST 以退出码 2 报 `INVALID_ARGUMENT`。

#### Scenario: 离线改上限

- **WHEN** 用户执行 `minihns goal s1 edit --max-rounds 8 写成两节`
- **THEN** 日志新增一条 `goal/updated`：`objective == "写成两节"`、`max_rounds == 8`、`revision` 递增、`phase` 不变

#### Scenario: 不做运行期控制

- **WHEN** 用户尝试 `minihns goal s1 pause`
- **THEN** 参数解析失败（退出码 2），不写日志

### Requirement: 步数上限用 --max-steps

`run` / `chat` SHALL 用 `--max-steps` 限制**一轮**的步数，默认 8。旧 flag `--max-turns` MUST NOT 被接受：argparse 视它为未知参数，命令以退出码 2 结束、stderr 含 `unrecognized arguments`，不建日志。

#### Scenario: 旧 flag 不再被接受

- **WHEN** 用 `--max-turns 2` 跑一次 run
- **THEN** 退出码 2，stderr 里是 `unrecognized arguments`，不建日志

### Requirement: --proxy 让真实端点经显式代理出去

`run` / `chat` / `host` SHALL 接受 `--proxy URL`，把它交给 provider 的 HTTP transport。它 MUST 只支持 `http://` 与 `https://` 且主机非空；其它形状（含 `socks5://`）SHALL 以 `INVALID_ARGUMENT` 退出（退出码 2），MUST NOT 建日志、MUST NOT 发请求。`--provider mock` 时给 `--proxy` SHALL 被接受但无效果（mock 不发 HTTP）。

#### Scenario: 坏代理值当场拒绝

- **WHEN** 用 `--proxy socks5://127.0.0.1:1080` 跑一次 run
- **THEN** 退出码 2，stderr 说明只支持 http/https，且没有新建 session 日志

#### Scenario: 好代理值不改日志形状

- **WHEN** 用 `--proxy http://127.0.0.1:7897` 跑一次 run
- **THEN** `session/start` 的键集合与不给 `--proxy` 时完全相同（代理不进 payload）

### Requirement: 默认工作区是会话专属目录

未显式给出 `--workspace` 时，系统 SHALL 把会话工作区解析为 `$MINIHNS_HOME/workspaces/<session_id>/`（`MINIHNS_HOME` 未设时为 `~/.mini-harness`），并在装配期创建（含缺失的父目录）。创建失败 SHALL 以 `INVALID_ARGUMENT`（退出码 2）失败，不发任何请求、不建日志。`session_id` SHALL 在工作区解析之前生成。显式 `--workspace` 的解析 MUST NOT 因本条改变。

会话工作区是**围栏根**：file/bash/subagent/present 等一切改动边界与 bash 的工作目录都锚它。发现根（`mini.config.toml`、skills 项目两级根、`AGENTS.md` 项目契约）SHALL 锚**启动目录**——显式 `--workspace` 时为该目录，否则为当前目录——MUST NOT 锚默认的会话工作区。

#### Scenario: 默认模式下产物落会话目录

- **WHEN** 在项目目录启动一次会话（不传 `--workspace`），模型在工作区内 `write snake/core.py`
- **THEN** 文件出现在 `$MINIHNS_HOME/workspaces/<session_id>/snake/core.py`，启动目录与项目仓库根没有任何新文件

#### Scenario: 显式 --workspace 逐点同旧

- **WHEN** 执行 `--workspace <dir>` 的会话，模型在工作区内写文件
- **THEN** 文件出现在 `<dir>` 下，与加默认隔离之前完全一致

#### Scenario: 工作区创建失败当场失败

- **WHEN** `$MINIHNS_HOME` 指向一个只读路径，执行一次 run
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，且没有创建 session 日志

#### Scenario: 发现根仍锚启动目录

- **WHEN** 启动目录放着 `mini.config.toml`、`AGENTS.md` 与 `.minihns/skills/<n>/SKILL.md`，不传 `--workspace` 启动会话
- **THEN** 配置、项目契约与项目技能照常生效，就像显式把 `--workspace` 指到启动目录一样

### Requirement: `run` 可选流式

`minihns run` SHALL 接受 `--stream`。未给 `--stream` 时行为与 stdout（session id）MUST 与现状逐点一致；给 `--stream` 时 MUST 让 provider 走流式，并把正文增量写到 stdout。`--events jsonl` MUST 仍只输出 durable 日志，MUST NOT 输出 delta。

#### Scenario: 默认不流式

- **WHEN** 运行 `minihns run -p ...` 且不给 `--stream`
- **THEN** stdout 仍只有 session id（或 `--events jsonl` 的日志行），日志 `model/response.streamed=false`

#### Scenario: 流式正文

- **WHEN** 运行 `minihns run --stream -p ...`，mock 或真实 provider 返回正文 delta
- **THEN** delta 写到 stdout，日志 `model/response.streamed=true`

### Requirement: host 的远程选项

`minihns host` SHALL 接受 `--tls-cert PATH`、`--tls-key PATH`、`--workspace PATH` 与可重复的 `--trusted-host AUTHORITY`；TLS 两项必须成对，`--trusted-host` 的取值必须是可解析的 `host` 或 `host:port`（非法值在启动期以退出码 2 拒绝），`--workspace` 缺省为启动目录。这些选项 MUST NOT 改变 `run` / `chat` / `serve` 的 flag 表。

#### Scenario: TLS 只给一半是启动错误

- **WHEN** 执行 `minihns host --http --tls-cert cert.pem`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，不绑定端口

#### Scenario: trusted-host 可重复

- **WHEN** 执行 `minihns host --http --trusted-host a.example --trusted-host b.example:8443 --os-write-deny`（写拒绝后端可用）
- **THEN** 启动成功，两个 authority 都被信任栅栏接受

#### Scenario: 只给 trusted-host 不给写拒绝是启动错误

- **WHEN** 执行 `minihns host --http --trusted-host a.example`
- **THEN** 退出码为 2，stderr 说明反代可达需要 OS 写拒绝，不绑定端口

#### Scenario: 其它入口没有这些选项

- **WHEN** 执行 `minihns run --trusted-host a.example -p "x"`
- **THEN** 以退出码 2 拒绝未知参数

### Requirement: host 的审批等待超时

`minihns host` SHALL 接受 `--approval-timeout SECONDS`：取值 SHALL 是 `>= 0` 的整数，缺省 `300`；`0` SHALL 表示无限等待。负数 SHALL 在绑定端口之前以退出码 2 结束、stderr 含 `INVALID_ARGUMENT`；非整数 SHALL 由参数解析以退出码 2 结束（文案按解析器标准错误，不要求 `INVALID_ARGUMENT`）。两者均 MUST NOT 创建会话日志。该选项 MUST NOT 出现在 `run` / `chat` / `serve` 的 flag 表中——这些入口给该参数 SHALL 按未知参数以退出码 2 结束。未来引入无人值守入口时，该入口 MUST NOT 接受 `0`（无限等待 + 无人 = 永久占用）。

#### Scenario: 缺省仍是 300 秒

- **WHEN** 执行 `minihns host --http` 且不给 `--approval-timeout`
- **THEN** 启动成功，`GET /health` 的 `capabilities.approval_timeout_seconds` 为整数 `300`

#### Scenario: 零表示无限等待

- **WHEN** 执行 `minihns host --http --approval-timeout 0`
- **THEN** 启动成功，`capabilities.approval_timeout_seconds` 为整数 `0`，且审批等待不因 300 秒或任何固定时刻自动塌成拒绝

#### Scenario: 负数在绑定前拒绝

- **WHEN** 执行 `minihns host --http --approval-timeout -1`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，不绑定端口，session 目录没有新日志

#### Scenario: 非整数由解析器拒绝

- **WHEN** 执行 `minihns host --http --approval-timeout abc`
- **THEN** 退出码为 2，不绑定端口，session 目录没有新日志

#### Scenario: 其它入口没有该选项

- **WHEN** 执行 `minihns run --approval-timeout 0 -p "x"`
- **THEN** 以退出码 2 结束并报未知参数，不建日志

