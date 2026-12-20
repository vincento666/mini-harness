## ADDED Requirements

### Requirement: 旧 provider 库的迁移与回滚窗口

宿主启动时读到 `version: 1` 的 `providers.json` SHALL 先按 B1 的规则把每条记录的 token 写进受管凭据文件并读回确认，再写同目录 `providers.json.bak`（0600）并原子替换为 `version: 2`。任一步失败 MUST NOT 改写 `providers.json`、MUST NOT 留下 `.bak`，本次启动 SHALL 继续按旧 token 口径服务，stderr SHALL 只有一条不含密钥值的告警。迁移成功且绑定成功后 SHALL 删除 `.bak`（删除时机是迁移那次启动，不是下一次）；绑定失败时 `.bak` SHALL 保留，等下一次以 v2 成功启动时删。迁移没成功期间，任何写路径 MUST 保持 `version: 1` 与原有 token，MUST NOT 写出带明文 token 的 `version: 2` 文件。两条 v1 记录指向同一 `api_key_env` 而 token 不同时，迁移 MUST 安全失败：保留 v1、写出并保留 `.bak`、给出代码 `CREDENTIALS_MIGRATION_CONFLICT`，提示 MUST NOT 含 token。

#### Scenario: v1 迁移与回滚窗口
- **WHEN** 启动时 `providers.json` 是含 token 的 `version: 1`
- **THEN** 凭据文件出现对应键、`providers.json` 变成 v2、同目录有 0600 的 `providers.json.bak`；该 provider 可直接建会话；迁移那次启动（绑定成功）后 `.bak` 消失

#### Scenario: 迁移失败保留旧路径
- **WHEN** 写凭据文件失败（坏文件或锁超时）
- **THEN** `providers.json` 仍是 v1、没有 `.bak`；本次启动仍能用旧 token 建会话（`session/start.api_key_env` 仍是 `MINIHNS_PROVIDER_TOKEN`），stderr 只有一条不含值的告警

#### Scenario: 迁移失败后的写路径
- **WHEN** 迁移因坏凭据文件失败，随后宿主保存一条新 provider
- **THEN** `providers.json` 仍是 `version: 1`、原有 token 原样保留、新记录只有 `api_key_env`；修好坏文件重启后迁移成功，`version: 2` 且无任何 token

#### Scenario: 同键不同 token 的冲突
- **WHEN** v1 里两条记录指向同一个键（如同一个 preset）但 token 不同
- **THEN** 迁移失败并返回 `CREDENTIALS_MIGRATION_CONFLICT`（提示不含 token），`providers.json` 仍是 v1，`.bak` 写出且不被删除，两条记录的本会话仍按各自 token 服务
