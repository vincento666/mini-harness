# host-approval-timeout：真实端点验收

**日期**：2026-12-09。**结论：PASS。**

## 环境与命令

```bash
set -a; . ~/.config/minihns/openrouter.env; set +a
uv run python /tmp/real_endpoint_approval_timeout.py
```

- provider / model：`openrouter` / `qwen/qwen4-35b-a3b`
- 启动：`minihns host --http --provider openrouter --model qwen/qwen4-35b-a3b --approval-timeout 0`
- 会话：`POST /sessions`（不给 workspace，宿主按默认分配到 `~/.mini-harness/workspaces/<id>`）
- 提示：请调用 `write` 创建 `notes.md`，内容 `hello`
- 审批：等到日志出现 `approval/request` 后，等 1 s 再 `POST /approvals/{tool_call_id} {"decision":"approve"}`

## 观察

| 项 | 值 |
|---|---|
| `/health.capabilities.approval_timeout_seconds` | `0`（int），`protocol` 为 `1` |
| 审批应答 | `{"resolved": true}`，HTTP 200 |
| `tool/result.outcome` | `OK` |
| `notes.md` | 内容 `hello` |
| 等待 1 s 后应答 | 没有提前塌成 `UNAVAILABLE`（证明 `0` 不是立即/300 s 超时） |

原始输出：

```json
{"verdict": "PASS", "approval_timeout": 0, "decision": {"resolved": true}, "tool_outcome": "OK", "file": "hello", "workspace": "/Users/vincento/.mini-harness/workspaces/3056bfebf67a4e2f8d77f43fa54f7b1e"}
```

## 覆盖与缺口

- 覆盖：真实 provider 下 `--approval-timeout 0` 的 flag → 门 → 审批回程 → 工具结果全链路；capabilities 如实报 `0`。
- 缺口：真实端点不验证 300 s 超时（本 change 的有界分支由 seam ⑥ 的 `--approval-timeout 1` 用例覆盖）；心跳由独立 UAT 场 5 覆盖。
