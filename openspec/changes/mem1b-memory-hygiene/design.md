# 设计

## D1 `search` 的形状

- 参数：`action="search"` + `scope` + `query`（非空、≤ 200 字符）。
- 行为：`store.read(scope)` 取全文（> 64 KiB → `MEMORY_FULL`）；按行 `casefold()` 子串匹配；返回 `行号: 原文`，行号从 1 开始。
- 上限：**40 条匹配、输出 4096 字节**；超出加 `（结果已截断，缩小 query）`。
- 只读：`mutates()` 对 `read` / `search` 都返回 False；`judge_fence` 不看它；计划模式放行。
- **不替代 `read`**：不写 `last_read`。`search` 只看到匹配行，不能作为 CAS 的读依据；否则模型可以「search 一下 → append」绕过全文读。
- 无匹配：`未找到匹配：{query}`；文件不存在：`（空记忆）`。
- 不支持正则：避免 ReDoS 与转义歧义；子串足够。
- 空 query：`model_validator` 拒绝（参数校验失败，不产生结果词）。

## D2 重复 `append`

- 归一：`needle = content.strip()`；`haystack = "\n" + 现有正文 + "\n"`；若 `"\n" + needle + "\n"` 是 `haystack` 的子串 → 已有完整行/块。
- 命中：`MEMORY_DUPLICATE`，不写盘，`last_read` 不变（digest 没变，后续 `append` 仍可用）。
- 只做精确匹配；不做空白折叠、不做大小写折叠、不做语义相似——改述去重是 MEM2 的 `MERGE`。
- 多行块按整块匹配；`content` 末尾换行不影响（`strip`）。

## D3 预算反馈

- 写入成功：`已更新 {display}：{n}/{MEMORY_BUDGET} 字节（{pct}%）`；`pct = min(100, n * 100 // MEMORY_BUDGET)`。
- `pct >= 80`：追加 `。接近上限，先用 replace 合并或删除旧条目再 append`。
- `read`：若 `len(content.encode("utf-8")) > MEMORY_BUDGET`，正文末尾追加
  `\n\n（提示：{n} 字节已超过每轮注入预算 {MEMORY_BUDGET} 字节；注入只含前 {MEMORY_BUDGET} 字节，可用 search 定位。）`。
- `MEMORY_FULL` 语义不变（仍是硬拒绝）。

## D4 截断 marker

`render_memory` 的 marker 改为：

`Memory budget: truncated {path} to {MEMORY_BUDGET} bytes. Use memory(action="search") to locate a line, or memory(action="read") to load the full file.`

只影响渲染文本；`memory/loaded.content` 落盘随之变化，但 `replay` 用同一条记录，不读文件。

## D5 工具描述

在现有 `DESCRIPTION` 后补：只记跨会话仍有用的隐性规则、决策与坑；一行一条；不记临时状态、能从代码/仓库直接读出的事实、密钥；更新旧事实用 `replace`，别重复 `append`。**不写「只能记失败教训」这类硬限制**（CL-Bench 的教训）。

## D6 结果词与可达性

- `tools/registry.py` 的 `TOOL_OUTCOMES` 增加 `MEMORY_DUPLICATE`；`tests/test_tool_registry.py` 的计数同步。
- `tests/test_vocabulary_reachability.py` 增加一次重复 `append`，确保新词可达。
- 按调用判 mutates 的机制不变：`MemoryArgs.per_call_mutates = True`，`mutates()` 改为 `action not in {"read", "search"}`。

## D7 兼容性

- 无新事件类型；`memory/loaded` 的 schema 不变（`content` 文本变化）。
- `replay` 仍只用日志；`search` 只读文件，不写日志、不改进上下文。
- 旧测试对 marker / 写结果文案的精确断言需要同步更新。
