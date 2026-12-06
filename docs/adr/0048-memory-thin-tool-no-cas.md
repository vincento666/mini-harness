---
status: superseded
superseded_by: 0053
---

# 记忆写入放弃 CAS 与索引，改用唯一子串匹配

> 被 0053 **部分取代**：恢复索引 / topic；no-CAS、无先读与唯一子串匹配仍然有效。

`memory` 从「索引 + topic + 先读后写 + digest CAS」收缩为两个固定文件上的 `add` / `replace` / `remove`：`replace` / `remove` 只要求 `old_string` 在正文中恰好出现一次，不要求本会话先 `read`，也不比较 digest；字符上限改为 project 2200 / user 1375。索引、topic、lint、split 一并删除。

Considered options：保留 CAS 并强制先 `read`——否，薄工具没有只读动作，先读要另开一个接口，回到 MEM1 的复杂度；用文件锁做并发控制——否，单进程 CLI 没有并发写者，外部编辑器仍是最后写入者胜；唯一子串匹配——是，目标不存在或不唯一时安全失败，语义足够小。

Consequences：外部并发改写不再报 `STALE_EDIT`，以最后写入者为准；`replace` / `remove` 可能因文件被手改而找不到目标，模型需要重新看注入快照或让用户处理。项目记忆在显式 `--workspace` 时仍可被文件工具直接改写、绕过审批；这是「项目记忆是普通文件」的既有边界（ADR-0008），不再有 lint 事后发现索引漂移。触发条件：若出现并发写者或多 agent 同写，重新评估文件锁或 CAS。
