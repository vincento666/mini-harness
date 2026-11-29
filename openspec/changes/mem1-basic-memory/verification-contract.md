# 验证契约

**日期**：2026-11-29。这是人审的那一页；通过后进入 apply。

## 目标

会话 A 里记住的一件事，会话 B 首轮就能在上下文里看到；改或删 `MEMORY.md` 不会让旧会话的
`replay` 失配；`memory` 的写入只能在两个固定文件上发生，并受预算、档位与审批约束。

## 可观察行为

1. **加载与注入**（seam ⑥）：每轮装配前按 digest 观测两个 scope；首次、变化、压缩遮蔽后写
   `memory/loaded`；文件删除写 `removed: true`。
2. **重放**（seam ⑥）：`replay` 只用日志里的 `content` 重建，不读当前文件。
3. **工具语义**（seam ②）：`read` / `append` / `replace`；先读后写与 digest CAS；
   `replace` 目标唯一；超 8 KiB 拒绝为 `MEMORY_FULL`。
4. **边界**（seam ②）：scope 只映射两个固定路径；`read-only` 拒绝写、`ask` 先问人、
   计划模式拒绝。
5. **跨会话召回**（seam ⑥）：新 session 的首轮上下文含上一会话写入的事实。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | `tests/test_memory.py`：首轮两条 `memory/loaded` 且进入 `context/assembled`；两轮不变不重发；外部改文件下一轮重发；删除后 `removed: true` |
| 2 | 黑盒：会话加载记忆 → 改/删文件 → `replay`，`context/assembled` 逐点相等；`--resume` 不重复注入 |
| 3 | `tests/test_memory.py` + 工具单测：`WRITE_WITHOUT_READ`、`STALE_EDIT`、`EDIT_TARGET_NOT_FOUND` / `EDIT_TARGET_AMBIGUOUS`、`MEMORY_FULL` 且文件字节不变 |
| 4 | 工具管线：`read-only` → `SANDBOX_DENIES_WRITE`；`ask` → `approval/request` → `DENIED_BY_APPROVAL`；计划模式 → `DENIED_BY_PLAN`；参数里没有路径字段 |
| 5 | 黑盒：两次独立 `run`（同一 `$MINIHNS_HOME` 与发现根），第二次首轮 `memory/loaded` 的 `content` 含第一次写入的事实 |

## 坏法清单（变异种子）

1. 只在会话启动加载一次——会话内写入对后续轮不可见。
2. `replay` 用当前文件重算——改文件后旧日志 `context/assembled` 失配。
3. digest 不变仍每轮重发——上下文被重复记忆撑大。
4. 写工具不校验「本会话先读」——模型可以盲写，CAS 形同虚设。
5. 预算只在加载截断、写入不拒绝——文件无限增长，最终每轮都被截断。
6. 项目记忆锚会话工作区——默认模式下每会话一份，跨会话召回失败。
7. 渲染不转义 `</system-reminder>`——记忆正文能提前关闭框架。
8. 计划模式没拦 `memory`——计划阶段就能改持久事实。

## 不验什么

- 向量检索 / embedding（`search` 留接口不实现）。
- 自动抽取、每轮总结、MEM2 定时巩固。
- 斜杠命令 `/memory` `/remember` `/forget`（另开 change）。
- 父目录链（Codex / Pi 的 root→cwd 合并）与 monorepo 的多层记忆。
- 多宿主同时写同一 `MEMORY.md` 的并发保证（原子写只防半份，不防丢更新）。
- Windows 上的路径大小写与符号链接细节（跑既有跨平台判据，不新增平台专属断言）。

## 待裁决

- 无。四项已于 2026-11-29 定：项目锚发现根（五家主流调研）、每轮 digest、专用边界 + `ask`、
  8 KiB / scope。
