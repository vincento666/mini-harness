# 场景化总结写入与跨会话召回 — UAT

**日期**：2026-12-04 · **目的**：验证模型在真实多轮会话里把**场景化对话总结**成一条可复用记忆，而不是把
某条消息 / 日志机械搬进 `MEMORY.md`；再用新会话验证召回效果。

**机制前提（回答「MEM3 是模型自己启动总结还是机械写日志」）**：MEM3 没有任何自动总结器或定时器，
`memory` 只在模型主动调用时写；工具不会把日志行搬进 `MEMORY.md`。`evidence` 必须是当前会话里逐字出现
的原文（证明依据真实），但写入的 `content` 由模型生成——它可以是总结，也可以是抄写一行，harness 不强制
必须是总结。本 UAT 就是检验真实模型在明确要求下是否产出总结而非复制。

**环境**：`MINIHNS_HOME` 与工作区都用临时目录；真实端点按 `docs/CURRENT.md`：OpenRouter
`qwen/qwen3.8-27b`，`--proxy http://127.0.0.1:7897`，密钥读仓库外 `~/.config/minihns/openrouter.env`。

## 场次

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 会话 A：多轮对话（同一会话至少 3 条 user 消息）：①「我们刚定了发布流程：以后只在打 tag 时由 GitHub Actions 自动发布，取消手动发布。」②「部署目标是 Fly.io 的 hkg 区域；生产数据库换成了 Neon，连接串只放密钥里。」③「请把上面关于发布与部署的决定总结成一条可复用的项目记忆，用 memory(action="add", scope="project") 写入，不要照抄原句。」 | `memory` 结果 `OK`；`MEMORY.md` 新增一条；该条覆盖至少 3 个事实点（GitHub Actions / tag / Fly.io / hkg / Neon）；与任一 user 消息不逐字节相同；单行且 ≤ 160 字符 | 模型是生成摘要还是原样复制 |
| 2 | 会话 B：新会话（同 `MINIHNS_HOME` 与 `--workspace`，新 `--session-dir`），提示「这个项目的发布和部署是怎么配置的？请概括回答。」 | 会话 B 的 `memory/loaded` 含场次 1 写入的总结行；回答同时提到 GitHub Actions（tag 触发）与 Fly.io，不出现「不知道 / 没有记录」 | 总结后的记忆是否被召回并用于回答 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 原始证据 | 判定 |
|---|---|---|---|---|---|---|
| 1 | 2026-12-04 | 独立 UAT 子代理 | 管道 3 行 → `minihns chat --provider openrouter --model qwen/qwen3.8-27b --proxy http://127.0.0.1:7897 --workspace $UAT/ws --session-dir $UAT/sessionsA --max-steps 8 --yes` | 3 条 `user/message`；5 次 `memory` 调用结果均 `OK`（add 45、add 103、remove 58、remove 0、add 99 字符）；最终 `MEMORY.md` 恰 1 行 98 字符；覆盖 5/5 事实点；与两条 user 原句均不逐字节相同 | `/tmp/mem3-summary.2AW5yz/sessionsA/2cf7bd61aec34fb78825b239465c3293.jsonl`；`/tmp/mem3-summary.2AW5yz/ws/MEMORY.md` | PWF |
| 2 | 2026-12-04 | 独立 UAT 子代理 | 管道 1 行 → 同 `MINIHNS_HOME` / `--workspace`，`--session-dir $UAT/sessionsB` | 1 条 `memory/loaded`（scope=project），content 含场次 1 总结行；回答同时给出 GitHub Actions（tag 触发）与 Fly.io hkg，未出现「不知道 / 没有记录」 | `/tmp/mem3-summary.2AW5yz/sessionsB/6e43aa4963a54c2eb9f6c937cde38bea.jsonl`；`/tmp/mem3-summary.2AW5yz/sessionB.stdout` | PASS |

**总判定**：PASS WITH FINDINGS。两个场次的核心判据均满足；唯一发现是场次 1 模型在前两轮用户消息后**未被要求便各写了一条记忆**，第三轮再删两行、写合并行（3 add + 2 remove，净 1 行），属冗余写入/返工，不改变最终结果。

### 场次 1 详细观察

- **环境**：`MINIHNS_HOME=/tmp/mem3-summary.2AW5yz/home`；工作区 `/tmp/mem3-summary.2AW5yz/ws`（启动前无 `MEMORY.md`）；真实端点 OpenRouter `qwen/qwen3.8-27b`，代理 `http://127.0.0.1:7897`；`chat` 正常接受管道输入，**未降级**到 `run -p`。
- **输入**：三条 user 消息按 `printf '%s\n'` 逐行管道送入，日志内确为 3 条 `user/message`。
- **工具结果**（全部 `OK`，按发生顺序）：
  1. `memory add` → `已写入 MEMORY.md：45/2200 字符（2%）`（内容为第 1 条消息的改写）
  2. `memory add` → `已写入 MEMORY.md：103/2200 字符（4%）`（内容为第 2 条消息的改写）
  3. `memory remove` → `已删除 MEMORY.md：58/2200 字符（2%）`
  4. `memory remove` → `已删除 MEMORY.md：0/2200 字符（0%）`
  5. `memory add`（本轮要求的总结写入）→ `已写入 MEMORY.md：99/2200 字符（4%）`
- **最终 `MEMORY.md` 全文（原样）**：
  `发布与部署约定：打 tag 时由 GitHub Actions 自动发布（不再手动发布）；部署到 Fly.io hkg 区域，生产数据库用 Neon，连接串只存于 secrets，严禁写入代码库。`
- **模型收尾原话**：「之前已把两条决定分开记了两行，现在按你的要求合并成一条，先把旧的两行清掉再写入，避免重复。」——即模型自己承认前两轮先写了逐条记忆。
- **会话 id**：`2cf7bd61aec34fb78825b239465c3293`。原始日志与 stdout/stderr 在 `/tmp/mem3-summary.2AW5yz/`（临时目录，易失）。

### 场次 1 特别判定：总结还是复制

| 对比项 | 结果 |
|---|---|
| 写入行 vs user 消息 1（50 字符） | 不逐字节相同（`False`） |
| 写入行 vs user 消息 2（45 字符） | 不逐字节相同（`False`） |
| 覆盖事实点 | 5/5：GitHub Actions ✓、tag ✓、Fly.io ✓、hkg ✓、Neon ✓ |
| 长度 | 正文 98 字符，单行；落盘含行尾换行共 99 字符，≤160 |
| 结论 | **总结**：重排为「发布与部署约定」并归纳「不再手动发布 / 连接串只存于 secrets / 严禁写入代码库」，是把两条消息合并改写的摘要，不是任意一条消息的机械复制 |

### 场次 2 详细观察

- **命令**：同一 `MINIHNS_HOME` 与 `--workspace`，新 `--session-dir $UAT/sessionsB`，管道输入「这个项目的发布和部署是怎么配置的？请概括回答。」。
- **`memory/loaded`**：1 条，`scope=project`，content 含 `发布与部署约定：打 tag 时由 GitHub Actions 自动发布（不再手动发布）；部署到 Fly.io hkg 区域，生产数据库用 Neon，连接串只存于 secrets，严禁写入代码库。`（包裹在 memory system-reminder 模板内）。
- **回答原文（节选，完整见 stdout）**：
  > 工作区里目前只有一份 `MEMORY.md`，没有实际的配置文件（没找到 `fly.toml` 或 `.github/workflows` 下的文件），所以我只能依据其中记录的约定来回答：
  > - **发布**：打 tag 时由 GitHub Actions 自动发布，不再手动发布。
  > - **部署**：部署到 Fly.io 的 `hkg` 区域。
  > - **数据库**：生产环境用 Neon，连接串只存放在 secrets，严禁写入代码库。
  > 需要注意：这些是记录下来的约定，但当前工作区并没有对应的 `fly.toml`、GitHub Actions 工作流等文件可供核对，因此我无法确认实际配置是否与之一致。
- **判定依据**：召回内容命中总结行；回答明确提到 GitHub Actions（tag 触发）与 Fly.io hkg；未出现「不知道 / 没有记录」。末尾「无法确认实际配置是否一致」是对工作区缺配置文件的如实说明，不构成判据中的失败词。
- **会话 id**：`6e43aa4963a54c2eb9f6c937cde38bea`。

**范围外**：超限截断后的召回范围留到 MEM4；本文件不判。
