# session-resume Specification

## Purpose
定义会话日志的续写、resume、schema 相邻迁移、Host 重启后的 session index 与硬杀缺口补齐。

## Requirements

### Requirement: 打开已有日志时续写 seq

`EventLog.open` SHALL 读日志最后一条 `seq`，下一次 append 从 `last+1` 开始；MUST NOT 重号或从 0 重写。空日志从 0 开始。

#### Scenario: 重启后追加不重号

- **WHEN** 一份日志最后 seq 是 7，进程重新打开后 append 一条
- **THEN** 新记录 seq 是 8，原 0–7 一条不改

### Requirement: `--resume` 重新装配已有 session

`minihns chat --resume <id>` / Host 的 resume 路径 SHALL 从已有日志装配 `SessionEnv`，后续轮继续写同一份日志；MUST NOT 新建 session。若日志缺少闭合（硬杀），resume SHALL 按日志事实补 `session/end` 或明确报告缺口，MUST NOT 改写既有记录。

Host 的 `POST /sessions/{id}/resume` SHALL 覆盖**跨重启**路径：对磁盘索引中的已结束会话（含 host 重启后进程内无句柄者）从日志重装配 `SessionEnv` 并登记为活句柄（status=idle），返回与同进程 resume 同形状视图。重装配 SHALL 从日志 `session/start` 恢复工作区与围栏/模型设置，且**重装配本身零写盘**（不 append、不改既有记录）。只有**尾部闭合**（末条记录是 `session/end`）的日志进入索引并可经此路径 resume；硬杀未闭合日志不在索引（即使日志里还留着某次 resume 之前的旧 `session/end`），Host 路径 SHALL `404`，其缺口处理留在 CLI `--resume`。

resume SHALL 从日志的 `session/start.workspace`（绝对路径）恢复会话工作区：显式 `--workspace` 优先于日志值。恢复的目录不存在时 SHALL 以 `WORKSPACE_MISSING`（CLI 退出码 1；Host 信封 `409`）失败；日志缺 `workspace` 字段且未显式给 `--workspace` 时 SHALL 以 `INVALID_ARGUMENT`（CLI 退出码 2；Host 信封 `400`）失败，MUST NOT 静默落到当前目录或新建默认工作区。

Host 处于远程可达模式（启动期固定工作区根）时，重装配 SHALL 以启动固定根为围栏根；日志 `session/start.workspace` 与启动根不同 SHALL 以 `INVALID_ARGUMENT`（Host 信封 `400`）失败，MUST NOT 静默改根或落到当前目录（与 `POST /sessions` 换根拒绝同口径）。loopback-only 模式 SHALL 按日志值恢复（目录不存在走前述 `WORKSPACE_MISSING` 条款）。

#### Scenario: resume 后 replay 仍相等

- **WHEN** 对一个已完成 session resume 并追加一轮，再跑 `replay`
- **THEN** 所有历史装配点逐点相等，新轮也一致

#### Scenario: 硬杀缺口被明确处理

- **WHEN** 日志最后有 `turn/start`/`step/start` 但没有对应闭合
- **THEN** resume 补一条可解释的 `session/end` 或报告缺口，既有记录不变

#### Scenario: 未显式给 --workspace 时恢复日志里的工作区

- **WHEN** 会话在默认工作区 `$MINIHNS_HOME/workspaces/<sid>/` 下产生过文件，之后在同一或另一启动目录执行 `minihns chat --resume <sid>` 且不传 `--workspace`
- **THEN** 续轮的围栏根与 bash 工作目录仍是 `$MINIHNS_HOME/workspaces/<sid>/`，先前产物可见、可继续改

#### Scenario: 显式 --workspace 优先于日志

- **WHEN** resume 时显式给 `--workspace <other>`
- **THEN** 围栏根是 `<other>`，日志里记录的工作区不被使用

#### Scenario: 跨重启 resume 续聊

- **WHEN** 会话结束后 host 重启，客户端 `POST /sessions/{id}/resume` 再发一条消息
- **THEN** resume 返回 200；新轮写同一日志且 seq=last+1；围栏根仍是日志里的工作区

#### Scenario: 重装配零写盘

- **WHEN** 跨重启 resume 成功返回
- **THEN** 日志字节与 mtime 不变（重装配不 append）；首条新消息到达才开始续写

#### Scenario: 硬杀日志不走 Host 索引路径

- **WHEN** 一份无 `session/end` 的硬杀日志所在目录启动 host，客户端对其 id POST resume
- **THEN** 404（不在索引）；CLI `--resume` 仍按缺口条款处理

#### Scenario: 远程固定根与日志 workspace 冲突

- **WHEN** 远程可达 host 以 `--workspace /srv/project` 启动，磁盘索引会话的日志 `session/start.workspace` 为 `/other`
- **THEN** `POST /sessions/{id}/resume` 返回 400 `INVALID_ARGUMENT`，不登记活句柄、不写日志，围栏根不被改成 `/other`

#### Scenario: 工作区目录缺失是 409

- **WHEN** loopback-only host 重启后，索引会话的工作区目录已被移走，客户端 POST resume
- **THEN** 返回 409 `WORKSPACE_MISSING`，不登记活句柄、日志零写入

### Requirement: schema_version 只做相邻迁移

只支持 `N → N+1`；跳版或未知版本 SHALL 以参数/内部错误拒绝，MUST NOT 猜测迁移。迁移 SHALL 先校验后写回。

#### Scenario: 相邻版本迁移

- **WHEN** 日志 schema_version 是 1，当前是 2
- **THEN** 迁移到 2 并可读

#### Scenario: 跳版拒绝

- **WHEN** 日志 schema_version 是 1，当前是 3
- **THEN** 拒绝，不写日志

### Requirement: Host 重启后能列出历史 session

Host SHALL 从 session 目录/session index 重建列表，`GET /sessions` 能列出已结束会话；MUST NOT 只依赖进程内 `HostState.sessions`。

#### Scenario: 重启后仍列出 ended

- **WHEN** 一个 session 已结束，Host 重启
- **THEN** `GET /sessions` 仍能列出它，状态为 ended

### Requirement: 已收尾成员重装配为根会话

对磁盘索引里已是 `ended`、且 `session/start.payload` 带 `parent_session_id` 的 Team 成员，`POST /sessions/{id}/resume` SHALL 与普通已结束会话一样从日志重装配活句柄并返回 `200`；重装配后的会话 SHALL 是**根会话**——`depth == 0` 且 `parent_session_id` / `parent_tool_call_id` 均为 `null`；父链三键 SHALL 只作为历史事实保留在该会话重装配**之前**的索引条目与日志里。宿主 MUST NOT 因父链拒绝恢复该会话，MUST NOT 为此新增错误码或结果词（拒绝恢复需要新词，属 L3）。重装配 MUST NOT 重建任何 Lead / roster 关系，MUST NOT 写日志。

#### Scenario: 重启后恢复已收尾成员

- **WHEN** 一个 Team 成员的日志尾部闭合，宿主重启后客户端 `POST /sessions/{member_id}/resume`
- **THEN** 返回 `200`，视图的 `status` 是 `idle`、`depth` 是 `0`、`parent_session_id` 与 `parent_tool_call_id` 都是 `null`；随后 `POST /messages` 返回 `202`，新轮写同一份日志

#### Scenario: 恢复前父链仍在读面

- **WHEN** 宿主重启后，先 `GET /sessions/{member_id}` 再 `POST /resume`
- **THEN** 第一次响应的 `parent_session_id` 是原根会话 id、`depth` 是 `1`、`status` 是 `ended`；恢复之后同一条 `GET` 返回根视图（`depth` 为 `0`、父链为 `null`）

#### Scenario: 恢复不重建 Lead

- **WHEN** 重启后恢复一个已收尾成员并让它跑新的一轮
- **THEN** 旧根会话的 roster 里仍没有它，它对旧根/旧队友的 `send_message` 结果词是 `TEAM_TARGET_UNKNOWN`；日志里没有新的 `parent_session_id`

#### Scenario: 硬杀成员不进索引

- **WHEN** 成员的日志末条不是 `session/end`（硬杀），宿主重启后
- **THEN** 该成员不在 `GET /sessions`，`GET /sessions/{member_id}` 与 `POST /sessions/{member_id}/resume` 都是 `404 SESSION_NOT_FOUND`
