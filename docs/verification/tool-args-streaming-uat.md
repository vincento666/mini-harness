# UAT：tool-args-streaming

**状态**：已执行（2026-12-07，独立代理代跑；场次 1、4 经人确认继续代跑）。

**前置**：人裁接受 proposal 的推荐项 A 后进入 apply；本表在 apply 完成后由独立代理执行。

**关键场次先问人**：场次 1、4 涉及 tty 观感与 Ctrl-C，开跑前先问人「继续代跑还是人来跑」；人未确认不得记为通过。

## 场次与观察表

| # | 场景 | 命令 / 输入 | 观察点 | 预期 | 结果 | 判决 |
|---|---|---|---|---|---|---|
| 1 | 单调用长参数 | `minihns chat --stream` + 让模型把长命令放进 `bash.arguments` 的提示词 | stderr 在 `[tool] bash ->` 之前是否出现参数片段；完整行是否只出现一次 | 片段先出现；行完整；无重复；stdout 无参数 JSON | 会话 `1e49feef24ba4359942ca44536d66cfd`，退出码 0。stderr 行序：`[thinking]` → `[tool] bash {"command":"echo TAS_UAT_S1_20261207_…"}`（第 5 行；冒号后无空格，是流式原文而非规范行）→ `[tool] bash -> OK: 退出码 0 TAS_UAT_S1_20261207_…`（第 6 行）。`[tool] bash {` 计 1 次；规范形态 `[tool] bash {"command": ` 计 0 次；stdout 中 `{"command"` 计 0 次。日志无 delta 事件，`tool/call` 带完整 arguments；`replay` 退出码 0。 | PASS |
| 2 | 同一步两个调用 | fixture：两个 `tool_calls` 各有 `tool_deltas` | 是否两行独立、顺序与 index 一致 | 两行；无 `}{`；两行间无空行 | 会话 `ac8bee4a09ab4eec9a7515fbfb25e7c2`，退出码 0。stderr 第 3、4 行连续为 `[tool] read {"file_path": "a.md"}` 与 `[tool] read {"file_path": "b.md"}`，顺序同 index 0→1；两行间无空行；`}{` 计 0；stdout 只有「完成」，无 `file_path`。 | PASS |
| 3 | 正文 + 工具同一步 | fixture：先正文 delta，再工具参数 delta | `[tool]` 是否贴正文末尾 | `[tool]` 从新行开始；正文不受影响 | 会话 `a8996828fe9a4f7f9f8b65f45f12e8ec`，退出码 0。mock 固定按 reasoning→tool_deltas→deltas 发出，「正文先于工具」无法用 CLI fixture 构造，改用反向边界：stderr 第 3 行 `[tool] bash {"command": "echo hi"}` 以换行收尾，第 4 行 `[answer]` 独占一行，未与工具行粘连；stdout 只有正文「我先执行。」，无参数 JSON。该正向由 seam ⑥ 单测 `test_renderer_starts_a_tool_row_on_a_new_line_after_body` 覆盖。 | PASS（反向边界通过；正向顺序不可经 CLI 构造，依据单测覆盖） |
| 4 | 参数流中 Ctrl-C | `chat --stream` + 长参数 fixture，片段出现后按 Ctrl-C | 是否回到提示符；日志是否有半条 `model/response` | 回到提示符；无半条记录；已显示片段不撤回 | 会话 `6870742780844ad7832d835de6be311e`。pty（`.tmp/uat-tas/s4_pty.py`）启动真实端点 `chat --stream --provider openrouter --sandbox workspace-write --yes`；写入长 echo 提示词后，读到 stderr 的 `[tool] bash {"command": "echo TAS_UAT_S4_…"}` 即向进程组发 SIGINT。5.04s 后回到提示符 `> ` 并以 Ctrl-D 结束，退出码 0；pty 日志保留已显示的参数片段（未撤回）。日志事件：`session/start…model/request` → `model/response(interrupted:true, content="\n\n", blocks 含已显示 reasoning, tool_calls=[], finish_reason=interrupted)` → `error/abort(ABORTED)` → `step/end(ABORTED)` → `turn/end(ABORTED)` → `session/end`；无成功或半条成功记录，仅此 1 条 interrupted 锚点（既有取消语义）。另见工具行与 `[轮] 收尾 ABORTED` 之间有一个空行（收尾时 thinking 未复位导致的二次换行，不在本场判据内）。 | PASS（回提示符、退出 0、片段未撤回；无半条成功记录，仅 1 条 interrupted:true 锚点） |
| 5 | `--no-stream` 回归 | 同一 fixture 加 `--no-stream` | 是否出现参数片段；规范行次数 | 无片段；`[tool] <name> <json>` 各一次 | 会话 `f2dbd773e92244c5b1893a978981a70a`，退出码 0。stderr 仅有 `[tool] bash {"command": "ls"}` 一次与 `[tool] bash -> OK: 退出码 0 sessions`；片段原文 `{ "command":   "ls"}` 计 0 次；stdout 为「完成」，`{"command"` 计 0 次。 | PASS |
| 6 | `run --stream` 回归 | `minihns run --stream --fixture <带 tool_deltas>` | stderr 是否出现参数片段 | 不出现；与加本能力前一致 | 会话 `fbed0121596e49219c653d46269f5751`，退出码 0。stderr 只有「工作区 …」一行，`command` 计 0 次；stdout 为「完成」与会话 id，`{"command"` 计 0 次；日志事件类型与普通成功轮一致，无 delta 事件，`tool/call` 带完整 arguments。 | PASS |
| 7 | 交错 index 降级 | fixture：`index 0, 1, 0` 交错片段 | 是否参数错位或 `}{` | 本步降级；两个完整规范行各一次 | 会话 `48066cf0b88f4cb392526245f500e503`，退出码 0。stderr 依次为残留片段 `[tool] read {"file_path":`（换行收尾）→ `[tool] read {"file_path": "b.md"}`（b 的流式行）→ `[tool] read {"file_path": "a.md"}` → `[tool] read {"file_path": "b.md"}`（两个 tool/call 的规范行）；交错后不再新开流式行，`}{` 计 0，两段未错位，stdout 只有「完成」。b 的残留片段恰等于其完整 JSON，故 b 形状出现两次，属 spec 允许的「与残留片段重复」；落盘规范行 a、b 各一次。 | PASS |

## 观察记录要求

- 每场记录 session id、命令、fixture 路径或提示词原文、终端的原始 stderr 片段（可截取）。
- 「结果」列只填观察事实；「判决」列由独立代理填 PASS/FAIL，不由实现者代填。
- 场次 1、4 若由人跑，记录人确认的时间与原话；未确认前状态保持「未执行」。
