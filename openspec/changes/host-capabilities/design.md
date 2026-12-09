# host-capabilities：设计

## 1. 形状

`GET /health` 响应增 `capabilities`（顶层既有 `protocol` / `sessions` / `features` 保留不动）：

```json
{ "protocol": 1, "sessions": 0, "features": ["delta", "chunks"],
  "capabilities": {
    "allow_danger_full_access": false,
    "allow_auto_approval": false,
    "max_sessions": 4,
    "queue_depth": 1,
    "approval_timeout_seconds": 300
  } }
```

| 字段 | 来源 | 现值 |
|---|---|---|
| allow_danger_full_access | 启动 flag `--allow-danger-full-access` | false |
| allow_auto_approval | 启动 flag `--allow-auto-approval` | false |
| max_sessions | `MAX_SESSIONS` 常量（`session/host.py:54`） | 4 |
| queue_depth | `submit_message` 隐式深度 1（`session/host.py:519-533`：队列非空即 `SESSION_BUSY`），**无命名常量**（复核 m1） | 1 |
| approval_timeout_seconds | `APPROVAL_TIMEOUT_SECONDS`（float `300.0`，`session/host.py:56`）→ 装配时 `int()` 转整数（复核 M2） | 300 |

## 2. 机制

`_health` 从启动配置与常量装配 capabilities；不读请求参数、不读会话状态、不新增进程内状态。`/health` 现状免 Bearer（`cli/host.py:410` 守卫豁免 `HEALTH_PATH`），本 change **不改鉴权口径**（复核 m8 直述）。

## 3. 语义

- 附加字段：旧客户端忽略 `capabilities` 继续工作；`protocol` 不变 ⇒ 壳 fail-loud 兼容检查不受影响。
- 启动期快照：运行中不可变（与 host defaults 不可变决策一致）；改值须重启。**陈旧缓存处置**：壳启动读一次、**重连必须重读 `/health`**；服务端换配置重启后旧缓存即失效，故事前预判与 4xx 兜底**双实现、双测试**并存。**重读发生的时机与判定归壳侧**（`/health` 请求是无状态的，服务端不追踪客户端缓存），故它不进 seam ⑥ 的服务端判据，由壳的契约/UAT 承担——本 change 的 seam ⑥ 只判「同一进程内多次 `GET /health` 值恒等、重启换配置后值随之改变」这一可观察前提。
- **`approval_timeout_seconds` 的 `0` 语义（OQ18 2026-12-09 裁为可配置）**：`--approval-timeout 0` 表示**无限等待**；此时本字段 SHALL 报 `0`，壳据此把倒计时 UI 切成「无限等待 + 取消入口」，MUST NOT 把 `0` 当「立即超时」渲染。缺省 300 不变。该 flag 与心跳由 `host-approval-timeout` change 落地；本 change 只保证**字段能如实表达 0**（当下常量非 0，但契约与判据不得把 0 当非法值）。
- 只含布尔与整数：无密钥、无 env 值、无 token、无工作区绝对路径。
- **与错误码的边界**：capabilities 只做 declarative 事前可知（UI 事前禁用/标注非法预设、显示队列深度与倒计时取值），**不替代**服务端逐请求强制拒绝（拒绝权威在服务端）：400 `INVALID_ARGUMENT`；429 `TOO_MANY_SESSIONS`；`SESSION_BUSY` 按错误信封为 **409**、仅 `/messages` 消息路径映射 **429**（`cli/host.py:628-630`，复核 m6 拆分）。与 `/health` 既有 `protocol`/`features` 同模式；**不是**服务上下线健康状态，也不把 4xx 重定义为「服务中断」。

### 3.1 成本 / 收益（复核后补记）

- **收益**：① 错误回归「异常」而非「常规试探」，少浪费往返与错误横幅抖动；② 禁用控件带原因＝正确 affordance＋无障碍可读，用户不误归因「服务坏了」；③ 客户端常量单一真源（倒计时/队列深度/上限不再硬编码，OQ18 可配置化时不漂移）；④ 与已接受的 `protocol`/`features` fail-loud 同模式，零新机制；⑤ 安全 posture 不变——事前禁用是便利不是权威，绕过 UI 仍被服务端拒。
- **代价**：① 公开契约面 +1 组字段，以后每加字段都是契约变更（须人裁＋冻结时考虑）；② 启动快照会陈旧（见 §3 处置）；③ 配置披露：向已鉴权客户端暴露开关/上限（无密钥值），v1 单用户无害，多用户须按租户 scope（**deferred**：触发条件＝多用户形态启用（ADR-0059），届时按租户过滤 `max_sessions`/`queue_depth` 等 per-tenant 值，不能报全局常量）；④ 4 条新 seam 判据＋变异种子的测试负担；⑤ 过度暴露的纪律成本（SSE 上限等运维量已排除）。
- 净判断：收益 > 代价且代价可控；不做它的替代方案是「硬编码常量（漂移）」或「错误试探（坏 UX）」，都更差。

## 4. DSH 三层对照（复核 M1 纠锚后；一手 commit `da0d9842537f`）

| 层 | DSH 一手 | mini | 结论 |
|---|---|---|---|
| 形状 | 权限预设目录经 `session.permissions` RPC 投影 `ctx.permissionPresets` → `PermissionOption` DTO（archived feature note 2026-07-23）；picker 在 `ui-permission-presets` | capabilities = 两 allow 布尔 + 三整数上限 | **simplified**（目录可见同向；布尔+上限为 added） |
| 机制 | boot 合成部署默认（`mode=workspace-write`、`approvalPolicy=ask`）+ 会话内 `session.setPermission` 切换 | 启动快照、运行中不可变、不做会话内切换 | **simplified** |
| 语义 | fail-safe `read-only`（sandbox-policy）+ 默认 `ask`；无权限合成→空目录、客户端隐藏控件 | allow 默认 false；旧客户端忽略附加字段继续工作 | **aligned** |
| 暴露面 | 一手无「allow 开关经 health/info 暴露」对照（对照是 RPC 目录，形状不同） | `/health.capabilities` | **deferred/added** |

## 5. 被否备选

- 独立 `/capabilities` 端点：多一条路由与鉴权面，无收益；否。
- capabilities 放进 `GET /sessions` 列表响应：混淆列表语义、每会话重复传输；否。
- 暴露 SSE 连接上限/慢读者阈值：运维量非 UI 决策所需，过度暴露；否（人裁项 2 建议）。

## 6. 与审批等待策略（OQ18）的关系

capabilities 只**报告现值**：若 OQ18 裁为可配置（`--approval-timeout`）或无限挂起，本字段随之报告配置值（无限挂起的表示法——`0` 或 `null`——须随 OQ18 另裁，不在本 change 定）。SSE 心跳属**传输层保活**（空闲连接被反代/NAT 掐断的问题），与 capabilities 和审批寿命均无关；推荐部署已设 `proxy_read_timeout 1h`，v1 有界等待基本不需心跳，无限挂起才必需（见 PRD OQ18 注记）。