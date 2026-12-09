# host-capabilities：设计

## 1. 形状

`GET /health` 响应增 `capabilities`：

```json
{ "protocol": 1, "features": ["delta", "chunks"],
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
| max_sessions | `MAX_SESSIONS` 常量 | 4 |
| queue_depth | 队列深度常量（submit_message 语义） | 1 |
| approval_timeout_seconds | `APPROVAL_TIMEOUT_SECONDS` | 300 |

## 2. 机制

`_health` 从启动配置与常量装配 capabilities；不读请求参数、不读会话状态、不新增进程内状态。响应仍免 Bearer？——**否**：`/health` 现状鉴权口径保持不变（本 change 不改鉴权）。

## 3. 语义

- 附加字段：旧客户端忽略 `capabilities` 继续工作；`protocol` 不变 ⇒ 壳 fail-loud 兼容检查不受影响。
- 启动期快照：运行中不可变（与 host defaults 不可变决策一致）；改值须重启。
- 只含布尔与整数：无密钥、无 env 值、无路径。
- **与错误码的边界**：400 `INVALID_ARGUMENT` / 429 `TOO_MANY_SESSIONS`/`SESSION_BUSY` 仍是服务端逐请求强制拒绝（拒绝权威在服务端），capabilities **不替代**它们；它只做 declarative 事前可知（UI 事前禁用/标注非法预设、显示队列深度与倒计时取值），与 `/health` 既有 `protocol`/`features` 同模式；**不是**服务上下线健康状态，也不把 4xx 重定义为「服务中断」。

## 4. DSH 三层对照

| 层 | DSH 一手 | mini | 结论 |
|---|---|---|---|
| 形状 | 预设表客户端可见（芯片/预设提交） | capabilities 暴露允许预设+上限 | aligned（双轴映射） |
| 机制 | 桌面同进程可信、无暴露面需求 | 远程单用户需事前可知 | deferred（无对照） |
| 语义 | 预设即时提交 /permission | 会话级不可变、新建时选定 | added（mini 自有） |

## 5. 被否备选

- 独立 `/capabilities` 端点：多一条路由与鉴权面，无收益；否。
- capabilities 放进 `GET /sessions` 列表响应：混淆列表语义、每会话重复传输；否。
- 暴露 SSE 连接上限/慢读者阈值：运维量非 UI 决策所需，过度暴露；否（人裁项 2 建议）。