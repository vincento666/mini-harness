# credentials-provider-b2：proposal

> 切片 B 的第二支（stacked），自 `change/credentials-provider-b1b@937bc21` 切出。落 umbrella `credentials-provider` 的 4.2：v1→v2 迁移与 `.bak` 回滚窗口（F1 已裁：迁移那次启动绑定成功后删）。

## Why

- B1 已把记录形状与保存 / 删除改成 v2，但老文件里的明文 token 不会自己搬进凭据文件；不迁移就等于让老用户丢 key。
- 迁移必须可回滚：写一半或写坏时要能回到旧二进制可读的状态。

## What Changes

1. `migrate(store, credentials)`：v1 记录逐条 `put` + `has` 读回确认 → `write_backup()`（0600）→ 原子写 v2。
2. `ProviderStore.load()` 带上 `version`，供迁移与启动确认判 v1 / v2。
3. `HostServer.__init__` 启动期调用；失败只告警（不含值）、不改 v1、本次启动按旧 token 口径服务。
4. `confirm_startup()`：绑定成功后删 `.bak`（F1）。

## 明确不做

- 不改 B1 的记录形状、保存 / 删除 / `has_token` 语义；不改 umbrella 的 host-api delta。
- 不做永久保留 `.bak`、不做双向迁移、不做自动修复迁移失败。

## 分叉落点（任务输入已裁，2026-12-20）

- **F1**：`.bak` 保留到 v2 首次成功启动后删（绑定成功即删；收掉一份明文副本优先于永久回滚）。
