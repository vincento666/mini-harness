# s2-network-isolation：验证契约

**日期**：2026-12-15。基线 `trial/s3-read-isolation`（`d7700a3d`，本 change 叠在 S3 的 fences delta 之上；归档顺序须 S3 → S2）。

## 0. 目标与证据等级

**一句话目标**：开启 `--os-write-deny` 后，模型用 `bash` 默认连不上任何出站网络；需要联网必须在装配处显式 `allow_network=True`，默认关闭。

**可观察行为（按 seam）**：

1. Linux 包装后的 argv 默认含 `--unshare-net`，`allow_network=True` 时不含；探针 argv 与实跑一致（seam ②，**跑到**）。
2. macOS profile 默认含 `(deny network-outbound)` 且不含 allow、deny 排在 `(allow default)` 之后；opt-in 时 allow 排在 deny 之后（seam ②，**跑到**，`shutil.which` 打桩）。
3. 真实子进程视角：父进程回环监听，默认子进程连不上、监听端无 accept；opt-in 时连得上（seam ②，**推到**：本沙箱没有 `bwrap`，用例 `skipif`）。
4. `danger-full-access` 与既有读写语义不变（seam ②，**读到**：既有判据）。

**证据等级**：1/2/4 = 跑到；3 = 推到（本沙箱 `bwrap` 不可用、平台是 Linux，两条真实行为用例被跳过，这是本 change 的**主要证据缺口**）；真实端点与 UAT、变异、`openspec validate` = 未做（见 `tasks.md` §3–4）。

## 1. 判据（seam 映射）

| 行为 | 坏法清单 | 判据 |
|---|---|---|
| Linux 默认断网 | 忘加 `--unshare-net`；只给实跑加、探针不加；opt-in 后仍加 | 默认 argv 含 `--unshare-net`；`allow_network=True` 的 argv 不含；探针捕获的 argv 也含 |
| macOS 默认断网 | 缺 `(deny network-outbound)`；deny 排在 `(allow default)` 之前；opt-in 只删 deny 不补 allow | profile 含 deny、不含 allow，`(allow default)` 下标小于 deny；opt-in 时 deny 下标小于 allow |
| 工厂透传 | `write_deny_provider_for` 吞掉 `allow_network` | `write_deny_provider_for("darwin", allow_network=True)` 的 profile 含 allow |
| 真实连不上 / 放行 | 只在 argv 层对、实跑不生效（flag 拼错、命名空间没建） | 默认子进程非零退出、`connected` 缺席、监听端无 accept；opt-in 子进程 0 退出、accept 到连接 |
| 不回归写 / 读 | 为断网改工作区绑定或读遮蔽顺序 | 既有 `tests/test_write_deny.py` 判据全绿 |

## 2. 不验什么

- 外网可达性、DNS 与 UDP（真实行为只用父进程的回环监听，不依赖外网）。
- 域名白名单与出站代理（没有实现，deferred）。
- Windows 网络隔离（没有实现，S4 待裁决）。
- CLI flag `--sandbox-allow-network`（本 change 白名单外，ADR-0070 记欠账）。

## 3. 待裁决

- **用户面 opt-in**：`--sandbox-allow-network` 与 `session/start` 记账要不要做、放在哪个 change；在它还清前，命令行用户无法 opt-in。
- **全放行的边界**：opt-in 后没有域名白名单；是否需要按 DSH 的 network-proxy 形状做域名策略，另裁。
- **真实行为证据**：本沙箱 `bwrap` 不可用，Linux 真实断网用例被 `skipif` 跳过；须在装了 `bubblewrap` 的 Linux 上补跑 `pytest tests/test_write_deny.py -q` 并把输出记进 `docs/verification/s2-network-isolation-real-endpoint.md`。
