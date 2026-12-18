# scheduled-tasks：真实端点验收（BLOCKED）

**状态**：**BLOCKED（2026-12-18）**。本环境没有 provider 密钥（`OPENROUTER_API_KEY` / `OPENAI_API_KEY` 均未设置，`env | grep -i api_key` 为空），按任务约束不做耗时尝试。以下补跑命令与三条判据由有密钥的环境执行，通过后把「结果」列改成实测值。

端点口径照 `docs/reference/verification-endpoint.md`：OpenRouter `qwen/qwen3.8-27b`，密钥只进环境变量。

## 补跑命令

```bash
export OPENROUTER_API_KEY=...            # 只进当前进程，不落盘、不回显
export MINIHNS_CONFIG_DIR=$(mktemp -d)   # 隔离 schedules.json
export MINIHNS_HOST_TOKEN=$(python3 -c 'import secrets; print(secrets.token_hex(24))')
WS=$(mktemp -d)
uv run --no-sync minihns host --http --port 19410 \
  --provider openai --base-url https://openrouter.ai/api/v1 \
  --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY \
  --workspace "$WS" --session-dir "$WS/sessions" --static-dir shell/dist &

# 建一条 interval 任务，provider_id 留空表示跟随宿主默认（上面这条真实端点）
curl -s -X POST -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" -H 'Content-Type: application/json' \
  -d "{\"name\":\"真实端点\",\"prompt\":\"只回复 OK\",\"kind\":\"interval\",\"expression\":\"1m\",\"timezone\":\"Asia/Shanghai\",\"workspace\":\"$WS\",\"provider_id\":\"\"}" \
  http://127.0.0.1:19410/schedules
# 等一次触发（≤ 80 s），然后取任务与会话
curl -s -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" http://127.0.0.1:19410/schedules
curl -s -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" http://127.0.0.1:19410/sessions
```

## 三条判据（钉值）

| # | 观察点 | 通过值 | 结果 |
|---|---|---|---|
| 1 | 一次运行新建会话且只一条 | `GET /sessions` 比触发前多 1 条；`schedules[].last_run.session_id` 指向它；会话结束时 `status == "ended"` | BLOCKED |
| 2 | 触发记录落日志 | 该会话 `user/message` 的 `payload.trigger == {"kind":"schedule","id":"<task id>"}`，且 `payload.source == {"kind":"user"}` | BLOCKED |
| 3 | 结果与下一次时间落库 | `last_run.result == "success"`（底层 `turn/end.stop_reason == "MODEL_COMPLETED"`）、`consecutive_failures == 0`、`next_run_at` 从创建时刻向前推进一个间隔 | BLOCKED |

## 未做与理由

- 未跑：无密钥。mock 的等价路径由 `tests/test_schedule_host_runner.py`（执行器）与 UAT U8（真实 3 分钟停机补跑）覆盖，但那不是真实模型端点，不能替代本页。
- 不测 provider 故障重试：本 change 明确不做重试/死信（proposal「不做什么」），失败只累计连续失败并暂停。
- 不测多任务并发：单飞是规格，UAT 与单测覆盖，真实端点只验证「能跑通一条」。
