# s4-windows-acl：design

## 1. seam 与边界

- **缝不变**：仍是 seam ②（工具注册与管线）与 seam ⑥（CLI 黑盒）。本 change 不新增缝。
- **契约不变**：`WriteDenyProvider` 只有 `probe()` 与 `confine()` 两个方法；`CommandRunner` 只认
  `ConfinedCommand.argv` 交给 `create_subprocess_exec`。Windows 的差异全部收在 argv 里面——
  **启动器就是那条 argv 的第一段**，编排进程不碰 Windows API。
- **为什么不是两条 argv**：AppContainer 要靠 `STARTUPINFOEX.lpAttributeList` 里的
  `PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES` 生效，`create_subprocess_exec` 表达不了；
  改 `CommandRunner` 会动到 POSIX 两个后端共用的那条路径（S3 与既有判据都在看它），代价大于收益。

## 2. 形状（数据与接口）

```
confine(command, workspace) ->
    [python, "-m", "mini_harness.tools.write_deny_windows",
     "--workspace", realpath(workspace), "--", command]
```

启动器（普通权限进程，`cwd` 已是工作区）：

1. `CreateAppContainerProfile("Minihns.WriteDeny", …)`；`HRESULT_FROM_WIN32(ERROR_ALREADY_EXISTS)`
   时改调 `DeriveAppContainerSidFromAppContainerName`（profile 是机器级持久对象，只建一次）。
2. `ConvertSidToStringSidW` → `S-1-15-2-…`。
3. 对「工作区根」与「容器临时目录」各做一次：
   - `icacls <dir> /grant *<SID>:(OI)(CI)(M) /T /Q`；`icacls <dir> /setintegritylevel (OI)(CI)L /T /Q`；
   - 先跑 `icacls <dir>` 看包 SID 在不在，在就整段跳过（不然每条命令都递归一遍）。
4. `TMP` / `TEMP` 指到 `<LOCALAPPDATA>\Packages\Minihns.WriteDeny\AC\Temp`（只放宽这一个目录）。
5. `CreateProcessW(None, "\"<comspec>\" /c <command>", …, bInheritHandles=TRUE,
   EXTENDED_STARTUPINFO_PRESENT, env=NULL, cwd=workspace, &si, &pi)`；`si.StartupInfo.dwFlags =
   STARTF_USESTDHANDLES`，三个标准句柄取自启动器自己（就是 `CommandRunner` 建的管道）。
6. `WaitForSingleObject(INFINITE)` → `GetExitCodeProcess` → 原样返回退出码。
7. 任何一步失败：stderr 一行中文原因 + 退出码 `125`（`LAUNCH_FAILURE_EXIT`），**不让子进程照常跑**。

## 3. 机制（谁在何时做什么）

| 时机 | 谁 | 做什么 | 失败形状 |
|---|---|---|---|
| 启动期（bind 之前 / 建日志之前） | `host_main` / `assemble` 既有的 `probe()` 调用点 | 平台闸 + 版本闸 + 跑一次真实受限包装 | `SandboxUnavailable` → `SANDBOX_UNAVAILABLE` |
| 每条 `bash`（`workspace-write` + 开关） | `CommandRunner.run` 既有的 `provider.confine()` 分支 | 拿到启动器 argv 并 exec | 启动器非零 → 该次命令的退出码非零 |
| 启动器内 | 本模块 | 建/复用 profile、补 ACL 与完整性标签、起 AppContainer 子进程 | 125 + stderr |

没有新增事件类型、没有新增日志字段：开关值早在 `session/start.payload.os_write_deny` 里（既有判据）。

## 4. 语义（默认值、边界、错误）

- **可写位置**：会话工作区根（realpath）与容器临时目录。用户的 `%TEMP%` **不在**清单内——
  与 POSIX 后端「系统临时目录可写」的语义等价物是容器临时目录，因为它对 `bash` 就是 `%TMP%`。
- **工作区外**：DACL 上没有包 SID → 双主体判定的交集为空 → 拒绝；不依赖「有没有写标志位」。
- **完整性**：AppContainer 恒为 Low IL，写 Medium 对象会被 no-write-up 拒；所以两个目录都要
  `/setintegritylevel (OI)(CI)L`，否则「工作区内写成功」这条判据必红。
- **平台/版本**：非 Windows → `SandboxUnavailable`；`sys.getwindowsversion() < (6, 2)` →
  `SandboxUnavailable`。没有「尽力而为」的分支。
- **退出码**：子进程退出码原样透传；启动器自己的失败是 125（与 `bash` 的 `127/126` 约定不冲突，
  也不会和「命令自己返回 125」混淆——那种情况下 stderr 不会有启动器前缀）。

## 5. 测试策略

- **Linux 门禁跑规划层**（不碰 Windows API）：`confine` 的 argv 逐段相等、`icacls` 两条清单的
  参数、`acl_lists_sid` 的大小写、moniker 的字符集与长度、版本闸、平台闸、启动器用
  `-m` 跑起来在非 Windows 上退出码 125 且 stderr 有原因、`main()` 返回 125。
- **Windows 门禁（windows-latest）跑真行为**：`probe()` 成功；`Win32CommandRunner` +
  真 provider 在 `tmp_path` 写 `inside.txt` 成功；写 `%USERPROFILE%\minihns-s4-<pid>.txt` 被拒且文件不存在。
- **不 mock Windows API**：mock 掉的 AppContainer 等于没验；规划层与真行为分开，各自用能跑到的那一端。
- **覆盖率**：Windows 专属块标 `# pragma: no cover`（与 `process_containment` / `command_runner`
  的既有做法一致），POSIX 门禁机上的度量因此不把不可达行算进分母。

## 6. 接线说明（等 S3 合入后由集成任务做）

见 `docs/s4-windows-acl-wiring.md`：`write_deny.py` 的 `write_deny_provider_for` 加一个
**函数内** import 的 `win32` 分支（模块级 import 会成环：`write_deny → write_deny_windows →
write_deny`），并把 `tests/test_write_deny.py::test_platform_selection_fails_closed_outside_macos_and_linux`
里 `win32 → UnavailableWriteDeny` 的断言改成新后端。`UnavailableWriteDeny` 的 docstring 里
「（Windows）」那句要一并改口。
