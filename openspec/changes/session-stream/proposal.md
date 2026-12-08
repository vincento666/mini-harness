# session-stream：会话层统一流（P2）

## Why

四个入口现在各接各的增量：`chat` 装终端渲染器，`run --stream` 只装正文/思考，`host` 在会话层装 `publish_delta` / `publish_reasoning`，`serve` 完全不装（只有 durable 帧），工具参数片段只有 `chat` 可见。同一份 fixture 在四个入口看到不同事件，调试结论不能迁移；壳也无法在 `tool/call` 落盘前看到 provisional 工具参数。

2026-12-07 人裁把原 `host-tool-delta-frames` / `stream-chunk-envelope` / `host-stream-chunks` 合并为会话层 `session-stream`：chunk 与日志事件在会话层产生一次，入口只换渲染器。本 change 落地 P2（ephemeral），durable 回放留给 P3 `durable-stream-chunks`。

## What Changes

- 新增 `StreamChunk`：`block-start` / `text-delta` / `reasoning-delta` / `tool-call-delta` / `block-end`，由步循环在 provider 三条 sink 之上统一产生；ephemeral，不落日志、不带 `id`、不参与游标。
- `SessionEnv` 用单一的 `stream: SessionStream | None` 取代 `on_delta` / `on_reasoning` / `on_tool_delta`；`on_step_end` 仍只给终端回退。`chat --no-stream`、`run` 默认、`serve` 默认保持 `stream=None`。
- `chat --stream` 与 `run --stream` 共用 `_ChatStreamRenderer` 与 `_tool_observer`；`run --stream` 因此新增思考行与工具行。
- `host` 从同一条流发 `model/chunk` 帧；既有的 `model/delta` / `reasoning/delta` 帧继续发（由 chunk 派生），`/health.features` 变 `["delta", "chunks"]`。
- `serve` 新增 opt-in `--stream`：帧序列与 host 等价（durable + 兼容 delta + chunk）；不带时逐点不变。`--stream` 走进程内 `EventLog` 订阅，保证 chunk 不会跑到 `model/request` 之前。
- `host` 与 `serve` 共用 chunk 帧编码与「`model/response` 前冲刷」顺序。

## Impact

- 代码：新增 `session/stream.py`；改 `loop/turn_loop.py`、`session/host.py`、`cli/main.py`、`cli/serve.py`、`cli/host.py`。
- 规格：新增 `session-stream`；修改 `host-api`（health features、`model/chunk` 帧）、`host-stream-sync`（chunk 无 `id`）、`event-stream`（`serve --stream`）、`chat-streaming`（`on_tool_delta` 由会话层统一安装）。
- 测试：seam ①（chunk 序列、block 生命周期、取消/失败收尾）、seam ⑥（四入口日志/帧/终端一致）。
- 文档：`docs/CURRENT.md`、`docs/prd-web-shell.md` F4 落地结论。

## Non-goals

- 不做 durable chunk 落日志 / `seq` 回放（P3 `durable-stream-chunks`），不审 ADR-0032。
- 不改 provider `generate` 契约（仍 `on_delta` / `on_reasoning` / `on_tool_delta`），adapter 不改。
- 不改日志事件类型、`model/response` 形状、`fold`、`replay`、`snapshot`。
- 不做工具摘要 / presenters / 工具输出增量 / 子会话实时流（P4）。
- 不删旧 `model/delta` / `reasoning/delta` 帧；不改 `serve` 默认帧序列、`run` 默认（非 `--stream`）行为。
- 不做多用户、ring buffer、断线补过程。

## 人裁与取舍（2026-12-07 规划文档 + 本 change 复核）

1. **兼容双发**：保留旧 delta 帧，同时新增 `model/chunk`。依据是规划文档「旧客户端行为不变」与 PRD F4 的目标形态；代价是正文/思考增量双发，P3 durable 定稿后复审是否删旧帧。
2. **provider 三 sink 保留，统一在会话层适配**：`chat-streaming` 规格要求 provider 契约不变；代价是 block 生命周期由适配器推断，而非 adapter 原生发出。记 `simplified`。
3. **兼容 delta 由 chunk 派生**：host/serve 不再有独立 delta 源，保证一条流；帧顺序由共用冲刷器固定，`serve --stream` 用进程内 `EventLog` 订阅避免文件批量读把 chunk 排到 `model/request` 之前。
4. **`run --stream` 增加思考与工具行**：roadmap 明确「chat 与 run --stream 共用终端渲染与 tool observer」；这是对 `run --stream` 的可见变化。
5. **`serve --stream` opt-in**：默认 `serve` 仍「一帧一条记录」，不破坏 `event-stream` 现有判据。
6. **`block-end` 在一步的模型调用结束时发**（成功、失败、取消都发）；不伪造没有到过的 delta，步末回退仍只走终端钩子。
7. **入口对齐的排除项**：整条 `session/start`（`entry` / `prompt` / `capabilities` / `components` 天然不同）与 `model/response.first_token_ms`（每 run 的单调时钟值）不参与「逐字段相等」；其余日志与 chunk 序列必须一致。
8. **DSH 对照暂记 deferred**：本机无一手 checkout；形状/机制差异按 `simplified` 记，逐项表由独立复核产出 `docs/verification/session-stream-dsh-review.md`。
