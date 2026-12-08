# Tasks

## 1. 实现

- [ ] 1.1 `--os-write-deny` 进三个入口与 `session/start`（seam ⑥）：先写判据——默认 `false`、开启 `true`、非法平台启动退出 2 且无日志；再实现 flag 透传与载荷字段
- [ ] 1.2 `WriteDenyProvider` 协议与 runner 包装点（seam ②）：先写 fake provider 判据——`workspace-write` 走包装、`danger-full-access` 不走、关闭不走、argv 含工作区/临时目录/`/dev/null`、文件工具（`write` 工作区外）仍走 `OUTSIDE_WORKSPACE` 且不碰这层；再实现
- [ ] 1.3 `SandboxUnavailable` 的启动期与运行期语义（seam ②）：先写判据——探针失败不建日志、provider/runner 在执行命令前失败是 `DENIED_BY_FENCE` + `SANDBOX_UNAVAILABLE`；再实现，复用 M10 的 dispatch 映射
- [ ] 1.4 macOS Seatbelt provider 与真实执行（seam ⑥）：先写判据——工作区内写成功、工作区外写失败、临时目录写成功、符号链接不扩大边界；再实现 `sandbox-exec` 包装与探针
- [ ] 1.5 Linux bwrap provider（seam ⑥）：先写判据——有 `bwrap` 时工作区内写成功、工作区外失败、`--unshare-pid` 生效；无 `bwrap` 时 `SANDBOX_UNAVAILABLE`；测试按平台/命令存在性跳过；再实现
- [ ] 1.6 Windows 明确不可用（seam ②，用平台桩，不需要真 Windows）：先写判据——`--os-write-deny` 启动退出 2、stderr 含 `SANDBOX_UNAVAILABLE`、不建日志；再实现 fail-closed 分支
- [ ] 1.7 写 ADR 并更新 `docs/reference/host-security-threat-model.md` 的层 4 状态（若人裁接受平台梯度）
- [ ] 1.8 apply 前填好 `openspec/changes/m15b-write-deny/verification-contract.md` 的日期、行为与判据（§0.3）
- [ ] 1.9 apply 时同步 `session` 主规格的「替换 CommandRunner」Scenario：runner 入参从 `(command, 工作区根, timeout)` 扩为附带 `sandbox` / `os_write_deny`

## 2. 收尾

- [ ] 2.1 真实端点验收：macOS 上真 `sandbox-exec` 跑工作区内/外写各一次，再用真实模型（`qwen/qwen4-35b-a3b`）在一次会话里触发一次被拒写；记录到 `docs/verification/m15b-write-deny-real-endpoint.md`
- [ ] 2.2 UAT 验收（独立代理跑与独立判决，非实现者；**本件是权限与安全面，先问人「代跑还是人跑」**；场次手册 `docs/verification/m15b-write-deny-uat.md`）
- [ ] 2.3 变异测试一轮（记录 `docs/verification/m15b-write-deny-mutation.md`；至少覆盖：可写根清单、`danger-full-access` 绕过、探针 fail-closed、符号链接规范化）
- [ ] 2.4 Learning Gate（`docs/lessons.md` 收件箱或 `NO-PROMOTION`）
