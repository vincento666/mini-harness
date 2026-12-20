# credentials-provider-b1b：proposal

> 切片 B 的第二支（stacked），自 `change/credentials-provider-b1a@d87e172` 切出。落 4.1 的后半步与 4.3：**自定义** provider 也换成 `api_key_env` 引用，键名由宿主按 id 派生（F2）；宿主侧凭据失败从 `400 INVALID_ARGUMENT` 升为 `500 CREDENTIALS_*`。v1→v2 迁移与 `.bak` 在 B2。

## Why

- B1a 只把预设记录搬进受管凭据文件；自定义记录仍把 token 写进 `providers.json`，与「记录只留键名」的目标不一致。
- 自定义记录如果共用一个固定键名，多条记录会互相覆盖；键名必须由记录 id 派生才稳定且不串。
- 坏凭据文件 / 锁超时是宿主侧存储问题，落到 400 会和「请求形状不对」混在一起。

## What Changes

1. F2：`api_key_env_for(id)` 派生 `MINIHNS_PROVIDER_<ID>_API_KEY`（非字母数字转 `_`、转大写），自定义记录落盘时写它；`build_record` 对两种模式都只返回待写 token，记录里不再留 token。
2. 保存 / 删除 / `/models` / 建会话的凭据失败统一走 `_credential_response`，映射 `500 CREDENTIALS_UNAVAILABLE` 与 `500 CREDENTIALS_WRITE_FAILED`。
3. 删掉 B1a 里「自定义记录沿用旧 token 字段」的分支与替换时回填 token 的那一行。
4. 判据：自定义键名派生与落盘、共享键删除、两种 500、`/models` 每次重新解析（热更新）。

## 明确不做

- v1→v2 迁移与 `.bak`（B2）；不改 `turn_loop` / `protocol` / `shell/src`；不改 umbrella 的 host-api delta。
