---
status: accepted
supersedes: 0048
---

# 最小恢复记忆索引与 topic 按需读

`memory` 在 `MEMORY.md` 首行带 `<!-- mini-memory-index v1 -->` 时进入索引模式：只注入索引与 `Memory dir:`，topic 用标准文件工具按需读；写入只加 `write_topic` / `delete_topic`，保留 no-CAS 与无先读，不恢复 lint / split / 只读动作，索引预算沿用 project 2200 / user 1375 字符。

代价：topic 与索引是两次原子写，中间失败会留下孤儿 topic 或索引漂移，不能当一次事务；索引模式下 `consolidate` 不可用（topic 级巩固 deferred）；`Memory dir` 暴露用户记忆目录的绝对路径，读路径可见性增加但写仍只经工具。换来的是单文件装不下时有按需读出口，同时 flat 路径逐字节不变。
