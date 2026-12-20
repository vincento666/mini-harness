# credentials-provider-b1：design

## 1. 形状

`providers.json`（`version: 2`）：

```
{version, default_id, providers: [{id, mode, preset, provider, base_url, model, proxy, api_key_env}]}
```

- `ProviderRecord` 增 `api_key_env`；`token` 退化为「v1 记录的原样字段」（v2 记录恒为空串、不落盘）。
- 值只在 `$MINIHNS_HOME/.credentials.yaml` 的 `refs[api_key_env]`；`providers.json` 里没有任何值。

## 2. 机制

| 时点 | 谁 | 做什么 |
| --- | --- | --- |
| 保存 | `_save_provider` | `build_record` → 有 token 先 `put`（`Credentials` 自己的锁内）→ 写记录 |
| 列表/详情 | `_provider_response` | `has_token(record, credentials)`：v1 看遗留 token，v2 问三层 |
| 删除 | `_delete_provider` | 先 `delete`（仅当无其它记录引用该键），再写记录 |
| 模型列表 | `_provider_models` | `Credentials.resolve(记录键)`；坏文件是 500 |
| 会话 | `_bind_provider` | v2：`api_key_env=记录键名`、不注入；v1：维持 `MINIHNS_PROVIDER_TOKEN` 注入 |

## 3. 语义与边界

- 键名派生：预设 → `PROVIDER_PRESETS[preset].api_key_env`；自定义 → `MINIHNS_PROVIDER_<ID>_API_KEY`（非字母数字转 `_`、转大写）。只依赖记录 id，跨重启稳定。
- 改预设会换键名：旧键不再被引用但不会被主动清掉（删除路径只清被删记录的键），`has_token=false` 时再次保存必须给 token（400）。
- 失败不改变记录：`put` / `delete` 失败（含锁超时）返回 500，`providers.json` 保持原样。
- 错误码映射：`CREDENTIALS_UNAVAILABLE`（坏文件 / 权限过宽 / 读不出）与 `CREDENTIALS_WRITE_FAILED`（等锁超时）都是 500；detail 只有名字、路径与错误名。

## 4. 测试缝

seam ⑥（宿主黑盒）判保存、`has_token`、共享键删除、自定义键名、500 与热更新；不新增缝。

## 5. 已知代价

- 未迁移的 v1 文件继续按旧注入口径服务；`providers.json` 里仍有明文 token，直到 B2 的迁移把值搬进凭据文件。
- 旧键在改预设后残留（见 §3），要清需人删一次记录。
