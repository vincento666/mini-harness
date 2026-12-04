# e2-subagent-policy UAT

**状态**：已由独立代理执行并判决（2026-12-04，5/5 PASS），可归档。

环境：`--provider mock` + fixture（或真实端点另记），工作区与 `MINIHNS_HOME` 隔离到临时目录。命令统一形如 `uv run --project /Users/vincento/work/develop/mini-harness minihns ...`。

## 场次

| 场次 | 动作 | 预期 |
|---|---|---|
| S1 | 不配置 `[subagent]`，父会话派一个子代理（fixture 驱动） | 父子日志各一份；父只有一对 `tool/call` + `tool/result`；子 `session/start` 带 entry/parent/depth；`components` 9 条、末项 `subagent/inherit`；结果文本为子最终文本 |
| S2 | 配置 `[subagent] preset = "reader"`（只给 `read`/`glob`），父会话派子代理后子会话调 `bash` | 子 `session/start.preset = "reader"`、`tools = ["read","glob"]`；`bash` 结果为 `UNKNOWN_TOOL`；`components` 末项 `subagent/presets` |
| S3 | 不配置 `[subagent]`（子继承父工具表，含 `subagent`），让子会话再调 `subagent` | 子会话的结果为 `DEPTH_EXCEEDED`，父步继续；不产生孙会话日志 |
| S4a | 配 `allowed_presets = ["reader"]`，fixture 直接向 `subagent` 传白名单外的 `agent_preset = "writer"` | `tool/result` 是 `TOOL_ARGS_INVALID`；没有子会话日志 |
| S4b | 默认 `preset` 指向一个 `presets` 里不存在的 id | 装配期退出码 2、stderr 指明 preset、session-dir 无日志 |

## 观察表

| 场次 | 实际观察 | 结论 | 别扭在哪 |
|---|---|---|---|
| S1 | 父/子日志各 1 份（父 `b4f1c36b…`、子 `2b412274…`）；父恰一对 `tool/call`+`tool/result`（c1，outcome=OK）；子 `session/start` entry=subagent、parent_session_id=`b4f1c36b…`、depth=1、parent_tool_call_id=c1；父子 components 均 9 条、末项 `subagent/inherit`；`tool/result.content`=「子会话的最终答案」=子最终文本 | PASS | 无 |
| S2 | 父/子日志各 1 份；子 `session/start` preset=reader、tools=`["read","glob"]`；子 `bash`（c2）`tool/result.outcome`=UNKNOWN_TOOL（content「未注册的工具：bash」）；父子 components 均 9 条、末项 `subagent/presets` | PASS | 无 |
| S3 | 仅父/子 2 份日志（父 `c71304c7…`、子 `69f210e2…`），无孙会话日志；子 `subagent`（c2）`tool/result.outcome`=DEPTH_EXCEEDED（「深度 2 超过 maxDepth 1」）；父 `turn/end.stop_reason`=MODEL_COMPLETED | PASS | 无 |
| S4a | 仅父 1 份日志（`acf5a67e…`），无子日志；父 `tool/result`（c1）outcome=TOOL_ARGS_INVALID，content 为 pydantic 校验错误（只接受 `'reader'`，收到 `'writer'`）；父回合继续到 MODEL_COMPLETED | PASS | TOOL_ARGS_INVALID 的 content 是原样英文 pydantic 校验错误，作为面向人的结果文案偏噪声（行为本身符合预期） |
| S4b | 退出码 2；stderr=`INVALID_ARGUMENT: [subagent] preset ghost 不在 presets 里`；session-dir 未创建，无任何日志 | PASS | 无 |

**结论**：PASS（5/5，S1/S2/S3/S4a/S4b 全通过）。

## 附：人跑时可留意

- 本 change 预计无 tty 交互或屏幕观感判据，四场可由 agent 代跑与判决；若出现需要人判断的场次，先问「继续代跑还是人来跑」。
- S2 若用相对 `dirs`，确认工作区锚点与 `settings.workspace` 的关系（沿用 D9 语义）；S3 不配 preset，靠继承父工具表才能到深度闸门。

证据路径：S1 `/tmp/e2sp-uat-yUKbrZ`（父 `b4f1c36b015849848336ca26ddb0b595`，子 `2b41227478484b3aad6b5f6d21b7a0f3`）；S2 `/tmp/e2sp-uat-vardPx`（父 `ecaeb75bc1e547bca65982dddae40310`，子 `8910bddef05e4b1eb184015eddfe4291`）；S3 `/tmp/e2sp-uat-s6VdbY`（父 `c71304c7cfb74323a7e50b757b9fd01e`，子 `69f210e275004fa1a1cce7188200c86d`）；S4a `/tmp/e2sp-uat-LUegP1`（父 `acf5a67e6d144e93a86da4cecf1c94e5`）；S4b `/tmp/e2sp-uat-KTwvzn`（退出码 2，无日志）。命令基线：`uv run minihns run --provider mock --fixture <tmp>/fx.json [--config <tmp>/ws/mini.config.toml] --workspace <tmp>/ws --session-dir <tmp>/sessions -p 父任务`。
