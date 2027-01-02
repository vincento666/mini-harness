# schedule-adapter-cas：UAT 场次骨架

> 场次 + 观察表；按 `openspec/config.yaml` 的 rules 在 propose 阶段立骨架，让人与实现同步跑。**本轮只落骨架，观察值为空**，apply 期按实测填。
> 被测对象：适配进程（`sidecar/schedule-adapter`）＋ 真实日程数据根；mini 侧写工具 `schedule_update_item` / `schedule_delete_item`。

## 前置

- [ ] 适配进程真进程已起（随机端口 + 临时数据根），健康检查通过
- [ ] 已准备一条测试 item（记下其 `id` 与初始 `version`）
- [ ] 已订阅 `GET /schedule/events`（观察 revision 与 `changed` 帧）

## 场次

| # | 场次 | 操作 | 期望观察 |
| --- | --- | --- | --- |
| U1 | 过期版本写被拒 | 先无条件写一次把 `version` 推到 N，再带 `expectedVersion=N-1` 写同一 item | 409；`errorDetail.code=SCHEDULE_VERSION_CONFLICT`；`details={expectedVersion:N-1, actualVersion:N}`；item 标题不变；revision 不前进；无 `changed` 帧 |
| U2 | 版本相符写成功 | 带 `expectedVersion=N` 写 | 200；item `version` = N+1；revision +1；一条 `changed` 帧 |
| U3 | 省略版本仍是 LWW | 不带 `expectedVersion` 写 | 200；写生效；无 409（与旧 UI 行为一致） |
| U4 | 删除的版本判定 | 带过期 `expectedVersion` 删 | 409；item 仍在；revision 不前进 |
| U5 | 非法版本值 | 带 `expectedVersion=0` / `-1` / `1.5` 写 | 400；`field=expectedVersion`；零写入 |
| U6 | 并发同版本写 | 并发两个同 `expectedVersion` 的 PUT | 恰好一个成功、一个 409；`version` 只 +1 |
| U7 | mini 侧冲突呈现 | 用 `schedule_update_item` 带过期 `expectedVersion` | 工具结果 `outcome=TOOL_IO_FAILED`；`content.error.code=SCHEDULE_VERSION_CONFLICT`；`details` 透传 |
| U8 | 审批简报口径 | 打开写操作审批卡 | 简报**不再**写「适配层忽略 expectedVersion，不能假定 CAS」；状态行带目标 item 当前 `version`（待 D-7 裁定文案） |
| U9 | 壳侧 409 不覆盖本地 | 壳上编辑一个已被并发改过的 item | 本地值不被 409 响应覆盖；显示既有错误区（08 契约 SHELL-3 既有要求） |

## 观察表（apply 期填实测值）

| 场次 | 实测结果 | 实测值 / 响应原文摘要 | 判定 | 备注 |
| --- | --- | --- | --- | --- |
| U1 | | | | |
| U2 | | | | |
| U3 | | | | |
| U4 | | | | |
| U5 | | | | |
| U6 | | | | |
| U7 | | | | |
| U8 | | | | |
| U9 | | | | |

## 判读规则

- **U1 是本 change 的核心**：它必须复现 F8 的同一场景并给出相反结果（F8 记录：过期 `expectedVersion=1` 写入照写成功、`version` 2→3、revision 6→7、无 409，见 `docs/verification/schedule-integrations-config-real-endpoint.md:335`）。
- U3 / U9 是**零回归**判据：旧 UI 与壳的行为不得改变。
- U6 区分两种落点：只在适配层前置校验的方案未必做得到「恰好一成一拒」，若做不到，须在判决里如实记为 **misses** 而不是判 PASS。
