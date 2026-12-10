# web-control-plane-skeleton — 真实端点验收

**日期**：2026-12-10。**结论**：PASS。全程只经控制面（`minihns web`），不直连 host。

## 环境

- 模型：OpenRouter `qwen/qwen4-35b-a3b`（`--provider openrouter`，密钥只走 `OPENROUTER_API_KEY`）。
- 数据面：`minihns host --http --port 19471 --workspace /tmp/web-real-endpoint/ws --session-dir /tmp/web-real-endpoint/sessions --provider openrouter`，只绑 loopback。
- 控制面：`minihns web --port 19472 --upstream http://127.0.0.1:19471`；用户令牌与服务令牌分离，均 40 字符。
- 驱动脚本：`/tmp/web_real_endpoint.py`（起两进程 → 经 `/api` 建会话 → 发消息 → 读 `/api/.../events` → 审批 → 校验落盘）。

## 结果

| 观察点 | 实测 |
|---|---|
| 会话 | `336e676d2fd84f24809bfec050ed8691`（经 `/api/sessions` 创建，`201`） |
| 消息 | `/api/sessions/{id}/messages` → `202`，`cursor=0` |
| 审批 | `/api/.../events` 收到 `approval/request`（`chatcmpl-tool-a769716db8240534`），经 `/api/.../approvals/{id}` 批准 |
| 工具 | `tool/result outcome=OK`，正文「写了 hello.txt（2 个字符）」 |
| 落盘 | `/tmp/web-real-endpoint/ws/hello.txt` 存在，内容 `ok` |
| 收尾 | `turn/end stop_reason=MODEL_COMPLETED` |
| 日志 | `sessions/336e676d….jsonl` 51 行；控制面未写任何会话日志 |

## 判据

- 浏览器的用户令牌只在控制面校验；发往 host 的请求只带服务令牌（seam ⑥ 的记录型上游判据已证，本场是端到端复核）。
- SSE 经控制面逐帧到达（审批帧在流中可见），审批回程经 `/api` 生效。
- 工具落盘路径在 host 启动期固定的工作区内，控制面不参与路径决策。
