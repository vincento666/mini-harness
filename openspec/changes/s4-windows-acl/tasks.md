# Tasks

## 1. 实现（规划层）

- [x] 1.1 `confine()` 只做规划并返回启动器 argv（seam ②）：先写判据——argv 逐段相等、命令原样、`realpath`
- [x] 1.2 启动器入参解析（seam ②）：`--workspace <dir> -- <command>`；缺命令时 `SandboxUnavailable`
- [x] 1.3 ACL 与完整性两张清单（seam ②）：`icacls /grant *<SID>:(OI)(CI)(M)`、`/setintegritylevel (OI)(CI)L`
- [x] 1.4 平台与版本闸（seam ②）：非 Windows、`< (6, 2)` 都是 `SandboxUnavailable`
- [x] 1.5 容器 moniker 与容器临时目录（seam ②）：名字稳定、字符集合法、临时目录落在包 profile 下

## 2. 实现（Windows 侧）

- [x] 2.1 `CreateAppContainerProfile` / `DeriveAppContainerSidFromAppContainerName` + `ConvertSidToStringSidW`
- [x] 2.2 `STARTUPINFOEX` + `PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES` 的 `CreateProcessW`，
      标准句柄继承、`cwd` 与退出码透传
- [x] 2.3 `TMP` / `TEMP` 指到容器临时目录；失败统一 `125` + stderr 一行原因
- [x] 2.4 `probe()` 跑一次真实受限包装（`cmd.exe /c exit /b 0`）

## 3. 判据

- [x] 3.1 Linux 规划层 16 条（`tests/test_write_deny_windows.py`），本机 `16 passed / 2 skipped`；
      全量 `1533 passed / 31 skipped / 1 failed`（既有 seatbelt 用例在 Linux 上必失败），`TOTAL 94.27%`
- [x] 3.2 Windows 真行为 2 条（`skipif(not WIN32)`）：探针成功；工作区内写成功、`%USERPROFILE%` 写被拒
- [ ] 3.3 windows-latest CI 实跑 3.2 并留 `TOTAL` —— **待跑**（本机是 Linux，见 `docs/verification/s4-windows-acl-uat.md` 的观察表）

## 4. 文档账

- [x] 4.1 ADR-0071：AppContainer + 工作区 ACL，`CreateRestrictedToken` 不单独用，降 Low IL 的代价
- [x] 4.2 本 change 的 proposal / design / spec delta / 验证契约 / UAT 骨架
- [x] 4.3 接线说明 `docs/s4-windows-acl-wiring.md`（两处改动 + 一处测试断言 + 一处 docstring）

## 5. 接线（不属本 change 的写域）

- [x] 5.1 S3 合入后由集成任务改 `write_deny.py` 的 `win32` 分支（函数内 import，避免成环）并更新
      `tests/test_write_deny.py` 的平台选择断言；本 change 因此**不归档**（已由 `88ad9fcc` 完成）

## 6. 收尾（change 末尾固定）

- [ ] 6.1 真实端点验收：Windows 上接真实 provider 跑一场 `bash` 写工作区外文件被拒的会话（**未做**：
  本机 Linux，无 Windows 运行时）
- [ ] 6.2 UAT 验收（独立代理跑与独立判决，非实现者；场次手册 `docs/verification/s4-windows-acl-uat.md`，
  propose 时已立骨架）（**未做**）
- [ ] 6.3 变异测试一轮：候选是「删除 `(OI)(CI)L` 完整性标签」「`confine` 丢掉 `--`」「启动器失败返回 0」
      「版本闸恒真」四条；记进收尾时的 `docs/verification/s4-windows-acl-mutation.md`（**未做**：
      依赖 Windows CI 先绿）
- [ ] 6.4 Learning Gate（**未做**，随归档前一轮补）
