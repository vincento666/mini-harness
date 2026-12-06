# Tasks: MEM2b 记忆索引与按需读取

## 0. 门槛与证据

- [ ] 0.1 记录需求证据：统计本机会话日志里的 `MEMORY_FULL` 与 `truncated: true`；没有日志时如实写「未取得」，触发条件记为人裁提前（2026-12-06）

## 1. 存储与注入（切片 1）

- [ ] 1.1 红：marker 只认首行；索引模式渲染含 `Memory dir:` 且不含 topic 正文；flat 渲染与 payload 逐字节不变（seam ①/③）
- [ ] 1.2 绿：`MemoryDocument.indexed`、索引渲染、`memory/loaded` 的 `kind` / `dir`；冻结与遮蔽重发沿用（seam ①/③）

## 2. 工具动作（切片 2）

- [ ] 2.1 红：`write_topic` 新建 / 同 slug 覆盖并 upsert 索引；`delete_topic` 删索引行再删文件；索引超限、topic 超 16 KiB、slug / title / summary 非法；flat 下拒绝；index 下 `add` / `replace` / `remove` / `consolidate` 拒绝（seam ②）
- [ ] 2.2 绿：参数模型与互斥校验、`MEMORY_INDEX_MODE`、两次原子写与失败文案、三态围栏（seam ②）
- [ ] 2.3 回归：flat 的四个动作字节与事件序列不变，不读日志、不建 topic 目录（seam ②）

## 3. 提示面与记账（切片 3）

- [ ] 3.1 红：`DESCRIPTION` 说明两种模式、按需读路径与模式互斥；80% 提示在索引模式指向 `delete_topic`（seam ②）
- [ ] 3.2 绿：更新 `DESCRIPTION`、`docs/reference/memory.md`、`docs/roadmap.md`（MEM2b 行）
- [ ] 3.3 新增 `docs/adr/0053-memory-index-lazy-topics.md`，把 ADR-0048 标 `superseded`
- [ ] 3.4 确认没有新增运行时依赖、没有改 A–F 不变量

## 4. 收尾

- [ ] 4.1 真实端点验收（索引注入、按需读 topic、写入/删除、flat 回归）
- [ ] 4.2 UAT 验收（独立代理跑与判决；场次手册 `docs/verification/mem2b-memory-index-uat.md`）
- [ ] 4.3 变异测试一轮（记录 `docs/verification/mem2b-memory-index-mutation.md`）
- [ ] 4.4 Learning Gate
