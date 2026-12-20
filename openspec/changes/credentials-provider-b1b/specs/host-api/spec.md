## MODIFIED Requirements

### Requirement: 模型服务与 token 由宿主持有

（承 umbrella `credentials-provider` 的同名 Requirement；本切片把 B1a 的「自定义记录仍带 token」收口。）`providers.json` SHALL 是 `version: 2`，每条记录只含 `id` / `mode` / `preset` / `provider` / `base_url` / `model` / `proxy` / `api_key_env`，MUST NOT 含 token。预设记录的 `api_key_env` SHALL 是预设的默认环境变量名；自定义记录 SHALL 是宿主派生的 `MINIHNS_PROVIDER_<ID>_API_KEY`（非字母数字转 `_`、转大写）。`has_token` SHALL 只回答存在性。保存带 token 的 provider SHALL 在同一把跨进程锁下写受管凭据文件；删除 SHALL 连凭据一起删，但同一键仍被其它记录引用时 MUST NOT 删。凭据读写失败 SHALL 是 `500 CREDENTIALS_UNAVAILABLE`（文件不可读 / 损坏 / 权限过宽）或 `500 CREDENTIALS_WRITE_FAILED`（等锁超时），detail MUST NOT 含密钥值，且 MUST NOT 改变已有记录。

#### Scenario: 自定义记录的键名由 id 派生
- **WHEN** `POST /providers` 发自定义 provider（`mode: custom` 且带 token）
- **THEN** 201；记录里 `api_key_env` 是 `MINIHNS_PROVIDER_<ID>_API_KEY`、没有 token；凭据文件该键是 token

#### Scenario: 凭据失败的响应
- **WHEN** 受管文件损坏（带 token 保存，或建会话引用记录），或写锁被占超过 5 秒
- **THEN** 分别是 `500 CREDENTIALS_UNAVAILABLE` 与 `500 CREDENTIALS_WRITE_FAILED`，body 只有错误信封、不含密钥值，`providers.json` 不变

#### Scenario: 删除不误删共享键
- **WHEN** 两条记录都引用 `DEEPSEEK_API_KEY`，删其中一条
- **THEN** 记录消失、键仍在；删最后一条引用者时才删键
