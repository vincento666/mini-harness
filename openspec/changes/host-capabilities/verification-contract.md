# 验证契约

**日期**：2026-12-09（第一轮 GAPS 修正后）。这是人审的那一页；通过后进入 apply。

## 目标

壳不建会话就能从 `/health` 事前知道宿主的权限开关与资源上限，非法预设在新建面板即被禁用。

## 可观察行为

1. `capabilities` 各字段与启动 flags/常量逐点相等，含反向（未开 flag 为 false）（seam ⑥）
2. 未给 allow flags 时默认 `false`；`max_sessions=4`、`queue_depth=1`、`approval_timeout_seconds=300`（整数）（seam ⑥）
3. 附加兼容：`protocol: 1` 与 `features` 与改动前逐点相同（字段名/值/顺序），既有 `sessions` 保留（seam ⑥）
4. capabilities 只含布尔与整数，不含注入的已知密钥值/token/工作区绝对路径（seam ⑥）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：subprocess 以 `--allow-auto-approval` 起 host → `/health.capabilities` 五字段逐点等于 `{allow_danger_full_access: false, allow_auto_approval: true, max_sessions: 4, queue_depth: 1, approval_timeout_seconds: 300}`；再以默认 flags 起 → 两 allow 布尔均 false（反向断言，复核 m9）；证据等级：跑到 |
| 2 | seam ⑥：默认 flags 起 host → 五字段等于默认值表，且 `approval_timeout_seconds` 为 int `300`（非 `300.0`）；证据等级：跑到 |
| 3 | seam ⑥：断言响应 `protocol` / `features` / `sessions` 与改动前 fixture 逐点相同（字段名、值、顺序）；去掉「流程不红」措辞（复核 m5）；证据等级：跑到 |
| 4 | seam ⑥：capabilities 值类型仅 bool/int；测试环境**注入已知密钥值**（如 `MINIHNS_TEST_SECRET=known-canary-…`）与 token 后断言响应全文不含该值（复核 m4）；另断言响应全文不含启动 `--workspace` 的绝对路径形态（复核 m3）；证据等级：跑到 |

## 坏法清单（变异种子）

1. capabilities 读请求参数或会话状态（应是启动期快照）
2. allow 字段名与启动 flag 错位（UI 误判可用性）
3. 把 `api_key_env` 的**值**或 token 漏进 capabilities（判据 4 注入已知值后可杀）
4. 顺手改 `protocol` 数字（旧壳 fail-loud 拒绝渲染）
5. float 直序列化 `300.0`（int 断言红；复核 M2）
6. 工作区绝对路径漏进响应（判据 4 路径扫描可杀；复核 m3）

## 不验什么

- 运行中修改 capabilities（非目标）
- 独立 /capabilities 路由（非目标）
- SSE 连接上限暴露（人裁项 2 建议不暴露）

## 待裁决

- 无：proposal「人裁项」1–4 已于 2026-12-09 经用户全按建议裁决（见 proposal 裁决行）。剩余门禁为独立复核第二轮闭合。