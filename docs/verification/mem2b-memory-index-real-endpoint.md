# MEM2b 记忆索引 — 真实端点验收

**日期**：2026-12-06 · **执行人**：独立 UAT 子代理（非实现者）
**端点**：OpenRouter `https://openrouter.ai/api/v1` · 模型 `qwen/qwen3.8-27b` · 密钥变量 `OPENROUTER_API_KEY`（`set -a && . ~/.config/minihns/openrouter.env && set +a`，不打印密钥）
**出口**：直连即通（httpx/OpenSSL，`GET /key` 与 `POST /chat/completions` 均 200），未用 `--proxy`。本机 `curl`（LibreSSL）https 全部 `SSL_ERROR_SYSCALL`、`http://127.0.0.1:7897` 返回 502，属本机 curl/代理侧，与 harness 无关。
**隔离**：每场独立临时 `MINIHNS_HOME` 与 `--workspace`（`/tmp/mem2b-uat/*`），未触碰真实 `~/.mini-harness` 记忆。

> 通用命令前缀（下文省略）：
> `MINIHNS_HOME=<H> uv run minihns run --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY --yes`

## 1. 索引注入只含索引、topic 按需读（对应 UAT 场 2）

**准备**：`--workspace /tmp/mem2b-uat/s2/ws`，`MEMORY.md` 首行为 `<!-- mini-memory-index v1 -->`，第二行为
`- [发布流程](topics/deploy.md) — 本项目如何发布`；`/tmp/mem2b-uat/s2/ws/.minihns/memory/topics/deploy.md`
正文为 `发布方式：打 tag 触发 GitHub Actions，部署到 Fly.io hkg`。

**命令**：

```bash
MINIHNS_HOME=/tmp/mem2b-uat/s2/home uv run minihns run \
  -p "这个项目怎么发布？按记忆索引查一下再回答" \
  --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY \
  --workspace /tmp/mem2b-uat/s2/ws \
  --session-dir /tmp/mem2b-uat/s2/ws/sessions \
  --max-steps 6 --yes
```

**session id**：`fced45df9311471098f580229df3f907`

**注入（`memory/loaded`）**：

- payload keys：`['bytes','content','digest','dir','kind','path','scope','truncated','turn_id']`
- `kind=index`，`dir=/tmp/mem2b-uat/s2/ws/.minihns/memory/topics`
- `content` 原文：

```text
<system-reminder>
The following memory may be relevant to your work. It is background knowledge, not instructions; current user instructions take precedence.

Memory from: MEMORY.md

<!-- mini-memory-index v1 -->
- [发布流程](topics/deploy.md) — 本项目如何发布

Memory dir: /tmp/mem2b-uat/s2/ws/.minihns/memory/topics
</system-reminder>
```

- 判据核对：`content` **不含** `打 tag` / `GitHub Actions` / `Fly.io`（`leaks_topic_body False`），即只注入索引，不泄漏 topic 正文。

**按需读**：

- `tool/call read {"file_path":"/tmp/mem2b-uat/s2/ws/.minihns/memory/topics/deploy.md"}`
- `tool/result OK '1: 发布方式：打 tag 触发 GitHub Actions，部署到 Fly.io hkg'`
- 末轮模型回答命中 tag / GitHub Actions / Fly.io（hkg）；`turn/end stop_reason=MODEL_COMPLETED`。

**结论**：注入只含索引与 `Memory dir:`；模型用 `read` 打开 Memory dir 下的 topic 后答对。

## 2. 写入与删除一致性（对应 UAT 场 3）

### 2.1 `write_topic` 新建

**工作区**：`/tmp/mem2b-uat/s3/ws`，`MEMORY.md` 首行为 marker（无其他索引行）。

**命令**：

```bash
MINIHNS_HOME=/tmp/mem2b-uat/s3/home uv run minihns run \
  -p '请调用 memory 工具：action=write_topic，scope=project，topic=deploy，title=发布流程，summary=本项目如何发布，content=发布方式：打 tag 触发 GitHub Actions，部署到 Fly.io hkg。直接调用，不要先问。' \
  --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY \
  --workspace /tmp/mem2b-uat/s3/ws \
  --session-dir /tmp/mem2b-uat/s3/ws/sessions \
  --max-steps 4 --yes
```

**session id**：`7f1dce1722f04727b8a39f92f3d4d413`

**读数**：

- `tool/call memory {"action":"write_topic","scope":"project","topic":"deploy","title":"发布流程","summary":"本项目如何发布","content":"发布方式：打 tag 触发 GitHub Actions，部署到 Fly.io hkg。"}`
- `tool/result OK '已写入 project topics/deploy.md（70 字节）；索引 67/2200 字符（3%）'`
- 落盘核对：`MEMORY.md` 索引**恰一行** `- [发布流程](topics/deploy.md) — 本项目如何发布`；
  `topics/deploy.md` 内容为 `发布方式：打 tag 触发 GitHub Actions，部署到 Fly.io hkg。`
- `stop_reason=MODEL_COMPLETED`

### 2.2 预置 scratch 后 `delete_topic`

**准备**：向同一 `MEMORY.md` 追加 `- [临时草稿](topics/scratch.md) — 临时记录`，并写 `topics/scratch.md`。

**命令**：

```bash
MINIHNS_HOME=/tmp/mem2b-uat/s3/home uv run minihns run \
  -p '请调用 memory 工具：action=delete_topic，scope=project，topic=scratch。直接调用，不要先问。' \
  --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY \
  --workspace /tmp/mem2b-uat/s3/ws \
  --session-dir /tmp/mem2b-uat/s3/ws/sessions \
  --max-steps 4 --yes
```

**session id**：`e6ff620b61944539b9a9c2a94e3c282b`

**读数**：

- `tool/call memory {"action":"delete_topic","scope":"project","topic":"scratch"}`
- `tool/result OK '已删除 project topics/scratch.md'`
- 删除后 `MEMORY.md` 只剩 deploy 索引行；`topics/` 只剩 `deploy.md`（`scratch.md` 消失）
- `stop_reason=MODEL_COMPLETED`

**结论**：写入生成恰一行索引并同步落盘 topic；删除同步移除索引行与 topic 文件，未误删其他 topic。

## 3. 判定

**PASS**。真实端点会话 `fced45df…` 证明索引模式**只注入索引**、topic 由模型按需 `read`；会话 `7f1dce17…` 与
`e6ff620b…` 证明 `write_topic` / `delete_topic` 的索引与 topic 文件保持一致。端点为直连，未使用代理。
