# Tasks

## 1. 2A 读路径（索引 + topic 只读）

- [ ] 1.1 布局判据：marker 检测（首条非空行 / 去 BOM）/ 无 marker = 扁平 / slug 校验 / 项目与用户两套路径
- [ ] 1.2 实现 `FileMemoryStore` 的索引模式（`IndexDocument`、`list_topics`、`read_topic`），跑到 1.1 绿
- [ ] 1.3 注入判据：`memory/loaded.kind` / `topics[]`（name / bytes / updated）/ `Memory dir` 是唯一绝对路径 / digest 覆盖 topic 元数据（topic 改一次 → 重发一次）/ 正文不含 topic 内容
- [ ] 1.4 实现 `turn_loop` 的索引注入与摘要，跑到 1.3 绿；确认 `fold` / `replay` 不变
- [ ] 1.5 检索判据：`search` 跨索引 + topics、`index:` / `topic:` 前缀、4096 字节上限、大小写不敏感
- [ ] 1.6 实现跨 topic `search`，跑到 1.5 绿
- [ ] 1.7 lint 判据：死链 / 孤儿 / 重复标题 / 索引超限 / topic 超限 / 缺 marker / 非法行；CLI 退出码 0/1/2；`--json`
- [ ] 1.8 实现 `lint_memory` 与 `minihns memory lint`，跑到 1.7 绿
- [ ] 1.9 注入 lint 摘要判据（干净不显示 / 有 finding 一行）与实现
- [ ] 1.10 标准文件工具判据：`Memory dir` 下的 topic 能被 `read` 与 `bash cat` 读到（默认模式、文件在工作区外），且读不触发围栏；注入块不出现其他绝对路径

## 2. 2B 写路径（topic CRUD + 索引维护）

- [ ] 2.1 `write(topic)` 判据：新建 / 更新索引行 / 容量预检先于 topic 写 / 索引写失败留孤儿并报 `TOOL_IO_FAILED` / 扁平模式 `MEMORY_NOT_INDEXED`
- [ ] 2.2 实现 `write_topic`（topic → 索引顺序、索引 upsert、CAS），跑到 2.1 绿
- [ ] 2.3 `delete(topic)` 判据：需先 `read(topic)`、digest 不符 `STALE_EDIT`、先删文件再删索引行、索引删失败留孤儿
- [ ] 2.4 实现 `delete_topic`，跑到 2.3 绿
- [ ] 2.5 `append` / `replace` 带 `topic` 判据：目标为 topic 时键是 `scope:topic`，与索引写互不干扰
- [ ] 2.6 实现带 `topic` 的 `append` / `replace`，跑到 2.5 绿
- [ ] 2.7 档位 / 审批 / 预算判据：`read` / `search` 只读；`write` / `delete` 在 read-only 拒绝、ask 问人、计划模式拒绝；索引 4096 / topic 16384 的 `MEMORY_FULL`
- [ ] 2.8 `TOOL_OUTCOMES` 加 `MEMORY_NOT_INDEXED`；词表计数与可达性判据同步

## 3. 2C 迁移（split）

- [ ] 3.1 `split --dry-run` 判据：按 `##` 分节 / 无分节按顶层 bullet 一条一个 topic / 散文整份 `general` / 条目超 32 或索引超 4096 时拒绝 / 打印 slug 与字节 / 不写盘 / 已有 marker 拒绝
- [ ] 3.2 实现 `split_memory(..., dry_run=True)` 与 CLI，跑到 3.1 绿
- [ ] 3.3 `split --write` 无损判据：按索引顺序把 topic 正文拼回与原文逐字节相等（末尾换行归一）；`##` 与 bullet 两种形态各一例；失败不动 `MEMORY.md`
- [ ] 3.4 实现 `--write` 与「topic → 校验 → 索引」顺序，跑到 3.3 绿
- [ ] 3.5 CLI 收口：`minihns memory lint` / `minihns memory split` 的帮助、退出码与 `--workspace` 发现根一致

## 4. 文档

- [ ] 4.1 `docs/reference/memory.md` §4 与最终实现对齐（预算、marker、读写顺序、lint、split）
- [ ] 4.2 `docs/roadmap.md` 的 MEM 表把 MEM2 状态改成「apply 中 / 已归档」并补证据
- [ ] 4.3 若实现偏离 `docs/analysis-memory-architecture-2026-11-30.md`，同步修订并注明原因

## 5. 收尾四项

- [ ] 5.1 真实端点验收（OpenRouter `qwen/qwen3.8-27b`）：预置索引 + 两个 topic，模型按索引 `read(topic)` 找到事实并答对；记录会话 id 与关键行
- [ ] 5.2 UAT 场次手册（`docs/verification/mem2-memory-wiki-uat.md`）五场：索引注入 / 按索引读 topic / 跨 topic 搜索 / lint 报孤儿与死链 / split 两段式；人跑或人裁代跑
- [ ] 5.3 变异测试一轮（7 种子）：marker 检测去掉 / digest 不含 topic 元数据 / 跨 topic 搜索漏 topic / 删除先删索引 / split 不校验拼接 / 索引预算放水 / 注入块不给 `Memory dir`
- [ ] 5.4 Learning Gate：至少一条可复用教训（候选：派生元数据要自动维护但 lint 兜底；多文件写用「宁可孤儿不死链」的顺序）
