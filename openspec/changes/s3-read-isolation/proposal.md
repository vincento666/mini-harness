# s3-read-isolation：proposal

> S3 敏感路径读隔离。在现有 `--os-write-deny`（M15b）层里加**读**这一侧：`bash` 子进程不得读到宿主的 SSH 私钥、本机配置、云与集群凭据、容器凭据。基线 `trial/agent-rd`（`05b0155f`）。

## Why

- **写被拒了，读没有**：M15b 只承诺写拒绝（`docs/adr/0056`），一条 `cat ~/.ssh/id_ed25519` 或 `cat ~/.aws/credentials` 在今天仍能原样拿到私钥。ADR-0068 把凭据从**环境变量**里清掉了，磁盘上的凭据目录是同一个威胁模型的另一半。
- **模型只需要一条 `bash`**：围栏的边界轴不管 `bash`（ADR-0008），所以读隔离只能在 OS 层做；`read` / `grep` 工具层加白名单拦不住 `bash cat`。
- **误伤是有代价的**：`~/.gitconfig` 也在 `~` 下，遮蔽它会让 `git` 丢身份——那会让「安全加固」变成「命令坏了」。清单必须逐个交代，不能一把梭 `~/`。

## What Changes

- **清单**（家目录相对路径，模块常量 `SENSITIVE_HOME_PATHS`）：`.ssh`、`.config/minihns`、`.aws`、`.kube`、`.docker`。**`.gitconfig` 不在清单里**。
- **Linux（bwrap）**：在既有 `--ro-bind / /` 之上对每个**存在的目录**叠 `--tmpfs <path>`，放在工作区 `--bind` **之后**（遮蔽压过工作区，避免「工作区覆盖敏感路径」成为绕过口）。探针与实跑用同一组 flag。
- **macOS（Seatbelt）**：profile 追加 `(deny file-read* (subpath "<path>"))`，每路径一条规则，排在 `(allow default)` 之后；路径过 `sbpl_quote` 转义。
- **Windows**：不做读隔离，`UnavailableWriteDeny` 保持 fail closed；S4 待裁决。
- **判据**（`tests/test_write_deny.py`）：
  - Linux argv 判据：五个路径各一对 `--tmpfs <path>`，`/tmp` 之后出现、工作区 `--bind` 之前不出现；`.gitconfig` 不在 argv。
  - macOS profile 判据（可跨平台跑，`shutil.which` 打桩）：五条 `(deny file-read* (subpath ...))` 都在、排在 `(allow default)` 之后、profile 里没有 `.gitconfig`。
  - 真实行为判据（`skipif` 平台/`bwrap`）：伪造家目录 + 哨兵，`cat` 五个路径都读不到（非零退出、目录列表为空），`cat ~/.gitconfig` 与工作区文件读得到。
  - 修 `test_seatbelt_profile_lists_exactly_the_writable_roots` 缺失的 `skipif(not MACOS)`：它在 Linux 上是红的，让全量 pytest 不再因它失败。

## 明确不做

- **不做写侧清单的改动**：可写根仍是工作区 + 系统临时目录 + `/dev/null`，不变。
- **不遮 `~/.gitconfig`**：理由见上，ADR-0069 已记。
- **不扩到 `~/.config/gh` / `~/.npmrc` / `~/.netrc` / `~/.config/gcloud`**：清单只收本次点名的五个，扩清单要另裁（黑名单永不完整，代价记 ADR-0069）。
- **不在 `read` / `grep` 工具层加同类拦截**：那层拦不住 `bash`，不是同一件事。
- **不改开关名**：仍是 `--os-write-deny`，语义扩张记 ADR-0069；不改 `session/start.os_write_deny`。
- **不做 Windows 读隔离**：S4 待裁决。
- **不做网络隔离 / 进程可见性**：不在本 change 判据内。

## DSH 对齐（一手资料缺口）

**本沙箱没有 DSH 源码副本**（`docs/dsh-reference/` 只有索引与图集，`re/` 不存在），在索引里检索 `file-read` / `.ssh` 无命中，**因此本 change 没有与 DSH 一一对应的赋值点可引**——这是证据等级的弱点，按 `inferred` 标注，不是「已对齐」。

- **无对照（added）**：敏感路径读清单与「遮蔽压过工作区」的顺序，是 mini 按威胁模型自己定的形状，未见 DSH 一手实现对应。
- **aligned（延用 M15b 的对照）**：仍只在 `workspace-write` 生效、`danger-full-access` 绕过、`read-only` 在派发前拒绝 `bash`、启动期探针 fail closed（`docs/verification/m15b-write-deny-dsh-review.md` 的十项结论不因本 change 改变）。
- **deferred**：DSH 若有一手读隔离配方的对齐复核；Windows 侧（S4）。
