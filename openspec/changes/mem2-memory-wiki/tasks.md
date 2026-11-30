# Tasks

## 0. apply 前门（propose 阶段）

- [x] 0.1 契约与对齐复核落盘：`docs/verification/mem2-memory-wiki-dsh-review.md`（六项 + DSH 十项，结论只用 aligned / simplified / deferred）
- [x] 0.2 UAT 场次骨架落盘：`docs/verification/mem2-memory-wiki-uat.md`（五场标题与观察表头）

## 1. 2A 读路径（索引 + topic 只读）

- [x] 1.1 布局判据：marker 检测（首条非空行 / 去 BOM）/ 无 marker = 扁平 / slug 校验 / 项目与用户两套路径
- [x] 1.2 实现 `FileMemoryStore` 的索引模式（`IndexDocument`、`list_topics`、`read_topic`），跑到 1.1 绿
- [x] 1.3 注入判据：`memory/loaded.kind` / `topics[]`（name / bytes / updated）/ `Memory dir` 是唯一绝对路径且索引链接相对它解析 / digest 覆盖 topic 元数据（topic 改一次 → 重发一次）/ 正文不含 topic 内容 / 注入正文 ≤ 8192 / 手改索引 5000 字节 → 截断到 4096 且 `truncated: true`
- [x] 1.4 实现 `turn_loop` 的索引注入与摘要，跑到 1.3 绿；确认 `fold` / `replay` 不变
- [x] 1.5 读与检索判据：`read(topic)` 命中并记 `<scope>:<topic>`、不存在 `MEMORY_NOT_FOUND` 列可用 topic、扁平 `MEMORY_NOT_INDEXED`、孤儿可读、非法 slug `TOOL_ARGS_INVALID`；`search` 跨索引 + topics（含孤儿 topic）、`index:` / `topic:<slug>:` 前缀、4096 字节上限、大小写不敏感、不更新 `last_read`
- [x] 1.6 实现 `read(topic)` 与跨 topic `search`，跑到 1.5 绿
- [x] 1.7 lint 判据：死链 / 孤儿 / 重复标题 / 索引超限 / topic 超限 / 缺 marker / 非法行；CLI 退出码 0/1/2；`--json`
- [x] 1.8 实现 `lint_memory` 与 `minihns memory lint`，跑到 1.7 绿
- [x] 1.9 注入 lint 摘要判据（干净不显示 / 有 finding 一行）与实现
- [x] 1.10 标准文件工具判据：`Memory dir` 下的 topic 能被 `read` 与 `bash cat` 读到（默认模式、文件在工作区外），且读不触发围栏；索引链接 `topics/…` 相对 `Memory dir` 解析；注入块不出现其他绝对路径

## 2. 2B 写路径（topic CRUD + 索引维护）

- [x] 2.1 `write(topic)` 判据：新建不要求先读 / 替换已存在 topic 没读 → `WRITE_WITHOUT_READ` / 新建与更新索引行 / 容量预检先于 topic 写 / 索引写失败留孤儿并报 `TOOL_IO_FAILED` / 扁平模式 `MEMORY_NOT_INDEXED` / 索引模式裸 `append` → `MEMORY_NOT_INDEXED` / 重复标题 → `MEMORY_DUPLICATE` / title、summary 含换行被参数校验拒绝
- [x] 2.2 实现 `write_topic`（topic → 索引顺序、索引 upsert、CAS），跑到 2.1 绿
- [x] 2.3 `delete(topic)` 判据：需先 `read(topic)`、digest 不符 `STALE_EDIT`、先删索引行再删文件、索引删失败无副作用、文件删失败留孤儿可重试
- [x] 2.4 实现 `delete_topic`，跑到 2.3 绿
- [x] 2.5 `append` / `replace` 带 `topic` 判据：目标为 topic 时键是 `scope:topic`，与索引写互不干扰；标准文件工具读过 topic 仍不满足先读
- [x] 2.6 实现带 `topic` 的 `append` / `replace`，跑到 2.5 绿
- [x] 2.7 档位 / 审批 / 预算判据：`read` / `search` 只读；`write` / `delete` 在 read-only 拒绝、ask 问人、计划模式拒绝；索引 4096 / topic 16384 的 `MEMORY_FULL`
- [x] 2.8 `TOOL_OUTCOMES` 加 `MEMORY_NOT_FOUND` 与 `MEMORY_NOT_INDEXED`；词表计数与可达性判据同步

## 3. 2C 迁移（split）

- [x] 3.1 `split --dry-run` 判据：按 `##` 分节（前言进 `general`）/ 无分节按顶层 bullet（前言进 `general`，条目间散文跟随前一条）/ 散文整份 `general` / fenced code 内不切 / 条目超 32 或索引超 4096 时拒绝 / 重复标题、重复 slug、已有同名 topic 拒绝 / 缺 `--scope` 退出 2 / 打印 slug 与字节 / 不写盘 / 已有 marker 拒绝
- [x] 3.2 实现 `split_memory(..., dry_run=True)` 与 CLI，跑到 3.1 绿
- [x] 3.3 `split --write` 无损判据：按索引顺序把 topic 正文拼回与原文逐字节相等（末尾换行归一）；`##`、bullet、前言 + bullet 三种形态各一例；失败不动 `MEMORY.md`
- [x] 3.4 实现 `--write` 与「topic → 校验 → 索引」顺序，跑到 3.3 绿
- [x] 3.5 CLI 收口：`minihns memory lint` / `minihns memory split` 的帮助、退出码与项目发现根（当前目录）一致；`split` 的 `--scope` 必填

## 4. 文档

- [x] 4.1 `docs/reference/memory.md` §4 与最终实现对齐（预算、marker、读写顺序、lint、split）
- [x] 4.2 `docs/roadmap.md` 的 MEM 表把 MEM2 状态改成「apply 中 / 已归档」并补证据；`docs/CURRENT.md` 同步活动 change 与门禁读数
- [x] 4.3 若实现偏离 `docs/analysis-memory-architecture-2026-11-30.md`，同步修订并注明原因（复核：未偏离）
- [x] 4.4 工具描述更新：索引/ topic 工作流、`Memory dir`、裸 `append` 拒绝、文件工具读不满足先读

## 5. 收尾四项

- [x] 5.1 真实端点验收（OpenRouter `qwen/qwen3.8-27b`）：预置索引 + 两个 topic，模型按索引 `read(topic)` 找到事实并答对；记录会话 id 与关键行
- [x] 5.2 UAT 场次手册（`docs/verification/mem2-memory-wiki-uat.md`）五场：索引注入 / 按索引读 topic / 跨 topic 搜索 / lint 报孤儿与死链 / split 两段式；骨架已在 propose 时立好，apply 后填表；关键场次人跑，非手感场次人裁代跑
- [x] 5.3 变异测试一轮（10 种子）：marker 检测去掉 / digest 不含 topic 元数据 / 跨 topic 搜索漏 topic / 删除先删文件 / split 不校验拼接 / 索引预算放水 / 注入块不给 `Memory dir` / split 丢前言 / 裸 append 放行 / 文件工具读算先读
- [x] 5.4 Learning Gate：至少一条可复用教训（候选：派生元数据要自动维护但 lint 兜底；多文件写用「宁可孤儿不死链」的顺序——写 topic→索引、删索引→文件）
