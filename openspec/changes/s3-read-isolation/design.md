# Design：s3-read-isolation

## 1. 边界

读隔离是**包装 argv / profile 时的一次清单计算**，不新增工具、不改围栏轴、不改日志：

- 缝仍只有 ②（工具注册与管线）与 ⑥（CLI 黑盒）；本 change 的判据落在 ② 的既有测试文件。
- `sensitive_read_paths()` 只回答「哪些绝对路径要被遮」，不读日志、不看模型参数、不碰审批。
- 写侧清单（`writable_roots`）、`write` / `edit` 的路径判定、CAS、探针时序全部不变。

## 2. 形状

```
SENSITIVE_HOME_PATHS: tuple[str, ...]        # 家目录相对路径，顺序即清单
sensitive_read_paths(home=None) -> list[str] # 只收存在的目录；每个 realpath
LinuxBwrapWriteDeny._mask_flags() -> list[str]  # ["--tmpfs", path, ...]
_macos_profile(roots, masked) -> str            # 追加 (deny file-read* ...)
```

- 清单是**模块常量**，没有配置项、没有调用方入口；`home` 参数只为测试注入，生产永远 `Path.home()`。
- `--os-write-deny` 开关与 `session/start.os_write_deny` 不变（ADR-0069 记语义扩张）。

## 3. 机制

1. `LinuxBwrapWriteDeny.confine`：`--ro-bind / /` → … → `--bind <workspace> <workspace>` → `--tmpfs <sensitive>`（每个存在的目录）→ `-- /bin/sh -c <cmd>`。
2. `LinuxBwrapWriteDeny.probe`：与实跑同一组 flag（含遮蔽），起 `/bin/true`；遮蔽配方坏掉时在启动期就 `SANDBOX_UNAVAILABLE`，不会等到模型跑命令才暴露。
3. `MacSeatbeltWriteDeny.confine`：`(allow default)` → `(deny file-write*)` → `(allow file-write* <roots> (literal "/dev/null"))` → 每路径一条 `(deny file-read* (subpath "..."))`；SBPL 后写覆盖先写，所以 deny 必须排在 allow 之后。
4. `danger-full-access` 仍在 `_SubprocessRunner.run` 里绕过整层（既有分支，不改）；`read-only` 仍在派发前拒绝 `bash`。

## 4. 备选与取舍

| 方案 | 不选的理由 |
|---|---|
| 遮蔽整个 `~` | 打断 `git`、语言工具链、只读系统路径；误伤面远大于收益 |
| 也遮 `~/.gitconfig` | `git` 丢身份（用户名/邮箱/`insteadOf`），它不是凭据 |
| 白名单「只许读工作区」 | 同上，且 `bash` 连 `/bin`、`/etc` 都要读；黑名单的坏法是「少漏一个」 |
| 遮蔽放在工作区 `--bind` 之前 | 工作区恰好覆盖 `~/.ssh` 时会被 `--bind` 盖回去，成为绕过口 |
| 只查 `--tmpfs` 不传探针 | 探针通过不保证实跑可用（M15b 第四轮 review 已指出过同类问题） |
| 在 `read` / `grep` 工具层拦 | 模型一条 `bash cat` 就绕过，不是同一个边界 |

## 5. 测试策略（seam ②）

判据钉**子进程实际读到什么**，不钉实现形状；每条先列坏法：

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| Linux 遮蔽五个路径 | 清单少一项；只遮 `.ssh`；遮蔽放在 `--bind` 之前 | argv 里五个路径各一对 `--tmpfs`；最后一个 `--bind` 的下标小于第一条遮蔽的下标 |
| 不误伤 `.gitconfig` | 顺手把 `.gitconfig` 加进清单；把整份 `~` 遮掉 | argv 与 profile 里都不出现 `.gitconfig` |
| macOS profile | 缺 `(deny file-read*)`；把 deny 写在 `(allow default)` 之前；多 filter 挤一句 | 五条 `(deny file-read* (subpath "..."))` 都在，且下标在 `(allow default)` 之后 |
| 真实行为（Linux/macOS，可用时） | 只在 argv 层对、实跑不生效（flag 拼错、tmpfs 挂错点） | 五个路径 `cat` 非零退出且哨兵不出现、目录列表为空；`.gitconfig` 与工作区文件读得到 |
| 平台可用性 | 在 Linux 上跑 macOS 专属用例（原缺失 `skipif` 的坏法） | `test_seatbelt_profile_lists_exactly_the_writable_roots` 带 `skipif(not MACOS)` |

## 6. 不验什么

- 不验 Windows 的真实读隔离（没有实现，S4 待裁决）。
- 不验清单外的凭据文件（`~/.npmrc`、`~/.netrc`、`~/.config/gh` 等）——黑名单的已知边界，ADR-0069 记代价。
- 不验「遮蔽后 `git push` 失败」这条副作用（与 ADR-0068 同向的有意代价，不是缺陷）。
- 不验 `sandbox-exec` / `bwrap` 被移除后的行为（M15b 已验 fail closed，本 change 不重复）。
