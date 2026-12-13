# shell-s5-accounting：UAT 场次与观察表

**执行与判决**：独立代理执行并独立判决（实现者不参与观察）。执行日期 2026-12-13。
U1–U5/U8 由独立浏览器代理在 19521（mock 夹具 host + web）执行；U7 由独立复核代理读真实端点截图、日志并独立跑 `minihns usage` 判决。U6 无 tty 依赖，用自动化判据替代并在表中记 PWF。

## 观察表

| # | 预期 | 实测 | 判决 | 证据 |
|---|---|---|---|---|
| U1 | 速率分列；流式中 `…` | ended 会话只观察到定稿值「思考 4 tok/s · 正文 3 tok/s」；流中 `…` 由 E2E `s5-accounting` 覆盖 | PASS | 浏览器代理报告 + `shell/e2e/s5-accounting.spec.ts` |
| U2 | hover 三元组 | `title="已用 20 / window 128000 / reserve 8192 token"` | PASS | 代理 `browser_evaluate` innerHTML |
| U3 | 与 CLI 对账 | 面板 `输入 30 / 输出 30`，2 轮 2 步；CLI 对同一夹具逐桶一致 | PASS | 代理面板快照 |
| U4 | CSV 导出 | 点「导出 CSV」触发下载、无错误文本 | PASS | 代理观察；内容由 E2E 字节级断言覆盖 |
| U5 | 不完整轮 | 1 行轮标「不完整」，合计 `7 / 0 / 0 / 2`；按步仅 s1，无伪造行 | PASS | 代理面板快照 + 截图 |
| U6 | 回放口径 | 回放中 `cursor=4` 无 usage、`cursor=5` 出现 `1/1`；停止后恢复 | PWF | `shell/tests/components/Replay.test.tsx`「回放中计量只统计游标前缀」 |
| U7 | 真实端点 | 单一 `53 tok/s`、无「思考」；账单 `4829/0/0/5`、1 轮 1 步；CLI 逐项相等 | PASS | 独立复核代理读截图 + 日志 + 亲跑 `minihns usage` |
| U8 | 事件日志导出 | 点「导出事件日志」触发下载、无错误文本 | PASS | 代理观察；行数/seq/失败分支由 E2E 与 RTL 覆盖 |

