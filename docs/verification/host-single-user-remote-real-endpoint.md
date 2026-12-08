# host-single-user-remote 真实端点验收

**日期**：2026-12-08 · **平台**：macOS 15.4.1 · **端点**：OpenRouter `qwen/qwen4-35b-a3b`（`OPENROUTER_API_KEY`，直连）。

## 场景

`minihns host` 以远程可达形态启动：loopback + 自签 TLS + `--trusted-host app.example` + `--os-write-deny`，工作区与会话目录由启动期固定。

```
minihns host --http --port <free> \
  --tls-cert <tmp>/cert.pem --tls-key <tmp>/key.pem \
  --trusted-host app.example --os-write-deny \
  --workspace <tmp>/workspace --session-dir <tmp>/sessions
```

客户端用 httpx（`verify=False`）访问 `https://127.0.0.1:<port>`，每个请求带 `Host: app.example`、`Origin: https://app.example`、`Authorization: Bearer <token>`。

## 结果

- `/health` 200；启动行 `host 监听 https://127.0.0.1:<port>`。
- `POST /sessions`（provider=openrouter，model=`qwen/qwen4-35b-a3b`，不带 workspace）→ 201，`session_id=df60454c41804decbf306b09dc4b2956`。
- `POST /sessions/{id}/messages` → 202；`GET /events?snapshot=1` → 200，帧序列以 `model/response → step/end → turn/end` 结束。
- `turn/end`：`stop_reason=MODEL_COMPLETED`、`steps=1`、`tool_calls=0`；没有 `error/fence`。
- `session/start`：`provider=openrouter`、`model=qwen/qwen4-35b-a3b`、`sandbox=workspace-write`、`os_write_deny=true`、`workspace=<启动期固定的 workspace>`。
- 宿主 stderr 只有监听行与工作区行，没有 token。

## 结论

TLS 监听、Host/Origin 栅栏、trusted-host、token 鉴权、SSE 与真实模型的一次完整回合在远程可达形态下同时成立；固定工作区生效，日志与会话索引可用。
