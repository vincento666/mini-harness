# mem1b-memory-hygiene — UAT 场次手册（已代跑，非手感；待人跑复核）

**状态**：**已代跑（2026-11-30，agent；非手感）→ 人裁（2026-11-30）接受代跑作为验收**。判的是「记忆长大之后的手感」：找得到、不重复、知道快满了、截断后知道下一步。

> **人裁记录（2026-11-30）**：用户明确「接受代跑作为验收」。本手册保留为非手感口径；日后若补跑 tty，读数与结论追加在「观察记录」，不推翻本条裁定。

**注意**：`search` 是子串匹配，不是语义检索；大小写不敏感；用 `行号: 原文` 返回。

## 跑之前的准备

```bash
cd /Users/vincento/work/develop/mini-harness
rm -rf .tmp/uat-mem1b && mkdir -p .tmp/uat-mem1b/{ws1,ws2,ws3,ws4,ws5,s1,s2,s3,s4,s5}

# 场 1：三条含 pnpm 的记忆（大小写混用）
printf -- '- 包管理器：pnpm\n- PNPM 的锁文件是 pnpm-lock.yaml\n- 构建命令：pnpm build\n' > .tmp/uat-mem1b/ws1/MEMORY.md

# 场 2：一条已有记忆
printf -- '- 项目用 pnpm\n' > .tmp/uat-mem1b/ws2/MEMORY.md

# 场 3：7000 字节（85%）
python3 -c "open('.tmp/uat-mem1b/ws3/MEMORY.md','w').write('- ' + 'x'*6997 + '\n')"

# 场 4：9000 字节（超过 8192 注入预算）
python3 -c "open('.tmp/uat-mem1b/ws4/MEMORY.md','w').write('- ' + 'x'*8997 + '\n')"

# 场 5：100 行都含 pnpm
python3 -c "open('.tmp/uat-mem1b/ws5/MEMORY.md','w').write(''.join(f'- pnpm 事实 {i} ' + 'x'*40 + '\n' for i in range(100)))"

# fixture：场 1（read + search）
cat > .tmp/uat-mem1b/f1.json <<'JSON'
[
  {"content":"","finish_reason":"tool_calls","tool_calls":[
    {"id":"c1","name":"memory","arguments":{"action":"read","scope":"project"}},
    {"id":"c2","name":"memory","arguments":{"action":"search","scope":"project","query":"pnpm"}}]},
  {"content":"好","finish_reason":"stop"}
]
JSON

# fixture：场 2（read + 重复 append + 改述 append）
cat > .tmp/uat-mem1b/f2.json <<'JSON'
[
  {"content":"","finish_reason":"tool_calls","tool_calls":[
    {"id":"c1","name":"memory","arguments":{"action":"read","scope":"project"}}]},
  {"content":"","finish_reason":"tool_calls","tool_calls":[
    {"id":"c2","name":"memory","arguments":{"action":"append","scope":"project","content":"- 项目用 pnpm\n"}}]},
  {"content":"","finish_reason":"tool_calls","tool_calls":[
    {"id":"c3","name":"memory","arguments":{"action":"append","scope":"project","content":"- 包管理器是 pnpm\n"}}]},
  {"content":"好","finish_reason":"stop"}
]
JSON

# fixture：场 3（read + 小 append）
cat > .tmp/uat-mem1b/f3.json <<'JSON'
[
  {"content":"","finish_reason":"tool_calls","tool_calls":[
    {"id":"c1","name":"memory","arguments":{"action":"read","scope":"project"}}]},
  {"content":"","finish_reason":"tool_calls","tool_calls":[
    {"id":"c2","name":"memory","arguments":{"action":"append","scope":"project","content":"- 新事实\n"}}]},
  {"content":"好","finish_reason":"stop"}
]
JSON

# fixture：场 4（read）
cat > .tmp/uat-mem1b/f4.json <<'JSON'
[
  {"content":"","finish_reason":"tool_calls","tool_calls":[
    {"id":"c1","name":"memory","arguments":{"action":"read","scope":"project"}}]},
  {"content":"好","finish_reason":"stop"}
]
JSON

# fixture：场 5（search）
cat > .tmp/uat-mem1b/f5.json <<'JSON'
[
  {"content":"","finish_reason":"tool_calls","tool_calls":[
    {"id":"c1","name":"memory","arguments":{"action":"search","scope":"project","query":"pnpm"}}]},
  {"content":"好","finish_reason":"stop"}
]
JSON
```

## 场次

| # | 跑法 | 判据 |
|---|---|---|
| 1 | 场 1 加 `--sandbox read-only`（证明 `search` 只读放行） | `search` 结果含 `2: ` 与 `PNPM`（大小写不敏感）；`read` 仍是 `OK` |
| 2 | 场 2 用 `--sandbox workspace-write` | 第一次 `append` 是 `MEMORY_DUPLICATE`；第二次（改述）是 `OK`；文件最终两行 |
| 3 | 场 3 | `append` 结果是 `OK`，含 `（85%）` 与「接近上限」 |
| 4 | 场 4 | 会话日志 `memory/loaded.truncated=true`，content 含 `memory(action="search")` 与 `memory(action="read")`；`read` 结果末尾含「注入只含前 8192 字节」 |
| 5 | 场 5 | `search` 输出最多 4096 字节，带「结果已截断，缩小 query」 |

逐场命令（每场独立 `--session-dir`）：

```bash
uv run minihns run -p "跑一条命令" --provider mock --fixture .tmp/uat-mem1b/f1.json --workspace .tmp/uat-mem1b/ws1 --session-dir .tmp/uat-mem1b/s1 --sandbox read-only --yes
uv run minihns run -p "跑一条命令" --provider mock --fixture .tmp/uat-mem1b/f2.json --workspace .tmp/uat-mem1b/ws2 --session-dir .tmp/uat-mem1b/s2 --sandbox workspace-write --yes
uv run minihns run -p "跑一条命令" --provider mock --fixture .tmp/uat-mem1b/f3.json --workspace .tmp/uat-mem1b/ws3 --session-dir .tmp/uat-mem1b/s3 --sandbox workspace-write --yes
uv run minihns run -p "跑一条命令" --provider mock --fixture .tmp/uat-mem1b/f4.json --workspace .tmp/uat-mem1b/ws4 --session-dir .tmp/uat-mem1b/s4 --sandbox workspace-write --yes
uv run minihns run -p "跑一条命令" --provider mock --fixture .tmp/uat-mem1b/f5.json --workspace .tmp/uat-mem1b/ws5 --session-dir .tmp/uat-mem1b/s5 --sandbox workspace-write --yes
```

## 代跑记录（2026-11-30，agent；**非手感验收**）

| # | session | 读数 | 判定 |
|---|---|---|---|
| 1 | `4208bf3d…` | `read` `OK` 88 字节；`search` `OK` 96 字节，三行含 `2: - PNPM …`（大小写不敏感） | 通过 |
| 2 | `8c216240…` | 第一次 `append` → `MEMORY_DUPLICATE`；第二次（改述）→ `OK`；文件两行 | 通过 |
| 3 | `2af35a13…` | `append` → `OK`，`7012/8192（85%）` + 「接近上限」 | 通过 |
| 4 | `cf99dabe…` | `memory/loaded.truncated=true`，8192 字节；marker 含 `memory(action="search")` / `memory(action="read")`；`read` 结果尾部含注入预算提示（经单条剪枝仍保留，带 spill 指针） | 通过 |
| 5 | `606a986c…` | `search` 输出 **4047 字节**（≤ 4096），65 条匹配，带「结果已截断」 | 通过 |

**结论**：五场机制全部成立。**2026-11-30 人裁：接受代跑作为验收**（口径仍标非手感）。日后补跑 tty 时按上表复核 `wc -c`、结果词与文件内容即可。

## 观察记录

（人跑后填：日期、会话 id、每场结果词与关键行、任何偏差。）

## 已知边界

- `search` 只做子串，不做语义相似；中文不分词。
- 精确去重不拦改述；同一事实换说法仍会重复，靠 MEM2 的 `MERGE` 治理。
- 场 3/4 的大文件是手写构造，不经过 `memory` 工具，`truncated` 与 `read` 提示是兜底路径。
