# mem1-basic-memory — 真端点验证（契约 5.1）

**口径**：OpenRouter `qwen/qwen3.8-27b`，管道喂提示词（无 tty 手感要求）；验证「真模型会不会用
`memory` 工具写、新会话能不能召回」。本机 `OPENROUTER_API_KEY` 已在 `~/.config/minihns/openrouter.env`
里 `export`。

## 场次

| 场 | session | 做什么 | 结果 |
|---|---|---|---|
| A | `60d8f3219f9f4df4af17fd9f91e752e9` | 提示「记住：包管理器是 pnpm，回答先给结论；用 memory 写进项目记忆（先 read 再 append）」 | 通过 |
| B | `f6123e3a016546a2ad0dfec978d98348` | 同 workspace/home 新会话问「这个项目用什么包管理器？只回答」 | 通过 |

## 读数

**场 A**（`s1/60d8f321….jsonl`）：

```
tool/call   memory {"action":"read","scope":"project"}
tool/result OK     （空记忆）
tool/call   memory {"action":"append","scope":"project","content":"- 本项目的包管理器是 pnpm；回答问题时先给结论。"}
tool/result OK     已更新 MEMORY.md：68/8192 字节
model      已写入项目记忆：本项目的包管理器是 pnpm，回答问题时先给结论。
```

`ws/MEMORY.md` 落盘一行：`- 本项目的包管理器是 pnpm；回答问题时先给结论。`；用户级文件未创建
（模型没有越 scope）。

**场 B**（`s2/f6123e3a….jsonl`）：

- 第一条 `memory/loaded`：`scope=project`、`digest=760066c1…`、`bytes=68`、`content` 含 `pnpm`。
- 模型回答：`pnpm。`（只回答，没有调用工具）。
- 场 A 与场 B 的 session id 不同；B 没有复制 A 的对话。

## 结论

真模型在「先 read 再 append」的约束下能一次写成；新会话第一轮就通过 `memory/loaded` 拿到事实并正确召回。
两 scope 的边界也成立：模型只写了项目级，没有碰用户级。

## 备注

- 场 A 第一次 `read` 返回「（空记忆）」是空文件的既有文案；模型据此继续 `append`，不需要重试。
- 两场的 `run` 都是 `rc=0`；工具结果词分别为 `OK`。
