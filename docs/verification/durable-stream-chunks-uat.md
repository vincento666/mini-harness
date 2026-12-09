# durable-stream-chunks UAT 场次

**状态**：骨架（propose 时立；apply 后由独立代理执行、独立判决）。
**前置**：按 `docs/reference/verification-endpoint.md` 准备真实端点；mock fixture 可用于前四场，场 5 用真实 provider。

## 观察表

| 场 | 目标 | 操作 | 期望 | 判决 | 证据 |
|---|---|---|---|---|---|
| S1 | 流式入口落 chunk | `minihns run --stream --events jsonl -p "…"`（带正文 + 工具 fixture） | 日志在 `model/request` 后、`model/response` 前有 `assistant/chunk`；`block-start` / `block-end` 成对；无 `model/chunk` / `model/delta` 记录 | | |
| S2 | 非流式不动 | 同一 fixture 跑 `run`（不带 `--stream`） | 日志无 `assistant/chunk`；按 `(type, payload)` 投影（不比 `seq` / `ts` / `session_id`）与 S1 相同；`replay` 退出码 0、`final_context.messages` 相同、`verified` 装配点数量相同 | | |
| S3 | 重连补过程 | 起 host，连 `GET /events` 读到中途断开，带 `Last-Event-ID` 重连 | 重连后 `assistant/chunk` 按 `seq` 补发、每条恰好一次；兼容 delta 不补；日志行与帧逐条对应；`?snapshot=1` 只给消息基线、不补当前步骤 chunk | | |
| S4 | serve 与 host 等价 | 同一 fixture 分别跑 `serve --stream` 与 host | durable 帧（含 chunk）与兼容 delta 帧按归一化投影逐项相等；无 `model/chunk`；`serve` 默认帧数等于日志行数 | | |
| S5 | 取消收块 | 真实 provider 跑长回复，中途 Ctrl-C / cancel | 已开块有 `block-end`；没有伪 delta；`replay` 绿；会话按取消退出码收尾 | | |
| S6 | 折叠不重复 | 跑两步流式会话，检查第二步的 `context/assembled` 与 `model/request` | 上一步 chunk 正文没有重复进入模型上下文；含/不含 chunk 的预算读数相同 | | |
| S7 | 失败路径的暴露面 | 用真实 provider 制造一次失败或取消（例如中途取消带工具参数的调用） | 日志里新增的部分工具参数/正文只以 `assistant/chunk` 出现；与失败终态记录并列，客户端能从 `error/*` / `model/response` 判断失败 | | |

## 判决口径

- `PASS`：六场全部符合期望，证据可复核。
- `PASS WITH FINDINGS`：有非阻塞偏差，记录位置与影响。
- `FAIL`：任一条期望不成立，或出现未捕获异常 / 日志损坏。

## 不验什么

- 日志体积上限、存储打包、脱敏（本 change 明确不做）。
- UI 渲染与手感（没有壳）。
- 宿主协议冻结（后续 change）。
