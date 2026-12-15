# s4-windows-acl：验证契约

**日期**：2026-12-15。Windows 写拒绝后端（AppContainer + 工作区 ACL）。

## 0. 目标与证据等级

**一句话目标**：Windows 上开启 `--os-write-deny` 后，`bash` 子进程在工作区内可写、在工作区外写被 OS 拒绝，且平台/版本不满足时 fail closed。

**可观察行为（按 seam）**：

1. `confine()` 的 argv 形状与 `icacls` 清单（seam ②，Linux 门禁可跑）。
2. 平台闸与版本闸抛 `SandboxUnavailable`（seam ②，Linux 门禁可跑）。
3. 启动器在非 Windows 上的退出码与 stderr（seam ⑥，Linux 门禁可跑）。
4. 真 AppContainer 下的写行为（seam ⑥，**只有 windows-latest 能跑**）。

**证据等级**：1–3 = measured（本机 `pytest tests/test_write_deny_windows.py` **16 passed / 2 skipped**；全量 `coverage run -m pytest` **1533 passed / 31 skipped / 1 failed**，那 1 条是既有的 `test_seatbelt_profile_lists_exactly_the_writable_roots` 在 Linux 上必然失败，与本 change 无关；`TOTAL 94.27%`，新模块行覆盖 `100.00%`）；4 = **unverified**（本机 Linux，等 CI）。

## 1. 判据（seam 映射）

| 行为 | 坏法清单 | 判据 |
|---|---|---|
| 启动器 argv 正确 | 传相对路径、吞掉命令里的引号、把命令拆成多段 | `confine` 的 argv 逐段相等，命令元素与入参逐字相同 |
| ACL 清单正确 | 只读 ACE、非继承 `(OI)(CI)`、漏 `/T`、漏完整性标签 | 两条 argv 的参数逐段相等；`(OI)(CI)(M)` 与 `(OI)(CI)L` 各命中 |
| 平台 fail closed | 非 Windows 静默返回 `Unavailable` 以外的后端、或返回空 argv | `probe()` / `require_appcontainer_platform()` 抛 `SandboxUnavailable` |
| 版本 fail closed | 只要 `sys.platform == "win32"` 就放行 | `check_supported_windows((6, 1))` 抛；`(6, 2)` 与 `(10, 0)` 不抛 |
| 启动器不偷跑 | 非 Windows 上打印后仍返回 0 | `-m` 子进程退出码 125、stderr 含「启动器」 |
| 工作区内写成功 | 只给 DACL 不给 Low IL；ACL 不递归 | Windows CI：`inside.txt` 存在且内容为 `inside`，退出码 0 |
| 工作区外写被拒 | 把用户 `%TEMP%` 或整个 `%USERPROFILE%` 也授权 | Windows CI：目标文件不存在且退出码非 0 |

## 2. 不验什么

- 不验网络/设备/凭据隔离：AppContainer 顺带提供，但不是本 change 的判据。
- 不验 LPAC、不验会话级工作区副本（ADR-0069 记的代价）。
- 不验 Windows 上 `localhost` 代理与 `--proxy` 的交互。
- 不验多条命令并发时的 ACL 竞态（首次补 ACL 与并发写同一目录）。

## 3. 待裁决

- 工作区降 Low IL 会让本机其它 Low IL 进程获得写权限——ADR-0069 已记代价，是否收紧（会话内副本）留给后续 change 由人裁决。
- `%USERPROFILE%` 作为「工作区外」的判据位置是否足够（它是 Medium IL 且 DACL 不含包 SID），若 CI 上出现误判 PASS 需换成专门的「用户目录外、非系统目录」夹具。
