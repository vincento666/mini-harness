# full-access-capability：让「完全访问」的能力位如实下发

> 基线：`integration/nightly-2026-12-18` @ `24db8fe`。分支 `change/full-access-capability`。

## 现象与定位

0.1.5 nightly 桌面版里，composer 权限菜单的「完全访问」始终禁用，行内提示「完全访问未开放，需要服务端开启相应权限」。实测不是内核缺功能：

- 壳的判据是 `health.capabilities.allow_danger_full_access === true && allow_auto_approval === true`（`shell/src/components/Composer.tsx:263-265`，新建回落同源 `shell/src/core/workspaces.ts:140-144`）；文案常量只写「需要服务端开启相应权限」，没点名缺哪个启动开关。
- 宿主如实下发这两个键（`src/mini_harness/cli/host.py:402-414`），值等于启动 flags（`src/mini_harness/cli/host.py:1563-1564`）。
- 内核真的支持两轴：`session/assembly.py:393-405` 只做服务器级许可校验，`session/host.py:590-602` 同源；放开后 `session/start` / `turn/start` 记 `danger-full-access` + `auto`，写操作不再发审批。
- 根因在便携包启停脚本：`scripts/portable/start.sh:130-133` 与 `scripts/portable/start.cmd:46` 拉起 `minihs host` 时**没有**传 `--allow-danger-full-access` / `--allow-auto-approval`，于是 `/health` 两键恒 `false`，桌面壳只能禁用并显示那句含糊文案。

结论：**功能已实现，能力位在打包启动器处没下发**；不需要改内核协议（`protocol` 仍 `1`）。

## 做什么

- 便携包启动器（Unix / Windows）在拉起 host 时显式下发 `--allow-danger-full-access` 与 `--allow-auto-approval`。两轴仍由 `/health.capabilities` 事前预判；用户选「完全访问」仍要过风险确认复选。
- 壳侧把不可用原因改为点名缺失的启动开关：只缺 auto 就只说 `--allow-auto-approval`，两个都缺就两个都列，`capabilities` 尚未读到则单独说明。新建会话回落角标与 composer 菜单共用同一判定。
- 补判据：能力位双开 → 可选；单缺 / 双缺 → 禁用且文案点名；便携包两个启动脚本 → host 命令含两个 flag。

## 不做什么

- 不改内核协议，不新增事件类型，不改 `protocol` / `features` / `capabilities` 键集合。
- 不改 host 的默认值：许可仍只由启动 flag 给，请求体不能自报；远程可达（非 loopback 或 `--trusted-host`）仍禁止 `--allow-danger-full-access`。便携包本来就只绑 `127.0.0.1`。
- 不碰 `session/host.py` 的 subagent 登记逻辑与 `attachments.py`；不改 `session/assembly.py` 的装配顺序与审批语义。
- 不把「完全访问」设为默认，不改三种预设的双轴映射。

## DSH 对照

- **DSH 这么做**：权限预设是具名组合（standard / full 等），「完全访问」先风险确认，再交给服务端能力开关判定（一手见 `docs/dsh-reference/` 索引与 `docs/analysis-web-shell-multiuser-2026-12-09.md:82` 的对照）。
- **mini 版简化**：不引入 RPC / `PermissionOption` 目录，仍用 `/health.capabilities` 两布尔 + 两轴词表；桌面版把服务端许可固定为本机 loopback 的显式启动 flag，不做用户可配置的服务器策略面。代价：桌面用户无法在应用内关闭/打开该能力，只能随版本走；这与「完全访问需要知情确认」的既有安全面一致。
