# shell-v6-visual-alignment：真实端点验收

- 日期：2026-12-15
- 端点：OpenRouter（`qwen/qwen3.8-27b`，真实网络，非 fixture）；本机外网需显式 `--proxy`（harness 不读 `HTTP_PROXY`，传 `--proxy "$HTTPS_PROXY"` 即可出站；直连时真实 host 记 `error/model` `PROVIDER_TRANSPORT`）
- 宿主：`uv run minihns host --http --port 19511 --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY --proxy <本机 HTTPS_PROXY> --allow-auto-approval --workspace /tmp/v6-real-ws --session-dir /tmp/v6-real-sessions`
- 控制面：`MINIHNS_HOST_TOKEN=... MINIHNS_WEB_TOKEN=... uv run minihns web --port 19521 --upstream http://127.0.0.1:19511 --static-dir shell/dist`（`shell/dist` 为本 change 后重建）
- 会话：`fbab31676c6d41dca6621bc97d04c69f`（`GET /api/health`：`protocol: 1`，`features: ["delta","chunks"]`，`allow_auto_approval: true`）
- 驱动：Playwright Chromium 打开真实控制面页面，发送一条同时要求 Markdown 元素与 `write` 写入 `proof-v6.txt` 的消息，逐项读取 DOM / 计算样式 / 坐标；另以 CLI 核对落盘文件

## 场次与观察

| 场 | 操作 | 观察 | 判决 |
|---|---|---|---|
| R1 | 选中会话后看侧栏会话行（静置 / hover / 键盘 focus 外的落点） | 行内容高 28px、圆角 4px、静置底色透明；静置 `session-time` 可见、`session-menu-anchor` `visibility: hidden`；无 `session-turns-*`；hover 后时间 `visibility: hidden`、同槽菜单触发器 24×24 可见、行底为 `--surface-hover`（`rgb(240, 240, 240)`）；点开菜单移开指针后菜单与行底保持，`Esc` 关闭后焦点仍在触发器（`focus-within` 保持换显，符合规格），blur 后时间恢复可见 | PASS |
| R2 | 点设置入口 | `role="dialog"` 仅 1 个且为 `settings-dialog`；`settings-panel` 无 `role` / `aria-modal`；`settings-close` 为 0、`dialog-close` 恰 1 个且打开即 `document.activeElement`；Esc 关闭后焦点回 `settings-open`；再次打开点遮罩（8,8）关闭 | PASS |
| R3 | 读 composer 输入卡几何 | `composer-card` 圆角 8px、1px 边框、底色 `--surface`（`rgb(255,255,255)`）、上内距 8px、行间距 12px、`overflow` 非 hidden；输入四边边框 0、底色透明、`min-height: 36px`、14px/24px、内距 `4px 8px 0 14px`；`.composer-tools` `space-between`、gap 8px、内距 `4px 8px 8px 8px`；`permission-select.x=261 < model-select.x=934.84 < composer-send.x=1187`；发送 32×32、圆角 `9999px`、`aria-label="发送"` | PASS |
| R4 | 真实发送消息并等轮完成 | 模型调用 `write` 创建 `/tmp/v6-real-ws/proof-v6.txt`，落盘内容 `shell-v6 ok`（11 字符）；轮 `idle`，`turn/end.steps=4, tool_calls=1`；统计行出现并读取 `1 轮 / 4 步 / 思考 205 tok/s · 正文 565 tok/s / 20503 tok / 缓存 49.3% / ◷4%`；`usage-bar` 内无 `usage-occupancy` 与 `usage-input` | PASS |
| R5 | 点统计行打开 `UsageBillPanel` | 账单内 `usage-occupancy` 存在：`data-level=normal`、`data-ratio=0.041890625`、`title="已用 5362 / window 128000 / reserve 8192 token"`；`reserve-line` 存在；四桶锚点 `usage-input=10122`、`usage-cache-read=9856`、`usage-cache-write=0`、`usage-output=525` | PASS |
| R6 | 读取真实回答的 Markdown 计算样式 | 回答含 `## 验收结果`、2 项无序列表、引用、`hr`、行内 code、`https://example.com` 链接、ts 围栏；p margin 16/16、h2 margin 32/16、ul margin 16/16 + padding-left 18、第二项 li margin-top 6、blockquote margin-top 16 + border-left 2 + padding-left 14、hr margin 32/32 + height 0.5 + border 0、行内 code 边框 >0 且 ≤1 + padding-left 5 + 圆角 4；链接静置 `text-decoration-line: none`，hover 为 `underline` + `dotted` + offset 3px | PASS |
| R7 | 读取用户消息与助手正文 | 用户消息底色 `--surface-raised`（`rgb(245,245,245)`）、圆角 12px、内距 10px 16px、四边边框 0；助手正文底色透明、圆角 0、边框 0 | PASS |
| R8 | 核对范围 | `git diff --name-only main...HEAD -- src/` 输出为空；`GET /api/health` 的 `protocol == 1`，无新增 durable 事件类型 | PASS |

原始输出（节选）：

```
bar: "1 轮 · 4 步 · 思考 205 tok/s · 正文 565 tok/s · 20503 tok · 缓存 49.3% · ◷4%"
bill: {"occupancy": true, "level": "normal", "ratio": "0.041890625",
       "title": "已用 5362 / window 128000 / reserve 8192 token",
       "reserveLine": true, "input": "10122", "cacheRead": "9856",
       "cacheWrite": "0", "output": "525"}
markdownStyles: {"p":{"marginTop":16,"marginBottom":16},"h2":{"marginTop":32,"marginBottom":16},
  "ul":{"marginTop":16,"marginBottom":16,"paddingLeft":18},"li2":{"marginTop":6},
  "quote":{"marginTop":16,"borderLeftWidth":2,"paddingLeft":14},
  "hr":{"marginTop":32,"marginBottom":32,"height":0.5,"borderTopWidth":0},
  "inlineCode":{"borderTopWidth":1,"paddingLeft":5,"borderTopLeftRadius":4},
  "link":{"textDecorationLine":"none"}}
linkHover: {"line":"underline","style":"dotted","offset":3}
user: {"background":"rgb(245,245,245)","radius":"12px","paddingTop":"10px","paddingLeft":"16px","border":"0px"}
assistant: {"background":"rgba(0, 0, 0, 0)","radius":"0px","border":"0px"}
proof-v6.txt = "shell-v6 ok"
health = {"protocol": 1, "features": ["delta", "chunks"]}
```

## 观察备注

- 首次启动未带 `--proxy` 时，真实 host 在 0.5s 内记 `error/model` `PROVIDER_TRANSPORT`（本机沙箱网络需经代理出站）；按既定不变式 harness 只认显式 `--proxy`，加上后同一命令真实调用成功。验收脚本曾误把「菜单关闭后焦点仍在触发器」当成静置态等待，修正观察方式后通过，不是产品缺陷。
- 真实回答在 `qwen/qwen3.8-27b` 上完整给出全部 Markdown 元素并调用 `write`，无需重试。
