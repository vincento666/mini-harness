## MODIFIED Requirements

### Requirement: 模型服务与 token 由宿主持有

（承 umbrella `credentials-provider` 的同名 Requirement；本切片只改**预设**记录。）预设 provider 的 `providers.json` 记录 SHALL 只含 `api_key_env`（预设的默认环境变量名）、MUST NOT 含 token；保存带 token 的预设记录 SHALL 在同一把跨进程锁下写受管凭据文件，失败 MUST NOT 改变已有记录。`has_token` SHALL 只回答存在性。删除记录 SHALL 连凭据一起删，但同一键仍被其它记录引用时 MUST NOT 删。自定义记录在本切片仍按旧字段保存 token，其 `api_key_env` 由 B1b 引入。

#### Scenario: 预设保存写进受管文件
- **WHEN** `POST /providers` 发 `{"mode":"preset","preset":"deepseek","token":"sk-x"}`
- **THEN** 201；`providers.json` 该记录只有 `api_key_env: DEEPSEEK_API_KEY`、没有 token；`$MINIHNS_HOME/.credentials.yaml` 该键是 `sk-x`

#### Scenario: 删除不误删共享键
- **WHEN** 两条预设记录都引用 `DEEPSEEK_API_KEY`，删其中一条
- **THEN** 记录消失、键仍在；删最后一条引用者时才删键
