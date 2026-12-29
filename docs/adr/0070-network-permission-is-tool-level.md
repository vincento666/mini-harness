# 0070 联网权限是工具级开关，不是 OS 级网络隔离

## Status

accepted（2026-12-17，`change/network-permission`：默认开启，关闭时网络类工具在派发前被拒）

## Context

需要在不改 provider TLS 分支、不改 GUI 视觉的前提下，给会话一个可持久化、可随请求传给宿主的「允许联网」开关。OS 级网络命名空间 / 防火墙在 Linux、macOS、Windows 上不可移植，且 roadmap 明确 MVP 不做网络隔离；当前工具表里真正会出网的是 `subagent`（经 provider 调用模型），`bash` 则是任意子进程，harness 无法在不做 OS 隔离的情况下可靠区分它是否联网。

## Decision

`network_access` SHALL 作为 `SessionSettings` 的一条权限轴（默认 `true`），随 `session/start` 落盘；关闭时只有声明 `requires_network` 的工具在派发前被拒，结果词为 `NETWORK_DISABLED`，本轮以 `stop_reason=NETWORK_ERROR` 收口。provider 自身的端点连接不受该开关影响；`bash` 等子进程的网络访问不做 OS 级拦截。

## Consequences

- 正面：可移植、可测、不触碰 provider TLS；拒绝发生在执行前，不消耗步数。
- 负面：`bash` 仍可联网；要真正隔离需要另立 OS 沙箱 change。
- 可回退性：删掉字段与派发检查即可；旧日志缺该字段按 `true` 处理。
