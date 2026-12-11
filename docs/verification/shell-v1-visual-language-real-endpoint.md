# shell-v1-visual-language — 真实端点验收

- **日期**：2026-12-11
- **环境**：真实 `minihns host --http --port 19451`（`--workspace /tmp/v1-real/ws`，`--session-dir /tmp/v1-real/sessions`，`--allow-auto-approval`）+ `minihns web --port 19461 --static-dir shell/dist`（当次构建产物）+ OpenRouter 真实模型（`qwen/qwen4-35b-a3b`）。
- **被测会话**：`5a40fdb21e1d4574ac9f3f2a9f874d6a`（1 轮 / 2 step / 1 次工具调用 / 末 seq 54，`idle`）。
- **驱动**：Playwright 直连（预置 `minihns.web.token` 与 `shell:settings:1`），真实数据、真实模型，不用 mock fixture。
- **证据**：`docs/verification/shell-v1-visual-language-evidence/`（`dark-hover.png`、`dark-expanded.png`、`light-expanded.png`、`light-static.png`）。

## 1. 真实一轮

发送「先用 bash 运行 printf hi，然后用一句话总结结果。」→ 模型返回 reasoning + `bash(printf hi)` 工具调用 + 最终文本「命令执行成功（退出码 0），输出了字符串 "hi"。」；`turn/end` 为 `MODEL_COMPLETED`（2 steps / 1 tool_call）。画布出现任务头、思考行、工具行、用户与助手消息。

## 2. 过程行几何（暗色，真实页面）

| 观察 | 实测 |
|---|---|
| `tool-row-surface` 高 | 32px |
| 边框 / 阴影 / 圆角 / 静置底色 | `0px` / `none` / `6px` / `rgba(0, 0, 0, 0)` |
| `task-summary-surface` 高 | 48px（统计行换行后，落在 32–72） |
| 摘要静置色 | `rgb(163, 163, 163)`（`--fg-secondary`） |
| hover 底色 / 摘要色 | `rgb(31, 31, 31)`（`--surface-hover`）/ `rgb(245, 245, 245)`（`--fg`） |
| 展开体 | `margin-left 24px`、`border-left 1px`、`padding-top 4px`、透明底、`border-radius 0px` |
| chevron | 展开后 90°；`prefers-reduced-motion: reduce` 下 `transition-property` 为 `none` |

## 3. 正文层级（真实页面）

| 观察 | 实测 |
|---|---|
| 助手消息 | 底色透明、无边框、`border-radius 0px`、文字 `rgb(245, 245, 245)` |
| 用户消息 | 底色 `rgb(23, 23, 23)` = `--surface-raised` |
| 「来源」按钮 | ghost（静置无边框，命中区 ≥24px，见 E2E 同款判据） |

## 4. 浅色主题与静态任务头

- 浅色：`data-theme=light`，摘要静置色 `rgb(82, 82, 82)` = `--fg-secondary`（对白底 7.82:1），过程行静置仍透明。
- 自动折叠关闭：`task-summary` 内 `button[aria-expanded]` 数量 0，工具行仍直接可见；`task-summary-surface` 高 48px（落在 32–72）。

## 5. 结论

真实端点与真实模型下，三处过程行、hover 升档、引导线展开体、chevron 旋转、助手/用户层级、浅色与静态形态均与规格一致；真实流式过程中未出现边框闪现或行高抖动。**PASS**。

遗留：本机此前会话遗留的 19451/19461 旧进程被停掉后按本 change 重新拉起，令牌沿用本文件环境值。
