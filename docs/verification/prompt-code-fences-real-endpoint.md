# prompt-code-fences：真实端点与变异

**日期**：2026-12-13 ｜ 模型：OpenRouter `deepseek/deepseek-chat` ｜ 入口：`minihns run`

## 对齐依据（2026-12-13 二手调研后改口径）

- **DSH**：系统提示是一张固定槽位表（`packages/core/system-prompt/src/index.ts` 的 `SECTION_ORDERS`），**没有任何**代码块格式条款；客户端只认围栏（`packages/client/ui-chat/README.md`），流式未闭合允许降级，不修复、不重试。
- **Codex CLI**：`gpt_5_codex_prompt.md` “Code samples or multi-line snippets should be wrapped in fenced code blocks; include an info string as often as possible.”；`gpt_5_2_prompt.md` “Wrap all commands, file paths, env vars, code identifiers, and code samples in backticks”；`tui/src/markdown.rs` 用 pulldown-cmark 并对未闭合围栏优雅降级、剥 ```markdown 表壳，**不做格式重试**。
- 因此本轮口径：**照 Codex 写提示，渲染层只保留未闭合降级**（`shell/e2e/v3-render.spec.ts` 已断），不加「孤立语言名 + 缩进 → 代码块」启发式。

## 真实端点（不带任何围栏要求的用户提示词）

提示词固定为「输出一个 20 行的 python 函数，简单说明用途」，每次新会话。

| 版本 | 运行 | 结果 |
|---|---|---|
| 改动前（旧 `SYSTEM_PROMPT`） | 3 次 | **0/3 有围栏**；正文首行是 `python` / `typescript`，327 条 chunk 零反引号 |
| 第一版约定 | 3 次 | 1/3 有围栏 |
| 加强版约定（中文两句） | 4 次 | 1/4 有围栏 |
| **Codex 措辞版（当前：GFM + 围栏/info string + 行内反引号）** | 3 次 | **0/3 有围栏** |
| 同提示词直连 OpenRouter（不经 harness，旧提示词 + 裸系统提示） | 3 + 3 次 | 裸系统提示 3/3 有围栏；旧 harness 系统提示 0/3 |

结论：
- 系统提示词确实影响模型是否写围栏（裸提示 3/3 vs agentic 提示 0/3），但**在 `deepseek/deepseek-chat` 这条路由上不起作用**：换成 Codex 措辞后仍 0/3，说明合规率主要由模型/上游路由决定，不是措辞问题。
- 本环境试过的替代模型都不可用：`deepseek/deepseek-reasoner` → `400 not a valid model ID`；`openai/gpt-4o-mini` → `403 not available in your region`。所以「换模型就顺」只有外部证据（Codex 自家模型 + pulldown-cmark），本机无法复验。
- 壳按「没有围栏就不渲染」处理，不做启发式修补（与 DSH / Codex 一致）；UAT 若要观察代码块，用显式要求围栏的提示词（V3 的 U3.1 即如此拿到 10.4 s 出现唯一代码块）。

## 变异

| 变异 | 改法 | 结果 |
|---|---|---|
| M1 | 删掉 `SYSTEM_PROMPT` 里的两句围栏约定 | `test_system_prompt_declares_the_code_fence_format` 变红（`AssertionError: '三反引号围栏'`），还原后转绿 |

## 门禁

`ruff format --diff` / `ruff check` / `mypy --strict` 全绿；全量 **1487 passed / 7 skipped**，覆盖率 `TOTAL 94.77%`（≥94）；`openspec validate --all --strict` 通过。
