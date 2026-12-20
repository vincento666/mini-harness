# credentials-provider-b：design

## 1. 形状

`providers.json`（`version: 2`）：

```
{version, default_id, providers: [{id, mode, preset, provider, base_url, model, proxy, api_key_env}]}
```

- `ProviderRecord` 增 `api_key_env`；`token` 退化为「未迁移 v1 记录的原样字段」（迁移成功后恒为空串、不落盘）。
- `ProviderStore.load()` 返回 `(records, default_id, version)`；坏文件按「空集合 + 当前版本」处理（不崩、不猜）。
- 值只在 `$MINIHNS_HOME/.credentials.yaml` 的 `refs[api_key_env]`；`providers.json` 里没有任何值。

## 2. 机制

| 时点 | 谁 | 做什么 |
| --- | --- | --- |
| 宿主启动 | `HostServer.__init__` | `migrate(store, credentials)`：v1 记录逐条 `put` + `has` 读回确认，然后 `write_backup()` + `write()` v2 |
| 绑定成功 | `_serve_loop` | `confirm_startup()`：当前文件已是 v2 时删 `.bak` |
| 保存 | `_save_provider` | `build_record` → 有 token 先 `put`（`Credentials` 自己的锁内）→ 写记录 |
| 列表/详情 | `_provider_response` | `has_token(record, credentials)`：v1 看遗留 token，v2 问三层 |
| 删除 | `_delete_provider` | 先 `delete`（仅当无其它记录引用该键），再写记录 |
| 会话 | `_bind_provider` | v2：`api_key_env=记录键名`、不注入；v1：维持 `MINIHNS_PROVIDER_TOKEN` 注入 |

## 3. 语义与边界

- 键名派生：预设 → `PROVIDER_PRESETS[preset].api_key_env`；自定义 → `MINIHNS_PROVIDER_<ID>_API_KEY`（非字母数字转 `_`、转大写）。只依赖记录 id，跨重启稳定。
- 改预设会换键名：旧键在删除「最后一条引用它的记录」时清掉；新键没有凭据时 `has_token=false`，再次保存必须给 token（400）。
- 迁移失败：不写 `.bak`、不改 `providers.json`、已写入的部分凭据不回滚（下次启动重试）；stderr 一条不含值的告警；本次启动按 v1 旧口径服务。
- 失败不改变记录：`put` / `delete` 失败（含锁超时）返回 500，`providers.json` 保持原样。
- 错误码映射：`CREDENTIALS_UNAVAILABLE`（坏文件 / 权限过宽 / 读不出）与 `CREDENTIALS_WRITE_FAILED`（等锁超时）都是 500；detail 只有名字、路径与错误名。

## 4. 测试缝

seam ⑥（宿主黑盒）判保存、删除、`has_token`、迁移、`.bak`、500 与热更新；迁移与旧口径另有 seam ⑤ 级的纯函数判据（`migrate` / `_bind_provider`），用临时目录，不碰真实 home。

## 5. 已知代价

- 旧二进制读 v2 库会报缺密钥（单向迁移）；回滚只到 `.bak` 被删之前（F1）。
- 迁移失败期间 `providers.json` 里仍有一份明文 token（与 v1 相同），直到下次迁移成功。
- 改预设（或换 id）会把记录指向新键，旧键不再被引用但不会被主动清掉（删除路径只清「被删记录的键」）；要清需人删一次记录或手改凭据文件。这是本切片的已知缺口，未在规格里承诺。
