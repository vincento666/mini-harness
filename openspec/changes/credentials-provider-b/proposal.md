# credentials-provider-b：proposal

> 切片 B，自 `change/credentials-provider-a2@de42df2` 切出（A2 已含 O4）。它把 umbrella `credentials-provider` 的 tasks 4.1–4.3 落成实现：`providers.json` v2、v1 迁移、F1/F2 的裁决结果。A1/A3/A2 已提供 `Credentials` 的全部读写 API 与 `build_provider` 每次重新解析，本 change 只动宿主侧的记录、迁移与失败面。

## Why

- `providers.json` 仍内联明文 `token`，与 A1–A3 的受管凭据文件是两套存储：壳保存的 key 与 CLI 读的 key 没有共同的键。
- `_bind_provider` 把 token 注入 `MINIHNS_PROVIDER_TOKEN`，`build_provider` 的「受管文件」那一层在宿主侧永远轮不到。
- 没有 v1→v2 迁移，改记录形状本身就会让老用户丢 key。

## What Changes

1. `provider_store` v2：记录字段 `token` → `api_key_env`（预设取预设默认名；自定义取 `MINIHNS_PROVIDER_<ID>_API_KEY`，F2）。
2. 保存：带 token 时 `Credentials.put`（锁内），失败 500 且不动记录；不带 token 且同 id 已有记录时沿用，预设首次保存仍要求有密钥。
3. `has_token` 只问存在性（三层解析）；`GET /providers` 仍是九键。
4. 删除：删记录；仅当没有其它记录引用同一 `api_key_env` 时才删凭据。
5. 迁移：读到 v1 先写凭据并读回确认，再写 `.bak`（0600）+ 原子替换 v2；失败保留 v1 与旧注入口径。`.bak` 在 v2 首次成功启动（绑定成功）后删（F1）。
6. 失败面：`CREDENTIALS_UNAVAILABLE` / `CREDENTIALS_WRITE_FAILED` → `500`，detail 不含值。
7. `_bind_provider`：v2 记录用记录自己的键名、不再注入副本；v1 未迁移记录维持旧口径。

## 明确不做

- 不碰 `turn_loop`、`protocol`、A1–A3 的 credentials 层与 `shell/src`；`GET /providers` 九键不变。
- 不做 keychain、密钥轮换、`describe` 预览；不改 umbrella 的同段 delta（归档时人裁以哪份为准）。
- 迁移失败除「下次启动重试」外不做自动修复。

## 分叉落点（任务输入已裁，2026-12-20）

- **F1**：`.bak` 保留到 v2 首次成功启动后删（绑定成功即删；收掉一份明文副本优先于永久回滚）。
- **F2**：自定义 provider 的键名由宿主派生 `MINIHNS_PROVIDER_<ID>_API_KEY`，壳不暴露。
