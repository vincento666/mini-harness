# prompt-code-fences：proposal

## Why

壳（V3）按 ``` 围栏把回答渲染成代码块；但内核的内置系统提示从未规定过代码片段格式。真实端点证据：会话 `463a9699…` 的 `model/response.content` 里正文首行是 `markdown` / `typescript`，327 条 `assistant/chunk` 里零反引号；同一模型在显式要求围栏时能正常输出。

## 一手调研（2026-12-13）

| 产品 | 提示词 | 客户端兜底 | 重试 |
|---|---|---|---|
| DSH | **没有任何代码块格式条款**；系统提示是固定槽位表（`SECTION_ORDERS`），AGENTS.md 以 `user/message` + `<system-reminder>` 注入且不能覆盖 | 只认围栏：有语言+内容进 fence 槽，无语言当普通 code；流式未闭合允许降级，不修复 | 无 |
| Codex CLI | `gpt_5_codex_prompt.md`：“Code samples or multi-line snippets should be wrapped in fenced code blocks; include an info string as often as possible.”；`gpt_5_2_prompt.md`：“Wrap all commands, file paths, env vars, code identifiers, and code samples in backticks” | `tui/src/markdown.rs` 用 pulldown-cmark，“degrades gracefully on unclosed fences”，并剥 ```markdown 表壳 | 无 |
| Claude Code | 官方未发布系统提示；只有 `--append-system-prompt` | 仅语法高亮开关 | `--output-format json` 是外壳结构 |
| Cursor（社区复述） | “Format your response in markdown.”；“specify the language ID after the initial backticks” | 有 markdown 解析 | 无 |
| pi | 未取到原文；`.pi/SYSTEM.md` 可整段替换 | 未查到 | 未查到 |
| alma | 指代不明（三个同名物，无公开提示） | — | — |

出处：`github.com/deepseek-ai/deepseek-harness/blob/master/packages/core/system-prompt/src/index.ts`、`.../packages/client/ui-chat/README.md`、`raw.githubusercontent.com/openai/codex/main/codex-rs/core/gpt_5_codex_prompt.md`、`.../gpt_5_2_prompt.md`、`.../codex-rs/tui/src/markdown.rs`、`code.claude.com/docs/en/output-styles`、`pi.dev/docs`。

结论：**DSH 没有可照抄的条款**（它就是接受模型偶尔不写围栏）；Codex 的作法是**一句提示 + 成熟 CommonMark 渲染**，不做格式重试。mini 的壳与两者一样只渲染围栏。

## What Changes

- `SYSTEM_PROMPT`（`src/mini_harness/events/fold.py`）补一段，措辞**照 Codex 两条**改写成中文：GFM；代码样本/多行片段用三反引号围栏并尽量带语言标注；命令、路径、环境变量、代码标识符用行内反引号；不要只写一行语言名代替围栏。
- 判定：`tests/test_context_fold.py::test_system_prompt_declares_the_code_fence_format` 断言上述五处语义。
- **渲染层不动**：只保留既有的「未闭合围栏按进行中代码块降级」（`shell/e2e/v3-render.spec.ts`「流式未闭合围栏：同一代码块收拢且画布不跳」已断），不加「孤立语言名 + 缩进 → 代码块」启发式——Codex 与 DSH 都不这么做，误吞正文的风险不值。
- 不改折叠算法、字段、`--append-system-prompt` 语义，不新增依赖。

## 不解决什么（诚实记录）

该约定提高合规率但不保证：OpenRouter `deepseek/deepseek-chat` 在带工具的流式请求下仍会偶发丢掉围栏（同一请求体直连也时有时无）。壳按「没有围栏就不渲染」处理，不做启发式修补。

## 风险

`header_fingerprint` 随 `SYSTEM_PROMPT` 变化：新会话指纹变化；旧日志重算仍以 `context/assembled` 为准，一致性判据只要求同一条日志重复折叠相同。
