# shell-s6-session-mgmt：真实端点验收

日期 2026-12-13。真实上游：`openrouter` / `deepseek/deepseek-chat`（`OPENROUTER_API_KEY` 来自环境变量），不经代理。

host：`MINIHNS_HOST_TOKEN=… minihns host --http --port 19531 --provider openrouter --model deepseek/deepseek-chat --api-key-env OPENROUTER_API_KEY --workspace /tmp/s6-real/ws --session-dir /tmp/s6-real/sessions --static-dir shell/dist`；
web：`MINIHNS_WEB_TOKEN=… minihns web --port 19541 --upstream http://127.0.0.1:19531 --static-dir shell/dist`。
浏览器：Playwright Chromium；脚本只做用户动作（选中会话），不改写日志、不注入请求。

会话 `76241cfbc90e4590a432c9d694a58155`，日志 `/tmp/s6-real/sessions/76241cfbc90e4590a432c9d694a58155.jsonl`。

## 判据与实测

| 判据 | 实测 |
|---|---|
| 头部标题 | 「请只回复四个字：会话头通过」，`title` 为全文 |
| `session_id` 短形 | `76241cfb`，`title` 为完整 `76241cfbc90e4590a432c9d694a58155` |
| 工作区 | 显示并 `title` 给出 `/private/tmp/s6-real/ws`，与 `session/start.payload.workspace` 逐字相等 |
| 模型组合 | `openrouter/deepseek/deepseek-chat`，等于 `provider` + `/` + `model` |
| 审批 | 显示「询问」，`title` 为 `approval=ask` |
| 沙箱 | 显示「工作区可写」，`title` 为 `sandbox=workspace-write` |
| 状态徽标 | 「空闲」（轮已结束），`data-tone=idle`；无危险档位徽标（`sandbox` 非 `danger-full-access`） |
| 零新增请求 | 打开会话只出现 `/events?snapshot=1`、`/api/commands?session_id=…`、`/events`，全部命中白名单；头部与状态点没有额外请求 |

`session/start.payload`：`{"provider":"openrouter","model":"deepseek/deepseek-chat","sandbox":"workspace-write","approval":"ask","workspace":"/private/tmp/s6-real/ws"}`。

截图：`docs/verification/shell-s6-session-mgmt-real-endpoint.png`。
