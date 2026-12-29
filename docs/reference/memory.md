# 记忆：薄工具、索引模式与两个固定 scope

**定位**：对外行为以 `openspec/specs/memory/spec.md` 为准；本文记录「为什么这样」与代码落点。
2026-12-01 记忆层收缩为 Hermes 同形的薄工具；2026-12-06（MEM2b）只恢复「索引 + topic 按需读」，
不恢复 lint / split / CAS / 只读动作。

## 1. 形状

- 两个工具：`memory` 在 flat 做 `add` / `replace` / `remove` / `consolidate`、索引模式做
  `delete_topic`；`memory_write_topic`（五字段全必填）只做索引模式下的 topic 写入。没有 `read` /
  `search` / lint。
- 索引模式由 `MEMORY.md` 首行 `<!-- mini-memory-index v1 -->` 打开（允许 BOM / CRLF）；topic 在
  project `<发现根>/.minihns/memory/topics/<slug>.md`、user `$MINIHNS_HOME/memory/topics/<slug>.md`，
  用标准文件工具按注入的 `Memory dir:` 读。
- 两个固定索引文件，`scope` 只映射它们，不接受路径：
  - project：`<发现根>/MEMORY.md`（默认模式是启动目录；显式 `--workspace` 时就是该目录）
  - user：`$MINIHNS_HOME/MEMORY.md`（默认 `~/.mini-harness/MEMORY.md`）
- 会话开始冻结注入：每个 scope 一条 `memory/loaded`，之后文件变化不重发；压缩遮蔽后重读当前文件重发一次。
  索引模式只注入索引与 `Memory dir:`，不注入 topic 正文。
- 预算按字符：project **2200**、user **1375**（Hermes 同形，索引模式含 marker 行）；单 topic **16 KiB**
  UTF-8 字节；超限写 `MEMORY_FULL`，`remove` 的缩短写入例外。
- `replay` 只用日志里的 `content`，不读当前文件。

## 2. 为什么保留工具

用户级记忆在 `$MINIHNS_HOME`，围栏工作区之外，文件工具写不到；项目级记忆是普通文件，工作区覆盖发现根时
本来就能用文件工具读写。保留一个薄工具，是给围栏外的那一份留固定入口，不是另造一套文件系统。

默认会话模式的工作区是 `$MINIHNS_HOME/workspaces/<session_id>/`，发现根是启动目录，两者不重合；所以
「项目记忆用文件工具随便写」只在显式 `--workspace` 时成立。项目记忆不搬进会话工作区——那会变成会话级记忆。

## 3. 工具契约

| action | 必填 | 行为 | 失败 |
|---|---|---|---|
| `add` | `content` | 追加一条；完整行/块完全相同时拒绝 | `MEMORY_DUPLICATE` |
| `replace` | `old_string` / `new_string` | 唯一子串替换（`new_string` 可为空串） | 0 次 `EDIT_TARGET_NOT_FOUND`；多次 `EDIT_TARGET_AMBIGUOUS` |
| `remove` | `old_string` | 删除唯一子串；整行删除时连同行尾换行，不残留空行 | 同上 |
| `consolidate` | `operations`（1-32 项） | 每项 `add` / `replace` / `remove` 都要带 `evidence` 与非空 `reason`；整批原子 | 证据不成立或任一操作失败 `MEMORY_CONSOLIDATION_REJECTED`；超预算 `MEMORY_FULL` |
| `memory_write_topic` | `scope` / `topic` / `title` / `summary` / `content` | 原子写 topic，再 upsert 索引行；同 slug 原位替换、多行合并 | 索引或 topic 超限 `MEMORY_FULL`；第二笔失败 `TOOL_IO_FAILED` 且说明 topic 已写入 |
| `delete_topic` | `topic` | 先删索引行，再删 topic 文件；文件已缺失也算成功 | 索引无此 slug `EDIT_TARGET_NOT_FOUND`；第二笔失败 `TOOL_IO_FAILED` 且说明索引已更新 |

- 这些动作都不要先读，都不做 digest CAS；外部并发改写以最后写入者为准，唯一子串匹配让替换/删除在目标
  不存在或不再唯一时安全失败。
- 它们都算写：`read-only` → `DENIED_BY_FENCE`；`ask` → `approval/request`。计划模式**不**额外拒绝它们（ADR-0077 只硬拦 `subagent` / `team_spawn` / `team_stop`），写类交由审批与沙箱。
- 模式互斥：flat 下调用 `memory_write_topic` / `delete_topic`、索引模式下四个 flat 动作都返回
  `MEMORY_INDEX_MODE`；`consolidate` 只支持 flat（topic 级巩固 deferred）。
- `consolidate` 的证据只认当前会话日志里 `user/message` 与 `tool/result` 的 `content`，且必须恰好出现一次；
  `model/response` 不计入，防止模型先自述再引用。成功后向
  `$MINIHNS_HOME/consolidations/<session_id>.jsonl` 追加一行审计（前后 digest、sources、operations），
  审计不进会话日志、不参与注入与 `replay`（ADR-0052）。
- 成功结果：`N/<上限> 字符（P%）`；`P >= 80` 提示先 `consolidate` 或 `remove` 旧条目。
- 原子写：同目录临时文件 + fsync + `os.replace`。

## 3.5 会话流水召回（MEM4）

- 新工具 `recall(query, limit=5)`：只读、默认关闭（`[memory] recall = false`；关闭时不进工具表）。
- 只扫当前 `session_dir`；只认 `session/start.project_root`（发现根 = 启动目录）与当前会话相等的日志；
  排除当前会话；没有 `project_root` 的旧日志跳过，不拿 `workspace` 兜底。
- 可搜 `user/message` / `tool/result` / `model/response` 的 `payload.content`；字面、大小写不敏感、
  空白弹性；先对整条正文脱敏（六类已知形状）再取 **200** 码点片段；最多扫 **200** 份；按 `ts` 倒序。
- 结果形如 `session_id#seq [type] ts — 片段`，作为普通 `tool/result` 进当前日志；`replay` 不变。
- 已知限制（UAT F1）：`run` 的初始 prompt 只在 `session/start.prompt`，不产生 `user/message`，所以纯
  `run` 会话的用户原话不可召回；`chat` / `host` 的 `user/message` 可召回。
- DSH 的 FTS5 索引、相关性排序、分页与投影过滤都简化掉了，代价与触发条件见 ADR-0054。

## 4. 注入与状态

`_maybe_emit_memory(env, turn_id)` 在每个 turn 装配前调用：

1. 每个 scope `load` 当前文件；不存在就跳过（会话开始不存在的文件，会话中新建也不注入）。
2. 已有可见 `memory/loaded` 且未被压缩遮蔽 → 跳过（冻结）。
3. 没有可见记录或被遮蔽 → 写一条 `memory/loaded`：

```json
{
  "turn_id": "s1",
  "scope": "project",
  "path": "MEMORY.md",
  "digest": "sha256:…",
  "bytes": 123,
  "truncated": false,
  "kind": "index",
  "dir": "/abs/path/memory/topics",
  "content": "<system-reminder>…Memory dir: …</system-reminder>"
}
```

`MemoryState` 只有 `last_seq` 与 `absent`；resume 时 `_adopt_memory` 从最后一条可见记录回填，旧日志的
`removed: true` 视为未注入，`kind` / `dir` / `topics` 多出来也不影响。渲染转义 `</system-reminder>`；
flat 不写绝对路径，索引模式写一行 `Memory dir:`（同样转义）。

## 5. 代码落点

| 关注点 | 落点 |
|---|---|
| store 与渲染 | `src/mini_harness/memory.py` |
| 注入与状态 | `loop/turn_loop.py`：`_maybe_emit_memory`、`_adopt_memory`、`MemoryState` |
| 折叠 | `events/fold.py` 的 `memory/loaded` 分支；`events/vocabulary.py` |
| 工具 | `tools/memory.py`；`config/assembly.py` 注册；`tools/dispatch.py` 的按调用 `mutates` |
| 召回 | `src/mini_harness/recall.py`（扫描/过滤/脱敏/片段）；`tools/recall.py`；`[memory] recall` |
| 构造点 | `turn_loop.run_session`、`cli/main.py`、`session/host.py`、`tools/subagent.py` |

## 6. 与主流的对照（2026-12-01 核）

| 系统 | 记忆形态 | 工具 |
|---|---|---|
| Hermes Agent | `MEMORY.md` 2200 字符 / `USER.md` 1375 字符，会话开始冻结快照 | `add` / `replace` / `remove` |
| Claude Code | `~/.claude/projects/<project>/memory/MEMORY.md`，注入前 200 行 / 25 KB | 标准文件工具 |
| Codex | `~/.codex/memories/`，后台整理 | 无独立工具 |

DSH 没有独立 memory 子系统；这条是 mini 的扩展，不是对齐项。

## 7. 历史与未实现

- MEM1 / MEM1b / MEM2 的索引、topic、lint、split、CAS 已由 `memory-thin-tool` 删除；历史规格在
  `openspec/changes/archive/2026-11-29-mem1-basic-memory/`、`2026-11-30-mem1b-memory-hygiene/`、
  `2026-11-30-mem2-memory-wiki/`。
- MEM3 已落地为 `memory(action="consolidate")`（见 §3）；它不写会话事件，审计行在会话日志之外
  （ADR-0052）。MEM2b（2026-12-06）只恢复索引 + topic 按需读，ADR-0053 部分取代 0048。
  MEM4（会话流水检索）已落地为默认关闭的 `recall`（ADR-0054）；真实触发证据仍是 0/2，按人裁提前进入。
- `/memory`、`/remember`、`/forget` 壳面命令仍未实现；它们只调用同一个 `memory` 工具。
