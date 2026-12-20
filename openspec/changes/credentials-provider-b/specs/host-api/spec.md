## MODIFIED Requirements

### Requirement: 模型服务与 token 由宿主持有

（承 umbrella `credentials-provider` 的同名 Requirement，本切片落地的差异以这里为准。）`providers.json` SHALL 是 `version: 2`，每条记录只含 `id` / `mode` / `preset` / `provider` / `base_url` / `model` / `proxy` / `api_key_env`，MUST NOT 含 token；预设记录的 `api_key_env` SHALL 是预设的默认环境变量名，自定义记录 SHALL 是宿主派生的 `MINIHNS_PROVIDER_<ID>_API_KEY`。`has_token` SHALL 只回答存在性（继承 env / 受管文件 / 密钥文件三层），SHALL NOT 读值。保存带 token 的 provider SHALL 在同一把跨进程锁下写受管凭据文件；删除 SHALL 连凭据一起删，但同一键仍被其它记录引用时 MUST NOT 删。启动时读到 `version: 1` SHALL 先写凭据并读回确认，再写同目录 `providers.json.bak`（0600）并原子替换为 v2；任一步失败 MUST NOT 改写原文件，并 SHALL 按旧 token 口径服务本次启动。v2 首次成功启动（绑定成功）后 SHALL 删除 `.bak`。

#### Scenario: 保存写进受管文件
- **WHEN** `POST /providers` 发 `{"mode":"preset","preset":"deepseek","token":"sk-x"}`
- **THEN** 201；`providers.json` 该记录只有 `api_key_env: DEEPSEEK_API_KEY`、没有 token；`$MINIHNS_HOME/.credentials.yaml` 该键是 `sk-x`

#### Scenario: 删除不误删共享键
- **WHEN** 两条记录都引用 `DEEPSEEK_API_KEY`，删其中一条
- **THEN** 记录消失、键仍在；删最后一条引用者时才删键

#### Scenario: v1 迁移与回滚窗口
- **WHEN** 启动时 `providers.json` 是含 token 的 `version: 1`
- **THEN** 凭据文件出现对应键、`providers.json` 变成 v2、同目录有 0600 的 `providers.json.bak`；该 provider 可直接建会话；v2 首次成功启动后 `.bak` 消失

#### Scenario: 迁移失败保留旧路径
- **WHEN** 写凭据文件失败（坏文件或锁超时）
- **THEN** `providers.json` 仍是 v1、没有 `.bak`；本次启动仍能用旧 token 建会话，stderr 只有一条不含值的告警

#### Scenario: 凭据失败的响应
- **WHEN** 受管文件损坏（带 token 保存，或建会话引用记录），或写锁被占超过 5 秒
- **THEN** 分别是 `500 CREDENTIALS_UNAVAILABLE` 与 `500 CREDENTIALS_WRITE_FAILED`，body 只有错误信封、不含密钥值，`providers.json` 不变
