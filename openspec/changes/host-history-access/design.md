# host-history-access：设计

## 1. 形状

### 1.1 只读回放端点

`GET /sessions/{id}/history/events`（SSE，必带 Bearer，过 Host/Origin/`Sec-Fetch-Site` 栅栏）：

- 查询：`?from=N` 或 `Last-Event-ID`（半开区间，`0` 合法，负数/非整数 `400 INVALID_ARGUMENT`）。
- 帧：仅 durable 记录，`id`=seq、`event`=type、`data`=整行 JSON（与 `/events` 的 durable 帧同编码，复用 `sse_frame`）。
- 收尾：送完当前日志现存记录后发 `stream/end`（`reason=history_complete`，无 `id`、不落日志），再关响应。
- 错误：未知 id `404 SESSION_NOT_FOUND`；日志读不动 → `stream/end(reason=error, code=LOG_UNREADABLE)` 后关（既有契约同构）。
- **MUST NOT**：append 日志、改 status/`last_seq`、注册活句柄、发 ephemeral delta、发 snapshot、接受路径参数。

### 1.2 跨重启 resume 重装配

`POST /sessions/{id}/resume` 命中磁盘索引（ended）时：读索引条目 → 从日志 `session/start` 恢复 settings（workspace 绝对路径、围栏、模型组合）→ `assemble` 重建 `SessionEnv` → 登记 `HostState.sessions`（status=idle）→ 返回与同进程 resume 同形状视图。**重装配零写盘**；后续轮续写同一日志、seq 续号（`session-resume` 既有）。可恢复项逐项取自日志：`provider` / `base_url` / `model` / `api_key_env` / `max_steps` / `window` / `reserve` / `append_system_prompt` / `sandbox` / `approval` / `reasoning_effort` / `os_write_deny`；压缩参数只由配置层给（`AssemblyRequest` 不带），重装配按重启进程的配置取值，日志值仅作审计。

失败信封：工作区目录不存在 `409 WORKSPACE_MISSING`（进 host-api 错误表，复核 A 缺口）；日志缺 workspace 且请求未显式给 `400 INVALID_ARGUMENT`（与 CLI 退出码语义同构，映射到 HTTP 信封）。硬杀未闭合日志不在索引 → `404`（缺口处理留 CLI）。

**远程固定工作区冲突（复核 A 补）**：远程可达模式下启动根固定（host-api 既有 Requirement），重装配 SHALL 以启动根为围栏根；日志 `session/start.workspace` 与启动根不同 SHALL `400 INVALID_ARGUMENT`（与 `POST /sessions` 换根同口径），MUST NOT 静默改根或落当前目录。loopback-only 模式按日志值恢复（目录不存在走 `409 WORKSPACE_MISSING`）。

## 2. 机制

- `_history_events` handler：定位日志路径（活句柄取 `handle.log.path`，否则索引条目）→ `read_events` 全量读（v1；与 DSH shipped JSONL backend「全读后按逻辑 offset 切片」同形，见 §4）→ 按游标过滤逐条 yield → 收尾帧。不订阅 observer、不进 live 循环。
- 限流与连接上限：读类（与 `GET /events` 同档），不进变更类限流；SSE 连接上限计入既有全局/每会话上限。
- resume 重装配复用 `session/assembly.py` 与 CLI `--resume` 的恢复逻辑（搬移不重写）；索引扫描逻辑不变。

## 3. 语义

- 默认 `from=0`；活会话亦可回放（只读后缀，含开放轮已落盘的 durable 记录；未完成步骤的过程不承诺，与 snapshot 口径一致）。
- 回放是**有界**的：只送请求时刻现存记录，不跟随后续追加（跟随是 `/events` 的职责）。
- 幂等：同游标重连重放同序列；壳按 seq 去重。

## 4. DSH 三层对照（复核 A 纠锚后；一手 commit `da0d9842537f`）

| 层 | DSH 一手 | mini | 结论 |
|---|---|---|---|
| 形状 | handle-based seam：`open(id,'read')` + `handle.read(offset?,length?)` 切片只读、不取写所有权；`stat`/`list` 免读日志；web session-query 读面（listEvents/readEvent）与订阅面（observeSession）分离 | history/events 只读逐条 SSE；磁盘索引≈list/stat；/events 订阅面独立 | **aligned** |
| 机制 | shipped JSONL backend 全读后按逻辑 offset 切片（无物理 byte seek；seek 后缀仅 SQLite `loadStoredFrom`） | read_events 全量后游标过滤 | **aligned**（对 JSONL）；simplified 仅指无 revision token/偏移索引 |
| 语义 | 冷恢复闭合在 provider open 路径；单写者所有权经 open(id,'write') 认领 | 索引只含 session/end 日志 → 零写盘重装配、无合成闭合；硬杀留 CLI | **simplified** |

**版本 skew 声明**：npm `@deepseek-ai/dsh-session-persistence@0.0.1-rc.1` 包文档的 id-addressed 四读面 `prepare/load/inspect/readFrom` 已被 note `2026-08-27-handle-based-session-persistence` 的 redesign 取代；初稿误锚旧包文档，本表以 master 形状为准。产品页引句未能一手核实，已撤锚。

simplified 的代价：长会话/含 chunk 日志的回放连接成本线性于文件体积（DSH JSONL 同形，非 mini 独有退化）；缓解（偏移索引、snapshot 缓存）deferred 到性能 change，不在本 change 扩范围。

## 5. 被否备选

- 回放完直接关连接（不发终止帧）：壳 F14 把 EOF 当物理断线 → 重连风暴；否。
- history 端点顺带 resume（「打开即活」）：只读浏览变活会话、动日志，违反读面语义；否（OQ13③ 的教训）。
- 复用 `/events` 加 `readonly=1` 参数：把读面与订阅面混在一个 handler，语义分叉难测；否，独立端点。