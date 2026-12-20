# full-access-mode：真实宿主放行证据

**日期**：2026-12-18。**基线**：`integration/nightly-2026-12-18` @ `08ed1b7`（`0.1.5-nightly.20261218.08ed1b7`）。**证据等级**：跑到（真实 `minihs host` 子进程、真实工具执行、真实文件与真实 socket）。

模型侧用确定性 fixture（`/tmp/full-access-evidence/turns.json`），被验证的是宿主能力门控与工具放行；不依赖模型额度，也不替代 UAT。

## 0. 定位结论

| 环节 | 定义/判据 | 最新 nightly 的事实 |
|---|---|---|
| 壳渲染 | `Composer.tsx` 仅在 `health.capabilities.allow_danger_full_access && allow_auto_approval` 都为 `true` 时启用「完全访问」 | 两键都是 `false`，菜单项 `disabled`，附「默认关闭」 |
| 壳回落 | `workspaces.ts::planSessionBody` 在能力位不全时把预设回落 `standard` 并给 `fallbackReason` | 触发回落，提示「完全访问未开放，需要服务端开启相应权限」 |
| 宿主能力位 | `cli/host.py::_capabilities` 如实回显启动 flags | 启动方没给 flags，故恒 `false` |
| 宿主门控 | `session/host.py::select_permission` / `assembly.py`：请求体不能自报许可 | 无许可时 `400 PERMISSION_UNAVAILABLE` / `INVALID_ARGUMENT` |
| 启动器 | 桌面版唯一启动路径 `scripts/portable/start.sh` / `start.cmd`（`desktop/src/supervisor.mjs`） | **没有**传 `--allow-danger-full-access` / `--allow-auto-approval` |

结论：不是没渲染、不是宿主拒绝，也不是内核缺实现；是**打包启动器没有下发服务器级许可**，壳据此把「完全访问」禁用并静默回落到标准档。内核协议保持 `1`，本次只改启动器并补判据。

## 1. 修复前：不带权限 flags

```bash
MINIHNS_HOST_TOKEN=<token> .venv/bin/python -m mini_harness.cli.main host --http \
  --host 127.0.0.1 --port <port> --workspace /tmp/full-access-evidence/ws \
  --session-dir /tmp/full-access-evidence/sessions
```

`GET /health`：

```json
{"protocol": 1, "sessions": 0, "features": ["delta", "chunks"], "capabilities": {"allow_danger_full_access": false, "allow_auto_approval": false, "max_sessions": 4, "queue_depth": 1, "approval_timeout_seconds": 300, "schedules": 20}}
```

`POST /sessions` 带 `{"sandbox":"danger-full-access","approval":"auto"}`：

```json
{"status": 400, "body": {"error": {"code": "INVALID_ARGUMENT", "detail": "danger-full-access 需要服务器启动时显式给 --allow-danger-full-access"}}}
```

## 2. 修复后：与 `scripts/portable/start.sh` 相同的 flags

```bash
MINIHNS_HOST_TOKEN=<token> .venv/bin/python -m mini_harness.cli.main host --http \
  --host 127.0.0.1 --port <port> --allow-danger-full-access --allow-auto-approval \
  --workspace /tmp/full-access-evidence/ws --session-dir /tmp/full-access-evidence/sessions
```

`GET /health`：

```json
{"protocol": 1, "sessions": 0, "features": ["delta", "chunks"], "capabilities": {"allow_danger_full_access": true, "allow_auto_approval": true, "max_sessions": 4, "queue_depth": 1, "approval_timeout_seconds": 300, "schedules": 20}}
```

`POST /sessions`（`sandbox=danger-full-access`、`approval=auto`）→ `201`，会话 `9f55953ca6d14b3a84d86ab8e31eac8c`。

### 放行证据 1：命令执行

```json
{"type": "tool/result", "payload": {"step_id": "t1", "tool_call_id": "call-command", "outcome": "OK", "content": "退出码 0\ncommand-ok\n"}}
```

### 放行证据 2：工作区外写路径

工具调用写 `/tmp/full-access-evidence/outside/proof.txt`（工作区是 `/tmp/full-access-evidence/ws`）：

```json
{"type": "tool/result", "payload": {"step_id": "t1", "tool_call_id": "call-outside", "outcome": "OK", "content": "写了 ../outside/proof.txt（11 个字符）"}}
```

读回文件内容：`outside-ok\n`。

### 放行证据 3：网络

`bash` 在会话内请求本机真实 HTTP 服务（127.0.0.1，独立端口）：

```json
{"type": "tool/result", "payload": {"step_id": "t1", "tool_call_id": "call-network", "outcome": "OK", "content": "退出码 0\nnetwork-ok\n"}}
```

### 轮记录与审批

```json
{"type": "turn/start", "payload": {"turn_id": "s1", "sandbox": "danger-full-access", "approval": "auto"}}
{"type": "turn/end", "payload": {"turn_id": "s1", "stop_reason": "MODEL_COMPLETED", "steps": 2, "tool_calls": 3}}
```

同一日志里 `approval/*` 事件数为 `0`：`auto` 真的省掉审批，不只是 UI 文案。

## 3. 护栏：默认档不变

同一进程里 `POST /sessions` 不带 `sandbox` / `approval`：`201`，`session/start.payload` 的两条轴是 `workspace-write` + `ask`。下发许可不会把默认值改成完全访问；用户必须在 composer 里显式选「完全访问」并经风险确认。

## 4. 判据落点

- `desktop/test/portable-permissions.test.mjs`：两个启动脚本的 host 命令必须同时含两个 flag，且仍只绑 `127.0.0.1`。
- `tests/test_cli_host_permission.py::test_full_access_writes_outside_the_workspace_without_approval`：真实 host 子进程 + 工作区外写落地 + 无审批 + `turn/start` 两轴。
