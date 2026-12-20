# credentials-provider-b1a：proposal

> 切片 B 的第一支（stacked），自 `change/credentials-provider-a2@de42df2` 切出。落 4.1 的前半步：**预设** provider 的记录改成 `api_key_env` 引用、`has_token` 只看存在性、保存写凭据在锁内、删除只清无引用键。自定义 provider 仍在旧字段上（token 写记录里），它连同 F2 派生键名在 B1b；`CREDENTIALS_*` → 500 也在 B1b（本支是 `400 INVALID_ARGUMENT`）。

## What Changes

1. 预设记录：`api_key_env = PROVIDER_PRESETS[preset].api_key_env`，值写 `$MINIHNS_HOME/.credentials.yaml`，`providers.json` 不再有 token。
2. `has_token` 只问存在性；保存先 `put`（锁内）再写记录，失败不动记录。
3. 删除记录时，仅当没有其它记录引用同一键才删凭据。
4. 自定义记录保持旧口径（token 在记录里、会话注入 `MINIHNS_PROVIDER_TOKEN`）。

> **中间态：不可单独发布 / 合入。** 自定义记录仍是旧字段、凭据失败仍是 400；两者都由 B1b 收口，D 只能基于修复后的 B 栈重建。

## 明确不做

- 自定义记录的 `api_key_env` 与 F2 派生键名（B1b）；`CREDENTIALS_*` → 500（B1b）；v1→v2 迁移与 `.bak`（B2）。
- 不碰 `turn_loop` / `protocol` / `shell/src`，不改 umbrella 的 host-api delta。
