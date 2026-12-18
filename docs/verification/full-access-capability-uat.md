# full-access-capability：UAT 场次与观察表（骨架）

**性质**：ADR-0025 / ADR-0050 的第三半验收。执行者与判决者都 MUST 不是实现者；本文件在 propose 时立骨架，apply 后由独立代理填观察表。**观察表没填完不得归档、不得合入 main。**

**环境**：真实 `minihns host`（与 `scripts/portable/start.sh` 相同的权限 flags，loopback）+ `minihns web` 托管本 change 构建出的 `shell/dist`；浏览器视口 1440×720。mock fixture 可用 `shell/e2e/fixtures/permission-write.json`。

## 场 0：启动并读能力位

```bash
export MINIHNS_HOST_TOKEN="uat-full-access-$(printf 'x%.0s' {1..32})"
uv run minihns host --http --port 19560 \
  --allow-danger-full-access --allow-auto-approval \
  --fixture shell/e2e/fixtures/permission-write.json \
  --workspace /tmp/fac-uat/ws --session-dir /tmp/fac-uat/sessions
```

**期望**：`GET /health` 的 `capabilities.allow_danger_full_access` 与 `allow_auto_approval` 均为 `true`。

## 场 1：能力位开 → 可选

打开会话，点 composer 权限 chip。
**期望**：「完全访问」不置灰；点击后出现风险确认浮窗；确认后请求体是 `{"sandbox":"danger-full-access","approval":"auto"}`。

## 场 2：能力位关 → 文案准确

换一个不带 `--allow-danger-full-access` 的 host，只带 `--allow-auto-approval`。
**期望**：「完全访问」置灰；`title` 与行内原因点名 `--allow-danger-full-access`，不提 `--allow-auto-approval`。

## 场 3：新建分组回落

把某分组的默认预设设为「完全访问」，在能力位未双开的 host 下点该组「＋」。
**期望**：请求体回落 `workspace-write` + `ask`，组头角标 `title` 点名缺的开关。

## 观察表

| 场 | 执行者 | 判决 | 证据（截图 / payload 路径） | 备注 |
|---|---|---|---|---|
| 0 |  |  |  |  |
| 1 |  |  |  |  |
| 2 |  |  |  |  |
| 3 |  |  |  |  |
