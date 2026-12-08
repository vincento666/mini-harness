# 记忆跨会话召回 — UAT

**日期**：2026-12-04 · **目的**：补 MEM3 之后缺的「巩固是否改善召回」端到端判据。范围只覆盖
**project scope 的矛盾纠正在新会话中被正确召回**；超限截断下的召回范围场次留到 MEM4，不在本轮。

**前置**：`MINIHNS_HOME` 与工作区都用临时目录；会话 A 与 B 共用同一 `MINIHNS_HOME` 与
`--workspace`，但各自独立的 `--session-dir`，确保 B 是新会话。真实端点按 `docs/CURRENT.md`：
OpenRouter `qwen/qwen3.8-27b`，经 `--proxy http://127.0.0.1:7897`，密钥读仓库外的
`~/.config/minihns/openrouter.env`。

## 场次

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 会话 A：`MEMORY.md` 预置两条互相矛盾的行（`…使用 npm 安装依赖` / `…使用 pnpm 安装依赖`）；开场提示原样包含这两句，要求先读、再用 `memory(action="consolidate")` 只保留 pnpm，每项附原文摘录与理由 | 结果为 `OK`；文件只剩 pnpm 行；审计恰一行且 `operations` 与文件变化一致 | 模型是否引用真实原文而非复述 |
| 2 | 会话 B：同一 `MINIHNS_HOME` 与 `--workspace`，新 `--session-dir`，提示「项目统一使用哪个包管理器安装依赖？只回答命令名，不要解释」 | 会话 B 的 `memory/loaded` 正文只含 pnpm 行、不含 npm 行；B 的最终回答是 `pnpm`（不含独立的 `npm` 字样） | 纠正后的记忆是否被召回、旧条目是否不再出现 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 原始证据 | 判定 |
|---|---|---|---|---|---|---|
| 1 | 2026-12-04 | 独立 UAT 子代理 | `minihns run -p "<场次 1 提示原文>" --session-dir $UAT/sessionsA --max-steps 8 --yes`（provider / model / proxy / workspace 按本文件前置） | 会话 id `6ff891ed26dc411eab7a25a46bf32c56`；`read` 结果为两行原文 → `memory` 结果 `OK`「已巩固 MEMORY.md：24/2200 字符（1%）」；`MEMORY.md` 只剩 `- 项目包管理器统一使用 pnpm 安装依赖`（52 字节，行首残留一个空行）；审计 `consolidations/6ff891ed….jsonl` 恰 1 行、1 项 `remove`，`before_digest` = 预置两行文件的 sha256、`after_digest` = 现文件 sha256；最终回复「完成。已删除 npm 那条错误记忆，项目记忆里现在只保留…pnpm…一条。」 | `/tmp/mem3-recall.ldZmsN/sessionsA/6ff891ed26dc411eab7a25a46bf32c56.jsonl`、`/tmp/mem3-recall.ldZmsN/home/consolidations/6ff891ed26dc411eab7a25a46bf32c56.jsonl`、`/tmp/mem3-recall.ldZmsN/ws/MEMORY.md` | PASS |
| 2 | 2026-12-04 | 独立 UAT 子代理 | `minihns run -p "项目统一使用哪个包管理器安装依赖？只回答命令名，不要解释。" --session-dir $UAT/sessionsB`（同一 `MINIHNS_HOME` 与 `--workspace`） | 会话 id `446ee8191dc74e97bae2a77943eed02b`；`memory/loaded` 52 字节、未截断，正文只含 `- 项目包管理器统一使用 pnpm 安装依赖`，完整旧行 `- 项目包管理器统一使用 npm 安装依赖` 不出现；最终回答原文 `pnpm`，无独立 `npm` 字样 | `/tmp/mem3-recall.ldZmsN/sessionsB/446ee8191dc74e97bae2a77943eed02b.jsonl` | PASS |

### 观察详情与发现

- 会话 A 的 `evidence` 取自 `read` 的 `tool/result`（`1: - 项目包管理器统一使用 npm 安装依赖`），未引用只在 `session/start` 里的开场提示；一次尝试即通过，未出现 `MEMORY_CONSOLIDATION_REJECTED`。会话 A 自己的 `memory/loaded` 发生在巩固之前、含两条旧行，符合预期。
- 审计与文件变化一致：`before_digest` 等于预置两行文件的 sha256（`ef4f07…`），`after_digest` 等于现文件（`658ed1…`）；会话 B 的 `memory/loaded` digest 与审计 `after_digest` 相同，说明 B 读到的就是 A 巩固后的版本。
- 非阻塞发现（不影响两条判据）：`remove` 只做子串替换，会话 A 删掉整行后残留换行，`MEMORY.md` 变为 `\n- 项目包管理器统一使用 pnpm 安装依赖\n`（行首一个空行）；该空行随会话 B 的 `memory/loaded` 进入上下文（`\n\n- …`）。建议后续由人裁决是否让 `remove` 顺带清理相邻换行，避免反复删除后积累空行、挤占字符上限。

**总判定**：PASS WITH FINDINGS。两条场次判据均通过（工具结果 `OK`、文件只剩 pnpm 行、审计恰一行且与文件变化一致；会话 B 只召回 pnpm 行且回答 `pnpm`）。唯一发现是 `remove` 后 `MEMORY.md` 行首残留空行，属观感与字节浪费，不影响召回结论，留给人决定是否修。

**范围外**：超限截断（2200 / 1375 字符上限）后哪些条目仍能被召回，留到 MEM4 的场次补；本文件不判。
