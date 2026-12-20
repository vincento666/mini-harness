## MODIFIED Requirements

### Requirement: 模型服务与 token 由宿主持有

（承 umbrella `credentials-provider` 的同名 Requirement，本切片落地的差异以这里为准；迁移部分见 B2。）`providers.json` SHALL 是 `version: 2`，每条记录只含 `id` / `mode` / `preset` / `provider` / `base_url` / `model` / `proxy` / `api_key_env`，MUST NOT 含 token；预设记录的 `api_key_env` SHALL 是预设的默认环境变量名，自定义记录 SHALL 是宿主派生的 `MINIHNS_PROVIDER_<ID>_API_KEY`。`has_token` SHALL 只回答存在性（继承 env / 受管文件 / 密钥文件三层），SHALL NOT 读值。保存带 token 的 provider SHALL 在同一把跨进程锁下写受管凭据文件；删除 SHALL 连凭据一起删，但同一键仍被其它记录引用时 MUST NOT 删。凭据读写失败 SHALL 是 `500 CREDENTIALS_UNAVAILABLE`（文件不可读 / 损坏 / 权限过宽）或 `500 CREDENTIALS_WRITE_FAILED`（等锁超时），detail MUST NOT 含密钥值。

#### Scenario: 保存写进受管文件
- **WHEN** `POST /providers` 发 `{"mode":"preset","preset":"deepseek","token":"sk-x"}`
- **THEN** 201；`providers.json` 该记录只有 `api_key_env: DEEPSEEK_API_KEY`、没有 token；`$MINIHNS_HOME/.credentials.yaml` 该键是 `sk-x`

#### Scenario: 删除不误删共享键
- **WHEN** 两条记录都引用 `DEEPSEEK_API_KEY`，删其中一条
- **THEN** 记录消失、键仍在；删最后一条引用者时才删键

#### Scenario: 凭据失败的响应
- **WHEN** 受管文件损坏（带 token 保存，或建会话引用记录），或写锁被占超过 5 秒
- **THEN** 分别是 `500 CREDENTIALS_UNAVAILABLE` 与 `500 CREDENTIALS_WRITE_FAILED`，body 只有错误信封、不含密钥值，`providers.json` 不变
