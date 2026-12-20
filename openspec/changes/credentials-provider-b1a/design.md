# credentials-provider-b1a：design

## 形状与机制

- `ProviderRecord` 增 `api_key_env`（预设记录非空，自定义记录为空串）；`token` 保留给自定义 / v1 记录。
- 保存：`build_record` 给预设记录填键名并返回待写 token；`_save_provider` 先 `Credentials.put`（锁内）再 `write`；自定义记录没有待写 token，token 原样留在记录里。
- `has_token(record, credentials)`：`token != ""` 或 `credentials.has(api_key_env)`。
- `_provider_models` / `_bind_provider`：`api_key_env` 非空走三层解析、只把键名写进 `session/start`；为空走旧口径。
- 删除：`api_key_env` 为空或仍被其它记录引用时不动凭据文件。

## 语义

- 预设首次保存仍要求有密钥（400），不带 token 的替换沿用已有凭据。
- 凭据失败（坏文件 / 锁超时）在本片回 `400 INVALID_ARGUMENT`，detail 不含值，`providers.json` 不变。

## 测试缝与代价

seam ⑥。**本片是中间态，不可单独发布 / 合入**：自定义 provider 仍会把 token 写进 `providers.json`（B1b 换成引用），凭据失败仍是 400（B1b 升 500）。
