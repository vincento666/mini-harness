## MODIFIED Requirements

### Requirement: 技能发现按四级根与优先级

系统 SHALL 从下列根发现技能：项目内 `<目录>/.mini-harness/skills/` 与既有的 `<目录>/.minihns/skills/`（两者同 rank `100 + 2d`），其中 `<目录>` 从发现根开始**向上逐级**取祖先目录、`d` 是从发现根起算的层数（0 ≤ d ≤ 19，即最多扫 20 层祖先）；项目共享 `<发现根>/.agents/skills/`（rank 200）；用户级 `$MINIHNS_HOME/skills/`（默认 `~/.mini-harness/skills/`，rank 400）；内置 `src/mini_harness/builtin_skills/`（rank 600）。发现根是显式 `--workspace` 解析后的目录，未给 `--workspace` 时是当前目录（启动目录）；它 MUST NOT 锚默认的会话专属工作区。

一个技能 SHALL 是 `<dir>/SKILL.md` 或扁平的 `<name>.md`，MUST NOT 递归发现子目录；名字 SHALL 匹配 kebab-case（`^[a-z0-9]+(?:-[a-z0-9]+)*$`）。frontmatter SHALL 提供非空的 `name` 与 `description`，并 MAY 提供 `disable-model-invocation` 与 `user-invocable` 两个策略键（缺省都为允许）。策略键的取值 SHALL 接受大小写不敏感的 `true/false`、`yes/no`、`on/off`、`1/0`；其它拼写或非布尔值 SHALL 丢弃整个技能，MUST NOT 静默放行任何一面。名字不合规、frontmatter 缺失或**未闭合**、描述为空或单个文件读不出的条目 SHALL 跳过并记一条 warning，MUST NOT 让会话启动失败；**根目录本身扫不动**（`iterdir` 失败）SHALL 把这次发现标记为不完整（见「发现完整性」），MUST NOT 静默当作「没有技能」。描述进清单前 SHALL 截到 500 字符。同名技能 SHALL 只保留一个，rank 数字小者胜出（并列取路径字典序小者）；同一目录下两个根 rank 相同，因此同名时按路径字典序取小者，`.mini-harness/skills/` 的路径排在 `.minihns/skills/` 之前，新根胜出。发现结果 SHALL 按名字排序，保证确定性。每条技能的 `path` SHALL 是来源 `SKILL.md` 的路径，并作为对外报告的 `source`。

#### Scenario: 四级根各有一个技能

- **WHEN** 四个根里各放一个不同名的技能
- **THEN** 清单按 rank 100 → 200 → 400 → 600 排列

#### Scenario: 未给 --workspace 时项目技能仍被发现

- **WHEN** 启动目录的 `.minihns/skills/` 放一个技能，不传 `--workspace` 启动会话
- **THEN** 该技能出现在清单里（rank 100）；会话专属工作区下的同名目录不被扫描

#### Scenario: 同名技能高优先级胜出

- **WHEN** 项目内与用户级各有一个 `tdd` 技能
- **THEN** 清单里只有一个 `tdd`，来自项目内（rank 100）

#### Scenario: 名字不合规的条目被跳过

- **WHEN** 某个根里有一个名字带大写的 `Bad_Name.md`
- **THEN** 它不出现在清单里，会话照常开始

#### Scenario: 缺 description 或无 frontmatter 的条目被跳过

- **WHEN** 某个根里有一个没有 frontmatter 的 `flat.md`
- **THEN** 它不是技能，不出现在任何出口

#### Scenario: 非法策略值丢弃整个技能

- **WHEN** 某个技能写 `disable-model-invocation: maybe`
- **THEN** 整个技能被跳过，而不是按默认值放行

#### Scenario: 项目技能从启动目录向上逐级发现

- **WHEN** 启动目录是 `<repo>/pkg/app`，`<repo>/pkg/app/.mini-harness/skills/near/` 与 `<repo>/.minihns/skills/far/` 各放一个技能
- **THEN** 两个技能都出现在清单里；`near` 的 rank 小于 `far`

#### Scenario: 更近的项目目录同名胜出

- **WHEN** 启动目录的父目录与祖父目录各有一个同名 `deploy` 技能，内容不同
- **THEN** 清单里只有一个 `deploy`，`path` 指向更近的那一层

#### Scenario: 同目录里新根胜过旧根

- **WHEN** 同一个目录下 `.mini-harness/skills/tdd/` 与 `.minihns/skills/tdd/` 同时存在
- **THEN** 清单里只有一个 `tdd`，`path` 落在 `.mini-harness/skills/tdd/SKILL.md`

#### Scenario: 来源路径可追溯

- **WHEN** 用户级目录里放一个 `review` 技能
- **THEN** 该技能的 `path` 是 `<home>/skills/review/SKILL.md` 的绝对路径，并被后续端点与设置页作为来源显示

## ADDED Requirements

### Requirement: 内置技能随包发布

harness SHALL 在包内 `src/mini_harness/builtin_skills/` 下随包发布内置技能，当前为 `skill-creator`（创作/校验/打包技能的元技能）。内置技能 SHALL 与其它层走同一条发现路径、同一条同名裁决与同一条启用开关：rank 600（最低），来源标 `bundled`，项目级与用户级同名技能 SHALL 胜出；禁用后 SHALL NOT 进入目录消息、`skill` 工具与命令面。内置技能目录里的 `scripts/` SHALL NOT 被递归发现（只认 `<name>/SKILL.md`），脚本 SHALL 只依赖标准库（`yaml` 可选）并在 harness 进程外直跑；这些脚本 MUST NOT 参与覆盖率统计（它们是技能资产，不是 harness 执行面），但 SHALL 通过 ruff 与 `mypy --strict`。

#### Scenario: 内置层出现在清单里

- **WHEN** 一个既没有项目技能也没有用户技能的目录里发现技能
- **THEN** 清单里有 `skill-creator`，`rank == 600`、`source == "bundled"`、`path` 落在包内 `builtin_skills/skill-creator/SKILL.md`，描述非空

#### Scenario: 同名时项目技能仍然胜出

- **WHEN** 项目里放一个名为 `skill-creator` 的技能
- **THEN** 清单里只有一个 `skill-creator`，`rank == 100`、`source == "project"`

#### Scenario: 内置技能可以被禁用

- **WHEN** `skills.json` 的 `disabled` 含 `skill-creator`
- **THEN** 目录快照为空，`get("skill-creator")` 为 `None`

#### Scenario: 脚本不被递归成技能

- **WHEN** 内置技能目录下有 `scripts/*.py`
- **THEN** 它们不出现在清单里，也不产生「目录里没有 SKILL.md」之外的告警

### Requirement: 坏技能文件只告警并跳过

单个技能文件的任何结构问题（缺 `name`、缺 `description`、名字不合规、frontmatter 未闭合、策略值非法、读取失败）SHALL 记一条 warning（文本含该文件路径与原因）并跳过该条目；发现 SHALL 继续处理同一根下的其它条目，会话 SHALL 照常启动。MUST NOT 因单个坏文件抛出异常、退出非零或让 `session/start` 失败。根目录本身不可读 SHALL 只把发现标记为不完整（见「发现完整性」）。

#### Scenario: 坏文件不影响同目录的好技能

- **WHEN** 一个根里有 `---\nname: Broken_Name\n---\n` 的坏条目与一个合法的 `good` 技能
- **THEN** 只有 `good` 进入清单，warning 里出现坏条目的路径，会话正常开始

#### Scenario: frontmatter 未闭合被跳过

- **WHEN** `SKILL.md` 只有开头的 `---`、没有闭合行
- **THEN** 该条目被跳过并记 warning，MUST NOT 把正文里的 `name:` 当成技能名

### Requirement: 技能启用开关与持久化

宿主 SHALL 把技能启用状态持久化到 `$MINIHNS_HOME/skills.json`（默认 `~/.mini-harness/skills.json`），形状为 `{"version": 1, "disabled": [<name>...]}`，文件权限 SHALL 是 0600（POSIX）。缺省状态 SHALL 是启用：文件不存在、读不出、不是 JSON 对象或 `disabled` 不是字符串数组时，SHALL 视为「全部启用」并记一条 warning，MUST NOT 使会话或端点失败。**禁用的技能 SHALL NOT 进入模型目录消息、`skill` 工具与命令面**；过滤 SHALL 发生在同名裁决之后，禁用一个名字 MUST NOT 让被它遮蔽的其它层同名技能顶上来。启用状态 SHALL 在下一次发现（新会话或显式重新扫描）生效，MUST NOT 热改已在运行的会话。

#### Scenario: 缺省全部启用

- **WHEN** `skills.json` 不存在
- **THEN** 发现到的技能全部进入清单，`GET /api/skills` 的每一项 `enabled` 都是 `true`

#### Scenario: 禁用的技能不注入上下文

- **WHEN** `skills.json` 的 `disabled` 含 `tdd`，项目里有一个 `tdd` 技能
- **THEN** 模型目录消息里没有 `tdd`，`skill` 工具调用 `tdd` 得到 `TOOL_ARGS_INVALID`，`/commands` 里没有对应命令

#### Scenario: 禁用名字不复活被遮蔽的层

- **WHEN** 项目级与用户级各有一个 `tdd`，`skills.json` 禁用 `tdd`
- **THEN** 清单里没有 `tdd`（不是回落到用户级那一份）

#### Scenario: 坏存储按全部启用处理

- **WHEN** `skills.json` 内容是 `not json`
- **THEN** 发现照常、全部技能启用，记一条 warning

#### Scenario: 写入是 0600

- **WHEN** 通过 `PATCH /api/skills/{name}` 禁用任意一个技能
- **THEN** `~/.mini-harness/skills.json` 存在且 POSIX 权限位是 `0600`，内容含该名字
