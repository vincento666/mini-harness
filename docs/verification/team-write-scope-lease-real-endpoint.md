# team-write-scope-lease：真实端点验收（写租约）

**日期**：2026-12-22。分支 `change/team-write-scope-lease-impl`（基线 `exp/agent-team-0.1.5@7b8e3eb`，提交 `76277bc`）。

## 端点与环境

| 项 | 值 |
|---|---|
| Provider | `deepseek`（`https://api.deepseek.com`） |
| 模型 | `deepseek-flash`（端点 `/models` 实测列表；预设里的 `deepseek-chat` 在本环境不存在） |
| 密钥 | `DEEPSEEK_API_KEY`（只从环境变量读，未落盘、未打印） |
| 出口 | 显式 `proxy=http://127.0.0.1:18080`（harness 忽略环境变量代理；直连被沙箱挡住，实测 `PROVIDER_TIMEOUT`） |
| 驱动 | `/tmp/real_endpoint_lease.py`（一次性脚本，未入库） |
| 证据 | `/tmp/wsl-real.json`；会话日志 `/tmp/wsl-real-sessions/*.jsonl` |

## 场景与实测

两个真实 provider 会话（成员 A / B）共用一张租约表，目标同一文件 `race.txt`。真成员轮的 `write` 只有毫秒级、进程外无法稳定制造重叠，因此脚本按**成员 B 的 session_id 预持**该路径的租约（成员 B 本身也是真实会话，稍后真的写了一次），让成员 A 的真模型写撞上它：

| 判据 | 实测值 |
|---|---|
| 成员 A 的模型生成 `write` | `tool/call`: `write {"file_path": "race.txt", "content": "ok"}` |
| 成员 A 被租约拒绝 | `tool/result.outcome=DENIED_BY_FENCE`；文案含持有者会话前 8 位与等待 5 s；`stop_reason=MODEL_COMPLETED`（回合未终止） |
| 拒绝耗时 | `6.118 s`（≈ 5 s 等待 + 一次模型/派发开销） |
| 释放后成员 B 真写 | `tool/result.outcome=OK`（`写了 race.txt（2 个字符）`）；`stop_reason=MODEL_COMPLETED` |
| 磁盘结果 | `race.txt == "ok"`（等于成功那次写入） |
| 日志 | 两侧均无 `error/fence`；`approval=auto` 下没有 `approval/*` |

`model/request` 片段（成员 A，截断）：

```json
{
  "step_id": "t1",
  "tools": ["read", "write", "edit", "glob", "grep", "bash", "subagent", "..."],
  "provider": "deepseek",
  "model": "deepseek-flash",
  "base_url": "https://api.deepseek.com",
  "api_key_env": "DEEPSEEK_API_KEY",
  "window": 128000,
  "reserve": 8192
}
```

成员 A 的 `tool/result`：

```json
{
  "tool_call_id": "call_00_mkq1xKlG8Xf7ou8sY0Rm9700",
  "outcome": "DENIED_BY_FENCE",
  "content": "文件 race.txt 正被会话 d144c5a5 的 write 写入，等待 5 秒后仍未释放；稍后重试或换别的文件。"
}
```

成员 B 的 `tool/result`：

```json
{
  "tool_call_id": "call_00_nB190NR4iyZ5oT92d4QE5056",
  "outcome": "OK",
  "content": "写了 race.txt（2 个字符）"
}
```

## 结论

真实 provider（DeepSeek `deepseek-flash`、显式代理）下：一次真模型 `write` 因租约冲突得到 `DENIED_BY_FENCE` 且回合继续；释放后另一次真模型 `write` 得到 `OK`，文件内容等于成功那次。**未验证项**：两个 LLM 成员在同一毫秒级写窗口内自然重叠的场景未在真实端点复现（受模型延迟与写耗时限制），该并发语义由 seam ② 的注入延迟判据覆盖。
