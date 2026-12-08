# e2-skill-catalog UAT

**状态**：agent 代跑（独立执行与判决，2026-12-04）。四场。环境 `--provider mock` + `tests/fixtures/scenarios/hello/turns.json`（S3/S4 用自建 subagent fixture），工作区 `/tmp/e2sc-uat/*`，`MINIHNS_HOME` 隔离到临时目录。

命令统一形如 `uv run --project /Users/vincento/work/develop/mini-harness minihns ...`，cwd 为对应工作区。

## 场次

| 场次 | 动作 | 预期 |
|---|---|---|
| S1 | 工作区放 `.minihns/skills/tdd`；`chat` 依次输入 `/skills`、`/skill tdd` | 清单列出 tdd 与描述；第二行打印正文；日志无 `turn/start` |
| S2 | 同工作区；`chat` 输入 `/tdd 只回复 OK` | 一条 `command/run`（name=tdd）、一条 `turn/start`，`user/message` 含技能正文 |
| S3 | 配 preset `reader` 挂 `.minihns/preset-skills`；全局与层各放 `tdd`，层里再加 `extra`；用 fixture 驱动父会话调 subagent | 父 `session/start.skills` 只有 tdd=全局；子有 tdd=preset 与 extra |
| S4 | 把 S3 的 `kind` 改成 `remote` 再跑 | 退出码 2、stderr 指 `kind`、session-dir 无日志 |

## 观察表

| 场次 | 实际观察 | 结论 | 别扭在哪 |
|---|---|---|---|
| S1 | stdout：`- tdd（rank 100）：先写红判据再实现`，随后 `第一步：写一个会失败的测试。`；日志仅 `session/start`、两条 `command/run`/`command/done`、`session/end`，**无 `turn/start`**；`session/start.components` 第 8 项为 `skill/filesystem`（`version=1.0.0`） | 通过 | stdin 里的 `/exit` 不是命令，stderr 多一行「未知命令：/exit」；会话靠随后的 EOF 正常收尾 |
| S2 | 日志有 `command/run {name:"tdd", raw_input:"/tdd 只回复 OK"}`、`turn/start {turn_id:"s1"}`；`user/message.content` 为 XML 三段，含 `<skill_instructions>第一步：写一个会失败的测试。</skill_instructions>` 与末尾 `只回复 OK` | 通过 | 场次脚本预期「正文含『请按技能执行』」，实际带指令参数时收尾是用户给的 `只回复 OK`，该句只在 `/tdd` 不带参数时出现；补跑 `/tdd` 确认默认收尾为「（用户调用了技能 tdd，请按技能执行。）」，两条路径都正常 |
| S3 | 父 `session/start.skills`=`[{tdd, 全局, project}]`；子 `session/start.skills`=`[{extra, 子会话独有, preset:reader}, {tdd, preset, preset:reader}]`；子会话工具面为 `read/glob/skill` | 通过 | 按脚本原样（不给 `--workspace`）跑时，相对 `dirs` 锚到默认的**会话工作区**而非项目根，子会话只看到全局 tdd；补 `--workspace /tmp/e2sc-uat/ws3` 后得到预期。这与既有 D9「相对 `settings.workspace` 解析」一致，不是本 change 引入 |
| S4 | `minihns run` 退出码 **2**；stdout 空；stderr 为 `INVALID_ARGUMENT: [subagent.presets.reader].skills.kind 只接受 filesystem`；`--session-dir` 下 0 个文件 | 通过 | 无；错误定位到键并给出唯一合法值 |

**结论**：通过。四场均为 mock 端点，不涉及真实模型；默认清单、正文、命令面与开轮时序与改动前一致，子会话 preset 层经 `scoped` 派生且父会话不受影响。

## 附：人跑时可留意

- 本 change 没有 tty 交互或屏幕观感类判据，四场都能由 agent 代跑与判决，无需人专场。
- S3 的「别扭」值得下一轮 UAT 由人裁决：默认工作区是会话专属目录，而 preset 的 `dirs` 相对 `settings.workspace` 解析——人在项目根用相对路径配 preset 技能层时，不显式给 `--workspace` 会看到「层没生效」。这是文档化语义，但界面没有提示。
