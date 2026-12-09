# 验证契约

**日期**：2026-12-09（第一轮 GAPS 修正后）。这是人审的那一页；通过后进入 apply。

## 目标

壳不建会话就能从 `/health` 事前知道宿主的权限开关与资源上限，非法预设在新建面板即被禁用。

## 可观察行为

1. `capabilities` 各字段与启动 flags/常量逐点相等，含反向（未开 flag 为 false）（seam ⑥）
2. 未给 allow flags 时默认 `false`；`max_sessions=4`、`queue_depth=1`、`approval_timeout_seconds=300`（整数）（seam ⑥）
3. 附加兼容：`protocol: 1` 与 `features` 与改动前逐点相同（字段名/值/顺序），既有 `sessions` 保留（seam ⑥）
4. capabilities 只含布尔与整数，不含注入的已知密钥值/token/工作区绝对路径（seam ⑥）
5. 快照语义前提：同一进程内多次请求值恒等；换配置重启后值随之改变（seam ⑥；壳侧「重连必重读」不在本判，见 design §3）
6. `approval_timeout_seconds` 能如实表达 `0`（`0` = 无限等待，OQ18 2026-12-09 裁），不被当非法值拒绝（seam ⑥）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：subprocess 以 `--allow-auto-approval` 起 host → `/health.capabilities` 五字段逐点等于 `{allow_danger_full_access: false, allow_auto_approval: true, max_sessions: 4, queue_depth: 1, approval_timeout_seconds: 300}`；再以默认 flags 起 → 两 allow 布尔均 false（反向断言，复核 m9）；证据等级：跑到 |
| 2 | seam ⑥：默认 flags 起 host → 五字段等于默认值表，且 `approval_timeout_seconds` 为 int `300`（非 `300.0`）；证据等级：跑到 |
| 3 | seam ⑥：断言响应 `protocol` / `features` / `sessions` 与改动前 fixture 逐点相同（字段名、值、顺序）；去掉「流程不红」措辞（复核 m5）；证据等级：跑到 |
| 4 | seam ⑥：capabilities 值类型仅 bool/int；测试环境**注入已知密钥值**（如 `MINIHNS_TEST_SECRET=known-canary-…`）与 token 后断言响应全文不含该值（复核 m4）；另断言响应全文不含启动 `--workspace` 的绝对路径形态（复核 m3）；证据等级：跑到 |
| 5 | seam ⑥：同进程连续 3 次 `GET /health` 五字段恒等；以 `--allow-auto-approval` 重启后同字段变 `true`（复核 N1）；证据等级：跑到 |
| 6 | seam ⑥：装配层以 `approval_timeout=0` 调用（单元级）→ 字段序列化为 int `0` 且无报错；若该 flag 尚未落地（`host-approval-timeout` 之前），以常量替换点断言「0 不被当作非法/被夹到最小值」；证据等级：跑到（单元）+ 端到端留 `host-approval-timeout` 的 UAT |

## 坏法清单（变异种子）

1. capabilities 读请求参数或会话状态（应是启动期快照）
2. allow 字段名与启动 flag 错位（UI 误判可用性）
3. 把 `api_key_env` 的**值**或 token 漏进 capabilities（判据 4 注入已知值后可杀）
4. 顺手改 `protocol` 数字（旧壳 fail-loud 拒绝渲染）
5. float 直序列化 `300.0`（int 断言红；复核 M2）
6. 工作区绝对路径漏进响应（判据 4 路径扫描可杀；复核 m3）
7. 每次请求重新读运行期状态（快照应恒定；判据 5 可杀）
8. `0` 被当成非法值夹到最小值或报错（判据 6 可杀，OQ18）

## 不验什么

- 运行中修改 capabilities（非目标）
- 独立 /capabilities 路由（非目标）
- SSE 连接上限暴露（人裁项 2 建议不暴露）

## 待裁决

- 无：proposal「人裁项」1–4 已于 2026-12-09 经用户全按建议裁决（见 proposal 裁决行）。剩余门禁为独立复核第二轮闭合。