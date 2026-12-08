# MEM3 离线巩固：带引用校验的批量记忆整理

## Why

薄化后的记忆只有 `add` / `replace` / `remove` 三个逐条动作。笔记变多后，模型要纠正矛盾、合并重复、删除过期条目，只能一条条改：中间失败会留下半整理状态，也没有任何记录说明「为什么改」。MEM3 要让模型在**会话内**用一次调用提交一批有来源引用的整理，整批要么全成、要么全不写，并留下可人工复核的审计行。

本轮最可能「做完但不对」的是**引用不被核实**：模型声称「根据用户说过的那句话」但摘录在会话里根本不存在、出现多次、过短，或只出现在模型自己的回复里。如果只信模型自述，巩固就变成另一条无依据的写入路径。因此证据校验必须由 harness 在**当前记忆正文 + 当前会话日志**上确定性完成，且不把 `model/response` 计入证据池。

## 一手调研

- DSH（`deepseek-ai/deepseek-harness@47f9438`）：仓库树**没有 memory 子系统**（唯一 `consolidated` 字样是 TUI 历史笔记）。本 change 无 DSH 对应实现，是 mini 自有扩展，结论 `deferred`。
- Anthropic《The components of agent memory》（2026-11-06）：dreaming 拿 transcript 对照笔记、纠错、合并重复、替换过期、生成新洞见；给强模型固定写入规则反而降效。→ 只定**证据与原子性**，整理内容交给模型（`simplified`）。
- Claude Managed Agents Dreams：异步、输入 store 永不修改、产出新 store、人审后采用。→ 本轮不做异步与影子 store，直接在原地整理并留审计（`deferred`）。
- Letta sleep-time：独立 agent 持写权；Hermes：薄工具、快满时模型自己 replace/add，无巩固命令；Mem0 v3：ADD-only；Karpathy Wiki lint：矛盾/过期/孤儿/缺页/缺链接。→ 取「矛盾、重复、过期」三类，不做 lint 报告与自动调度（`deferred`）。

对齐结论：DSH `deferred`（无对应模块）；Anthropic `simplified`；Claude Dreams `deferred`；其余系统只作形状参照。

## What Changes

- `memory` 工具新增 `action="consolidate"`，要求 `scope` 与 `operations`（1–32 项）；每项是 `add` / `replace` / `remove` 之一，带 `evidence`（≥12 字的原文摘录）与非空 `reason`。
- 证据校验**同时读当前记忆正文与当前会话日志**：摘录必须在当前会话日志的 `user/message` 与 `tool/result` 正文里**恰好出现一次**（`model/response` 不计入，防自证）；`add` 的重复检查、`replace` / `remove` 的目标匹配在记忆正文上进行。任一条不合法或日志不可读，整批拒绝（日志不可读返回 `TOOL_IO_FAILED`，其余返回新结果词 `MEMORY_CONSOLIDATION_REJECTED`，详情带操作序号）。
- 按现有 `add` / `replace` / `remove` 语义顺序应用；任一操作失败（重复 add、替换 0 次或多次）整批不写；最终超预算返回 `MEMORY_FULL`，但原文已超限时净变短的整批沿用 `remove` 的收缩例外；最终正文与原文相同则不写盘、不记审计。
- 成功后向 `$MINIHNS_HOME/consolidations/<session_id>.jsonl` 追加一行审计（schema、时间、scope、前后 digest、sources、operations（含逐项 reason）），O_APPEND + fsync；审计写失败返回 `TOOL_IO_FAILED`，并说明记忆已写入。
- 更新工具描述、80% 提示与截断 marker，把「先 remove」改为「先 consolidate 或 remove」。
- 不改：逐条 `add` / `replace` / `remove` 行为、两个 scope、预算常量、注入与 replay、围栏/审批/计划模式语义。

## Impact

- 代码：`src/mini_harness/tools/memory.py`（参数、批量应用、审计）、`src/mini_harness/tools/registry.py`（新结果词）、`src/mini_harness/memory.py`（截断 marker 文案）。
- 规格：`memory` delta——修改「固定 scope 上读、追加、替换」与「预算压力」两条，新增「巩固必须引用流水并经确定性校验」一条。
- 测试：seam ②（工具注册与管线）；`tests/test_memory_consolidation.py`、`tests/test_memory_tool.py`。
- 文档：`docs/verification/mem3-memory-consolidation-uat.md`；新增 ADR 0052（审计行在会话日志之外）。

## Non-goals（本轮明确不做）

- 不做 MERGE / SPLIT、自动剪枝、lint 报告、定时或后台巩固、跨 scope 合并。
- 不恢复 wiki / topic / 索引 / 检索。
- 不新增 CLI 子命令（`/memory consolidate` 仍走同一工具）。
- 不改会话事件词义、payload 或 A–F 不变量。
- 不在达到 80% 时自动触发巩固。

## 人裁决（2026-12-04）

1. **非目标**：不做双 agent / 多模型、不做定时或后台。
2. **最易假过**：引用不被核实——本轮以确定性校验堵住。
3. **一手调研**：补 Anthropic 原文与 Mem0 / Wiki lint，已完成。
4. **新机制对旧规则的外延**：新增独立审计文件 + ADR；审计行**不进会话日志**。
5. **预授权**：只做两个 scope、有界输入窗、可手动或在会话中巩固；定时另开 change。
6. **范围上限**：3 个切片；出现「改会话事件词义 / 加后台定时 / 新增运行时依赖」就停。
7. **入口与形状**：纯模型自主调用；实现为 `memory` 工具新增 `action="consolidate"`。
8. **证据形状（2026-12-04 二次裁决）**：用原文片段引用，不暴露 session id / seq；只读当前会话日志与当前记忆正文，跨会话暂不做，先看效果。
9. **本轮不做**：wiki / topic / 索引回归。
10. **取代关系**：本 change 取代遗留分支 `change/mem3-thin-consolidation` 的 CLI + 事件重放口径；该分支不在本轮合并范围，合入前由 `scripts/branch-inventory.sh` 盘点后交人处置。
