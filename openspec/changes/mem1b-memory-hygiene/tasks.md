# Tasks

## 1. 实现（TDD，一次切片）

- [ ] 1.1 `search` 判据：按行定位 / 大小写不敏感 / 40 条与 4096 字节上限 / 无匹配 / 空 query 拒绝 / 不更新 `last_read`
- [ ] 1.2 实现 `search`（`tools/memory.py` + `MemoryArgs`），跑到 1.1 绿
- [ ] 1.3 重复 `append` 判据：完整行与完整块命中 `MEMORY_DUPLICATE`；改述不误杀；文件不变
- [ ] 1.4 实现精确去重，跑到 1.3 绿
- [ ] 1.5 预算反馈判据：写入含 `N/8192（P%）`；≥80% 提示；`read` 超 8192 字节末尾提示
- [ ] 1.6 实现预算反馈，跑到 1.5 绿
- [ ] 1.7 截断 marker 判据与实现：marker 含 `memory(action="search")` 与 `memory(action="read")`
- [ ] 1.8 工具描述补「记什么」；判据断言四个关键短语存在
- [ ] 1.9 `TOOL_OUTCOMES` 加 `MEMORY_DUPLICATE`；词表计数与可达性判据同步

## 2. 文档

- [ ] 2.1 `docs/reference/memory.md` 增补 search / 去重 / 预算反馈 / 截断提示
- [ ] 2.2 `docs/analysis-memory-architecture-2026-11-30.md` 与最终实现对齐（若有偏差）

## 3. 收尾四项

- [ ] 3.1 真实端点验收（OpenRouter `qwen/qwen3.8-27b`：让模型 search 一条已有记忆并据此回答）
- [ ] 3.2 UAT 验收（人跑；场次手册 `docs/verification/mem1b-memory-hygiene-uat.md`）
- [ ] 3.3 变异测试一轮（记录 `docs/verification/mem1b-memory-hygiene-mutation.md`）
- [ ] 3.4 Learning Gate
