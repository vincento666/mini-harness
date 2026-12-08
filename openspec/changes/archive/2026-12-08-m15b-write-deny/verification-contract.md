# 验证契约

**日期**：2026-12-08。人审已过（proposal 的「已裁」），apply 完成后据此验收。

## 目标

显式开启 `--os-write-deny` 时，`workspace-write` 下的 `bash` 子进程只能写工作区、系统临时目录与 `/dev/null`；后端不可用时启动即拒绝，运行期绝不静默回退。

## 可观察行为

1. 默认关闭时行为不变，`session/start.os_write_deny` 为 `false`；开启时为 `true`（seam ①/⑥）。
2. `workspace-write` + 开启：工作区内写得进去、工作区外被 OS 拒；临时目录可写；符号链接不扩大边界；`danger-full-access` 绕过（seam ⑥，macOS Seatbelt）。
3. 后端不可用（Windows、无 `bwrap` 的 Linux、探针失败）时启动退出 2、stderr 含 `SANDBOX_UNAVAILABLE`、不建日志；运行期包装不可用塌成 `DENIED_BY_FENCE` + `SANDBOX_UNAVAILABLE` 且命令未执行（seam ②/⑥）。
4. 文件工具不吃这层：`write` 工作区外仍是 `OUTSIDE_WORKSPACE`（seam ③）。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：`tests/test_cli_run.py` 的 argument table 含 `--os-write-deny`；`tests/test_cli_os_write_deny.py` 断言默认 `false`；`tests/test_write_deny.py` 断言 `true` 落盘 |
| 2 | seam ⑥：`tests/test_write_deny.py` 真跑 `sandbox-exec`：内成功、外非零且文件不存在、临时目录成功、经工作区符号链接写外部被拒；`tests/test_cli_os_write_deny.py` 断 CLI 两档位 |
| 3 | seam ②：`test_a_failed_probe_rejects_startup_before_the_log`、`test_a_failing_confine_is_denied_by_fence`、`test_host_probes_before_binding`、`test_platform_selection_fails_closed_outside_macos_and_linux`、`test_missing_bwrap_fails_closed` |
| 4 | seam ③：`tests/test_fences.py` 与 `tests/test_file_write.py` 的越界写仍是 `OUTSIDE_WORKSPACE`（既有判据不改） |

## 坏法清单（变异种子）

1. 可写根清单漏掉工作区（或把 `/dev/null` 写成 `/dev/null/`）。
2. 用未 realpath 的工作区/临时路径拼 profile（`/tmp` 与 `/private/tmp` 分叉）。
3. `danger-full-access` 也走包装（只看开关、不看档位）。
4. 开关关闭时仍走包装（把 `os_write_deny` 当默认开）。
5. 探针失败后继续执行（fail open）或先建日志再探。
6. 符号链接规范化缺失（工作区里的链接把写引到外部）。
7. `ConfinedCommand.argv` 少了 `--unshare-pid` 或 `--die-with-parent`。

## 不验什么

- 网络、进程可见性、读取限制（不在本层）。
- `serve` 入口的远程语义（本 change 不覆盖；它经共享 flag 可用，但不是验收对象）。
- Windows ACL / Landlock（明确不做）。
- 结构化拒绝归因（`WRITE_DENIED` 等，deferred）。

## 待裁决

无（proposal 的「已裁（2026-12-08）」已锁定平台梯度、开关面、失败语义与探测时机）。
