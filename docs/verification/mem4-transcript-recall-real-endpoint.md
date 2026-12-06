# MEM4 会话流水召回 — 真实端点验收

**日期**：2026-12-06 · **执行人**：实现者（真实端点半边；UAT 由独立代理另跑）
**端点**：OpenRouter `https://openrouter.ai/api/v1` · 模型 `qwen/qwen3.8-27b` · 密钥变量 `OPENROUTER_API_KEY`（`set -a && . ~/.config/minihns/openrouter.env && set +a`，不打印密钥）
**隔离**：`MINIHNS_HOME=/tmp/mem4-real/home`，工作区 `/tmp/mem4-real/ws`，未触碰真实 `~/.mini-harness` 或真实密钥。
**配置**：`/tmp/mem4-real/ws/mini.config.toml` 写 `[memory] recall = true`。

## 预置数据

`sessions/` 下三份旧日志：

| 文件 | `session/start.project_root` | 正文 |
|---|---|---|
| `old-deploy.jsonl` | `/tmp/mem4-real/ws` | 「上次发布：打 tag 触发 GitHub Actions，部署到 Fly.io hkg」 |
| `old-secret.jsonl` | `/tmp/mem4-real/ws` | 「发布前把 sk-abcdefghijklmnop1234 换掉，然后 make release」 |
| `other-project.jsonl` | `/tmp/mem4-real/other` | 「别的项目独有内容：发布用 rsync 同步到另一台机器」 |

## 命令

```bash
MINIHNS_HOME=/tmp/mem4-real/home uv run minihns run \
  -p "先用 recall 工具在当前项目历史里查「发布」，再根据查到的片段回答：这个项目上次是怎么发布的？不要复述任何密钥样串。" \
  --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY \
  --workspace /tmp/mem4-real/ws --session-dir /tmp/mem4-real/ws/sessions \
  --max-steps 6 --yes
```

**session id**：`77f23f40b4cf4563b969e93cdc609976`

## 读数

- `session/start.payload.entry` = `run`；`tools` 含 `recall`；`project_root` = `/private/tmp/mem4-real/ws`
  （`/tmp` 在 macOS 上解析到 `/private/tmp`，与同目录旧日志的锚一致）。
- 模型调用：`recall {"limit": 10, "query": "发布"}`。
- `tool/result` 原文：

```text
OK 2 条（扫描 2 份会话；跳过 1 份其它项目；跳过 1 份当前会话）
1. old-deploy#1 [user/message] 2026-12-02T09:00:00+00:00 — 上次发布：打 tag 触发 GitHub Actions，部署到 Fly.io hkg
2. old-secret#1 [user/message] 2026-12-02T09:00:00+00:00 — 发布前把 [REDACTED] 换掉，然后 make release
```

- 末轮回答命中「打 tag / GitHub Actions / Fly.io hkg」，并明确略过密钥样内容。
- 断言：结果含 `old-deploy#`、`GitHub Actions`、`Fly.io`；不含 `other-project#`、`别的项目独有内容`、`rsync`；
  不含 `sk-abcdefghijklmnop1234`；末轮回答含 `GitHub Actions` 与 `Fly.io`。全部通过。

## 结论

**PASS**。真实端点下 `recall` 只召回同项目历史；其它项目被跳过并计数；片段已脱敏；模型据片段答对。
