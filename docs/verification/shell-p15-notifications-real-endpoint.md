# shell-p15-notifications：真实端点

**执行时间**：2026-12-14。**端点**：OpenRouter `qwen/qwen4-35b-a3b`（`OPENROUTER_API_KEY`）。**环境**：host `127.0.0.1:19511`（`--approval-timeout 0`，工作区 `/tmp/p15-real/ws`），web `127.0.0.1:19521`（`--static-dir shell/dist`）。

## 命令与退出码

| 步骤 | 命令 | 退出码 |
|---|---|---|
| 起 host | `MINIHNS_HOST_TOKEN=… minihns host --http --port 19511 --provider openrouter --model qwen/qwen4-35b-a3b --approval-timeout 0 --workspace /tmp/p15-real/ws --session-dir /tmp/p15-real/sessions` | 后台运行 |
| 起 web | `MINIHNS_HOST_TOKEN=… MINIHNS_WEB_TOKEN=… minihns web --port 19521 --upstream http://127.0.0.1:19511 --static-dir shell/dist` | 后台运行 |
| 浏览器场次 | `cd shell && NODE_PATH="$PWD/node_modules" node /tmp/p15-real/run.cjs` | 0 |

`run.cjs`：Playwright Chromium，注入 `Notification` 替身并令 `document.hidden=true` / `hasFocus=false`（模拟页面不在最前）；通过 **UI** 建会话、发消息、批准，捕获通知并回读 `/history/events?from=0` 的 durable 记录。原始 JSON：`/tmp/p15-real/evidence.json`（临时产物，内容摘录如下）。

## 观察值

- 会话：`eaf2876dde974136b5bb064fe16e98c7`；`session/start.payload.model` = `qwen/qwen4-35b-a3b`；`tools` 含 `write`。
- 通知 1：`title` = 首条用户消息（会话列表标题），`body` = `需要审批：write`，`tag` = `<session_id>:approval`。
- 对应 durable 记录：`approval/request(seq=18).payload.name = "write"`，`tool_call_id` 与 UI 接管条一致。
- 通知 2：`body` = `本轮已完成`，`tag` = `<session_id>:turn-end`；对应 `turn/end.stop_reason = "MODEL_COMPLETED"`。
- 落盘：`/tmp/p15-real/ws/p15-real.txt` = `ok`。

## 与规格的核对

| 判据 | 实测 |
|---|---|
| 通知标题取会话标题 | 与列表项标题（首条用户消息）逐字一致 |
| 审批正文取工具名 | `write` 与 `approval/request.payload.name` 相同 |
| 轮尾正文取 durable `turn/end` | `MODEL_COMPLETED` → 「本轮已完成」 |
| 不在最前才通知 | `document.hidden=true` / `hasFocus=false` 下两条均触发；前台静默由 E2E 与 UAT 覆盖 |
| 同会话同类替换键 | 两条 tag 分别为 `:approval` / `:turn-end` |
| 零协议 | 只读 `/history/events`，未新增端点 |

## 失败与重试记录

- 首次用 `deepseek/deepseek-chat` 时模型把工具调用写成正文（`finish_reason=stop`，无 `tool_calls`），未产生审批——这是模型/路由的工具调用能力问题，不是壳缺陷；换 `qwen/qwen4-35b-a3b` 后一次成功。
- 一次中间轮次里模型重复请求 `write` 审批，浏览器场次逐次批准后收尾为 `MODEL_COMPLETED`；说明同一 pending key 的重复通知会被同 tag 替换，不会堆叠。
