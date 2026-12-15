---
status: accepted
---

# `bash` 子进程默认拒绝出站网络（bwrap `--unshare-net` / Seatbelt `deny network-outbound`）

`--os-write-deny` 开启且档位是 `workspace-write` 时，`bash` 子进程除了写拒绝与读遮蔽，还默认不能建立出站网络连接：Linux 在既有 bwrap flag 里加 `--unshare-net`（私有网络命名空间），macOS 在 Seatbelt profile 的 `(allow default)` 之后加 `(deny network-outbound)`；需要联网的命令必须显式 opt-in（provider 的 `allow_network=True`，默认 `False`），opt-in 时 Linux 去掉 `--unshare-net`、macOS 在 deny 之后补 `(allow network-outbound)`。`danger-full-access` 仍绕过整层。本 change 的文件白名单不含 CLI 装配，所以用户面的 `--sandbox-allow-network` flag 与 `session/start` 记账**本次不做**，opt-in 目前只在 provider API 层可达，后续 change 补。

Considered options：做域名白名单 / 出站代理（DSH、Codex 的 network-proxy 形状）——否，需要代理、密钥注入与域名策略一整套设施，mini 版没有，维护成本高于本里程碑收益；只靠 host 进程绑定 loopback——否，`bash` 子进程不受 host 的监听约束，出站方向是另一个边界；只清凭据环境变量（ADR-0068）——否，网络能把工作区或清单外文件直接送出去，清 env 挡不住；默认放行、opt-in 才断网——否，安全默认应 fail closed，而构建与测试之外的大多数命令不需要出网。

Consequences：默认断网会让 `pip install`、`git fetch`、`curl` 在 `workspace-write` 下失败，报错是命令自身的网络错误（不是 `error/fence`），要联网须在装配处显式 `allow_network=True`；opt-in 是**全放行**，没有域名白名单，也不区分 TCP/UDP；macOS 的 `network-outbound` 不拦本地 unix socket 与已继承的 fd；本 change 只验回环连接在默认下失败、opt-in 下成功，不验外网可达性与 DNS；`--os-write-deny` 的名字仍不覆盖网络，语义扩张记在 ADR-0069 与本份；CLI flag 欠账未还前，用户无法从命令行 opt-in。
