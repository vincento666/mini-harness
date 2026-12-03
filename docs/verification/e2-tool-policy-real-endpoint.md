# e2-tool-policy — 真实端点验收

**日期**：2026-12-03。provider `openrouter`，model `qwen/qwen3.8-27b`，凭据来自 `~/.config/minihns/openrouter.env`。

## 命令

```bash
uv run minihns run --provider openrouter --model qwen/qwen3.8-27b \
  --workspace "$tmp" --session-dir "$tmp/sessions" -p "只回复 ok" --max-steps 1
```

## 读数（session `ebeb1c05204b45b391856a7e837f65a8`）

```text
events: session/start, turn/start, step/start, context/assembled, model/request,
        model/response, step/end, turn/end, session/end
components: provider/openrouter, approval/ask, tool/default, context/default,
            compaction/default, failure/default
tools: read, write, edit, glob, grep, bash, subagent, skill, exit_plan_mode,
       present, ask_user, todo, get_todos, get_goal, create_goal, update_goal, memory
turn/end: {"turn_id": "s1", "stop_reason": "MODEL_COMPLETED", "steps": 1, "tool_calls": 0}
```

## 判定

- 组件清单 6 条，`tool/default` 位于第 3 位，顺序符合 delta。
- 工具面与改动前一致（默认策略纯委托）。
- 真实端点正常完成，`MODEL_COMPLETED`，无供应商错误。
- 结论：通过。
