# Spec Delta: memory

## ADDED Requirements

### Requirement: 会话流水召回只在本项目内、默认关闭且脱敏

系统 SHALL 提供一个只读的 `recall` 工具，但**仅在**配置 `[memory] recall = true` 时注册；默认 `false` 时该工具 MUST NOT 出现在模型工具面，也 MUST NOT 出现在 `session/start.payload.tools`。配置形状不合法（未知键、非 bool）MUST 使启动失败（见 `config-layering`），且不创建会话日志。

`recall` 的参数是 `query` 与 `limit`。`query` MUST 去掉首尾空白、**不做内部空白折叠**，长度 MUST 在 1–200 个 Unicode 码点之间，按空白切出的片段数 MUST ≤ 20，MUST NOT 含 NUL（`\x00`）；`limit` MUST 是整数，默认 **5**，允许 `[1, 20]`，越界 MUST 拒绝而 MUST NOT 静默 clamp。任一不合法 MUST 返回 `TOOL_ARGS_INVALID`，且 MUST NOT 读任何日志。

检索范围 MUST 同时满足三条：① 只扫当前会话的日志目录（`session.log.path` 的父目录）；② 只扫 `session/start.payload.project_root`（按路径 `resolve()` 后）与本次会话项目锚相等的日志；③ MUST NOT 扫当前会话自己的日志。当前项目锚 MUST 取 `settings.discovery_workspace`；它为 `None` 时 MUST 直接不命中，MUST NOT 回落用 `workspace`。缺少 `project_root` 的旧日志 MUST 跳过并计数，MUST NOT 回落用 `session/start.workspace` 代替——默认模式下 `workspace` 是每会话目录，不能当项目锚。`project_root` MUST 是发现根的绝对路径，只在发现根存在时写入：默认模式是启动目录，显式 `--workspace` 时是该目录；MUST NOT 从 `workspace` 推导。**「项目」在本规格里就是发现根**，不是 git root。`project_root` MUST 由所有入口与子会话写入，子会话 MUST 继承父会话的值。

可召回的正文 MUST 只来自日志记录的 `payload.content` 字符串，记录类型限 `user/message`、`tool/result`、`model/response`；`compaction/summary` 是另一种记录类型、正文在 `summary` 字段，本轮 MUST NOT 召回；被它遮蔽的原始记录仍在日志里，照常参与。`user/message` 的所有来源（含技能目录、工作区契约、goal 轮次等注入消息）都按同一规则参与，本轮 MUST NOT 按 `source` 过滤。匹配 MUST 是字面、大小写不敏感、空白弹性（查询内部空白按 `\s+` 匹配），MUST NOT 解释正则、词干或 FTS 语法。结果 MUST 按 `ts` 倒序（naive 时间按 UTC，坏时间置后），再按 `session_id` 升序与 `seq` 倒序，取前 `limit` 条。

**脱敏 MUST 先作用于整条候选正文，再取片段**；MUST NOT 先截片段再脱敏。每条命中 MUST 含 `session_id#seq`、记录类型、`ts` 与片段；片段 MUST 先做空白折叠、去首尾空白，再截到 **200** 个 Unicode 码点。脱敏 MUST 至少覆盖：`sk-` 风格密钥、`api_key` / `secret` / `token` / `password` 键值对、`Bearer` 令牌、AWS `AKIA` 标识、GitHub `gh[pousr]_` 令牌、PEM 私钥块；替换为 `[REDACTED]`。截断 MUST NOT 切断 `[REDACTED]` 标记。若查询词只出现在被脱敏的密钥里，脱敏后查不到，MUST NOT 命中，MUST NOT 用原始偏移回退。脱敏 MUST 只作用于返回片段，MUST NOT 改写任何日志文件或既有记录；脱敏是 best-effort，工具描述 MUST 说明它只尽量覆盖已知形状。

没有命中或会话目录不存在时 MUST 返回 `OK 没有命中（扫描 N 份会话）`（`N` 为实际扫描份数）；单份日志坏行、所需字段缺失或读取失败 MUST 跳过该份并计数，MUST NOT 中断整次检索；`schema_version` 与当前值不同但 `type` / `seq` / `ts` / `payload.content` 仍可读出时 MUST 照常召回。会话目录存在但整体读不动 MUST 返回 `TOOL_IO_FAILED`。

`recall` MUST 是只读：`mutates()` 为假，MUST NOT 触发审批、MUST NOT 触发围栏写轴，计划模式 MUST NOT 拒绝。一次调用最多扫描 **200** 份日志（按文件 mtime 倒序），超出的份数 MUST 跳过并计数。

#### Scenario: 默认关闭时模型看不到工具

- **WHEN** 配置文件没有 `[memory]` 段或写 `recall = false`，会话正常开始
- **THEN** `session/start.payload.tools` 不含 `recall`，模型工具面也没有它；调用它得到 `UNKNOWN_TOOL`

#### Scenario: 开启后命中同项目历史

- **WHEN** 配置 `[memory] recall = true`；不传 `--workspace` 开会话；会话目录里有同项目旧会话，其中一条 `user/message` 含「发布用 tag 触发」
- **THEN** 结果以 `OK` 开头，恰含一条 `session_id#seq [user/message] …`，片段含「发布用 tag 触发」

#### Scenario: 其它项目的日志一条都不返回

- **WHEN** 同目录里有一份 `project_root` 指向另一个项目的会话，其正文含本项目查询词
- **THEN** 该会话的 `session_id` 与独有字符串一次都不出现在结果里，计数里记为「其它项目」

#### Scenario: 旧日志没有项目锚

- **WHEN** 一份旧日志的 `session/start` 没有 `project_root` 字段
- **THEN** 该日志被跳过并计数，结果不来自它

#### Scenario: 当前会话不召回

- **WHEN** 当前会话自己的日志里有查询词
- **THEN** 结果不包含当前 `session_id`，计数里记为「当前会话」

#### Scenario: 三种记录类型都可召回

- **WHEN** `user/message`、`tool/result`、`model/response` 各有一条含查询词，另一条 `tool/call` 也含同样文本
- **THEN** 前三条按规则命中，`tool/call` 不被召回

#### Scenario: 片段上限与脱敏

- **WHEN** 命中处附近有 `sk-abcdefghijklmnop1234` 且原文片段超过 200 码点
- **THEN** 返回片段 ≤ 200 码点、含 `[REDACTED]`、不含原密钥；日志文件字节不变

#### Scenario: 跨边界密钥也被脱敏

- **WHEN** 密钥起点落在片段窗口之前，或 PEM 私钥块长度超过 200 码点
- **THEN** 返回片段不含密钥的任何可识别片段；完整落在窗口内的标记保留为 `[REDACTED]`，被窗口边界切到的标记残片整体去掉（不要求出现完整标记）

#### Scenario: 密钥不可被检索捞出

- **WHEN** 查询词只出现在某条记录的 `sk-` 密钥里
- **THEN** 结果不命中该记录

#### Scenario: 坏日志不拖垮整次检索

- **WHEN** 会话目录里一份日志含坏 JSON 行，另一份同项目日志有正常命中
- **THEN** 结果仍是 `OK`，返回正常那份的命中，坏的那份计入「不可读」

#### Scenario: 旧 schema 的字段还在仍可召回

- **WHEN** 一份日志的 `schema_version` 与当前值不同，但 `type` / `seq` / `ts` / `payload.content` 都在
- **THEN** 该日志照常参与召回，不被当成坏日志

#### Scenario: 参数边界

- **WHEN** `query` 为空、超过 200 码点、含 NUL、或超过 20 个空白分隔片段；或 `limit` 为 0 / 21
- **THEN** 结果是 `TOOL_ARGS_INVALID`，不读任何日志

#### Scenario: 扫描份数上限

- **WHEN** 会话目录里有 201 份可读日志，且全部同项目
- **THEN** 只扫描 mtime 最新的 200 份，第 201 份计入「超出扫描上限」，不返回它的命中

#### Scenario: 只读不触发审批

- **WHEN** `--sandbox read-only`、`approval=ask` 或计划模式下调用 `recall`
- **THEN** 正常返回结果，不产生 `approval/request`，不产生 `DENIED_BY_FENCE` 或 `DENIED_BY_PLAN`
