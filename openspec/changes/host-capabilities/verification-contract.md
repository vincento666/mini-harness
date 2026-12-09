# 验证契约

**日期**：2026-12-09。这是人审的那一页；通过后进入 apply。

## 目标

壳不建会话就能从 `/health` 事前知道宿主的权限开关与资源上限，非法预设在新建面板即被禁用。

## 可观察行为

1. `capabilities` 各字段与启动 flags/常量逐点相等（seam ⑥）
2. 未给 allow flags 时默认 `false`；`max_sessions=4`、`queue_depth=1`、`approval_timeout_seconds=300`（seam ⑥）
3. 附加兼容：`protocol: 1` 与 `features` 不变，忽略 capabilities 的旧客户端照常工作（seam ⑥）
4. capabilities 只含布尔与整数，不含密钥/env 值/token（seam ⑥）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：subprocess 以 `--allow-auto-approval` 起 host → `/health.capabilities.allow_auto_approval == true` 且 `allow_danger_full_access == false`；证据等级：跑到 |
| 2 | seam ⑥：默认 flags 起 host → 五字段等于默认值表；证据等级：跑到 |
| 3 | seam ⑥：断言 protocol/features 与改动前逐点相同；只读 protocol/features 的客户端流程不红；证据等级：跑到 |
| 4 | seam ⑥：capabilities 值类型仅 bool/int；响应全文不含 token 与 `*_API_KEY` 值；证据等级：跑到 |

## 坏法清单（变异种子）

1. capabilities 读请求参数或会话状态（应是启动期快照）
2. allow 字段名与启动 flag 错位（UI 误判可用性）
3. 把 `api_key_env` 的**值**或 token 漏进 capabilities
4. 顺手改 `protocol` 数字（旧壳 fail-loud 拒绝渲染）

## 不验什么

- 运行中修改 capabilities（非目标）
- 独立 /capabilities 路由（非目标）
- SSE 连接上限暴露（人裁项 2 建议不暴露）

## 待裁决

- proposal「人裁项」1–2（公开契约新增字段、字段集）。