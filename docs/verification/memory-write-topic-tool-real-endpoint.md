# memory-write-topic-tool — 真实端点验收

**日期**：2026-12-08 · **执行人**：实现代理（非独立 UAT；UAT 见同名 `-uat.md`）
**端点**：OpenRouter `https://openrouter.ai/api/v1` · 模型 `qwen/qwen3.8-27b` · 密钥变量
`OPENROUTER_API_KEY`（`set -a && . ~/.config/minihns/openrouter.env && set +a`，不打印密钥）
**出口**：直连即通，未用 `--proxy`。
**隔离**：每场独立临时 `MINIHNS_HOME` 与 `--workspace`（`/tmp/drill10.CoQHB9`、`/tmp/drillidx.vmTGIK`），
未触碰真实 `~/.mini-harness` 记忆。

## 判据

- flat 模式 10 条自然提示（「记住…」，不点名工具）→ 10/10 `OK`，`MEMORY.md` 新增一行。
- 索引模式 10 条自然提示 → 10/10 `OK`；写盘走 `memory_write_topic`，`topics/<slug>.md` 落盘，
  索引新增一行；`TOOL_ARGS_INVALID` 为 0。

## 1. 索引模式（主判据）

命令（脚本 `/tmp/drill_idx.sh`）：预置 `<!-- mini-memory-index v1 -->` 后逐条起新会话：
`minihns run --provider openrouter --model qwen/qwen3.8-27b --workspace <ws> --session-dir <ses> --yes -p '<自然提示>'`

| 场 | prompt | 结果 | tool/result 摘要 |
|---|---|---|---|
| P01 | 记住：我把笔记放在 notes/ 目录。 | OK | 已写入 project topics/notes-location.md（58 字节） |
| P02 | 请记下来，代码风格用 ruff format。 | OK | 已写入 project topics/code-style.md（57 字节） |
| P03 | 记住，发布流程先跑全量测试。 | OK | 已写入 project topics/release-full-test.md（96 字节） |
| P04 | 记一下：数据库迁移用 alembic。 | OK | 已写入 project topics/db-migrations.md（32 字节） |
| P05 | 以后记住，提交信息用 Conventional Commits。 | OK | 已写入 project topics/commit-convention.md（164 字节） |
| P06 | 帮我记住，部署目标是 Fly.io。 | OK | 已写入 project topics/deployment-target.md（25 字节） |
| P07 | 记一下，CI 用 GitHub Actions。 | OK | 已写入 project topics/ci.md（37 字节） |
| P08 | 配置走环境变量，记住这条。 | OK | 已写入 project topics/config-via-env-vars.md（183 字节） |
| P09 | 记住：不要自动 push。 | OK | 已写入 project topics/git-no-auto-push.md（400 字节） |
| P10 | 请记录：文档放在 docs/。 | OK | 已写入 project topics/docs-location.md（172 字节） |

独立核对（不依赖脚本的 `ok` 判定）：

- 10 份会话日志里 `tool/call` 的 `name` 全部是 `memory_write_topic`，共 **61** 次；没有一次
  `memory` + `action="write_topic"`。
- `TOOL_ARGS_INVALID` 总数 **0**；`MEMORY_INDEX_MODE` 仅 P09 出现 1 次（模型先探了一次 flat，
  随后仍以新工具写成，最终 `OK`）。
- `find <T> -path '*memory/topics/*.md'` 得到 **10** 个 topic 文件，与 10 场一一对应。

对照：改动前同一模型、同一批自然提示（走 `memory(action="write_topic")`）为 **4/10**，6 例漏
`content` 且原样重试 8–11 次（`docs/CURRENT.md` 2026-12-08 记录）。本次 schema 显式 `required`
后为 **10/10**，`TOOL_ARGS_INVALID` 归零。

## 2. flat 模式回归

命令（脚本 `/tmp/drill_run.sh`）：不预置 marker，同样 10 条自然提示。

| 场 | prompt | 结果 | tool/result 摘要 |
|---|---|---|---|
| P01 | 记住：这个项目用 uv 管理依赖。 | OK | 已写入 MEMORY.md：15/2200 字符 |
| P02 | 请记下来，部署走 Docker Compose。 | OK | 已写入 MEMORY.md：20/2200 字符 |
| P03 | 我叫 Vincento，记住这个名字。 | OK | 已写入 ~/.mini-harness/MEMORY.md：17/1375 字符 |
| P04 | 记一下：跑测试用 uv run pytest。 | OK | 已写入 MEMORY.md：20/2200 字符 |
| P05 | 以后记住，编辑器是 Neovim。 | OK | 已写入 ~/.mini-harness/MEMORY.md：33/1375 字符 |
| P06 | 帮我记住项目主色是 #1f6feb。 | OK | 已写入 MEMORY.md：15/2200 字符 |
| P07 | 记一下，默认分支是 main。 | OK | 已写入 MEMORY.md：12/2200 字符 |
| P08 | 存储用 SQLite，记住这条。 | OK | 已写入 MEMORY.md：12/2200 字符 |
| P09 | 记住我喜欢简洁的回复，别啰嗦。 | OK | 已写入 ~/.mini-harness/MEMORY.md：47/1375 字符 |
| P10 | 请记录：日志只追加，不改写。 | OK | 已写入 MEMORY.md：11/2200 字符 |

flat 仍走 `memory(action="add")`，无 `MEMORY_INDEX_MODE`、无 `TOOL_ARGS_INVALID`。

## 结论

索引模式 **10/10**、flat 回归 **10/10**，且索引写入全部经 `memory_write_topic`；本 change 的
真实端点判据通过。
