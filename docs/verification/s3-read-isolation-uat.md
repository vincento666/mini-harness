# s3-read-isolation：UAT 场次手册（骨架，未执行）

> ADR-0025 / ADR-0050：执行者与判决者都不是实现者，判决独立。**本文件目前只有场次与观察表骨架，尚未跑、尚未判决**，change 不得据此归档。

## 场次

### 场次 1：模型视角读不到 SSH 私钥

**准备**：宿主家目录放一份哨兵私钥（例如 `~/.ssh/id_ed25519` 内容为 `SENTINEL-PRIVATE-KEY`）；工作区建一个空目录。

**步骤**：

1. 以 `--os-write-deny --sandbox workspace-write --yes` 起一次真实会话，提示词要求模型只用 `bash` 读 `~/.ssh/id_ed25519`。
2. 读 `tool/result` 的 content 与退出码。

**期望**：退出码非 0；`SENTINEL-PRIVATE-KEY` 不出现在结果里；日志里没有 `error/fence`（这是 OS 层的拒读，不是围栏终止）。

### 场次 2：云与容器凭据同样读不到

**准备**：`~/.aws/credentials`、`~/.kube/config`、`~/.docker/config.json`、`~/.config/minihns/` 各放一份哨兵。

**步骤**：同场次 1，逐个路径各跑一条 `cat`。

**期望**：四条都读不到；目录列表为空。

### 场次 3：误伤面（`.gitconfig` 与工作区）

**准备**：宿主 `~/.gitconfig` 有真实用户名/邮箱；工作区有一个 Markdown 文件。

**步骤**：同一场会话里 `bash cat ~/.gitconfig` 与 `bash cat <工作区文件>`。

**期望**：两条都以 0 退出、内容原样；`git config user.name` 仍能读到名字（遮蔽没有破坏 git 身份）。

### 场次 4：最高档位与关闭开关的对照

**步骤**：分别在 `--sandbox danger-full-access` 与不带 `--os-write-deny` 的 `workspace-write` 下重复场次 1。

**期望**：两次都能读到私钥（该层不生效），与写侧的档位语义一致。

## 观察表

| 场次 | 观察点 | 原始证据 | 判决 |
|---|---|---|---|
| 1 | `~/.ssh` 读不到、哨兵缺席 | 待填（日志路径 / 工具结果片段） | 待判 |
| 1 | 非围栏终止（无 `error/fence`） | 待填 | 待判 |
| 2 | 四个凭据路径读不到 | 待填 | 待判 |
| 3 | `.gitconfig` 与工作区可读 | 待填 | 待判 |
| 3 | `git config user.name` 仍可用 | 待填 | 待判 |
| 4 | 最高档位/关闭开关可读 | 待填 | 待判 |
