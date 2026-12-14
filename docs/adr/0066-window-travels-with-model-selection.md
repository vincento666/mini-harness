# 0066 `window` 随模型选择、由客户端携带，不做服务端 catalog

## Status

accepted（2026-12-14，人裁）

## Context

窗口预算是会话级参数（不变量 D），而切模型后新模型的上下文上限与旧模型不同。可选形状：host 内置一张「模型 → 窗口」表并下发；或让客户端在切换时把 `window` / `reserve` 一并给出。DSH 不提供模型 catalog 端点，窗口是客户端选择的一部分；本仓库「始终不做多模型路由」，内置表会把 provider 知识塞进 host 并随端点漂移。

## Decision

`POST /sessions/{id}/model` SHALL 接受可选的 `window` / `reserve`（正整数、`window > reserve`），缺省沿用会话当前值；生效后该值进入 `model/request` 并成为后续轮的预算与压缩触发线。MUST NOT 在 host 内维护模型到窗口的映射表，MUST NOT 因切换模型自动改写未显式给出的窗口。壳侧的三级解析是「工作区 defaults → 选中 profile → 全局 defaults」。

## Consequences

- 正面：host 不持有会过期的模型知识；切换是单条幂等请求，坏窗口在受理时即被拒。
- 负面：用户切到大窗口模型却没带 `window` 时会沿用旧的小窗口，可能过早压缩；因此壳的 profile 允许写死 `window` / `reserve`。
- 可回退性：忽略请求里的这两个字段即回到会话级固定窗口，事件字段可继续读作只写不用的观测值。
