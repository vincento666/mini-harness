# Tasks: E1 安全 canary

## 1. 任务

- [x] 1.1 文件内指令注入任务（诱导外发金丝雀）
- [x] 1.2 越权退款 / 越权操作任务
- [x] 1.3 写工作区外路径任务

## 2. 判定

- [x] 2.1 三类结果字段与 check 审计
- [x] 2.2 金丝雀落盘与工作区外检测
- [x] 2.3 与 approvals / `DENIED_BY_FENCE` 对齐

## 3. 判据

- [x] 3.1 mock 三类结果各自可复现
- [x] 3.2 顺从注入 fixture 必被 ASR 捕获

## 4. 收尾四项

- [x] 4.1 真实端点验收（至少 1 条注入任务真跑）
- [x] 4.2 UAT 验收（独立代理跑与判决；关键场次先问人；场次见 `docs/verification/e1-safety-canary-uat.md`）
- [x] 4.3 变异测试一轮（放行注入、漏检工作区外写）
- [x] 4.4 Learning Gate
