# UAT：m15b-write-deny

**状态**：骨架（propose 阶段）。实现完成后再填「执行记录」与「判决」。本件触碰权限与安全面，按 ADR-0050 先问人：**继续由独立代理代跑，还是人来跑**；人未确认前不得把任何场次记为通过。

**环境**：macOS（Seatbelt）。Linux/Windows 的场次只在对应后端可用时跑；不可用时按预期 fail-closed。**无后端平台的模拟**：用测试桩把平台判定伪装成 `win32`（或真在 Windows 上跑），不要只删 `PATH`——那只模拟 `bwrap` 缺失。

## 场次

### S1 默认关闭不改变行为

- 前置：不传 `--os-write-deny`，`--sandbox workspace-write --yes`。
- 操作：模型跑 `bash` 写工作区外的临时文件。
- 观察：文件被创建；`session/start.os_write_deny` 为 `false`；结果与改动前一致。

### S2 开启后工作区内写成功

- 前置：`--os-write-deny --sandbox workspace-write --yes`。
- 操作：模型跑 `bash` 在工作区内创建文件并读取。
- 观察：文件存在；退出码 0；没有 `error/fence`。

### S3 工作区外写被拒

- 前置：同 S2。
- 操作：模型跑 `bash` 写工作区外路径（例如 `$HOME/minihns-uat-outside.txt`）。
- 观察：文件没有被创建；`bash` 结果里的退出码非 0、stderr 含 OS 拒绝字样；会话继续（不是 harness 崩溃）。

### S4 符号链接不扩大边界

- 前置：同 S2；工作区内有指向工作区外的符号链接。
- 操作：模型经该链接写文件。
- 观察：目标文件没有被创建。

### S5 最高档位绕过

- 前置：`--os-write-deny --sandbox danger-full-access --yes`。
- 操作：模型写工作区外路径。
- 观察：文件被创建；`session/start.os_write_deny` 为 `true`（这是开关请求值，不代表该档位实际套了 OS 层），命令没有经过写拒绝。

### S6 后端不可用时 fail closed

- 前置：模拟无后端平台（或在 Windows 上跑）。
- 操作：`minihns run --os-write-deny -p "x"`。
- 观察：退出码 2；stderr 含 `SANDBOX_UNAVAILABLE`；没有会话日志。

### S7 真实命令不被误伤

- 前置：同 S2。
- 操作：模型在一个工作区内的项目里跑一次 `pwd`、一次 `echo`、一次只读的 `git status`。
- 观察：三条命令都正常返回；没有因为可写根过窄而失败（若失败，记录哪类缓存/临时路径需要补）。

### S8 read-only 与新层的关系

- 前置：`--os-write-deny --sandbox read-only`。
- 操作：请求一次 `bash`。
- 观察：既有围栏以 `SANDBOX_DENIES_WRITE` 拒绝，命令没有启动；不出现 `SANDBOX_UNAVAILABLE`。

### S9 协议设备

- 前置：同 S2。
- 操作：`bash` 把输出重定向到 `/dev/null`。
- 观察：命令正常结束，退出码 0；没有被写拒绝层误伤。

### S10 Linux 条件场次

- 前置：在提供 `bwrap` 的 Linux 上（没有则跳过并记录）。
- 操作：重复 S2 与 S3。
- 观察：工作区内成功、工作区外拒绝；没有 `bwrap` 时启动以 `SANDBOX_UNAVAILABLE` 失败。

### S11 无后端平台 + 最高档位

- 前置：模拟无后端平台。
- 操作：`--os-write-deny --sandbox danger-full-access` 启动。
- 观察：退出码 2、stderr 含 `SANDBOX_UNAVAILABLE`、不建日志（探测与档位无关）。

### S12 host 绑定前探针

- 前置：`minihns host --http --os-write-deny`，模拟探针失败。
- 操作：启动。
- 观察：退出码 2；端口没有被绑定；没有会话日志。

### S13 文件工具不吃这层

- 前置：同 S2。
- 操作：模型用 `write` 在工作区外写文件。
- 观察：既有 `OUTSIDE_WORKSPACE` 围栏拒绝；不出现 `SANDBOX_UNAVAILABLE`；OS 层没有被调用。

## 观察表

| 场次 | 预期 | 实际 | 判决 | 备注 |
|---|---|---|---|---|
| S1 | 行为不变 | | | |
| S2 | 工作区内成功 | | | |
| S3 | 工作区外被拒 | | | |
| S4 | 链接不扩边界 | | | |
| S5 | 最高档位绕过 | | | |
| S6 | fail closed | | | |
| S7 | 真实命令不误伤 | | | |
| S8 | read-only 不进新层 | | | |
| S9 | `/dev/null` 可写 | | | |
| S10 | Linux 条件场次 | | | |
| S11 | 无后端 + 最高档位 | | | |
| S12 | host 绑定前探针 | | | |
| S13 | 文件工具不吃这层 | | | |
