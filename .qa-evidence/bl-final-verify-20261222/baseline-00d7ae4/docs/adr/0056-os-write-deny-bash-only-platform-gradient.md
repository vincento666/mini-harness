---
status: accepted
---

# OS 写拒绝只覆盖 bash，按平台梯度交付且默认关闭

`--os-write-deny` 只包装 `bash` 子进程（`write` / `edit` 仍走路径判定），默认关，`workspace-write` 生效、`danger-full-access` 绕过；macOS 用已弃用但仍随系统提供的 `sandbox-exec` Seatbelt，Linux 要求部署安装 `bwrap` 才能开启，Windows 明确不可用。启动期探针失败退出 2 且不建日志，运行期包装在启动子进程之前报不可用塌成 `DENIED_BY_FENCE` + `SANDBOX_UNAVAILABLE`，绝不静默回退到未受限执行。代价：未装 `bwrap` 的 Linux 与 Windows 无法开启远程/写拒绝；不解析拒绝方言，包装器自身故障会终止整轮；macOS 依赖私有策略引擎，它一旦被移除就 fail closed。
