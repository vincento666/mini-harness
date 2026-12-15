# 0067 会话内权限切换以 `turn/start` 为每轮真相

## Status

accepted（2026-12-15，人裁：composer 的权限档位会话内可切换，双轴显式、壳只给三模式）

## Context

会话内改围栏两条轴需要一个「当前生效」的事实来源。可选形状：新增 `session/permission` durable 事件记录切换动作；或把该轮实际用的两条轴写在每条 `turn/start` 上。协议层已经明确把 `sandbox` 与 `approval` 当两条独立轴（不变量 E），而壳只向用户暴露「只读 / 工作区可写 / 完全访问」三个预设。新增事件类型会把 `protocol` 推到 2、并让 fold / projection / 壳 / resume 各跟一遍；核验过切换失败（`PERMISSION_UNAVAILABLE` / `INVALID_ARGUMENT`）必须无痕，事件方案做不到「先失败再不留记录」。

## Decision

`turn/start` payload SHALL 追加该轮实际生效的 `sandbox` / `approval`（值取自该轮 `env.settings`），MUST NOT 新增 durable 事件类型；切换本身不写记录。当前权限由「最后一条带 `approval` 的 `turn/start`」派生，没有则回落 `session/start.payload`；resume 与壳共用这条规则。宿主只接受两条轴（`POST /sessions/{id}/permission`），预设是壳侧常量；能力门控仍只在宿主启动期给。

## Consequences

- 正面：切换失败天然无痕；旧日志缺字段是合法历史；协议保持 `1`；六种轴组合都能表达。
- 负面：「切了但还没发消息」不可回放，壳用「待生效」补这段过渡；用户无法在 composer 独立调两条轴（记 deferred）。
- 可回退性：删掉 `turn/start` 两个字段与端点即可回到创建期口径；旧日志无需迁移。
