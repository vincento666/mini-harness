# mem3-memory-consolidation — UAT 场次手册

**状态**：骨架（待 apply 后由独立代理执行与判决；涉及数据丢失/不可逆的场次先问人）。

**前置**：`MINIHNS_HOME` 指向临时目录；项目记忆用临时工作区；真实端点场次按 `docs/CURRENT.md` 的可用端点与密钥变量跑。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 真实端点：在开场用户消息里放两份相互矛盾的原文（不要只靠 `memory/loaded`），开新会话让模型用 `memory(action="consolidate")` 纠正，每项引用用户消息或工具结果里出现过的原文摘录 | 结果为 `OK`；文件只剩纠正后的内容；`$MINIHNS_HOME/consolidations/<session_id>.jsonl` 新增一行，`operations` 与文件变化一致 | 模型是否引用真实原文而非自己的复述；摘录是否都能在日志里唯一命中 |
| 2 | 伪造/自证引用：让模型提交日志里不存在的摘录，或只把本步模型回复里的复述当证据（或注入固定 provider 触发同一调用） | 结果 `MEMORY_CONSOLIDATION_REJECTED`；文件字节不变；审计文件不新增 | 拒绝详情是否带操作序号；是否整批拒绝而非部分写入 |
| 3 | 逐条动作回归：同一预置文件分别跑 `add` / `replace` / `remove` | 每次结果与改动前语义一致；不产生 `consolidations/` 目录；事件序列无新增类型 | 默认路径是否零副作用 |
| 4 | 接近上限：把 project 记忆推到 80% 以上再 `add` | 成功结果含百分比与「先 consolidate 或 remove 旧条目」 | 提示是否与工具描述一致 |
| 5 | 审计核对：跑一次成功巩固后由人打开审计行 | 恰一行 JSON；含 `schema_version` / `ts` / `session_id` / `scope` / `before_digest` / `after_digest` / `sources` / `operations`（每项含 `reason`）；会话日志里没有新增事件 | 审计是否被误写进会话日志或注入上下文 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 原始证据 | 判定 |
|---|---|---|---|---|---|---|
| 1 | 待执行 | 独立 UAT 子代理 | | | | |
| 2 | 待执行 | 独立 UAT 子代理 | | | | |
| 3 | 待执行 | 独立 UAT 子代理 | | | | |
| 4 | 待执行 | 独立 UAT 子代理 | | | | |
| 5 | 待执行 | 独立 UAT 子代理 | | | | |

**总判定**：待执行。
