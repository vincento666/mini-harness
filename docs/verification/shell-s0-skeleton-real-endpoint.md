# shell-s0-skeleton — 真实端点验收

**日期**：2026-12-10。**端点**：`--provider openrouter` 预设（`https://openrouter.ai/api/v1`，默认模型 `qwen/qwen4-35b-a3b`），密钥取环境变量 `OPENROUTER_API_KEY`（只在本机进程内，不落盘）。**路径**：浏览器 → `minihns web`（`/api` 同源）→ `minihns host` → 真实模型。

## 启动

```bash
mkdir -p /tmp/minihns-shell-real /tmp/minihns-shell-real-sessions
MINIHNS_HOST_TOKEN=e2e-host-token-0123456789abcdef0123 \
  .venv/bin/minihns host --http --port 19411 \
  --workspace /tmp/minihns-shell-real --session-dir /tmp/minihns-shell-real-sessions

MINIHNS_HOST_TOKEN=e2e-host-token-0123456789abcdef0123 \
MINIHNS_WEB_TOKEN=e2e-web-token-0123456789abcdef0123 \
  .venv/bin/minihns web --port 19421 --upstream http://127.0.0.1:19411 \
  --static-dir shell/dist
```

浏览器（Playwright Chromium）打开 `http://127.0.0.1:19421/`，`localStorage["minihns.web.token"]` 写入用户令牌；在新建面板填 `provider=openrouter`、`model=qwen/qwen4-35b-a3b`、`workspace=/tmp/minihns-shell-real`，其余留空交给宿主默认。

## 场次与实测

| 步骤 | 操作 | 观察 |
|---|---|---|
| 1 | 新建会话 | 返回 `201`，画布打开 `data-session-id=f8adf2c853964c4fa22919169847e83a` |
| 2 | 发送「只回一个词：ok」 | 用户气泡与 assistant 回答各一次；回答正文 `ok` |
| 3 | 发送「再回一个词：done」，1.5s 后 `window.stop()` + 浏览器 offline | 出现「连接中断，正在恢复…」横幅，控制器带 `Last-Event-ID` 续读 |
| 4 | 恢复网络 | 横幅消失；等待第二轮落盘 |
| 5 | 清点画布 | 4 行消息：`只回一个词：ok` / `ok` / `再回一个词：done` / `done`，无重复、无缺口 |

**旁证**：宿主日志 `工作区 /tmp/minihns-shell-real`；web 日志 `web 监听 http://127.0.0.1:19421 -> http://127.0.0.1:19411`。全程没有直连 `19411`，浏览器只打控制面 `19421`。

## 结论

新建 → 发送 → 收答 → 断线恢复四步在真实模型上成立；断线用页面内 `window.stop()` 主动掐断已建立的 SSE（`setOffline` 只挡新连接，见 `docs/lessons.md` L-156），恢复后消息按 seq 补齐且不重复。

**未覆盖**：真实审批卡与工具卡（S0 不渲染）；物理杀宿主进程后的重启恢复（任务只要求连接断开—恢复）。
