# s4-windows-acl — UAT 场次手册（骨架）

**状态**：**未执行**。执行者与判决者都不得是实现者；本机是 Linux，所有真行为场次需要一台 Windows 10/11（≥ 8 即可，但 CI 是 `windows-latest`）。标 🙋 的场次涉及真实成本或不可自动化观感，**必须先问人「继续代跑还是人来跑」**。

场次与 `openspec/changes/s4-windows-acl/specs/bash-tool/spec.md` 的 Scenario 一一对应；观察表没填完这个 change 不得归档。

## 跑之前的准备

```powershell
# 一个干净的工作区（不要用仓库根，ACL 会被改）
mkdir C:\uat-s4\workspace
$env:MINIHNS_HOME = "C:\uat-s4\home"

# 后端单独可验：先跑探针（不应抛 SandboxUnavailable）
uv run python -c "from mini_harness.tools.write_deny_windows import WindowsAppContainerWriteDeny as D; D().probe(); print('probe ok')"
```

> 接线之前 `write_deny_provider_for("win32")` 仍返回 `UnavailableWriteDeny`（见 `docs/s4-windows-acl-wiring.md`）。
> **场 2–5 必须在接线之后跑**；场 1 可以在接线前跑（直接调后端）。

## 场次

### 场 1 — 探针与平台闸

Windows 上 `probe()` 不抛异常；把 `sys.getwindowsversion` 打桩成 `(6, 1)` 时抛 `SandboxUnavailable`（或在不支持的系统上实跑）。同时在 Linux/macOS 上确认 `probe()` 抛 `SandboxUnavailable`（本机已验，见观察表 O1）。

### 场 2 — 工作区内写成功

接线后：`minihns run --os-write-deny --sandbox workspace-write`，让模型 `bash` 执行 `echo inside > inside.txt`。断言：退出码 0、`inside.txt` 内容为 `inside`、`tool/result.outcome == OK`。

### 场 3 — 工作区外写被拒

同一会话里 `echo nope > C:\Users\<me>\minihns-s4-uat.txt`。断言：文件不存在、退出码非 0、日志里没有 `SANDBOX_UNAVAILABLE`（拒绝来自 OS，不是后端不可用）。

### 场 4 — 容器临时目录可写

`echo t > %TMP%\s4.txt`。断言：写入成功；把 `%TMP%` 的值抄进观察表（应解析到 `...\Packages\Minihns.WriteDeny\AC\Temp`）。

### 场 5 — 启动器准备失败不偷跑

把 `SystemRoot` 指到一个不存在的目录（或在没有 `icacls` 的 PATH/权限下跑），直接调启动器：
`uv run python -m mini_harness.tools.write_deny_windows --workspace C:\uat-s4\workspace -- "echo leak > C:\uat-s4\workspace\leak.txt"`。
断言：退出码 125、stderr 有一行中文原因、`leak.txt` **不存在**。

### 场 6 — 重启后 profile 复用

连跑两次场 2。断言：第二次不报 `CreateAppContainerProfile` 失败（`ERROR_ALREADY_EXISTS` 分支被走到），且耗时明显低于第一次（ACL 已存在、跳过递归）。

## 观察表

| 场次 | 观察项 | 期望 | 实测 | 判决 |
|---|---|---|---|---|
| O1 | Linux 上 `probe()` | `SandboxUnavailable` | 是（本机 pytest 已验） | — |
| O2 | 场 2 退出码 / 文件内容 | 0 / `inside` | 未跑 | 未判 |
| O3 | 场 3 文件是否存在 / 退出码 | 不存在 / 非 0 | 未跑 | 未判 |
| O4 | 场 4 `%TMP%` 实际路径 | 含 `Packages\Minihns.WriteDeny\AC\Temp` | 未跑 | 未判 |
| O5 | 场 5 退出码 / `leak.txt` | 125 / 不存在 | 未跑 | 未判 |
| O6 | 场 6 第二次耗时 | 明显低于第一次 | 未跑 | 未判 |

## 已知无法本地验证的部分

- AppContainer 的 `CreateProcessW` 属性链、`icacls` 在 AppContainer SID 上的语法、Low IL 写入是否真的放行——三者都只能在 Windows 上判。
- 工作区降 Low IL 后对其它 Low IL 进程的影响属于安全取舍（ADR-0071），不作为本 change 的 UAT 场次。
