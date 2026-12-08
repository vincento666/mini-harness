# e2-subagent-policy 真实端点

**日期**：2026-12-04。`--provider openrouter`（预设模型 `qwen/qwen3.8-27b`）。工作区 `/tmp/e2sp-real/ws`，父会话 `6ed3763fe62d45d5bf9c3e258d99b612`，子会话 `81467e5043a548fb80d939d3886a7b50`。

## 场次

默认装配（不配 `[subagent]`）。工作区放 `a.md`（正文「项目代号是 Kestrel。」）。任务：让模型用 `subagent` 工具把「读 a.md 并一句话说出代号」委派给子代理，拿到结果后只回复 DONE。

| 面 | 观察 | 结论 |
|---|---|---|
| 父 `session/start.payload.components` | 9 条，末项 `subagent/inherit`；顺序 `provider` / `approval` / `tool` / `context` / `compaction` / `failure` / `memory` / `skill` / `subagent` | 与规格一致 |
| 父 `tool/call` | `subagent {"task": "读取工作区根目录下的 a.md …"}`，`task` 自足 | 工具面仍拿到该工具 |
| 父 `tool/result` | `OK`，正文是子会话最终文本「项目代号是 Kestrel。」 | 结果词与正文同形 |
| 子 `session/start` | `entry=subagent`、`depth=1`、`parent_session_id` 与父一致、`parent_tool_call_id` 与父 `tool/call` 一致 | 父子配对无漂移 |
| 子 `components` | `approval/unavailable`；第 9 项仍是 `subagent/inherit`（继承策略） | 继承链一致 |
| 子过程 | 子会话自己 `read a.md` → `OK` → 最终文本；父日志只留一对 `subagent` 记录 | 子过程不污染父日志 |
| 父末条 `model/response` | `DONE` | 真实端点往返正常 |

## 结论

**通过**：真实端点下默认装配记录 9 条组件清单、末项 `subagent/inherit`；`subagent` 工具委派建出独立子会话与子日志（entry / depth / parent 配对正确），父日志只有一对工具记录，结果正文为子会话最终文本。

UAT（`docs/verification/e2-subagent-policy-uat.md`）另跑，不由本场替代。
