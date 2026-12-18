# full-access-capability：真实 host 验收

**日期**：2026-12-18。**环境**：本仓 `uv run --frozen minihs host`（loopback，mock fixture `shell/e2e/fixtures/permission-write.json`，workspace `/tmp/fac/ws`）+ `minihns web --static-dir shell/dist`（本 change 构建产物）+ 系统 Chrome `/opt/google/chrome/chrome`，视口 1440×720。**证据等级**：跑到（本机真实进程与真实 HTTP 响应）。

## 1. 修复前：不带权限 flags

```bash
MINIHNS_HOST_TOKEN=… uv run --frozen minihns host --http --port 19520 \
  --session-dir /tmp/fac/sessions --fixture shell/e2e/fixtures/permission-write.json \
  --workspace /tmp/fac/ws
```

`GET /health` 原始响应：

```json
{"protocol": 1, "sessions": 0, "features": ["delta", "chunks"], "capabilities": {"allow_danger_full_access": false, "allow_auto_approval": false, "max_sessions": 4, "queue_depth": 1, "approval_timeout_seconds": 300}}
```

`POST /sessions` 带 `{"sandbox":"danger-full-access","approval":"auto"}` 的原始响应：

```json
{"error": {"code": "INVALID_ARGUMENT", "detail": "danger-full-access 需要服务器启动时显式给 --allow-danger-full-access"}}
```

## 2. 修复后：与 `scripts/portable/start.sh` 相同的 flags

```bash
MINIHNS_HOST_TOKEN=… uv run --frozen minihns host --http --port 19521 \
  --allow-danger-full-access --allow-auto-approval \
  --session-dir /tmp/fac/sessions --fixture shell/e2e/fixtures/permission-write.json \
  --workspace /tmp/fac/ws
```

`GET /health` 原始响应：

```json
{"protocol": 1, "sessions": 3, "features": ["delta", "chunks"], "capabilities": {"allow_danger_full_access": true, "allow_auto_approval": true, "max_sessions": 4, "queue_depth": 1, "approval_timeout_seconds": 300}}
```

`POST /sessions` 带 `{"sandbox":"danger-full-access","approval":"auto","fixture":"shell/e2e/fixtures/permission-write.json","workspace":"/tmp/fac/ws"}` → `201 {"session_id":"9c926dde06aa444e8538acb1af9cb641","cursor":0}`。

会话日志（`/tmp/fac/sessions/9c926dde06aa444e8538acb1af9cb641.jsonl`）关键行，只摘相关字段：

```json
{"type":"session/start","payload":{"sandbox":"danger-full-access","approval":"auto","workspace":"/tmp/fac/ws","provider":"mock","capabilities":["ask_user","present"]}}
{"type":"turn/start","payload":{"turn_id":"s1","sandbox":"danger-full-access","approval":"auto"}}
{"type":"tool/result","payload":{"step_id":"t1","tool_call_id":"call-1","outcome":"OK","content":"写了 notes.md（6 个字符）"}}
```

同一日志里没有 `approval/request` 或 `approval/response`：`auto` 真的省掉了审批，不只是 UI 文案。

## 3. 默认权限不被改写

带两个 flags 启动后，`POST /sessions` 不带 `sandbox` / `approval`：

```json
{"sandbox": "workspace-write", "approval": "ask", "workspace": "/tmp/fac/ws", "provider": "mock"}
```

## 4. 壳截图

![composer 权限菜单：完全访问可选](full-access-capability-shell-1440x720.png)

截图里权限菜单恰三项（只读 / 工作区可写 / 完全访问），「完全访问」未置灰，且没有「完全访问未开放」原因行；Playwright 断言 `FULL_DISABLED false`、`REASON_NODES 0`。

## 5. 修复后：单缺开关的文案

组件测试与核心函数测试覆盖（见 `shell/tests/components/ComposerPermission.test.tsx`、`shell/tests/core/workspaces.test.ts`）：`allow_danger_full_access=true` + `allow_auto_approval=false` 时，`title` 与行内原因只点名 `--allow-auto-approval`，不提 `--allow-danger-full-access`。
