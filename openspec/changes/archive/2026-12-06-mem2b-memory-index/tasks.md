# Tasks: MEM2b 记忆索引与按需读取

## 0. 门槛与证据

- [x] 0.1 记录需求证据：统计本机会话日志里的 `MEMORY_FULL` 与 `truncated: true`；本机 `$MINIHNS_HOME` 无 sessions 日志，记为「未取得」，触发条件记为人裁提前（2026-12-06）

## 1. 存储与注入（切片 1）

- [x] 1.1 红：marker 只认首行（允许可选 BOM 与行尾 `\r`）；索引行按整行识别，散文里的同链接不改写；索引模式渲染含转义后的 `Memory dir:` 且记忆正文不含 topic 正文；flat 渲染与 payload 逐字节不变（seam ①/③）
- [x] 1.2 绿：`MemoryDocument.indexed`、`MemoryStore.topic_dir` / `topic_path`、索引渲染、`memory/loaded` 的 `kind` / `dir`；冻结与遮蔽重发沿用（seam ①/③）

## 2. 工具动作（切片 2）

- [x] 2.1 红：`write_topic` 新建 / 同 slug 覆盖并 upsert 索引；同 slug 两行合并且保留首个位置；`delete_topic` 先删索引行再删文件，topic 文件已缺失仍返回 `OK`；索引超限（含 marker 行）、topic 超 16 KiB、slug / title / summary 非法；两个新动作不要求先读、无 digest CAS；flat 下拒绝索引动作；index 下 `add` / `replace` / `remove` / `consolidate` 拒绝并给出固定详情；同步 `test_tool_registry.py` 与 `test_vocabulary_reachability.py`（seam ②）
- [x] 2.2 绿：参数模型与互斥校验、`MEMORY_INDEX_MODE`、两次原子写与失败文案、三态围栏（seam ②）
- [x] 2.3 回归：flat 的四个动作字节与事件序列不变，不读日志、不建 topic 目录（seam ②）

## 3. 提示面与记账（切片 3）

- [x] 3.1 红：`DESCRIPTION` 说明两种模式、按需读路径与模式互斥；80% 提示在索引模式指向 `delete_topic`（seam ②）
- [x] 3.2 绿：更新 `DESCRIPTION`、`docs/reference/memory.md`、`docs/roadmap.md`（MEM2b 行，并同步 MEM2 行与 MEM4 的「前提（索引）仍不存在」）
- [x] 3.3 新增 `docs/adr/0053-memory-index-lazy-topics.md`：**部分取代** 0048（恢复索引 / topic，保留 no-CAS 与无先读）；在 0048 的 `Status` 标明被部分取代
- [x] 3.4 归档 sync 时按 design §7 改写主规格 Purpose，去掉过时的 CAS / 8 KiB 表述
- [x] 3.5 确认没有新增运行时依赖、没有改 A–F 不变量

## 4. 收尾

- [x] 4.1 真实端点验收（OpenRouter qwen/qwen3.8-27b；索引注入、按需读 topic、写入/删除；`docs/verification/mem2b-memory-index-real-endpoint.md`）
- [x] 4.2 UAT 验收（独立代理跑与判决；5 场 PASS WITH FINDINGS：场 5 的 ask / 计划态未跑；`docs/verification/mem2b-memory-index-uat.md`）
- [x] 4.3 变异测试一轮（7/7 杀死，记录 `docs/verification/mem2b-memory-index-mutation.md`）
- [x] 4.4 Learning Gate：NO-PROMOTION（收件箱仍超 15 条，先消化；F1「marker 可由 replace 写入」记入 UAT，不晋升）
