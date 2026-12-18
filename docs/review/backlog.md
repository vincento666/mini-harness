# Review Backlog

验收复盘中「不阻塞当轮、但要单独 change 处理」的遗留项。一条一个条目，字段固定：来源 / 位置 / 问题 / 建议。

## P3 纯附件消息用例仍用假 id 打真实 `/messages`

- 来源：0.1.5 验收 P1-2 / 2026-12-18
- 位置：`shell/e2e/v15-attachments.spec.ts` 的「纯附件消息」用例
- 问题：仍用假 id `att-2` 调真实 `/api/sessions/*/messages`，只因断言只看请求体而绿；与 P1-2 同属 mock 失配
- 建议：改为同时 mock `/messages` 或真实上传；单独 change 处理
