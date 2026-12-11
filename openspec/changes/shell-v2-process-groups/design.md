# shell-v2-process-groups：design

## 1. 边界

纯壳改动：`shell/src/{components,core,runtime}`、`shell/src/index.css`、`shell/tests/**`、`shell/e2e/**`。零 `src/`（Python）、零协议、零依赖。改投影（`transcript.ts` 增轮级父行与标题数据）、改渲染（`SessionCanvas`）、新增分组/构词纯函数与 composer 状态行、新增木棉图标与扫光样式；退役 `StatusRow`、会话级任务头、`turn` 行与「对话流节点自动折叠」开关。

## 2. 投影形状

`transcript()` 已是「顺序追加 + 局部改写」的构建方式（`toolRows` / `provisional` / `attemptRows` 均持可变引用）。轮级父行沿用同一手法：

```ts
interface TurnGroupRow {
  kind: "turn-group";
  turn: number;                  // 1 起
  seq: number;                   // turn/start 的 seq
  running: boolean;
  startedAt: string | null;
  endedAt: string | null;
  steps: number;                 // 该轮 model/request 计数
  toolCalls: number;
  counts: Partial<Record<Category, number>>;
  stats: { editedPaths: string[]; readFiles: number; commands: number };
  liveCategory: Category | null; // 仍在运行的工具所属分类
}

type TranscriptRow = ... | TurnGroupRow;   // 取代 { kind: "turn" }；{ kind: "waiting" } 不新增
```

- `turn/start` 推入 `turn-group`（替代 `turn` 行）；`turn/end` 置 `running=false`、写 `endedAt`，`steps` / `tool_calls` 以事件值为准。
- `tool/call` 累加 `counts` 与 `stats`（编辑路径入集合去重、读取与命令按次数）；按 `tool_call_id → Category` 维护在跑表，`tool/result` / `tool/cancelled` 删除，`liveCategory` 取剩余中的最后一个。
- `model/request` 累加 `steps`；`model/retry` 不加分类。
- **等待与重试不建画布行**：它们是 composer 状态行的相位输入，`derivePhase` 已经是唯一真源。

## 3. 分组纯函数（新 `core/groups.ts`）

```ts
type CanvasEntry =
  | { kind: "row"; row: TranscriptRow }                                  // 消息、围栏、压缩、目标、工件
  | { kind: "group-header"; view: TurnGroupView; open: boolean }         // 父行，插在本轮第一条子行处
  | { kind: "group-child"; row: TranscriptRow; turn: number };           // 仅在 open 时产出

function groupCanvas(rows: readonly TranscriptRow[], open: ReadonlySet<number>): CanvasEntry[];
```

- 子行 = `reasoning` / `tool` / `attempt` / 静态 `retry`；消息、`goal-round`、`artifact`、`compaction`、`context-error`、`error` 是 `row` 条目，**永不折叠、永不移位**。
- 顺序：按输入顺序产出；父行 header 在第一条子行处产出一次；`open=false` 时子行条目不产出（消息条目照旧产出，所以消息保持原位、相对顺序不变）；`open=true` 时子行按原位产出。
- `open` 来自 `SessionCanvas` 的本地 `Set<turn>`；**所有轮默认不在集合内**（含运行中的最新轮）。点击父行切换。运行中的轮也允许展开（因此父行始终有 disclosure）。
- 等待/重试没有子行 → 没有 header 可插：一轮若只有等待（`model/request` 后无 chunk），父行插在 `turn-group` 自身 seq 位置，标题为「正在分析请求」。

## 4. 标题构词（纯函数 `titleOf`）

分类映射（mini 工具集）：

| 分类 | 运行标签 | 结束标签 | 工具 |
|---|---|---|---|
| `read` | 正在读取文件 | 已读取文件 | `read` |
| `search` | 正在搜索代码 | 已搜索代码 | `grep` / `glob` / `memory`(search) |
| `write` | 正在写入文件 | 已写入文件 | `write` |
| `edit` | 正在编辑文件 | 已编辑文件 | `edit` / `apply_patch` |
| `commands` | 正在运行命令 | 已执行命令 | `bash` |
| `subagents` | 正在协调子代理 | 已协调子代理 | `subagent` |
| `plan` | 正在更新计划 | 已更新计划 | `todo_write` / goal 工具 |
| `questions` | 等待你的操作 | 已提问 | `ask_user` |
| `tools` | 正在调用工具 | 已调用工具 | 其余 |

构词：

1. 运行中且有工具在跑 → 该工具分类的运行标签（不看计数最高者）。
2. 运行中、无工具、已有计数 → `结束态聚合 + ，正在思考下一步`。
3. 运行中、无工具、无计数 → `正在分析请求`。
4. 结束、0 类 → `已完成分析`；1 类 → 其结束标签；2 类 → `A和B`，第二标签以「已」开头时省略该「已」（例：`已执行命令和读取文件`）；3 类 → 逗号并列；>3 类 → 前三 + `等`。
5. 分类排序：计数降序，同数按固定类序（read → search → write → edit → commands → subagents → plan → questions → tools）。
6. 标题不含计数；`meta` = 运行中 `· {n}s···`，结束 `用时 {n}s · {steps} 步 · {toolCalls} 次工具调用` + 该轮文件/命令计数（零项省略），`tabular-nums`。

## 5. composer 上方状态行（新组件 `ComposerStatus`）

- 位置：composer 容器正上方（不是画布内部），`data-testid="composer-status"`。
- 内容：木棉 + 相位文案（`derivePhase` 的输出，含思考 / 工具 / 等待 / 重试 / 审批 / 问答的具名相位）+ `· {n}s` + `···`；无相位、无待决时不渲染。
- 动画：`status-shimmer`；与当前轮父标题共享时间原点（见 §7），保证高亮带位置一致。
- 时长键：`phase:{phase}:{seq}`；`document.hidden` 时 clock 不 tick。
- 无障碍：`aria-live="polite"` 只挂在相位词上；时长与 `···` `aria-hidden`；不接收点击（纯状态）。
- 会话统计与轮次信息不在这里重复（它们属于父行元信息）。

## 6. 渲染与 DOM

```
<div data-testid="turn-group" data-turn data-running data-open>
  <div data-testid="turn-group-surface" class="group/row relative flex min-h-8 items-center rounded-md px-2 hover:bg-surface-hover">
    <button aria-expanded aria-controls class="absolute inset-0 rounded-md" />
    <span data-testid="turn-group-icon" aria-hidden class="size-4 shrink-0">分类图标</span>
    <span data-testid="turn-group-title">标题</span>
    <span data-testid="turn-group-meta">元信息</span>
    chevron
  </div>
  {open ? <div id role="region" class="ml-6 border-l border-line py-1 pl-3">子行…</div> : null}
</div>
```

- 父行复用 `ProcessRow` 的几何，但**不**复用它的 disclosure 逻辑：父行始终有唯一 disclosure（含运行中）。
- 竖线：展开体自身 `ml-6 + border-l + pl-3`，子行图标位于展开体左缘 + 12px（`pl-3`）；判据量「子行图标左缘 = 展开体左缘 + 12 ± 1」与「展开体 `borderLeftWidth === 1px`」，不假设与父行 surface 的 24px 对齐。
- 子行图标：思考用木棉，工具用渲染意图符号（`$ ▤ ± ⌕ •`）；运行中扫光、定稿静态。
- 等待/重试**没有画布行**；`data-testid` 保留：`tool-row` / `reasoning-row` / `attempt-row` / `retry-row`（静态「已重试」）/ `turn-group`。

## 7. 木棉、扫光与同拍

- `KapokIcon`：内联 SVG、`viewBox="0 0 106 102"`、六段 `d` 与 `pattern` 逐字取自 `docs/kapok-dot-icon.svg`、`useId()` 隔离 id、静态层 0.35 + 运行态高亮层 0.85（`.kapok-sweep` 遮罩）。
- `.status-shimmer` / `.icon-sweep` / `.kapok-sweep` 与 `@keyframes`：1.6s linear infinite；端点只用 `--fg-muted` / `--fg-secondary`。
- **同拍**：模块级 `SHIMMER_EPOCH = performance.now()`；所有扫光元素渲染时设 `animationDelay = -(((performance.now() - EPOCH) % 1600))ms`（CSS 自定义属性 `--shimmer-delay`）。父标题与 composer 状态行因此永远对齐；`prefers-reduced-motion` 下动画关闭。
- 运行中的字符图标槽由调用方传 `sweepIcon`；木棉行不传（不叠双遮罩）。
- 非活跃轮：父/子标题 `--fg-muted`、无动画；hover 时父标题升 `--fg-secondary`。

## 8. 测试

- `tests/groups.test.ts`：`titleOf` 全部构词分支（含第二个「已」省略 → `已执行命令和读取文件`、四类 + `等`、标题无 `\d`）；分类计数与排序；`stats` 去重（同路径两次 `write` 计 1 个文件）；`groupCanvas` 的条目序列（父行在首个子行处、消息夹在子行之间且 `open=false` 时仍在原位、运行轮默认 `open=false`、`retry` 静态行属子行）。
- `tests/components/TurnGroup.test.tsx`：运行轮也有 disclosure（默认 `aria-expanded=false`）；点开后子行 `aria-expanded=false`；`Esc` 回焦；`data-*` 同步。
- `tests/components/ToolRow.test.tsx`：运行中 `正在运行命令 · bash · {首行}`、定稿 `已执行命令 · bash`、`data-name` 恒 `bash`。
- `tests/components/ComposerStatus.test.tsx`：各相位换词、无相位不渲染、时长 `aria-hidden`、`aria-live` 只在相位词、`--shimmer-delay` 值落在 `(-1600, 0]`。
- `tests/components/KapokIcon.test.tsx`、`tests/phase-clock.test.tsx`、`tests/elapsed.test.ts`、`tests/clock.test.ts`、`tests/status-shimmer.test.ts`：沿用（键改 `phase:{phase}:{seq}` / `turn:{turn}` / `reasoning:{seq}`）。
- 退役清算：删 `StatusRow.tsx` 与 `StatusRow.test.tsx`；改 `SessionCanvas.test.tsx`（`task-summary` → `turn-group`、折叠粒度按轮）、`transcript.test.ts`（`turn` → `turn-group`）、`stream.test.ts` 与 `Settings.test.tsx`（删开关）、`e2e/s1-conversation.spec.ts` 等既有 E2E 里的 `status-row` / `task-summary` / `turn-row` 断言。
- `e2e/v2-groups.spec.ts`：父行几何与默认折叠；点开后子行仍收起；消息仍在；两条标题扫光的 `animationDelay` 同拍；子行图标 x 对齐展开体；`reducedMotion` 静止且 `···` 仍在；`composer-status` 随相位换词。

## 9. 判据的可执行细节

- 「同拍」判据：读两个元素的 `animationDelay`（均为负值），换算到 1.6s 周期做差，断言 `|Δ| < 50ms`；同时断言 `animationDuration === "1.6s"` 与 `linear`。
- 「消息不移位」：`open=false` 时 `message-row` 在 DOM 且其 `offsetTop` 与展开前后一致（±1px）。
- 「竖线」：取展开体 `getBoundingClientRect().left + 12` 与子行图标 `left`，|Δ| ≤ 1；`borderLeftWidth === "1px"`；消息左缘不在该 x 上。
- 颜色与动画一律 E2E 计算样式；jsdom 只断结构与文案。
- 时长判据用假时钟；E2E 只匹配 `/· \d+s/`。
- 时钟可见性判据：`Object.defineProperty(document, "visibilityState", …)` + `vi.useFakeTimers()`。

## 10. 不新增的机制

- 不引 motion 库 / CSS-in-JS；不加设置开关（自动折叠开关删除，偏好键移除）。
- 不新增 store 切片：轮展开集合放 `SessionCanvas` 本地 state；不写日志。
- 不做 step 级分组、标题防抖、展开体高度上限、group 级滚动跟随。
- 不改 `derivePhase` 判定；不改围栏/接管条/目标横幅/压缩行。
