# s4-windows-acl：proposal

> 用户选 S4 A：Windows 的 `--os-write-deny` 不再停在 `UnavailableWriteDeny`，而是有真实的
> AppContainer 后端。本 change 只交**后端 + 判据 + 接线说明**；`write_deny.py` 正在被 S3 改，
> 为了不撞车，路由那两行由 S3 合入后的集成任务改（见 `tasks.md` 5.1 与接线说明）。

## Why

- **Windows 现在等于没有 OS 写拒绝**：`write_deny_provider_for("win32")` 返回 `UnavailableWriteDeny`，`--os-write-deny` 在 Windows 上一开就 `SANDBOX_UNAVAILABLE` 退出（fail closed 是对的，但能力缺口一直在）。
- **argv 契约在 Windows 上不够用**：`confine()` 只能回一条 argv，而 AppContainer 要把 `PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES` 塞进 `STARTUPINFOEX`——不是命令行能表达的。缺的是「同一模块的启动器」这一层，不是新的缝。
- **写冲突是硬约束**：S3 正在改 `src/mini_harness/tools/write_deny.py`；本 change 的新后端落在 `write_deny_windows.py`，测试落在 `tests/test_write_deny_windows.py`，路由留给人接。

## What Changes

- **新后端 `tools/write_deny_windows.py`**，与 `WriteDenyProvider` 同形：
  - `probe()`：平台/版本闸（非 Windows、低于 8 一律 `SandboxUnavailable`）+ 跑一次**真实的**受限包装（`cmd.exe /c exit /b 0`），不是「找了什么就当可用」。
  - `confine(command, workspace)`：只做规划，返回 `[python, "-m", "mini_harness.tools.write_deny_windows", "--workspace", <realpath>, "--", <command>]`。
  - 启动器主体：`CreateAppContainerProfile`（已存在则 `DeriveAppContainerSidFromAppContainerName`）→ `icacls` 给工作区与 `%LOCALAPPDATA%\Packages\<moniker>\AC\Temp` 补包 SID 的继承 ACE 并把完整性标签降到 Low → `TMP`/`TEMP` 指向容器临时目录 → `STARTUPINFOEX` + `SECURITY_CAPABILITIES` 的 `CreateProcessW` 起 `cmd.exe /c`，退出码原样透传，起不来一律 `125`。
  - 环境变量不显式传：启动器自己是被 `CommandRunner` 用清理过的 `env` 起起来的（ADR-0068），`CreateProcessW` 的 `lpEnvironment=NULL` 继承的就是那份。
- **判据**（`tests/test_write_deny_windows.py`）：Linux 跑规划层（argv 形状、ACL/完整性清单、版本与平台 fail closed、启动器非零退出），Windows 跑两条真行为（探针成功；工作区内写成功 + 工作区外被拒）。
- **文档账**：ADR-0071（AppContainer 取代受限令牌、工作区降 Low IL 的代价）、本 change、接线说明（`docs/s4-windows-acl-wiring.md`）。

## 明确不做

- **不改 `write_deny.py`**（S3 正在改）、**不改 `cli/host.py` / `session/assembly.py` / `command_runner.py`**、不碰 `main` 与 `shell/`：路由与探针调用点在既有代码里已经就绪，接线只需两行。
- **不做 LPAC**：要额外能力才碰得到注册表与 COM，`cmd.exe` 跑不起来；MVP 不需要。
- **不运行时会话级重建工作区副本**：工作区原地降 Low IL 的代价写进 ADR-0071，收紧留后续 change。
- **不做网络/设备/凭据隔离的验收**：AppContainer 顺带给了这些，但本 change 的判据只覆盖「写」。
- **不动 POSIX 两个后端**：macOS Seatbelt 与 Linux bwrap 的判据与语义不变。

## DSH 对齐

DSH 没有 Windows 写拒绝后端（一手：本仓库 `docs/dsh-reference/` 无对应章节，这是 `inferred`——没有可引用的实现）。本 change 的机制按 **Microsoft Learn 一手文档**对齐，而不是按 DSH：

- **aligned**：只包装 `bash` 子进程、命令的工作目录/超时/输出/退出码语义不变；探针跑一次真实受限包装；平台不满足 fail closed。
- **simplified**：用 `icacls` 代替 `SetNamedSecurityInfoW`；用 AppContainer 的 Low IL + 包 SID 双主体代替 `CreateRestrictedToken` 的 deny-only SID；子进程是 `cmd.exe`（ADR-0009）。
- **deferred**：LPAC、会话级工作区副本、ACL 变更的增量传播（现在首次全量、之后靠 SID 存在性跳过）。
