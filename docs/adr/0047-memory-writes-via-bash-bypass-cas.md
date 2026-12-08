---
status: superseded
superseded_by: 0048
---

# 记忆写的 CAS 只覆盖 `memory` 工具路径

`memory` 的先读后写与 digest CAS 只对工具调用生效；`bash` 的 `ToolArgs.target_path()` 返回 `None`，`judge_fence` 的边界轴对它恒真（ADR-0008），所以模型能直接改 `<发现根>/.minihns/memory/` 下的 topic 与 `MEMORY.md`，绕过 CAS。MEM2 注入 `Memory dir` 后，这条路径第一次变得「模型知道去哪写」。

Considered options：解析 bash 命令文本强制边界——否，要写 shell 解析器且两平台语义不同（ADR-0008 已拒绝）；把记忆目录放进工作区——否，项目记忆锚发现根、用户记忆在 home；接受并靠 lint 事后发现——是。

Consequences：多文件写的「孤儿可重试、死链不可重试」只对 `memory` 工具成立；`bash` 造成的索引/正文漂移由 `minihns memory lint` 报出。触发条件：要强制 CAS 时，先补 bash 路径解析或等 M15b 文件写拒绝。
