# Design: mem4 会话流水召回

## 0. 目标与边界

一个只读工具 `recall`，让模型在当前**项目**的历史会话里做字面检索，补上「上次怎么做的」这一层。它不取代记忆、不取代 `resume`、不把流水注入上下文，也不做语义检索。默认关闭。

## 1. 形状（数据与接口）

### 1.1 工具参数

```python
class RecallArgs(ToolArgs):
    query: str = Field(description="要找回的原话或关键词；去首尾空白后 1-200 码点")
    limit: int = Field(default=5, description="最多返回几条；1-20")

    def mutates(self) -> bool:
        return False
```

- `query` **先去掉首尾空白、不做内部空白折叠**，长度必须在 1–200 码点；按空白切出的片段数 ≤ 20；含 NUL（`\x00`）直接拒绝。越界一律 `TOOL_ARGS_INVALID`。
- `limit` **越界拒绝**（`[1, 20]`），不做 clamp；越界是 `TOOL_ARGS_INVALID`。
- 只读：`mutates() = False`；不触发审批、不触发围栏写轴、计划模式不拦。并发类别由 `ToolDefinition` 按 `mutates=False` 推导为 `parallel`，不在规格里另立一条。

### 1.2 项目锚

`session/start.payload` 新增一个字段：

```json
{"project_root": "/abs/path/to/discovery-root"}
```

- 取值 = `Path(settings.discovery_workspace).resolve()`，**只在 `discovery_workspace` 非 `None` 时写**。生产装配路径（`assemble`）总会设它：默认模式是**启动目录**（不是 `$MINIHNS_HOME/workspaces/<sid>`），显式 `--workspace` 时是它；只有手工构造的设置对象才可能为 `None`，此时**省略该字段**，MUST NOT 回落用 `workspace`。
- 所有入口（`run` / `chat` / `serve` / `host` / `subagent`）都写；子会话由 `replace(parent, ...)` 继承，值相同。
- 旧日志没有该字段：**不可召回**（跳过并计数），MUST NOT 用 `workspace` 兜底——默认模式的 `workspace` 是每会话目录，拿它过滤会让过去所有会话互相看不见。
- **「项目」的定义 = 发现根 = 启动目录**，与项目 `MEMORY.md` / `AGENTS.md` 同一个锚。它不是 git root：从共同父目录启动的多次会话会被视为同一项目。这是本 change 明确接受的限制，记入 ADR 0054 与人裁项；要改成 git root / 显式项目标记是另一个 change。
- 该字段对 `fold` / `replay` 惰性：折叠只读既有字段，不读 `project_root`。

### 1.3 输出

工具结果是文本，成功词仍是 `OK`：

```
OK 3 条（扫描 12 份会话；跳过 1 份其它项目、2 份无项目锚）
1. 3f2a9c0d4e5f60718293a4b5c6d7e8f9#17 [tool/result] 2026-12-01T09:00:00+00:00 — …片段…
2. 9e8d7c6b5a4938271605f4e3d2c1b0a9#4 [user/message] 2026-11-30T21:12:00+00:00 — …片段…
```

- 每条必有 `session_id#seq`、记录类型、`ts`、片段；片段空白折叠、去首尾空白、≤ 200 码点。
- 没有命中：`OK 没有命中（扫描 N 份会话）`（这是唯一文案，任务、契约与 UAT 都用它）。
- 会话目录不存在：`OK 没有命中（扫描 0 份会话）`；目录存在但读不动：`TOOL_IO_FAILED`。
- 单份日志坏行或读失败：跳过该份并计数，不中断整次检索（失败是结果）。
- 片段末尾被截断时必须保留 `…`；截断点落在 `[REDACTED]` 标记内时向前退到标记起点之前，不留半截标记。

## 2. 机制（谁在何时做什么）

1. 工具从 `DispatchContext.session` 取三样事实：`settings.discovery_workspace`（当前项目锚；为 `None` 时**直接不命中**，MUST NOT 回落 `workspace`）、`session.log.path.parent`（会话目录）、`session.log.session_id`（当前会话，排除）。
2. 会话目录下 `*.jsonl` 按 mtime 倒序，最多取 **200** 份；超出部分计数为「超出扫描上限」。
3. 每份日志逐行读（不整文件加载），分两遍：
   - 第一遍找第一条 `session/start`；找不到 → 计为「无项目锚」。不设行号上限。
   - `payload.project_root` 解析后与当前项目锚 `resolve()` 比较；不等 → 计为「其它项目」。
   - 与当前 `session_id` 相同 → 计为「当前会话」。
   - 任一行为坏 JSON / 非对象 / 读取失败 → 整份跳过，计为「不可读」。**不单独拒绝 `schema_version` 不匹配**：只要 `type` / `seq` / `ts` / `payload.content` 还能读出就参与；读不出所需字段才跳过。
4. 第二遍逐行取 `user/message`、`tool/result`、`model/response` 的 `payload.content`（字符串）。`user/message` 包含技能目录、工作区契约、goal 轮次等注入消息（它们也是 `user/message`）；本轮不按 `source` 过滤。`compaction/summary` 是另一种记录类型、正文在 `summary` 字段，本轮不召回；被它遮蔽的原始记录仍在日志里，照常可召回。
5. **先对整条 `content` 做脱敏，再在这份脱敏后的文本上匹配查询**：这样跨窗口边界的密钥不会只被截一半，也能保证「查询词只出现在密钥里」时不命中（不能靠检索把密钥捞回来）。脱敏后查不到查询词就**不命中**，MUST NOT 用原始偏移回退取窗口。
6. 片段：以命中为中心取原文窗口（前 60 / 后 140 码点），空白折叠，补 `…`，最后截到 200 码点；截断不得切断 `[REDACTED]` 标记。
7. 排序：`ts` 解析为带时区的时间（naive 按 UTC，坏时间按最小），倒序；再 `session_id` 升序、`seq` 倒序；取前 `limit` 条。

## 3. 脱敏（best-effort，非保证）

整条候选正文先过固定正则表，匹配段整段替换为 `[REDACTED]`：

| 目标 | 形状 |
|---|---|
| OpenAI 风格密钥 | `\bsk-[A-Za-z0-9_-]{16,}\b` |
| 键值对 | `(?i)\b(api[_-]?key|secret|token|password|passwd)\b\s*[:=]\s*["']?[^\s"']{8,}` |
| Bearer | `(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}` |
| AWS | `\bAKIA[0-9A-Z]{16}\b` |
| GitHub | `\bgh[pousr]_[A-Za-z0-9]{20,}\b` |
| 私钥块 | `-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----`（DOTALL） |

- **不做**高熵启发式、不上机器学习；无标签的裸密钥可能漏网。这是已知残余风险，写进规格与 UAT 观察表；工具描述用「尽量移除已知形状」的措辞，不承诺完整性。
- 脱敏作用于**整条候选正文**，再取片段；不是先截片段再脱敏（避免跨边界密钥被截半）。
- 脱敏只作用于**返回给模型的片段**；不改日志、不改工具结果落盘（不变量 A）。
- 项目过滤是主控制，脱敏是次控制；两者都失败时，最坏情况是用户自己项目里的旧片段进了当前会话日志（可审计、可删除会话）。

## 4. 默认关闭与工具表

- 配置新增 `[memory]` 段，只有一个键 `recall`（bool，默认 `false`）。未知键 → `CONFIG_UNKNOWN_KEY`；非 bool → `CONFIG_INVALID_VALUE`。
- 关闭时 `recall` **不进**内置目录：`tools` 白名单写 `recall` 是 `UNKNOWN_TOOL_NAME`，preset 引用它也是同一条失败。
- 开启时 `recall` 进入默认工具表；`session/start.tools` 因此含 `recall`，就是本次会话的审计事实，不另加字段。
- 开关只从配置文件来（与 `[subagent]` / `[goal]` 同一条先例），无 CLI flag。
- `session/assembly.py` 把 `recall_enabled` 同时传给 `build_subagent_policy` 与 `build_registry`，保证 preset 目录与父工具表同源。

## 5. 不变量与失败面

- **A**：只读；不写任何日志或记忆文件；命中进入当前会话日志的 `tool/result`，与别的工具同形。
- **B**：失败是结果词；坏日志跳过，不抛异常打断回合。
- **E**：只读不受工作区边界约束；不新增围栏码；不审批。
- **F**：结果文本本身就是可重放的审计事实；`replay` 只读 `tool/result.content`。
- **D**：单次结果上界约 `limit × 300` 码点（20 条时约 6k 码点）；这是显式结果体，小窗口下仍由既有预算与溢出机制处理，不声称「不占预算」。

## 6. 组合与扩展

- **不新增 `SessionComponents` 项**：`recall` 是功能工具，不是可替换策略；它只读 `DispatchContext.session` 的既有事实。
- 纯逻辑（扫描、过滤、脱敏、片段、排序）放 `src/mini_harness/recall.py`，工具层只做参数到调用的映射；测试仍走 seam ②（工具注册与管线），不为它新开缝。
- 子会话：`subagent/inherit` 继承父工具表；preset 目录在装配期按同一 `recall_enabled` 编译。

## 7. DSH 十项对照

| # | 项 | DSH（一手）与锚点 | mini | 结论 |
|---|---|---|---|---|
| 1 | 形状 | `searchSessions` / `searchEvents`，分页 hit；跨会话结果含 `bestMatch`（包文档 “Search contract”） | `recall(query, limit)` 扁平命中，`session_id#seq + 片段` | simplified；无分页/`bestMatch`，触发：命中 > 20 或需相关性排序 |
| 2 | 机制 | 观察 session 持久化，增量建 FTS5 索引并按需 reconcile（“Source and index lifecycle”） | 每次调用按 mtime 倒序线性扫描 JSONL | simplified；无索引、延迟随份数增长，触发：份数 > 200 或明显变慢 |
| 3 | 语义 | 字面短语、空白归一、NUL 拒绝；`defaultLimit` 20 / `maxLimit` 100 / `snippetChars` 240（“Search contract”“Configuration”） | 字面空白弹性、NUL 拒绝、默认 5 / 上限 20 / 片段 200 | simplified；默认更小，触发：需对齐 DSH 默认值 |
| 4 | 不变量 | 后端可信、**无调用方授权**（“Known Limitations”：No caller authorization） | 工具强制项目锚 + 默认关闭；日志只读 | aligned（授权都在工具/调用方面） |
| 5 | 面 | `current` / `shadowed` / `log-only` 默认可搜 | 搜 `user/message` / `tool/result` / `model/response`；不区分投影三态 | simplified；可能召回被遮蔽原文，触发：需按投影过滤时 |
| 6 | 失败 | `openAt: never` 时搜索失败 `SESSION_QUERY_SEARCH_DISABLED`；取消可传播（“When to defer or disable search”“Abort signals”） | 关闭时工具不存在；坏日志跳过计数；目录不可读 `TOOL_IO_FAILED` | simplified；没有运行期禁用码与「曾尝试调用」审计，触发：需要运行期开关时 |
| 7 | 组合 | 服务挂在 `ctx.sessionQuery`；单进程单索引所有者（“Source and index lifecycle”） | 无组件；工具每次调用自扫 | simplified；无缓存/单写者协调，触发：多实例或需缓存时 |
| 8 | 约束 | 谓词预算 14/13、绑定上限 32,766、分页（“Search contract”） | 200 份会话 / 200 码点片段 / 20 条 | simplified；固定上限替代上游预算，触发：需分页时 |
| 9 | 信任 | 明写「无调用方授权」，由模型工具或 UI 做访问策略（“Known Limitations”） | 项目过滤 + 排除当前会话 + 脱敏 + 默认关闭 | aligned（方向一致；过滤强度见 §9） |
| 10 | 回放 | 索引是派生物，可从日志重建（“Source and index lifecycle”） | 无索引；每次从日志现扫；召回结果作为 `tool/result` 进当前日志 | simplified（更弱但同向） |

一手锚点：<https://www.npmjs.com/package/@deepseek-ai/dsh-session-query-sqlite>（0.0.1-rc.1，2026-12-06 核）。表中引号内为包文档小节名。`bestMatch`、reconcile、投影三态、谓词预算与取消传播在 mini 侧**无对照**，按 `simplified` 记账。

`simplified` 的共同代价：线性扫描在大目录会慢、无相关性排序、无分页、无投影三态过滤、无运行期禁用码；触发条件是日志份数超过 200、真实检索质量不足、或需要按投影/运行期开关控制。触发后另立 change，不在本轮加索引。

## 8. 测试策略（seam）

| 切片 | seam | 判据 |
|---|---|---|
| 项目锚 | ① / ⑥ | 默认模式与显式 `--workspace` 的 `project_root` 值；旧日志无字段；`replay` 不变 |
| 开关与工具表 | ② / ⑥ | 默认关闭时模型面与 `tools` 都不含 `recall`；开启时都含；白名单/preset 引用关闭的工具是 `UNKNOWN_TOOL_NAME` |
| 检索与过滤 | ② | 只命中同项目；其它项目/无锚/当前会话/坏日志被计数且不返回；`limit` 与片段上限；空目录 |
| 脱敏 | ② | 六类正则各一条；不误伤普通文本；结果进当前日志且原文不被改写 |
| 回归 | ① / ② | 默认关闭时 `session/start` 除 `project_root` 外逐字段不变，工具面与事件序列不变 |

## 9. 风险与对策

- **隐私假过**：只测「有命中」会漏掉跨项目泄漏。判据必须断言「其它项目的独有字符串一次都不出现」。
- **项目边界是启动目录，不是 git root**：从共同父目录启动的多次会话共享同一锚；这是已接受的限制（ADR 0054 + 人裁项），UAT 必须有一场让它可见，不能静默当成「已隔离」。
- **跨边界密钥**：脱敏必须在取片段之前对整条正文做；判据要放「密钥起点在窗口前 / 终点在窗口后」与「PEM 块超过 200 码点」两种。窗口边界切到的 `[REDACTED]` 残片整体去掉，所以跨边界场景不要求片段里出现完整标记，只要求没有密钥残片。
- **锚错位**：用 `workspace` 当项目锚会让默认模式每会话互不可见。判据必须固定「默认模式 project_root = 启动目录」。
- **脱敏假过**：只测一个 `sk-` 会漏掉键值对与 Bearer。六类各一条，并加一条「普通文本不被改写」。
- **扫描失控**：几百份日志 × 大文件；用 mtime 倒序 + 200 份上限 + 逐行读，不整文件加载。
- **回放回归**：新增 `project_root` 是 payload 附加字段；判据固定旧日志 replay 逐点相等。

## 10. 延后（deferred）

SQLite / FTS5 索引、相关性排序、分页游标、UI 内容搜索与 250ms 防抖、跨项目/跨用户、语义或向量召回、自动摘要、按 surface 过滤、从命中自动写记忆、日志删除/归档。
