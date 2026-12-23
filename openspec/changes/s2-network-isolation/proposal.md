# s2-network-isolation：proposal

> 在 `--os-write-deny` 的 OS 沙箱层给 `bash` 子进程加**出站网络拒绝**：默认断网，要联网须显式 opt-in。基线 `trial/s3-read-isolation`（`d7700a3d`）。

## Why

- **写与读都收了，出口还开着**：ADR-0069 让 `bash` 读不到 `~/.ssh`，但一条 `curl -F file=@...` 仍能把工作区或清单外的文件送出去；读隔离与网络隔离是同一个威胁模型的两半。
- **模型只需要一条 `bash`**：围栏的边界轴不管 `bash`（ADR-0008），网络拒绝只能在 OS 层做；`read` / `grep` 工具层加白名单拦不住子进程的 socket。
- **默认必须 fail closed**：安全默认不该是「开着再让人关」；现有用户的多数命令（构建、测试）不需要出网，失败也可解释。

## What Changes

- **Linux（bwrap）**：`--os-write-deny` 的 `workspace-write` 包装里默认加 `--unshare-net`（私有网络命名空间）；探针与实跑同一组 flag（`_flags()` 是唯一来源）。
- **macOS（Seatbelt）**：profile 在 `(allow default)` 之后加 `(deny network-outbound)`；SBPL 后写覆盖先写，deny 必须在 allow 之后。
- **显式 opt-in**：`LinuxBwrapWriteDeny(allow_network=True)` / `MacSeatbeltWriteDeny(allow_network=True)` / `write_deny_provider_for(..., allow_network=True)`，默认 `False`；opt-in 时 Linux 不加 `--unshare-net`，macOS 在 deny 之后补 `(allow network-outbound)`。
- **判据**（`tests/test_write_deny.py`）：
  - Linux argv：默认含 `--unshare-net`；`allow_network=True` 时不含；探针 argv 与实跑一致。
  - macOS profile（跨平台可跑，`shutil.which` 打桩）：默认含 `(deny network-outbound)`、不含 allow、排在 `(allow default)` 之后；opt-in 时 allow 排在 deny 之后；工厂透传 opt-in。
  - 真实行为（`skipif(not (LINUX and BWRAP and PYTHON))`）：父进程起回环监听，默认子进程连不上（非零退出、监听端没有 accept）；opt-in 时连得上。

## 明确不做

- **不加 CLI flag**：`--sandbox-allow-network` 与 `session/start` 记账要动 CLI / 装配 / 日志契约，本 change 的文件白名单只含 `write_deny.py`、测试、docs/openspec，**留给后续 change**；本 change 的 opt-in 只在 provider API 层可达（ADR-0070 记欠账）。
- **不做域名白名单 / 出站代理**：那要代理、密钥注入与域名策略一整套设施；opt-in 是**全放行**。
- **不做 Windows 网络隔离**：`UnavailableWriteDeny` 保持 fail closed，S4 待裁决。
- **不改写 / 读隔离**：可写根、敏感路径清单与遮蔽顺序全部不变。
- **不改开关名**：仍是 `--os-write-deny`，语义扩张记 ADR-0070。
- **不改 harness 自身 provider 调用的网络**：只约束 `bash` 子进程。

## DSH 对齐（一手资料缺口）

本沙箱无 DSH 源码副本（`docs/dsh-reference/` 只有索引与图集，`re/` 不存在），索引里检索 `network-outbound` / `unshare-net` 无命中，因此**没有可引的 DSH 赋值点**，标记 `inferred`，不是「已对齐」。

- **aligned（延用 M15b 的对照）**：仍只在 `workspace-write` 生效、`danger-full-access` 绕过、启动期探针 fail closed。
- **deferred**：DSH 的出站代理 / 域名白名单对照；Windows 网络隔离（S4）；用户面 CLI opt-in flag。
