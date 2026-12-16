# s3-read-isolation：验证契约

**日期**：2026-12-15。基线 `trial/agent-rd`（`05b0155f`）。

## 0. 目标与证据等级

**一句话目标**：开启 `--os-write-deny` 后，模型用 `bash` 读不到宿主家目录里的 SSH 私钥、本机配置、云/集群/容器凭据，同时 `.gitconfig` 与工作区照常可读。

**可观察行为（按 seam）**：

1. Linux 包装后的 argv 里，五个敏感路径各有一对 `--tmpfs`，且都在工作区 `--bind` 之后（seam ②，**跑到**）。
2. macOS 的 profile 里，五个路径各有一条 `(deny file-read* (subpath ...))`，排在 `(allow default)` 之后，且不含 `.gitconfig`（seam ②，**跑到**，`shutil.which` 打桩）。
3. 真实子进程视角：五个路径 `cat` 非零退出、哨兵不出现、目录列表为空；`.gitconfig` 与工作区文件读得到（seam ②，**推到**：Linux 需 `bwrap`、macOS 需本机 Seatbelt，本沙箱两者都没有，用例 `skipif`）。
4. 不加读隔离的平台（Windows）保持 fail closed（seam ②，**读到**：`write_deny_provider_for("win32")` 与 `UnavailableWriteDeny` 的既有判据）。

**证据等级**：1/2/4 = 跑到；3 = 推到（本沙箱 `bwrap` 不可用、平台是 Linux，两条真实行为用例被跳过，这是本 change 的**主要证据缺口**）；真实端点与 UAT = 未做（见 `tasks.md` §4）。

## 1. 判据（seam 映射）

| 行为 | 坏法清单 | 判据 |
|---|---|---|
| Linux 遮蔽五个路径 | 清单少一项；只遮 `.ssh`；遮蔽放在 `--bind` 之前；探针与实跑 flag 不同 | argv 里 `--tmpfs` 的目标序列（除 `/tmp` 外）逐项等于五个 realpath；最后一个 `--bind` 的下标小于第一条遮蔽 |
| 不误伤 `.gitconfig` | 顺手把 `.gitconfig` 加进清单；把整份 `~` 遮掉 | argv 与 profile 里都不出现 `.gitconfig` |
| macOS profile | 缺 `(deny file-read*)`；deny 排在 `(allow default)` 之前；多 filter 挤一句；不转义引号 | 五条 `(deny file-read* (subpath "<realpath>"))` 都在，首条 deny 的下标在 `(allow default)` 之后 |
| 真实读不到 | 只在 argv 层对、实跑不生效（flag 拼错、挂错点、WorkingDirectory 覆盖） | 五条 `cat` 都是非零退出且哨兵缺席；`ls -A` 为空；`.gitconfig` 与工作区文件读到原文 |
| 平台可用性 | 在 Linux 上跑 macOS 专属用例（原缺失 `skipif` 的坏法） | `test_seatbelt_profile_lists_exactly_the_writable_roots` 在 Linux 上是 skipped 而不是 failed |

## 2. 不验什么

- Windows 真实读隔离（没有实现；S4 待裁决）。
- 清单外的凭据文件（`~/.npmrc`、`~/.netrc`、`~/.config/gh`、`~/.config/gcloud`）——ADR-0069 记代价。
- 遮蔽导致的 `git push` 失败（与 ADR-0068 同向的有意代价）。
- 网络隔离、进程可见性（不在该层承诺内）。

## 3. 待裁决

- **清单边界**：五个路径是否够（是否要加 `~/.config/gh`、`~/.npmrc`、`~/.netrc`、`~/.config/gcloud`）——本 change 按点名清单交付，扩清单要人裁。
- **开关名**：读隔离挂在 `--os-write-deny` 下，名字与语义不一致（ADR-0069 记）；是否改名另裁。
- **Windows**：S4 待裁决（受限令牌 / ACL 二选一，或明确不做）。
- **真实行为证据**：本沙箱 `bwrap` 装不上（apt 源不可达），Linux 真实读隔离用例被 `skipif` 跳过；须在装了 `bubblewrap` 的 Linux 上补跑一次 `pytest tests/test_write_deny.py -q` 并把输出记进 `docs/verification/s3-read-isolation-real-endpoint.md`，否则「读不到」只有形状证据。
