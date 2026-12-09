# Tasks

## 1. 实现

- [x] 1.1 判据：capabilities 与启动 flags 逐点相等（seam ⑥，先红）
- [x] 1.2 实现 `_health` capabilities 到绿
- [x] 1.3 判据+实现：默认值表与附加兼容（protocol/features 不变）
- [x] 1.4 判据+实现：只含 bool/int、无密钥/env 值/token/路径
- [x] 1.5 判据+实现：启动快照恒定（同进程多次请求值恒等）且重启换配置后随之改变（复核 N1）
- [x] 1.6 判据+实现：`approval_timeout_seconds` 如实表达 `0`=无限，不被当非法值（OQ18）

## 2. 收尾

- [ ] 2.1 真实端点验收
- [ ] 2.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/host-capabilities-uat.md`）
- [ ] 2.3 变异测试一轮（记录 `docs/verification/host-capabilities-mutation.md`）
- [ ] 2.4 Learning Gate