# Design：s2-network-isolation

## 1. 边界

网络拒绝是**包装 argv / profile 时的一次开关决定**，不新增工具、不改围栏轴、不改日志：

- 缝仍只有 ②（工具注册与管线）；判据落在 `tests/test_write_deny.py`。
- 只改 `src/mini_harness/tools/write_deny.py`：不改 `command_runner`、`fences`、`assembly`、CLI 与 `session/start`。
- 写侧清单（`writable_roots`）、读侧清单（`sensitive_read_paths`）、探针时序全部不变。

## 2. 形状

```
LinuxBwrapWriteDeny(bwrap=None, allow_network=False)
  _flags() -> list[str]                  # 默认含 "--unshare-net"；opt-in 时不含
MacSeatbeltWriteDeny(allow_network=False)
  confine(...) -> ConfinedCommand        # profile 里先 deny 后（opt-in 时）allow network-outbound
_macos_profile(roots, masked, allow_network=False) -> str
write_deny_provider_for(platform=None, *, allow_network=False) -> WriteDenyProvider
```

- `allow_network` 是**构造期**参数，默认 `False`；没有环境变量、没有全局配置，避免悄悄放大默认权限。
- `danger-full-access` 的绕过仍在 `_SubprocessRunner.run` 的既有分支里，本 change 不碰。

## 3. 机制

1. `LinuxBwrapWriteDeny.confine`：`--ro-bind / /` → `--dev /dev` → `--proc /proc` → `--unshare-pid` → `--die-with-parent` → `--tmpfs /tmp` → `--setenv TMPDIR /tmp` →（默认）`--unshare-net` → `--bind <workspace> <workspace>` → 读遮蔽 `--tmpfs` → `-- /bin/sh -c <cmd>`。
2. `LinuxBwrapWriteDeny.probe`：与实跑同一组 `_flags()`，所以 `--unshare-net` 建不出来时启动期就 `SANDBOX_UNAVAILABLE`，不会等到模型跑命令才暴露。
3. `MacSeatbeltWriteDeny.confine`：`(version 1)` → `(allow default)` → `(deny file-write*)` → `(allow file-write* <roots> (literal "/dev/null"))` → `(deny network-outbound)` →（opt-in）`(allow network-outbound)` → 每路径一条 `(deny file-read* (subpath "..."))`。SBPL 后写覆盖先写，所以网络 deny 必须在 `(allow default)` 之后，opt-in 的 allow 必须在 deny 之后。
4. `write_deny_provider_for` 把 `allow_network` 透传给两个平台后端；未知平台仍是 `UnavailableWriteDeny`，不因 opt-in 变成可用。

## 4. 备选与取舍

| 方案 | 不选的理由 |
|---|---|
| 默认放行、opt-in 才断网 | 安全默认应 fail closed；现有命令多数不需要出网 |
| 域名白名单 / 出站代理 | 需要代理、密钥注入与域名策略一整套设施，mini 版没有 |
| 只在 `read` / `grep` 工具层拦 | 模型一条 `bash` 就绕过，不是同一个边界 |
| 加 `--sandbox-allow-network` CLI flag | 要动 argparse、分层配置、装配、`session/start` 记账与 host 许可，超出本 change 白名单；留给后续 change |
| 用环境变量开关 opt-in | 环境变量会被子进程继承，等于把「谁都能给自己放行」写进契约 |
| macOS 只 deny `network*` 全家桶 | 会把本地 IPC 与已继承 fd 一起打断，误伤面大于收益 |

## 5. 测试策略（seam ②）

判据钉「argv / profile 里有没有那条规则」与「子进程实际能不能连上」，不钉实现形状；每条先列坏法：

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| Linux 默认断网 | 忘加 `--unshare-net`；只给实跑加、探针不加；opt-in 后仍加 | 默认 argv 含 `--unshare-net`；`allow_network=True` 的 argv 不含；探针捕获的 argv 也含 |
| macOS 默认断网 | 缺 `(deny network-outbound)`；deny 写在 `(allow default)` 之前；opt-in 只删 deny 不补 allow | profile 含 deny、不含 allow 且 deny 下标在 `(allow default)` 之后；opt-in 时 deny 下标小于 allow |
| 工厂透传 | 工厂吞掉 `allow_network` | `write_deny_provider_for("darwin", allow_network=True)` 的 profile 含 allow |
| 真实行为（Linux + bwrap + python3） | 只在 argv 层对、实跑不生效（flag 拼错、命名空间没建） | 父进程回环监听：默认子进程非零退出且监听端无 accept；opt-in 时子进程 0 退出且 accept 到连接 |
| 不误伤写/读 | 为了断网把工作区绑定或读遮蔽顺序改了 | 既有读写判据全绿 |

## 6. 不验什么

- 不验外网可达性、DNS 与 UDP（真实行为用例只用父进程的回环监听，避免依赖外网）。
- 不验域名白名单与出站代理（没有实现，deferred）。
- 不验 Windows 网络隔离（没有实现，S4 待裁决）。
- 不验 CLI flag（本 change 未加，见 §4 与 ADR-0070）。
