# subagent-structured-receipt：UAT 场次（骨架，propose 时立）

> 执行者与判决者都**不是实现者**。证据栏写「命令 + 退出码 + 产物路径」，判决栏只写 `PASS` / `FAIL` / `PWF`（platform-worked-fine 之外无法观察）。
> 身份与口令：宿主进程用环境变量 `MINIHNS_HOST_TOKEN`（**≥32 字符**）注入，不是从启动输出里抄。

## 0. 环境

| 项 | 值 |
| --- | --- |
| 分支 / commit | 待填（UAT 时钉住） |
| 宿主启动命令 | `MINIHNS_HOST_TOKEN=<32+ 字符> uv run --frozen minihns host --session-dir <tmp> --allow-auto-approval` |
| 壳 | 不需要（本 change 的观察面在日志与 HTTP） |
| 真实端点 | 4.1 单独跑；本表默认 mock 端点 |

## 1. 场次

| # | 场次 | 操作 | 观察点 | 证据（命令 + 退出码 + 产物） | 判决 |
| --- | --- | --- | --- | --- | --- |
| U1 | 成功委派 | 让根会话派一个会写 `write` 的子会话 | `tool/result.subagent` 八键、`receipt == 1`、`child_session_id` 与 `/sessions` 里子会话 id 相同 | 待填 | 待填 |
| U2 | 轮数与步数 | 同 U1，数子日志 | `turns` = `turn/start` 条数、`steps` = `step/start` 条数（两者**不相等**的场景才有区分力） | 待填 | 待填 |
| U3 | 失败收尾 | 让子会话撞 provider 报错（mock 返回 500） | `stop_reason` 非空、`failure_code` 是那条错误码、`content` 里诊断段单独一行 | 待填 | 待填 |
| U4 | 派发前失败 | 把 `max_depth` 设为 0 后再派 | 回执仍在、`child_session_id` 空串、`stop_reason` 为 `null`、计数 `-1` | 待填 | 待填 |
| U5 | 空收尾文本 | 让子会话只调工具、不说话 | `content` 里是固定句「它没有留下收尾文本。」、`turns` 仍 ≥ 1 | 待填 | 待填 |
| U6 | 回放一致 | 用 `/history/events?from=0` 重读整份父日志 | 回执字段与第一次读到的一致（无二次计算漂移） | 待填 | 待填 |

## 2. 判决

- 全部 `PASS` 才算本 change 的 UAT 通过；任何 `FAIL` 回新委派修，不由实现者自证。
- `duration_ms` 只判「整数且 ≥ 0」，不判具体值（机器相关）。
