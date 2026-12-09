# Tasks

## 1. 实现

- [x] 1.1 ADR `0060-freeze-host-protocol-v1`（canonical 版本规则、ephemeral delta 保留、已知例外）
- [x] 1.2 `host-protocol` 规格 + `host-api` MODIFIED delta（health 的 v1 标识与版本策略）
- [x] 1.3 判据：字面端点清单（独立硬编码）+ 会话路由 404 `error.code` + 错方法 405 + route-missing `text/plain`（seam ⑥；先落判据，再用临时删路由/改方法取得红证）
- [x] 1.4 判据：鉴权先于路由（401）、OPTIONS 204、HEAD 200、`POST /sessions` 非法体 400 且不建会话
- [x] 1.5 判据：`/health` 形状（键顺序、`type(protocol) is int and == 1`、`features` 精确列表、`sessions` int、capabilities 五键只 bool/int）
- [x] 1.6 实现到绿（预期零运行时改动；若判据测出与既有规格不一致，按既有规格修实现并记账）
- [x] 1.7 规格 ↔ 测试清单 ↔ 路由注册三方对读（UAT 场 7 的执行项；发现漏项先改规格再改判据）

## 2. 收尾

- [x] 2.1 真实端点验收
- [x] 2.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/host-protocol-freeze-uat.md`）
- [x] 2.3 变异测试一轮（记录 `docs/verification/host-protocol-freeze-mutation.md`；至少覆盖 contract 坏法 1–10 里的可执行项）
- [x] 2.4 Learning Gate
