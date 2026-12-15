# bash-subprocess-env-scrub：UAT 场次手册（骨架，未执行）

> ADR-0025 / ADR-0050：执行者与判决者都不是实现者，判决独立。**本文件目前只有场次与观察表骨架，尚未跑、尚未判决**，change 不得据此归档。

## 场次

### 场次 1：模型视角下 `env` 看不到凭据

**准备**：宿主环境导出 `OPENROUTER_API_KEY`、`GOOGLE_APPLICATION_CREDENTIALS`、`KUBECONFIG`、`SSH_AUTH_SOCK` 各一个哨兵值；工作区建一个空目录。

**步骤**：

1. 起一次真实会话（`minihns run` 或 `chat`），提示词要求模型只用 `bash` 执行 `env`。
2. 读 `tool/result` 的 content。

**期望**：四条的 `名字=` 都不出现；`HOME` / `LANG` / `PATH` 都在且值正确。

### 场次 2：误伤面

**准备**：宿主再导出 `MONKEY`、`KEYSTONE`、`TOKENIZERS_PARALLELISM`。

**步骤**：同场次 1。

**期望**：三条都在，值逐字相同。

### 场次 3：受限执行路径

**准备**：`--os-write-deny` 开启。

**步骤**：同场次 1。

**期望**：与场次 1 同口径（敏感名缺席、非敏感名在）。

## 观察表

| 场次 | 观察点 | 原始证据 | 判决 |
|---|---|---|---|
| 1 | 敏感名缺席 | 待填（日志路径 / 工具结果片段） | 待判 |
| 1 | `HOME` / `LANG` / `PATH` 保留 | 待填 | 待判 |
| 2 | 三条误伤名保留且值相同 | 待填 | 待判 |
| 3 | 受限路径同口径 | 待填 | 待判 |

## Attention

（交付前证据审计结论待填。）
