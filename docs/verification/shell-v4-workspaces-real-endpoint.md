# shell-v4-workspaces：真实端点验收

日期 2026-12-13。真实上游：`openrouter` / `deepseek/deepseek-chat`（`OPENROUTER_API_KEY` 来自环境变量），不经代理。
host：`minihns host --http --port 19431 --provider openrouter --model deepseek/deepseek-chat --api-key-env OPENROUTER_API_KEY --workspace /tmp/v4-real/ws --session-dir /tmp/v4-real/sessions --static-dir shell/dist`；
web：`minihns web --port 19441 --upstream http://127.0.0.1:19431 --static-dir shell/dist`。
浏览器驱动：Playwright Chromium，脚本只做用户动作（建工作区 → 组头「＋」→ 输入并回车），不注入请求。

## 判据与实测

| 判据 | 实测 |
|---|---|
| 面板建工作区后组头出现 | 通过；`shell:workspaces:1` 落盘 `{path:"/tmp/v4-real/ws-real", title:"真实端点"}` |
| 组头「＋」零输入建会话，请求体只带工作区与双轴 | POST body = `{"sandbox":"workspace-write","approval":"ask","workspace":"/tmp/v4-real/ws-real"}` |
| 新建成功后 composer 获得焦点 | `document.activeElement` 即 composer 输入框（脚本 `focused: true`） |
| 真实模型往返 | 用户「请只回复四个字：工作区测试通过」→ assistant「工作区测试通过」（`model/response`、`turn/end: MODEL_COMPLETED`） |
| 工作区默认值解析 | 会话 `session/start` 记 `provider:"openrouter"`、`sandbox:"workspace-write"`、`approval:"ask"`，workspace 为 `ws-real` |

会话日志：`/tmp/v4-real/sessions/510d30196b1c4b02a303af55738b0a28.jsonl`（含 `model/request`/`model/response` 与 token 用量）。
截图：`docs/verification/shell-v4-workspaces-real-endpoint.png`。
