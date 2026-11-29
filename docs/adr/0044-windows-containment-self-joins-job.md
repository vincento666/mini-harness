---
status: accepted
---

# Windows 硬杀收容用「宿主自入 job」，不照 DSH 的 runner 方案

Windows 上的硬杀收容由「宿主自己加入一个 `KILL_ON_JOB_CLOSE` 的 job object」实现，子进程靠继承获得成员身份，不采用 DSH master 的「私有 runner 拥有 job、target 以 suspended 状态创建后再 assign」。DSH 的形状是一手可查的：`packages/subprocess/win32-process/src/process.ts` 的 `createKillOnCloseJob`（`CreateJobObjectW` + `SetInformationJobObject` 写 `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`）与 `spawnCurrentTokenJobProcess`（`CREATE_SUSPENDED` → `AssignProcessToJobObject` → `ResumeThread`），runner 再经 IPC 把 direct result 与 Job 空判定交回父进程；mini 没有常驻 runner 层，自建 `CreateProcessW` 还要绕开 asyncio 的 spawn 路径。

Considered options：照 DSH 写 runner + IPC——否，等于在 Python 里重建一套 Node 式 runner 与句柄协议，超出 M15a 的「便宜」定位；完全不做 job——否，roadmap 的「host 被硬杀时子进程不残留」在 Windows 上就不成立。

**人裁（2026-11-29）**：本轮写 job，接受「假 API 单测 + 真机留 UAT」的验证边界。

Consequences：安装依赖外层 job 允许嵌套，失败只能 fail-open（stderr 告警一次，`bash` 继续可用）；整个宿主共用一个 job，无法按命令单独终止，正常退出时由最后一个句柄关闭兜底收后代；没有 suspended 创建那一步，但成员身份在 spawn 前已由继承决定，不存在 DSH 要防的 assign 窗口。
