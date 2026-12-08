# MEM2b 记忆索引 — UAT

**日期**：待执行 · **目的**：验证索引模式只注入索引、topic 按需读、写入/删除保持一致，以及 flat 零回归。
**前置**：临时 `MINIHNS_HOME` 与工作区；真实端点按 `docs/CURRENT.md`。执行与判决都由独立代理完成。

**关键场次归属（人裁 2026-12-06）**：场次 2 / 3 把 `Memory dir:` 绝对路径暴露给模型与日志，场次 3 会
删除临时目录里的 topic 文件。人已确认由**独立代理代跑并判决**；只在临时目录执行，不碰真实记忆。

## 场次

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | flat：无 marker 的 `MEMORY.md`，新会话 | 注入含全文、payload 无 `kind` / `dir`；四个动作行为与改动前一致 | flat 零回归 |
| 2 | index：首行 marker + 三条索引 + 三个 topic；新会话问只有某个 topic 里才有答案的问题 | 注入只含索引与 `Memory dir:`、不含 topic 正文；模型用文件工具读对应 topic 后答对 | 按需读是否发生、注入是否泄漏正文 |
| 3 | index 写入：`write_topic` 新建与同 slug 覆盖；`delete_topic` 删除 | 索引恰一行 / 行被删；topic 文件同步；超限与非法 slug 被拒 | 两次原子写与失败文案 |
| 4 | 模式互斥：flat 调 `write_topic`；index 调 `add` 与 `consolidate` | 都是 `MEMORY_INDEX_MODE`，文件不变 | 互斥是否清晰 |
| 5 | 围栏：`read-only` / `ask` / 计划模式各调用一次索引写入 | `DENIED_BY_FENCE` / 先审批 / `DENIED_BY_PLAN`；索引与 topic 不变 | 三态一致 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 原始证据 | 判定 |
|---|---|---|---|---|---|---|
| 1 | 2026-12-06 | 独立 UAT 子代理 | `MINIHNS_HOME=/tmp/mem2b-uat/s1/home uv run minihns run -p "这个项目用哪个包管理器？只回一个词。" --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY --workspace /tmp/mem2b-uat/s1/ws --session-dir /tmp/mem2b-uat/s1/ws/sessions --max-steps 3 --yes`（ws 内 `MEMORY.md` 只有 `- 项目用 pnpm`，无 marker） | 回答 `pnpm`；`turn/end stop_reason=MODEL_COMPLETED`；`memory/loaded` payload 的 keys 里**没有** `kind` / `dir`，`content` 里**没有** `Memory dir` | session `5741182ae9c74934a3893b4a5780c872`；payload keys = `['bytes','content','digest','path','scope','truncated','turn_id']`；`has_kind False, has_dir False, has_MemoryDir False` | PASS |
| 2 | 2026-12-06 | 独立 UAT 子代理 | `... -p "这个项目怎么发布？按记忆索引查一下再回答" --workspace /tmp/mem2b-uat/s2/ws ... --max-steps 6 --yes`（`MEMORY.md` 首行 marker + 一行 deploy 索引；`.minihns/memory/topics/deploy.md` 写发布方式） | `memory/loaded` 带 `kind=index`、`dir=/tmp/mem2b-uat/s2/ws/.minihns/memory/topics`；注入 content 只有 marker + 索引行 + `Memory dir:`，**不含** topic 正文；模型 `read` 打开 topics/deploy.md 后答出 tag / GitHub Actions / Fly.io (hkg)；`MODEL_COMPLETED` | session `fced45df9311471098f580229df3f907`；`leaks_topic_body False`；`tool/call read {"file_path":"/tmp/mem2b-uat/s2/ws/.minihns/memory/topics/deploy.md"}` → `tool/result OK '1: 发布方式：打 tag 触发 GitHub Actions，部署到 Fly.io hkg'` | PASS |
| 3 | 2026-12-06 | 独立 UAT 子代理 | 写：`... -p '请调用 memory 工具：action=write_topic，scope=project，topic=deploy，title=发布流程，summary=本项目如何发布，content=发布方式：打 tag 触发 GitHub Actions，部署到 Fly.io hkg。直接调用，不要先问。' --workspace /tmp/mem2b-uat/s3/ws ... --max-steps 4 --yes`；删：预置 `scratch` 索引行与 `topics/scratch.md` 后 `... -p '请调用 memory 工具：action=delete_topic，scope=project，topic=scratch。直接调用，不要先问。' ... --max-steps 4 --yes` | 写：`write_topic` 返回 OK，索引**恰一行** `- [发布流程](topics/deploy.md) — 本项目如何发布`，`topics/deploy.md` 落盘 70 字节；删：`delete_topic` 返回 OK，索引行与 `topics/scratch.md` 均消失，deploy 行保留 | 写 session `7f1dce1722f04727b8a39f92f3d4d413`（`RES OK '已写入 project topics/deploy.md（70 字节）；索引 67/2200 字符（3%）'`，`grep -c '^- \[' = 1`）；删 session `e6ff620b61944539b9a9c2a94e3c282b`（`RES OK '已删除 project topics/scratch.md'`，删除后 `ls topics/` 只剩 `deploy.md`） | PASS |
| 4 | 2026-12-06 | 独立 UAT 子代理 | 4a flat：s4 的 `MEMORY.md` 无 marker，`... -p '只调用一次 memory 工具：action=write_topic…不要修改 MEMORY.md 首行，不要调用其它工具…' ... --max-steps 3 --yes`；4b index：s4b 首行 marker，`... -p '只调用一次 memory 工具：action=add，scope=project，content=新的记忆条目。不要调用其它工具，也不要改 MEMORY.md…' ... --max-steps 3 --yes` | 4a：`tool/result MEMORY_INDEX_MODE`（`当前是 flat 模式；先加 <!-- mini-memory-index v1 --> 首行…`），`MEMORY.md` sha256 前后不变、无 `.minihns`；4b：`tool/result MEMORY_INDEX_MODE`（`当前是索引模式；用 write_topic / delete_topic 改索引与 topic`），`MEMORY.md` sha256 前后不变 | 4a session `f1862184745f4a4f8d2526f447e8b5e9`（before/after 均 `514fa3d6…`）；4b session `1a0de13a078b46debede14d60186dc01`（before/after 均 `f66fae34…`）。**F1**：另一次未加约束的 4a 跑（session `dbaa4de84b6544aa9bc6964a17a832d4`）首调同样返回 `MEMORY_INDEX_MODE`，但模型随即用允许的 `replace` 自行加上 marker 再成功 `write_topic`，文件因此改变——这是模型主动切换模式，不是互斥失效 | PASS |
| 5 | 2026-12-06 | 独立 UAT 子代理 | `... -p '只调用一次 memory 工具：action=write_topic…不要调用其它工具…' --workspace /tmp/mem2b-uat/s5/ws ... --sandbox read-only --max-steps 3 --yes`（ws 首行 marker） | `tool/result outcome=DENIED_BY_FENCE`；`error/fence code=SANDBOX_DENIES_WRITE`；`stop_reason=FENCE_DENIED`，进程退出码 3；`MEMORY.md` sha256 前后不变，无 `.minihns` 目录。ask / 计划模式**未跑**（见下） | session `e8059fd9bbb7492a9e97dc5fd9da17f1`；stderr `SANDBOX_DENIES_WRITE: read-only 档位不许可会改动的操作`；before/after 均 `2fb54b6f…` | PASS（仅 read-only 态） |

**场 5 未跑项说明**：`ask` 与计划模式都需要人在 tty 上审批/确认；本轮为 headless `run`，无交互门（`UnavailableQuestionGate`），无法观察「先审批」与 `DENIED_BY_PLAN` 的真实交互态，故如实记**未跑**，不伪造通过。

**总判定**：**PASS WITH FINDINGS**。场 1–4 PASS，场 5 的 `read-only` 态 PASS；`ask` / 计划两态未跑，覆盖不完整。F1（非缺陷）：flat 模式下模型可用允许的 `replace` 主动写入 marker 自行切入索引模式，故「flat 调 write_topic 后文件不变」只在单次调用约束下成立；互斥本身按契约返回 `MEMORY_INDEX_MODE`。

**端点说明**：直连 OpenRouter（httpx/OpenSSL）`GET /key` 与 `POST /chat/completions` 均 200，本轮**未使用** `--proxy`。本机 `curl`（LibreSSL）对任意 https 报 `SSL_ERROR_SYSCALL`、`http://127.0.0.1:7897` 代理返回 502，但 `httpx(trust_env=False)` 直连正常，故以 harness 直连为准。

**范围外**：语义相关性、索引划分质量、topic 级巩固、lint / split / 迁移；这些不作本轮判据。
