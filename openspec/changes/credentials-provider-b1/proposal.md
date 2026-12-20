# credentials-provider-b1：proposal

> 切片 B 的第一支（stacked），自 `change/credentials-provider-a2@de42df2` 切出。落 umbrella `credentials-provider` 的 4.1：`providers.json` v2 记录形状与保存 / 删除 / `has_token` 语义，外加 4.3 的 `CREDENTIALS_*` → 500。v1→v2 迁移与 `.bak`（F1）在 stacked 的 B2（`change/credentials-provider-b2`）。

## Why

- `providers.json` 仍内联明文 `token`，与 A1–A3 的受管凭据文件是两套存储：壳保存的 key 与 CLI 读的 key 没有共同的键。
- `_bind_provider` 把 token 注入 `MINIHNS_PROVIDER_TOKEN`，`build_provider` 的「受管文件」那一层在宿主侧永远轮不到。
- 宿主侧凭据失败（坏文件 / 锁超时）今天落到 `400 INVALID_ARGUMENT`，与「请求形状不对」混在一起。

## What Changes

1. `provider_store` v2：记录字段 `token` → `api_key_env`（预设取预设默认名；自定义取 `MINIHNS_PROVIDER_<ID>_API_KEY`，F2）。
2. 保存：带 token 时 `Credentials.put`（锁内），失败 500 且不动记录；不带 token 且同 id 已有记录时沿用；预设首次保存仍要求有密钥。
3. `has_token` 只问存在性（三层解析），`GET /providers` 仍是九键。
4. 删除：删记录；仅当没有其它记录引用同一 `api_key_env` 时才删凭据。
5. `_bind_provider`：v2 记录用记录自己的键名、不再注入副本；v1 未迁移记录维持旧口径。
6. 失败面：`CREDENTIALS_UNAVAILABLE` / `CREDENTIALS_WRITE_FAILED` → `500`，detail 不含值。

## 明确不做

- 不做 v1→v2 迁移、`.bak` 与「首次成功启动后删」（B2）。
- 不碰 `turn_loop`、`protocol`、A1–A3 的 credentials 层与 `shell/src`；不改 umbrella 的 host-api delta。
- 不做 keychain、密钥轮换、`describe` 预览。

## 分叉落点（任务输入已裁，2026-12-20）

- **F2**：自定义 provider 的键名由宿主派生 `MINIHNS_PROVIDER_<ID>_API_KEY`，壳不暴露。
- **F1**（`.bak` 生命周期）属 B2，本支不涉及。
