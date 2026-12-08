# Spec Delta: cli

## MODIFIED Requirements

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
