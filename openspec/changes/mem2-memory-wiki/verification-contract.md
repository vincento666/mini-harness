# 验证契约

**日期**：2026-11-30。这是人审的那一页；通过后进入 apply。

## 目标

单文件装不下时，记忆从「8 KiB 全文」变成「索引 + 按需 topic」：每轮注入变小，正文仍找得到、写得进、
拆得回，`replay` 不变。

## 可观察行为

1. `MEMORY.md` 第一条非空行是 marker → 索引模式；没有 marker → 扁平模式一字不改（seam ④ 上下文装配）
2. 索引模式只注入索引 + topic 清单 + 一行 lint 摘要，不注入 topic 正文（seam ④）
3. `read(topic)` 能取正文；标准文件工具按注入的 `Memory dir` 也能读到同一个 topic；`search` 跨索引与全部 topic，结果带 `index:` / `topic:` 前缀（seam ② 工具 / 文件系统）
4. `write` / `delete` 维护索引；索引写失败留孤儿、不假装成功（seam ②）
5. `minihns memory lint` 能报死链 / 孤儿 / 重复标题 / 超限 / 缺 marker，只读、退出码 0/1/2（seam ② / CLI）
6. `minihns memory split` 默认 dry-run；`--write` 后按索引拼回与原文逐字节相等（seam ② / CLI）
7. `memory/loaded` 带 `kind` / `topics`，topic 变化触发重发；`replay` 逐点相等（seam ④ / 日志）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | `tests/test_memory_wiki.py`：marker 首条非空行 / BOM / 无 marker / 畸形 marker；扁平模式的既有测试全绿 |
| 2 | `tests/test_memory_wiki.py`：注入 content 含索引与 topic 名、不含 topic 正文；lint 干净时无 `Lint:` 行 |
| 3 | `tests/test_memory_tool.py`：`read(topic)` 命中 / 不存在 `MEMORY_NOT_FOUND` / `search` 跨两个 topic / 4096 字节上限 / 不更新 `last_read`；`tests/test_memory_wiki.py`：`Memory dir` 存在且是唯一绝对路径，`read` 与 `bash cat` 都能读到工作区外的 topic |
| 4 | `write` 新建与替换索引行；`delete` 先删文件；注入失败桩 → `TOOL_IO_FAILED` + lint 报孤儿 |
| 5 | `tests/test_memory_wiki.py`：七类 finding 各一例；lint 前后文件字节不变；CLI 退出码 0/1/2 |
| 6 | dry-run 不写盘；无 `##` 按顶层 bullet 拆；40 条时拒绝；`--write` 拼接逐字节相等；已有 marker 拒绝 |
| 7 | `memory/loaded.kind` / `topics`；改 topic 后下一轮重发；`replay` 与 `context/assembled` 逐点相等 |

## 坏法清单（变异种子）

1. marker 检测改成「文件里出现 `topics/` 就当索引」（无 marker 也被误判）
2. digest 不含 topic 元数据（topic 改了不重发）
3. 跨 topic `search` 只搜索引（正文里的词搜不到）
4. `delete` 先删索引行再删文件（留下死链）
5. `split --write` 不校验拼接（丢内容也能过）
6. 索引预算按 8192 算（4 KiB 上限失效）
7. 注入块不给 `Memory dir`（标准文件工具找不到 topic）

## 不验什么

- 语义检索 / 向量 / 图记忆（不做）
- 自动抽取、每轮总结（MEM3）
- 语义去重 / MERGE（MEM3）
- 历史会话检索（MEM4 待评估）
- `lint --fix`（不做）

## 人裁结果（2026-11-30）

1. 索引预算：**4096 字节 / 32 条**（已定）。
2. topic 读取路径：**标准文件工具 + `memory` 工具双入口**，按主流 harness（Claude Code）做法；注入
   `Memory dir` 绝对路径，只暴露记忆目录。**更正**：mini 围栏只约束写，读不被拒。
3. 索引维护：**`write` / `delete` 自动 upsert / 删除**（已定）。
4. 拆分粒度：**`##` 按节；无分节按顶层 bullet 一条一个 topic**（按 Claude Code / Codex 做法，
   一条记忆一个文件）；散文整份 `general`；超出索引容量拒绝。
