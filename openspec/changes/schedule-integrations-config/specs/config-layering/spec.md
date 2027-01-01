## MODIFIED Requirements

### Requirement: 配置文件只承载设置类字段

配置文件 SHALL 只接受键：provider、base_url、model、api_key_env、max_steps、window、reserve、compaction_threshold_ratio、compaction_headroom_tokens、compaction_retain_ratio、compaction_retain_tokens、append_system_prompt、sandbox、approval、reasoning_effort、tools、session_dir、workspace、subagent、goal、team、memory、pricing、proxy、integrations。`prompt`/`fixture`、密钥值 MUST NOT 进配置（只配变量名）；压缩参数：ratio 接受 float、tokens 接受 int，`bool` 不算数字。

#### Scenario: prompt 进配置文件是参数错误

- **WHEN** 配置文件里有 `prompt = "任务"`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT` 并指出该键，且没有创建 session 日志

#### Scenario: 密钥值进配置文件是参数错误

- **WHEN** 配置文件里有 `api_key = "sk-..."`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，且没有创建 session 日志

#### Scenario: 空配置文件等价于没有配置文件

- **WHEN** 配置文件存在但没有任何键
- **THEN** 全部设置取内置默认，run 正常跑完；`recall` 默认关闭

#### Scenario: 压缩参数可以写进配置文件

- **WHEN** 配置文件写 `compaction_retain_ratio = 0.10`、`compaction_headroom_tokens = 0`
- **THEN** session 正常开始，`session/start` 的 payload 里这两个值分别是 0.10 与 0

#### Scenario: compaction 参数类型不对是参数错误

- **WHEN** 配置文件写 `compaction_retain_tokens = true`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，且没有创建 session 日志

## ADDED Requirements

### Requirement: `[memory]` 段只接受 `recall`

`[memory]` 段 SHALL 只接受一个键 `recall`（bool，缺省 `false`）；未知键 MUST 以 `CONFIG_UNKNOWN_KEY` 失败，非 bool MUST 以 `CONFIG_INVALID_VALUE` 失败，两者都在会话开始之前以退出码 2 结束且不创建日志。`recall` 只控制 `recall` 工具是否注册，MUST NOT 改变记忆注入、写入或 `replay`。

#### Scenario: memory 段默认关闭

- **WHEN** 配置文件没有 `[memory]` 段
- **THEN** 会话正常开始，模型工具面与 `session/start.payload.tools` 都不含 `recall`

#### Scenario: memory 段开启召回

- **WHEN** 配置文件写 `[memory]` 与 `recall = true`
- **THEN** 会话正常开始，`session/start.payload.tools` 含 `recall`

#### Scenario: memory 段未知键是参数错误

- **WHEN** 配置文件写 `[memory]` 与 `recall = true`、`search = true`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT` 与 `search`，且没有创建会话日志

#### Scenario: memory 段类型不对是参数错误

- **WHEN** 配置文件写 `[memory]` 与 `recall = "yes"`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT` 与 `recall`，且没有创建会话日志

### Requirement: `[integrations.schedule]` 配置段

`mini.config.toml` SHALL 接受顶层键 `integrations`，只接受 `schedule` 子段，顶层与子段 SHALL 都是表；`[integrations.schedule]` SHALL 只接受 `enabled`、`url`、`timeout` 三键。`enabled` 是 bool（缺省 `true`）；`url` 是仅 loopback（`127.0.0.1` / `localhost` / `::1`）的 `http(s)://host[:port]` 绝对地址，无 userinfo/query/fragment、path 为空或 `/`，缺省 `http://127.0.0.1:3210`；`timeout` 是正有限秒数（不接受 `bool`），缺省 `10.0`。未知键/子段 SHALL 以 `CONFIG_UNKNOWN_KEY` 失败，类型或形状不对 SHALL 以 `CONFIG_INVALID_VALUE` 失败；两者都在会话开始前退出码 2、不建日志。该段只有配置文件来源，无 CLI flag；`url` 的迁移窗口兼容见下一条 Requirement。

#### Scenario: 合法配置通过

- **WHEN** 配置文件写 `[integrations.schedule]`、`enabled = true`、`url = "http://127.0.0.1:3210"`、`timeout = 5`
- **THEN** 会话正常开始，没有配置错误

#### Scenario: 未写该段取缺省

- **WHEN** 配置文件没有 `[integrations.schedule]` 段
- **THEN** 会话正常开始，生效值取缺省（启用、`http://127.0.0.1:3210`、10.0 秒）

#### Scenario: 未知键是参数错误

- **WHEN** 配置文件写 `[integrations.schedule] retries = 3`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT` 与 `retries`（`CONFIG_UNKNOWN_KEY`），且没有创建 session 日志

#### Scenario: 未知子段是参数错误

- **WHEN** 配置文件写 `[integrations.calendar] enabled = true`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`（`CONFIG_UNKNOWN_KEY`），且没有创建 session 日志

#### Scenario: 段不是表是配置错误

- **WHEN** 配置文件写 `integrations = true`（或 `[integrations] schedule = 1`）
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`（`CONFIG_INVALID_VALUE`），且没有创建 session 日志

#### Scenario: url 非 loopback 是配置错误

- **WHEN** 配置文件写 `[integrations.schedule] url = "http://10.0.0.5:3210"`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT` 与 `url`（`CONFIG_INVALID_VALUE`），且没有创建 session 日志

#### Scenario: url 带路径是配置错误

- **WHEN** 配置文件写 `[integrations.schedule] url = "http://127.0.0.1:3210/api"`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT` 与 `url`（`CONFIG_INVALID_VALUE`），且没有创建 session 日志

#### Scenario: timeout 类型不对是配置错误

- **WHEN** 配置文件写 `[integrations.schedule] timeout = true`（或 `0`、`-1`）
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT` 与 `timeout`（`CONFIG_INVALID_VALUE`），且没有创建 session 日志

#### Scenario: enabled 类型不对是配置错误

- **WHEN** 配置文件写 `[integrations.schedule] enabled = "yes"`
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT` 与 `enabled`（`CONFIG_INVALID_VALUE`），且没有创建 session 日志

### Requirement: schedule 集成的开关与工具面

`[integrations.schedule] enabled = false` 时，六个 `schedule_*` 工具（`schedule_get_state`、`schedule_list_items`、`schedule_get_item`、`schedule_create_item`、`schedule_update_item`、`schedule_delete_item`）SHALL NOT 注册，`session/start.payload.tools` MUST NOT 含它们；`enabled = true`（含未写该段时的缺省、且未配置 `tools` 白名单）时 SHALL 与现状相同注册六个工具。配置了 `tools` 白名单时沿用既有筛选规则。`url` 与 `timeout` SHALL 供日程工具客户端与宿主 `/schedule/*` 代理使用；`enabled = false` 时二者仍 SHALL 按上一条要求校验形状。

#### Scenario: 缺省时工具面与现状相同

- **WHEN** 配置文件没有 `[integrations.schedule]` 段且没有 `tools` 白名单，启动一个会话
- **THEN** `session/start.payload.tools` 含六个 `schedule_*` 工具名，与加本配置段之前逐项相同

#### Scenario: 关闭后工具不注册

- **WHEN** 配置文件写 `[integrations.schedule] enabled = false`，启动一个会话
- **THEN** `session/start.payload.tools` 不含六个 `schedule_*` 工具名，模型工具面里也没有它们

#### Scenario: 关闭时仍校验 url 与 timeout

- **WHEN** 配置文件写 `[integrations.schedule] enabled = false` 与 `timeout = 0`
- **THEN** 退出码为 2（`CONFIG_INVALID_VALUE`），不创建 session 日志，不是静默忽略

### Requirement: `MINIHNS_SCHEDULE_URL` 迁移窗口优先级

在迁移窗口内，`[integrations.schedule] url` 显式给出时 SHALL 优先于环境变量 `MINIHNS_SCHEDULE_URL`；配置文件未给出 `url` 时 SHALL 以 `MINIHNS_SCHEDULE_URL` 兜底，兜底值同样 SHALL 满足上一条 Requirement 的 loopback 形状要求；两者都未给出时取缺省 `http://127.0.0.1:3210`。窗口结束 MUST 移除环境变量兜底，只认配置文件与缺省。该兼容窗口不改变 `enabled` 与 `timeout` 的来源。

#### Scenario: 配置显式 url 优先于环境变量

- **WHEN** 配置文件写 `[integrations.schedule] url = "http://127.0.0.1:4000"` 且环境变量 `MINIHNS_SCHEDULE_URL="http://127.0.0.1:5000"`
- **THEN** 生效 url 为 `http://127.0.0.1:4000`

#### Scenario: 配置未写 url 时环境变量兜底

- **WHEN** 迁移窗口内配置文件没有 `url` 且环境变量 `MINIHNS_SCHEDULE_URL="http://127.0.0.1:5000"`
- **THEN** 生效 url 为 `http://127.0.0.1:5000`

#### Scenario: 窗口结束后只认配置与缺省

- **WHEN** 迁移窗口结束且环境变量 `MINIHNS_SCHEDULE_URL="http://127.0.0.1:5000"`、配置文件未写 `url`
- **THEN** 生效 url 为缺省 `http://127.0.0.1:3210`，环境变量不再作为来源
