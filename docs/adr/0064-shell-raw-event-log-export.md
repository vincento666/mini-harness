# 0064 壳内允许导出原始事件日志

## Status

accepted（2026-12-13，人裁）

## Context

PRD v0.1–v0.13 把「原始日志下载」列为 v1 非目标（与 snapshot 是消息基线、不提供服务端投影同一批契约）。S5 调研发现 DSH 有官方 `@deepseek-ai/dsh-session-log-export`：头部按钮经 host `/export` 下载原始日志 ZIP。人裁决定允许壳内导出原始事件日志，同时保留「不新增 host 导出端点、不读宿主文件路径、不打包附件」的边界。

## Decision

壳 SHALL 由既有 `GET /sessions/{id}/history/events?from=0` 全量重建 durable 事件（与落盘日志同一批记录），按 seq 逐条写成 JSONL 供用户下载；MUST NOT 新增 host 导出端点、MUST NOT 直接读宿主文件、MUST NOT 打包附件或提供「复制全文」按钮。聚合账单 CSV 与该导出是两个入口：前者只含四桶数值，后者含完整事件 payload。

## Consequences

- 正面：单 owner 可离线复现会话、给 UAT/故障排查留证据；不扩协议面，host 仍零改动。
- 负面：JSONL 含未脱敏的模型输入输出与 `summary` 正文，离开 token 鉴权后由用户自行保管；分页阈值不影响该导出（它走全量历史端点，不是壳内已加载窗口）。
- 可回退性：删按钮与一个 runtime 函数即可回退，不影响事件日志格式与既有回放。
