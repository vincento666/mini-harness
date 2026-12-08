# UAT：host-tool-gating

**状态**：骨架（propose 阶段）。执行与判决由**未参与实现的独立代理**完成；涉及审批与围栏的场次
属于安全面，按 devops-loop §0.4 先问人「继续代跑还是人来跑」，人确认前不得记为通过。

**环境**：macOS；每场独立 `MINIHNS_HOME`、`--workspace` 与 session 目录。真实端点用
`qwen/qwen3.8-27b`（`~/.config/minihns/openrouter.env`，不打印密钥）。

## 场次

### S1 run：headless 工具面不含宿主工具

- 操作：`minihns run -p "读 README.md 并在 notes.md 写一句摘要"`。
- 观察：`session/start.payload.tools` 不含 `present` / `ask_user`；`payload.capabilities == []`；
  `model/request.tools` 同样不含；读与写正常完成。

### S2 chat：保留宿主工具且问人可用

- 操作：tty 里起 `minihns chat`，让模型调用 `ask_user` 问一个问题。
- 观察：`session/start.payload.tools` 含 `present` 与 `ask_user`；
  `payload.capabilities == ["ask_user", "present"]`；`question/asked` / `question/answered` 成对。

### S3 host：会话能力声明可审计

- 操作：起 host 服务，`POST /sessions`，再问一轮。
- 观察：`session/start.payload.capabilities` 为两项；工具面含两项；`present` 成功时
  `present/artifact` 出现在 SSE 事件流里。

### S4 subagent：子会话不继承父的壳能力

- 操作：host（或 chat）会话里让模型派一个子代理。
- 观察：子会话 `session/start.payload` 的 `entry="subagent"`、`capabilities == []`、`tools`
  不含 `present` / `ask_user`；父会话不受影响。

### S5 白名单与能力裁剪交叉

- 操作：配置 `tools = ["read", "present"]`，以 `run` 入口启动。
- 观察：会话正常开始（不报 `UNKNOWN_TOOL_NAME`）；`payload.tools` 只有 `read`；
  `present` 不可见。

### S6 审批默认值未被改动（安全回归）

- 操作：非 tty 下 `run` 一次需要写的任务，`approval=ask`（默认），不加 `--yes`。
- 观察：`approval/request` → `UNAVAILABLE` → `tool/result` 为 `DENIED_BY_APPROVAL`，
  文件未变；CLI 退出码按既有表。**不得出现默认批准。**

## 观察表

| 场次 | 预期 | 实际 | 判决 | 备注 |
|---|---|---|---|---|
| S1 | headless 无宿主工具 | | | |
| S2 | chat 保留且可问人 | | | |
| S3 | host 能力可审计 | | | |
| S4 | 子会话不继承 | | | |
| S5 | 白名单被裁剪不报错 | | | |
| S6 | 审批仍默认拒绝 | | | |

## 执行记录

（由独立执行代理填写：日期、会话 id、命令、关键事件摘录。）
