# shell-s3-finish：design

## 1. 目标与边界

S3 补齐 PRD §9 的收尾能力：F11 记忆徽标、F12 计量与预算、F13 轨迹导航 + 回放、F16 设置面板与主题、R2 折叠/展开视觉 UAT。**预期零 `src/` 改动、零新增运行时依赖**；全部事实来自 durable 事件与 `GET /health`。若实现中发现缺字段，先停人裁，不在本 change 顺手改协议。

## 2. 楼层与接缝

- `core/`（纯 TS，node 可测）：
  - `metering.ts`：`usageFromResponse`、`collectUsage(records)`（按 `step_id` 后写替换、四桶求和）、`windowOccupancy(records)`（从 `session/start` 取 window/reserve、从最近带 usage 的 `model/response` 取分子）、`stepSpeeds(records)`（步末速率）。
  - `memory.ts`：`memoryInjections(records)`（当前轮 `memory/loaded` → scope/path/kind/topic 列表）。
  - `trajectory.ts`：`trajectory(records)`（Turn/Step 分组、chips 指标、工具参数/结果摘要）。
  - `compaction.ts`：`compactions(records)` 与 `contextErrors(records)`。
  - `theme.ts`：`resolveTheme(preference, systemDark)` 纯函数。
- `runtime/`：
  - `prefs.ts` 扩为 `shell:settings:<schema>` 全局设置与 `shell:rightRail:<session>:<schema>` 并存，仍独占 localStorage。
  - `theme.ts`：读 `matchMedia("(prefers-color-scheme: dark)")`、监听变化、在 `document.documentElement` 上设 `data-theme` 与 `style.colorScheme`；只在 runtime 碰 DOM。
  - `replay.ts`：`startReplay({total, speed, onTick, onDone})` 用 `setInterval` 推进 seq 前缀，返回停止函数（与 `clock.ts` 同形）。
- `components/`：`UsageBar`、`MemoryBadge`、`CompactionRow`、`ContextBanner`、`TrajectoryView`、`SettingsPanel`；`SessionCanvas` 增「轨迹」页签与回放控制。
- `stores/`：新增 `settings`、`memory`、`usage`、`window`、`trajectory`、`replay` 状态与意图；持久化只调 `runtime/prefs.ts`，不碰 localStorage（壳门禁）。

不新增 Python 缝；测试仍为 vitest core/runtime、组件 RTL、Playwright E2E。

## 3. 数据形状与语义

### 3.1 计量（F12）

- `model/response` 的 usage 字段（与内核 `usage_from_payload` 同口径）：
  - `input_tokens` 为**未缓存**输入；缺省时用 `prompt_tokens - cache_read`；
  - `cache_read_tokens` 或 `prompt_cache_hit_tokens`；
  - `cache_write_tokens`；
  - `output_tokens` 或 `completion_tokens`（含 `reasoning_tokens` 子集）。
- `collectUsage`：只认带 `step_id` 且有 usage 的 `model/response`；同一 `step_id` 后一条**替换**前一条；按首次出现顺序输出 steps；`total` 是四桶逐项求和。**compaction 的 `model/response(purpose="compaction")` 也计入**（内核不改口径，零误差要求以同一日志的 `minihns usage` 为准）。
- 展示：`输入 {input_uncached} · 缓存读 {cache_read} · 缓存写 {cache_write} · 输出 {output}`；若任一步 `reasoning_tokens > 0`，输出后缀「（含 reasoning {sum}）」；未拿到任何 usage 时整条显示 `—`。
- 本会话口径 = 当前加载的全部 durable 记录（活流全量 replay + 只读历史），按会话重置。
- 窗口占用：`window`/`reserve` 取第一条 `session/start.payload`；分子 = 最近一次**带 usage** 的 `model/response` 的 `input_uncached + cache_read + cache_write + output`；分母 `window`。占用率 `min(1, 分子/分母)`；`> 0.8` 琥珀、`> 0.95` 红。无 `window` 或无 usage 显示 `—`；`window <= 0` 不画条。reserve 以竖线标在 `reserve/window` 位置。
- 步末速率：对每个已定稿 step，取该 step `assistant/chunk` 中首末 `ts` 差（缺 chunk 时退化为 `model/response.ts - model/request.ts`）；`output_tokens / 秒`，四舍五入整数；无 duration 或 output=0 不显示。只在 step 定稿后显示；流式中显示 `…`。
- `compaction/summary`：画布按 seq 插入**单条折叠行**（不替换上方 transcript），头行「已压缩 {shadowed_range 覆盖条数} 条 · {tokens_before} → {tokens_after} token」；展开显示 `summary` 正文；`shadowed_range` 形状不合法时显示「已压缩」并不可展开。对应的 compaction `model/response` 是记账，不进画布消息。
- `error/context`：红色横幅，文案「上下文超出窗口预算」+ `code` + `detail`；与通用 `error-row` 二选一（不再重复渲染）。

### 3.2 记忆（F11）

- 当前轮 = 最近一次 `turn/start` 之后的记录（没有 `turn/start` 时取全部）。
- 只取 `memory/loaded`：`{scope, path, kind?, dir?, content, truncated}`。
- 徽标：无记录时隐藏；有记录时显示「记忆 {scope 列表}」；索引模式（`kind=="index"`）在 `content` 中用 `\(topics\/[^)\s]+\.md\)` 去重计数并列出 `topics/<slug>.md`；非索引模式只显示文件名（`MEMORY.md` / `USER.md` 类）。
- 展开体列出 scope、path、topic 链接（纯文本，不做可点击文件打开）；`truncated` 时附「已截断」。
- 不读磁盘、不发 `/artifacts` 请求；只读回放重建结果与直播一致。

### 3.3 轨迹与回放（F13）

- `trajectory(records)`：
  - Turn：`turn/start` 开新组，`turn/end` 收集 `durationS`（首末 ts）、`steps`、`tool_calls`。
  - Step：`model/request`（排除 `purpose=="compaction"`）开新 step；该 step 内 `model/response`、`tool/call`/`tool/result` 归入。
  - 工具行：`tool/call.payload.name/arguments` → JSON 参数摘要；配对 `tool/result.payload.outcome/content` 前缀摘要；点击设置右栏 `tool` 页与 `selectedToolCallId`（复用 S1）。
  - 指标 chips：总时长 = 首末 durable `ts` 差；轮数 = `turn/start` 数；步数 = 非 compaction 的 `model/request` 数；工具调用数 = `tool/call` 数。
  - 未知/畸形 payload 不崩：跳过该行或显示类型名。
- `replay`：
  - 状态 `{active, cursor, speed}`；`cursor` 是当前重演到的 seq（含）。
  - 画布在 `active` 时用 `records.filter(r => r.seq <= cursor)` 重新投影（`visibleCanvas` 的投影分支），不消费 `baseline`、不移动连接 `lastSeq`。
  - `runtime/replay.ts` 从最小 seq 到最大 seq 每 `speedMs`（1x=120ms、2x=60ms、4x=30ms）推进一步；跳过 chunk？不跳过：chunk 也是可观察事件，但连续同 seq 增量可能让动画很长；按**事件记录条数**推进，chunk 帧同样占一步。
  - 开始回放时 composer 禁用（placeholder「回放中」）；结束或点「停止」立即恢复完整投影与实时尾部；期间到达的 live 帧继续写 `projection`，只是不参与回放视图，结束时可见。
  - 回放不修改 projection/baseline、不发请求、不写日志。

### 3.4 设置与主题（F16）

- 设置形状（`runtime/prefs.ts`，`schema=1`）：
  ```ts
  interface Settings {
    profiles: Array<{ name; provider; model; base_url; api_key_env; proxy }>;
    defaults: { preset: "standard"|"readonly"|"full"; max_steps?: number; window?: number; reserve?: number; workspace?: string };
    display: { autoCollapse: boolean; theme: "system"|"light"|"dark"; followBottom: boolean };
  }
  ```
  缺键/坏值回落默认：`profiles=[]`、`preset="standard"`、`autoCollapse=true`、`theme="system"`、`followBottom=true`。
- 新建任务面板：若存在选中档案，provider/model/base_url/api_key_env/proxy 预填；默认值预填 preset/max_steps/window/reserve/workspace。空字符串不写入请求体（沿用现有行为）。
- 节点自动折叠：`false` 时 `SessionCanvas` 把当前所有轮视为展开（不折叠过程行）；`true` 保持 S1 现有轮末折叠。只影响本地视图，不写日志。
- 主题：`resolveTheme(pref, systemDark)` → `"light"|"dark"`；runtime 设 `document.documentElement.dataset.theme` 与 `style.colorScheme`，并监听 `prefers-color-scheme` 变化（仅 `system` 时响应）。`tailwind.config.js` 的 `neutral` 色阶映射到 `rgb(var(--n-<shade>) / <alpha-value>)`；`index.css` 提供 `:root[data-theme="dark"]` 与 `[data-theme="light"]` 两套中性色值。琥珀/红/绿等语义色保持现有取值，不参与主题重映射。
- 设置面板四组：模型组合档案（增删改、存 localStorage）、新建默认值、对话显示、宿主状态（protocol / features / `max_sessions` / `queue_depth` / `approval_timeout_seconds` / `allow_*`，缺字段显示 `—`）。
- **边界**：无任何密钥值输入控件；不改 host 启动参数；无「max output tokens」；面板关闭不提交任何请求。

## 4. 机制与事件顺序

1. `reduce` 收到 durable 帧后，store 只更新 `projection`；`memory/usage/window/trajectory` 全部在渲染时由 `useMemo` 从 `projection.records` 派生，不另设第二真源。
2. `memory/loaded` 到达 → 下一帧渲染刷新徽标；`turn/start` 到达 → 当前轮重置。
3. `model/response` 到达 → 计量总数与窗口占用刷新；`compaction/summary` 到达 → 画布插入折叠行。
4. `error/context` 到达 → 画布顶部红色横幅；模型步定稿 → 该步速率从 `…` 变为数值。
5. 轨迹页签按需渲染；`replay` 状态只在 store 内存，tick 由 `runtime/replay.ts` 驱动。
6. 设置变更经 store action → `runtime/prefs.ts` 持久化 → 主题立即施加；新建面板读同一份设置。

## 5. 测试策略（TDD）

- core 单测：
  - metering：同 step 后写替换、四桶求和、缺字段回落、compaction 计入、窗口占用分子分母、reserve 线、无 usage `—`、步末速率首末 chunk。
  - memory：当前轮过滤、零注入、多 scope、索引 topic 去重、非索引、坏 payload。
  - trajectory：Turn/Step 分组、chips 计数、工具参数/结果配对、compaction 请求归入 Between turns（或同轮）、畸形不崩。
  - theme：`light/dark/system` 解析与坏值回落。
- 组件 RTL：UsageBar（分列/`—`/80/95 阈值/reserve）、MemoryBadge（零隐藏/计数/展开）、CompactionRow（折叠/展开/不可展开）、ContextBanner、TrajectoryView（分组/chips/点击工具）、SettingsPanel（无密钥值控件/档案预填/主题切换/自动折叠开关）、SessionCanvas 回放（前缀推进、停止恢复）。
- Playwright mock E2E：S3 夹具覆盖计量、记忆、压缩、context、轨迹、回放与主题切换；确认零新增网络请求。
- 真值 fixture：对 `shell/tests/fixtures/s2-goal-real.jsonl`（或新捕获 S3 会话）运行 `uv run minihns usage <session>`，把四桶结果与 step 列表写入 `shell/tests/fixtures/usage-expected.json`；core 测试断言逐桶相等。

## 6. 失败与边界

- usage 缺失或字段为负/非数：按 0，不猜；`window` 缺失：占用条不渲染。
- 记忆 `content` 畸形：徽标只显示 scope，不崩。
- compaction `shadowed_range` 非二元数组：显示「已压缩」且禁止展开。
- 回放中切换会话/关闭面板：先停回放再切，避免定时器泄漏。
- 主题 localStorage 坏值：回落 `system`；`matchMedia` 不可用（jsdom 缺失）时按 `light`。
- 只读回放：S3 所有面板均可重建；无写请求、无保存按钮。

## 7. DSH 对齐

| 能力 | 锚点 | 结论 |
|---|---|---|
| 轨迹 = 视图 tab 环成员 | `@deepseek-ai/dsh-client-ui-trajectory` README（slot ring） | aligned |
| Turn 粗分隔 / Step 内联标记 | 同上（Thick rules mark Turn boundaries） | aligned（简化实现） |
| 选中记录看 token/时长 | 同上（local inspector） | simplified：chips + 工具详情，无独立 inspector |
| compaction 单独成行 | 同上（Between turns section） | simplified：按 seq 位置单行，不分区 |
| 轨迹虚拟滚动/Overview/断点 | 同上（Known Limitations / Overview） | deferred |
| 主题 light/dark/system + 根属性 | `@deepseek-ai/dsh-client-ui-theme` README | aligned（token 表简化为 CSS 变量） |
| 设置分组注册 | `@deepseek-ai/dsh-client-ui-settings-general` README | simplified：单一面板四组，无插件注册 |
| host settings API / 打开配置文件 | 同上（loopback 特权面） | deferred：mini 无该协议 |
| 记忆徽标 | 无官方一手 | unverified |
| composer 计量条形态 | PRD 附录 D 转述 + 第三方 `dsh-token-meter` | unverified |
| `error/context` 横幅视觉 | PRD F12 | unverified |

一手资料接入后可把 `unverified` 升级；升级前按本文件与 spec 的 mini 语义实现。
