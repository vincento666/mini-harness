# agent-team-restart-semantics：真实端点验收

**日期**：2026-12-21。分支 `change/agent-team-restart-semantics`（基线 `exp/agent-team-0.1.5@7cf9069`，提交 `f027500`）。

## 端点与环境

| 项 | 值 |
|---|---|
| Provider | `deepseek`（`https://api.deepseek.com`），`model=deepseek-chat` |
| 密钥 | `DEEPSEEK_API_KEY`（只从环境变量读，未落盘、未打印） |
| 出口 | 显式 `proxy=http://127.0.0.1:18080`（本机环境变量代理对 harness 无效，按 AGENTS「出口只走显式 `--proxy`」传入） |
| 驱动 | `/tmp/real_endpoint_restart.py`（一次性脚本，未入库）：真 provider 跑成员轮 → 收尾 → 新 `HostState` → 真实 `HostServer` + `aiohttp` 客户端跑读面/取消面/恢复面 |
| 证据 | `/tmp/bl04-real.json`、会话日志 `/tmp/bl04-real.sessions/sessions/*.jsonl` |

## 判据与实测值

| 判据 | 实测 |
|---|---|
| `team_spawn` 真实模型跑完成员轮 | `outcome=OK`；成员日志 `model/response.content == "2"`（任务「只回一个数字：1+1 等于几」），`usage` 见日志 |
| `team_stop` 收尾 | `outcome=OK`；成员日志末条 `session/end` |
| 重启后活表为空 | 新 `HostState.children` 长度 `0` |
| A1 读面 | 成员条目 `status=ended`、`parent_session_id=<root>`、`depth=1`、`parent_tool_call_id="c1"`；`member_keyset_matches_root=true`（十键与根完全相同） |
| A2 roster / 工具面 | `roster_after_restart=0`；`list_agents = {"agents": [], "max_members": 8}`；`send_message(to="scout") → TEAM_TARGET_UNKNOWN` |
| A4 取消面 | `POST /cancel` → `200`、`{"cancelled": false}`（不是 404） |
| A4 恢复面 | `POST /resume` → `200`；视图 `status=idle`、`depth=0`、`parent_session_id=null`、`parent_tool_call_id=null` |
| 恢复后能继续跑 | `POST /messages` → `202`；真实模型回答 `content == "收到"`（`streamed=true`、`first_token_ms=636.1`），`turns` 由 1 增到 2，`idle` |
| 复活后没有 Lead | 旧根 roster 长度 `0`；活句柄 `parent_session_id is None` ⇒ `resume_now_root=true` |

证据全文（`/tmp/bl04-real.json`）：

```json
{
  "root_session_id": "3af1e2b1b0384df89e3252e87c95f2f2",
  "team_spawn_outcome": "OK",
  "member_session_id": "1e720f1b38474e17a5018258b8f27744",
  "member_parent_tool_call_id": "c1",
  "member_model_response_text": "2",
  "team_stop_outcome": "OK",
  "lead_status_before_close": "idle",
  "children_after_restart": 0,
  "member_entry": {
    "status": "ended",
    "parent_session_id": "3af1e2b1b0384df89e3252e87c95f2f2",
    "depth": 1,
    "parent_tool_call_id": "c1"
  },
  "member_keyset_matches_root": true,
  "roster_after_restart": 0,
  "cancel_status": 200,
  "cancel_body": {"cancelled": false},
  "resume_status": 200,
  "resume_view": {
    "status": "idle",
    "depth": 0,
    "parent_session_id": null,
    "parent_tool_call_id": null
  },
  "list_agents_after_restart": {"agents": [], "max_members": 8},
  "send_message_outcome": "TEAM_TARGET_UNKNOWN",
  "messages_status": 202,
  "resumed_turns": 2,
  "resumed_status": "idle",
  "roster_of_old_root": 0,
  "resume_now_root": true
}
```

## 过程记录（两次失败先于成功，保留以免误读为一次过）

1. 首次在沙箱内跑：`error/model` `PROVIDER_TIMEOUT`「无法联网：https://api.deepseek.com 超时」。这不是产品缺陷，是沙箱网络限制。
2. 脱沙箱再跑：仍超时——本机出网要走 `http://127.0.0.1:18080` 代理，而 harness 按设计忽略环境变量代理。按 AGENTS 的出口纪律，改为在 `AssemblyRequest.proxy` 显式传代理后通过。
3. 期间修了两处**脚本**问题（非产品）：`create_session` 必须拿到真实 `os.environ`；成员收尾会通知 Lead，关根会话前要等 Lead 自己的轮收尾（`SESSION_BUSY` 说明轮还在跑）。

## 结论

真实端点 **PASS**：A1 / A2 / A4 与「恢复后能继续跑真实模型轮」全部按判据落值；A3（硬杀）由判据文件覆盖，真实端点不重复构造（截断日志不是端点行为）。
