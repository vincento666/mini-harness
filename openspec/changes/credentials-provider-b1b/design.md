# credentials-provider-b1b：design

## 形状

- 所有 v2 记录（预设与自定义）都有非空 `api_key_env`；`token` 只作为 v1 文件的原样字段存在。
- 自定义记录的键名 = `MINIHNS_PROVIDER_<ID>_API_KEY`，`<ID>` 非 `[A-Za-z0-9]` 转 `_` 再转大写；只依赖记录 id。

## 机制

| 时点 | 谁 | 做什么 |
| --- | --- | --- |
| 保存 | `_save_provider` | `build_record` → 有 token 先 `put(api_key_env, token)`（锁内）→ 写记录 |
| 删除 | `_delete_provider` | 仅当没有其它记录引用同一键时才 `delete` |
| 模型列表 | `_provider_models` | `Credentials.resolve(api_key_env)`；失败 500 |
| 会话 | `_bind_provider` | 键名写进 `session/start`，值由 `build_provider` 每次解析 |
| 任一处凭据失败 | `_credential_response` | `CREDENTIALS_UNAVAILABLE` / `CREDENTIALS_WRITE_FAILED` → 500，detail 不含值 |

## 语义与边界

- 同一 id 的记录键名跨重启稳定；不同 id 不共享键，避免互相覆盖。
- 预设首次保存仍要求有密钥（400）；自定义允许没有 token（`has_token=false`，`/models` 用本地占位值）。
- 失败不改变记录：`put` / `delete` 失败时 `providers.json` 保持原样。

## 测试缝与代价

seam ⑥。代价：改预设仍会换键名，旧键不再被引用但不会被主动清掉（删除路径只清被删记录的键）。
