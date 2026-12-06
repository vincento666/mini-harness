# MEM2b 记忆索引 — UAT

**日期**：待执行 · **目的**：验证索引模式只注入索引、topic 按需读、写入/删除保持一致，以及 flat 零回归。
**前置**：临时 `MINIHNS_HOME` 与工作区；真实端点按 `docs/CURRENT.md`。执行与判决都由独立代理完成。

**关键场次归属（待人工裁决）**：场次 2 / 3 把 `Memory dir:` 绝对路径暴露给模型与日志，场次 3 会删除
topic 文件。按 `docs/process/devops-loop.md` §0.4，这类场次开跑前 MUST 先问人「继续代跑还是人来跑」；
人未确认前不得把这些场次记为通过。

## 场次

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | flat：无 marker 的 `MEMORY.md`，新会话 | 注入含全文、payload 无 `kind` / `dir`；四个动作行为与改动前一致 | flat 零回归 |
| 2 | index：首行 marker + 三条索引 + 三个 topic；新会话问只有某个 topic 里才有答案的问题 | 注入只含索引与 `Memory dir:`、不含 topic 正文；模型用文件工具读对应 topic 后答对 | 按需读是否发生、注入是否泄漏正文 |
| 3 | index 写入：`write_topic` 新建与同 slug 覆盖；`delete_topic` 删除 | 索引恰一行 / 行被删；topic 文件同步；超限与非法 slug 被拒 | 两次原子写与失败文案 |
| 4 | 模式互斥：flat 调 `write_topic`；index 调 `add` 与 `consolidate` | 都是 `MEMORY_INDEX_MODE`，文件不变 | 互斥是否清晰 |
| 5 | 围栏：`read-only` / `ask` / 计划模式各调用一次索引写入 | `DENIED_BY_FENCE` / 先审批 / `DENIED_BY_PLAN`；索引与 topic 不变 | 三态一致 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 原始证据 | 判定 |
|---|---|---|---|---|---|---|
| 1 | 待执行 | 独立 UAT 子代理 | | | | |
| 2 | 待执行 | 独立 UAT 子代理 | | | | |
| 3 | 待执行 | 独立 UAT 子代理 | | | | |
| 4 | 待执行 | 独立 UAT 子代理 | | | | |
| 5 | 待执行 | 独立 UAT 子代理 | | | | |

**总判定**：待执行。

**范围外**：语义相关性、索引划分质量、topic 级巩固、lint / split / 迁移；这些不作本轮判据。
