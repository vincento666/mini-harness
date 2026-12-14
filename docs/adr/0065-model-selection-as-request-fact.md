# 0065 会话内模型选择以 `model/request` 为每调用真相

## Status

accepted（2026-12-14，人裁：会话内切模型持续生效）

## Context

会话内切模型需要一个「当前生效」的事实来源。可选形状：新增 `model/selected` 事件记录切换动作；或把这次调用实际用的选择写在每条 `model/request` 上。DSH 的事件面以「每次请求自述」为主，切换不落独立事件；本仓库不变量 A 要求日志只追加，事件类型每加一种都要全链路（fold / projection / 壳 / 协议）跟一遍。核验过：切换失败（`MODEL_UNAVAILABLE` / `INVALID_ARGUMENT`）不应留痕，而事件方案必然先写一条再失败，要么写假记录要么补回滚。

## Decision

`model/request` SHALL 追加 `provider` / `model` / `base_url` / `api_key_env` / `window` / `reserve`（mock 另带 `fixture`），值取自该步的 `settings`；MUST NOT 新增 durable 事件类型，切换动作本身不写任何记录。当前选择由「最后一条带 `provider` 的 `model/request`」派生（壳与 resume 同一条规则），没有这样的记录时回落 `session/start.payload`。

## Consequences

- 正面：切换失败天然无痕；日志旧记录缺字段是合法历史（fold 不变）；没有第 N+1 种事件要维护。
- 负面：`session/start` 的端点字段不再是权威，读者必须知道派生规则；一次切换要等下一轮发出请求才在日志里可见（壳用 `model-pending` 补这段过渡）。
- 可回退性：删掉壳侧派生与三条写入即可回到 `session/start` 口径；旧日志无需迁移。
