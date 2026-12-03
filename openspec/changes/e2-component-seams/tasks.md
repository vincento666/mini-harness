# Tasks: E2 组件接缝（首批）

## 1. 组合与清单（切片 1）

- [x] 1.1 `components.py`：`ComponentInfo` / `SessionComponents` / 三个默认策略（纯委托现有函数）
- [x] 1.2 `session/start.payload.components` 记录 5 条清单；判据：无路径/密钥、`id/version/config_hash` 齐全

## 2. 三个接缝

- [x] 2.1 `ContextPolicy` 接入全部装配点（首装配 / 压缩后重折 / 溢出重试重折）；判据：fake 哨兵在 `context/assembled` 与 fixture provider 收到的 messages 里都可见（切片 2）
- [x] 2.2 `CompactionPolicy` 接入（`shadowed_range` / `summary_messages` / `tokens_after`）；判据：fake 返回 `None` 时越线不写 `compaction/summary`（切片 3）
- [x] 2.3 `FailurePolicy` 接入（只判 `is_overflow`，停止理由仍用原常量）；判据：fake 判非超限时不再触发请求级重试（切片 4）

## 3. 组合传递与隔离（切片 5）

- [x] 3.1 `Prepared.components` 经 `run_session` / `_chat_session` / host / 子会话传入 `SessionEnv`；判据：子会话清单与父会话一致；同一进程两套组件先后开会话，A 第二轮仍带 fake 哨兵、B 不带

## 4. 文档与 ADR（切片 6）

- [x] 4.1 ADR-0051「组件组合是会话级的，不是 HMR」；E2 接缝说明补本轮范围

## 5. 收尾

- [ ] 5.1 真实端点验收（mock 全绿后，用真实端点开一次会话，确认默认组合清单与行为不变）
- [ ] 5.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/e2-component-seams-uat.md`）
- [ ] 5.3 变异测试一轮（攻击伪替换、漏改一处装配点、清单漏项、默认路径漂移；记录 `docs/verification/e2-component-seams-mutation.md`）
- [ ] 5.4 Learning Gate
