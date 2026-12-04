# Tasks: MEM3 离线巩固

## 1. 证据与批量纯逻辑（切片 1）

- [x] 1.1 红：摘录在**用户消息与工具结果正文**里恰好一次才通过；0 次、多次、少于 12 码点、只出现在 `model/response` 或 compaction 摘要都失败；日志缺失 / 坏行分别归类（seam ②）
- [x] 1.2 绿：实现日志文本索引与证据匹配（只读 `env.log.path`；`user/message` / `tool/result` 的 `content`；先判文件存在）（seam ②）
- [x] 1.3 红：批量按 `add` / `replace` / `remove` 语义顺序应用；重复 add、replace 0 次 / 多次、remove 0 次 / 多次都使整批失败；失败后内存副本不被部分修改（seam ②）
- [x] 1.4 绿：实现批量应用，返回最终正文或「失败序号 + 原因」；不写盘（seam ②）
- [x] 1.5 判据：上述红测试全部先红后绿；失败时文件字节不变、审计目录不存在

## 2. 工具与审计（切片 2）

- [x] 2.1 红：成功 batch 写入正文、结果 `OK`、`consolidations/<session_id>.jsonl` 恰一行且字段齐全；前后 digest 与文件变化一致；会话日志事件数与 `replay` 上下文不变；测试显式把 `contracts_home` 指到 `tmp_path`（seam ②）
- [x] 2.2 绿：`MemoryArgs` 增加 `consolidate` / `operations`；工具分支接入纯函数、原子写、审计追加与 `approval_detail`；`registry.py` 增加 `MEMORY_CONSOLIDATION_REJECTED`（seam ②）
- [x] 2.3 红：工具层 `MEMORY_CONSOLIDATION_REJECTED` 映射；参数互斥与 `operations` 0 / 33、`reason` 空白 → `TOOL_ARGS_INVALID`；超预算与净变短例外；无变化；日志不可读；审计目录不可写；read-only / ask / 计划模式三态（seam ②）
- [x] 2.4 绿：补 `model_validator`、预算例外、审计失败文案与三态路径；逐条 `add` / `replace` / `remove` 默认路径回归，保证不读日志、不建审计目录（seam ②）

## 3. 提示面与记账（切片 3）

- [x] 3.1 红：`DESCRIPTION` 含 `consolidate` 与「用户消息 / 工具结果的原文摘录」规则；80% 提示与截断 marker 改为「先 consolidate 或 remove」；逐条 `add` 行为不变（seam ②）
- [x] 3.2 绿：更新 `DESCRIPTION`、`_write_result` 与 `render_memory` 措辞（seam ②）
- [x] 3.3 新增 `docs/adr/0052-consolidation-audit-outside-session-log.md`（1–3 句 + Status）；确认没有新增运行时依赖、没有改 A–F
- [x] 3.4 同步 `docs/roadmap.md` 的 MEM3 出口判据与 `docs/reference/memory.md` 的工具表；记录本 change 取代 `change/mem3-thin-consolidation`

## 4. 收尾

- [x] 4.1 真实端点验收
- [x] 4.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/mem3-memory-consolidation-uat.md`）
- [x] 4.3 变异测试一轮（记录 `docs/verification/mem3-memory-consolidation-mutation.md`）
- [x] 4.4 Learning Gate
