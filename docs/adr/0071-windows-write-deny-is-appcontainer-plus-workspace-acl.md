---
status: accepted
---

# Windows 的写拒绝后端用 AppContainer + 工作区 ACL

Windows 上 `--os-write-deny` 的等价机制是 AppContainer：`confine()` 返回本模块启动器的 argv，启动器用 `CreateAppContainerProfile` 取包 SID、用 `icacls` 给工作区与容器临时目录补一条带继承的包 SID 修改 ACE、把这两个目录的强制完整性标签降到 Low，再用带 `PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES` 的 `STARTUPINFOEX` 调 `CreateProcessW` 起 `cmd.exe /c <command>`——照 Microsoft Learn「Launch an AppContainer」一节，`CreateProcess` 自己由该属性派生 AppContainer 令牌，因此**不单独调 `CreateRestrictedToken`**：AppContainer 的访问判定是双主体（用户/组 SID 与包 SID 的**交集**）且恒为 Low IL，包 SID 这一层就是「受限」的实际来源，deny-only SID 只能删掉既有 ACE，建立不了「必须给包 SID 显式授权」的边界。

Considered options：`CreateRestrictedToken` 的 deny-only 或受限 SID 列表——否，它约束的是既有 ACE 的匹配，工作区里凡用户能写的位置照样可写，挡不住用户目录；LPAC——否，LPAC 要额外能力才碰得到注册表与 COM，`cmd.exe` 跑不起来，MVP 不需要多这一层；Windows 继续返回 `UnavailableWriteDeny`——否，用户已裁决做 S4 A；用 `SetNamedSecurityInfoW` 走 ctypes 改 DACL ——否，结构体对齐与继承传播都要自己写，`icacls` 可读、可复现、失败信息直接可贴进判据。

Consequences：工作区被降到 Low IL 后，本机**其它** Low IL 进程（浏览器渲染进程等）也获得了对该工作区的写权限——这是本案的已知代价，收紧它要把会话改成「沙箱内一份可写副本」，留待后续 change；每条命令首次会做一次递归 ACL（之后按包 SID 是否已在 DACL 里跳过），大仓库第一次有可感延迟；子进程是 `cmd.exe` 而非 POSIX shell（ADR-0009）；子进程的 `TMP` / `TEMP` 指向容器 profile 下的 `AC\Temp`，不是用户的 `%TEMP%`；平台或版本不满足（低于 Windows 8）一律 `SANDBOX_UNAVAILABLE`，不回退到未受限执行。**网络与读两侧在 Windows 上是另一个形状**：`_SecurityCapabilities` 的 `CapabilityCount` 为 0（不给 `internetClient`），所以容器默认就没有出站网络——不需要像 macOS / Linux 那样再加一条 deny（ADR-0070），但这也意味着**没有 opt-in**：`write_deny_provider_for` 只把 `allow_network` 传给 darwin / linux 后端，`WindowsAppContainerWriteDeny()` 不收这个参数、CLI 也没有联网开关，Windows 上要联网只能改后端；**读隔离（ADR-0069 的 `SENSITIVE_HOME_PATHS`）在 Windows 上未做**，AppContainer 这一层只挡写，家目录里的 `~/.ssh` 等对 `bash` 仍可读——两处不对称是已知缺口，补它要么给包 SID 加 `internetClient`（先有 opt-in），要么在 AppContainer 侧收 DACL，另立 change。
