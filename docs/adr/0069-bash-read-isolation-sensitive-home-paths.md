---
status: accepted
---

# `bash` 读隔离：遮蔽 `~/.ssh`、`~/.config/minihns`、`~/.aws`、`~/.kube`、`~/.docker`

`--os-write-deny` 开启且档位是 `workspace-write` 时，`bash` 子进程除了写拒绝，还读不到家目录下这五个路径：Linux 在只读根之上叠空 `--tmpfs`（读到的目录是空的，`cat` 得到「不存在」），macOS 在 Seatbelt profile 里加 `(deny file-read* (subpath "..."))`（排在 `(allow default)` 之后，后写的规则覆盖先写的）。**`~/.gitconfig` 故意不在清单里**：它不是凭据，而遮蔽它会让 `git` 丢掉用户名/邮箱与 `insteadOf`，把「安全加固」变成「git 身份坏了」；遮蔽放在工作区 `--bind` 之后，所以工作区恰好落在某个敏感路径里时也以遮蔽为准，代价是那种布法下 `bash` 读不到自己的工作区。Windows 本次不做读隔离（S4 待裁决），`--os-write-deny` 在 win32 仍是 fail closed。

Considered options：把 `~/.gitconfig` 一起遮——否，见上；扩到整个 `~` 或白名单式「只许读工作区」——否，会打断 `git`、语言工具链与只读系统路径，误伤面远大于收益；把开关改名成 `--os-sandbox`——否，动 CLI 与 `session/start.os_write_deny` 的日志契约，收益只是名词一致（不一致本身记在这里）；只在 `read` / `grep` 工具层拦——否，模型用一条 `bash cat` 就绕过去了，必须落在 OS 层。

Consequences：开关名与语义扩张不一致（`--os-write-deny` 现在也拒绝读）；清单是黑名单，`~/.config/gh`、`~/.npmrc`、`~/.netrc`、`~/.config/gcloud` 不在内；`~/.ssh` 被遮后 `bash` 里靠 ssh key 的 `git push` 也会失败（与 ADR-0068 丢 `SSH_AUTH_SOCK` 同向，那是有意的）；清单只收**已存在的目录**，路径不存在时不加遮蔽（bwrap 对不存在的挂载点会失败）；判据钉「子进程实际读得到什么」，不钉 argv/profile 形状。
