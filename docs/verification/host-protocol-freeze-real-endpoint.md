# host-protocol-freeze 真实端点检查

**日期**：2026-12-09。`--provider openrouter --model qwen/qwen4-35b-a3b`，loopback host，
临时 `MINIHNS_HOME` / workspace / session 目录。本 change 零运行时改动，只核对冻结面。

## 观察

| 检查 | 实测 |
|---|---|
| `GET /health` | 200；键顺序 `protocol, sessions, features, capabilities`；`protocol` int `1`；`features=["delta","chunks"]`；`approval_timeout_seconds` 是 int |
| `GET /protocol`（带 Bearer） | 404，`text/plain`（route-missing，不是 JSON 错误信封） |
| `GET /protocol`（不带 Bearer） | 401 JSON `UNAUTHORIZED`（鉴权先于路由） |
| `OPTIONS /protocol`（无 Bearer） | 204 |
| `PUT /health`（带 Bearer） | 405 |

## 结论

**通过**：真实端点进程下冻结面的形状与判据一致；未知道路的 route-missing 404、鉴权优先、
OPTIONS/HEAD 例外都在真实 host 上成立，本 change 未改任何运行时行为。
