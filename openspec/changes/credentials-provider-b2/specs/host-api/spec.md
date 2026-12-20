## ADDED Requirements

### Requirement: 旧 provider 库的迁移与回滚窗口

宿主启动时读到 `version: 1` 的 `providers.json` SHALL 先按 B1 的规则把每条记录的 token 写进受管凭据文件并读回确认，再写同目录 `providers.json.bak`（0600）并原子替换为 `version: 2`。任一步失败 MUST NOT 改写 `providers.json`、MUST NOT 留下 `.bak`，本次启动 SHALL 继续按旧 token 口径服务，stderr SHALL 只有一条不含密钥值的告警。迁移成功且绑定成功后 SHALL 删除 `.bak`；绑定失败时 `.bak` SHALL 保留，等下一次以 v2 成功启动时删。

#### Scenario: v1 迁移与回滚窗口
- **WHEN** 启动时 `providers.json` 是含 token 的 `version: 1`
- **THEN** 凭据文件出现对应键、`providers.json` 变成 v2、同目录有 0600 的 `providers.json.bak`；该 provider 可直接建会话；v2 首次成功启动后 `.bak` 消失

#### Scenario: 迁移失败保留旧路径
- **WHEN** 写凭据文件失败（坏文件或锁超时）
- **THEN** `providers.json` 仍是 v1、没有 `.bak`；本次启动仍能用旧 token 建会话（`session/start.api_key_env` 仍是 `MINIHNS_PROVIDER_TOKEN`），stderr 只有一条不含值的告警
