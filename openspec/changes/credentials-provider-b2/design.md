# credentials-provider-b2：design

## 1. 形状

- `ProviderStore.load()` 返回 `(records, default_id, version)`；缺 `version` 的文件按 `1` 处理（老文件没有这个字段）。
- `ProviderStore.backup_path` / `write_backup()`：同目录 `providers.json.bak`，从创建起 0600。
- 其余形状与 B1 相同：记录只有 `api_key_env`，值在 `$MINIHNS_HOME/.credentials.yaml`。

## 2. 机制

| 时点 | 谁 | 做什么 |
| --- | --- | --- |
| 宿主启动 | `HostServer.__init__` → `migrate(store, credentials)` | 读到 v1：逐条 `put` 旧 token + `has` 读回确认 → `write_backup()` → 原子写 v2 |
| 绑定成功 | `_serve_loop` → `confirm_startup()` | 当前文件已是 v2 时删 `.bak`（F1） |
| 启动失败 | `host_main` 的校验 / 绑定失败 | 迁移已写下的 v2 与 `.bak` 都留在盘上，下次启动收尾 |

## 3. 语义与边界

- 键名：v1 记录按 B1 的规则派生（预设默认名 / 自定义 `MINIHNS_PROVIDER_<ID>_API_KEY`），迁移后写进记录。
- 迁移失败（`put` 失败、读回不一致、备份或替换 I/O 失败）：**不写** `.bak`、**不改** `providers.json`、已写入的部分凭据不回滚（下次启动重试）；stderr 一条不含值的告警；本次启动按旧口径服务（`_bind_provider` 仍注入 `MINIHNS_PROVIDER_TOKEN`）。
- `.bak` 生命周期：迁移那次启动在绑定成功后删除；绑定失败则留着，下一次以 v2 启动成功时删。
- 没有可做的迁移（文件不存在、已是 v2）是正常路径，不产生 `.bak`。
- 迁移没成功时，任何写路径（保存 / 删除 / 改默认）都保持 `version: 1` 与原有 token，不把明文 token 写进 v2 声明；版本留在 1，修好坏文件后下次启动会重新迁移。改写一条未迁移记录且不带 token 时，旧 token 原样带回记录（不 `put`、不丢 key）。
- 两条 v1 记录指向同一个 `api_key_env` 但 token 不同：不合并，安全失败（代码 `CREDENTIALS_MIGRATION_CONFLICT`），保留 v1 并写出 `.bak`，`.bak` 不删。
- `.bak` 的删除时机只有一处：**迁移那次启动在绑定成功后删**；绑定失败则留着，下一次以 v2 启动成功时删。

## 4. 测试缝

- seam ⑤：`migrate` 的纯函数判据（v2 形状、凭据值、`.bak` 0600、失败保留 v1）与 `_bind_provider` 的旧口径判据。
- seam ⑥：以 v2 启动后 `.bak` 消失、`has_token` 为真、用该记录建会话 201。

## 5. 已知代价

- 旧二进制读 v2 库会报缺密钥（单向迁移）；回滚只到 `.bak` 被删之前。
- 迁移失败期间 `providers.json` 里仍有一份明文 token（与 v1 相同），直到下次迁移成功。
