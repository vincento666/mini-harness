# shell-v2-process-groups：design

## 1. 边界

纯壳改动：`shell/src/{components,core,runtime}`、`shell/src/index.css`、`shell/tests/**`、`shell/e2e/**`。零 `src/`（Python）、零协议、零依赖。改投影（`transcript.ts` 增轮级父行与标题数据）、改渲染（`SessionCanvas`）、新增分组/构词纯函数、新增木棉图标与扫光样式；退役 `StatusRow`、会话级任务头、`turn` 行与「对话流节点自动折叠」开关。**不新增**独立的 composer 状态组件：相位由运行中轮的轮尾父行承担。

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
  | { kind: "group-child"; row: TranscriptRow; turn: number }            // 仅在 open 时产出
  | { kind: "group-footer"; view: TurnGroupView; open: boolean };        // 父行 = 轮尾，恒在最后
```

- 子行 = `reasoning` / `tool` / `attempt` / 静态 `retry`；消息、`goal-round`、`artifact`、`compaction`、`context-error`、`error` 是 `row` 条目，**永不折叠、永不移位**。
- 顺序：按输入顺序产出该轮的 `row` 与 `group-child`；渲染时把该轮子行**集中到轮尾的展开体里**（父行之前），消息留在原位、位置不变，`open=false` 时子行不渲染。运行中的轮是最后一条，所以它的 footer 天然落在内容末尾（输入坞上方、左对齐、随内容滚动）。
- `open` 来自 `SessionCanvas` 的本地 `Set<turn>`；**所有轮默认不在集合内**（含运行中的最新轮）。点击 footer 切换。
- 一轮若只有等待（`model/request` 后无 chunk）则没有子行，footer 仍在该轮末尾，标题为「正在等待模型响应」。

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
4. 结束、0 类 → `已完成分析`；1 类 → 其结束标签；2 类 → `A和B`，第二标签以「已」开头时省略该「已」（例：`已执行命令和读取文件`）；3 类 → `A、B和C`（最后一项用「和」）；>3 类 → 前三 + `等`。
5. 分类排序：计数降序，同数按固定类序（read → search → write → edit → commands → subagents → plan → questions → tools）。
6. 标题不含计数；`meta` = 运行中 `· {n}s···`，结束 `用时 {n}s · {steps} 步 · {toolCalls} 次工具调用` + 该轮文件/命令计数（零项省略），`tabular-nums`。

## 5. 父行即状态行（单一元素）

- 运行中轮的父行（轮尾 footer）**就是**状态行：木棉 + 相位词（`derivePhase` 输出）+ `· {n}s` + `···`；结束态换成聚合标题。DSH 里底部状态与活跃轮标题是同一个东西，壳不另建 `ComposerStatus`。
- 位置：该轮内容之后的最后一条，因此在最新轮运行时就落在输入坞上方、左对齐；随内容滚动，不 sticky、不 fixed。
- 时长键：`turn:{turn}`（footer 整轮阶段）+ `phase:{phase}:{seq}`（相位词换词时重锚）；`document.hidden` 时 clock 不 tick。
- 无障碍：`aria-live="polite"` 只挂在相位词/聚合标题上；时长与 `···` `aria-hidden`。
- 审批与问答待决时，footer 标题显示 `等待你的审批` / `等待你的回答`；画布别处不再出状态节点。

## 6. 渲染与 DOM

```
<div data-testid="turn-block" data-turn>
  {open ? <div id role="region" class="ml-6 border-l border-line py-1 pl-3">子行…</div> : null}
  <div data-testid="turn-group" data-turn data-running data-open>
    <div data-testid="turn-group-surface" class="group/row relative flex min-h-8 items-center rounded-md px-2 hover:bg-surface-hover">
      <button aria-expanded aria-controls class="absolute inset-0 rounded-md" />
      <span data-testid="turn-group-icon" aria-hidden class="size-4 shrink-0">木棉/分类图标</span>
      <span data-testid="turn-group-title">相位词或聚合标题</span>
      <span data-testid="turn-group-meta">元信息</span>
      chevron
    </div>
  </div>
</div>
```

- 父行是**轮尾**：子行容器在父行之前（展开时才出现），父行永远是该轮最后一条——运行中轮的父行因此紧贴输入坞上方。
- 父行复用 `ProcessRow` 的几何，但**不**复用它的 disclosure 逻辑：父行始终有唯一 disclosure（含运行中）。
- 竖线：展开体自身 `ml-6 + border-l + pl-1`（子行自身 `px-2`），子行图标位于展开体左缘 + 12px 左右；判据量「子行图标左缘 = 展开体左缘 + 12 ± 1」与「展开体 `borderLeftWidth === 1px`」。
- 子行图标：思考用木棉，工具用渲染意图符号；运行中扫光、定稿静态。
- `data-testid`：`turn-group`（父行，轮尾）/ `turn-group-title` / `turn-group-surface` / `tool-row` / `reasoning-row` / `attempt-row` / `retry-row`（静态「已重试」）。

## 7. 木棉与扫光

- `KapokIcon`：内联 SVG、`viewBox="0 0 106 102"`、六段 `d` 与 `pattern` 逐字取自 `docs/kapok-dot-icon.svg`、`useId()` 隔离 id、静态层 0.35 + 运行态高亮层 0.85（`.kapok-sweep` 遮罩）。
- `.status-shimmer` / `.icon-sweep` / `.kapok-sweep` 与 `@keyframes`：1.6s linear infinite；端点只用 `--fg-muted` / `--fg-secondary`。**只有一个状态元素**，所以不需要跨元素同步：扫光在父标题与运行中的子行标题上各自常驻即可。
- 运行中的字符图标槽由调用方传 `sweepIcon`；木棉行不传（不叠双遮罩）。
- 非活跃轮：父/子标题 `--fg-muted`、无动画；hover 时父标题升 `--fg-secondary`。

## 8. 测试

- `tests/groups.test.ts`：`titleOf` 全部构词分支（含第二个「已」省略 → `已执行命令和读取文件`、四类 + `等`、标题无 `\d`）；分类计数与排序；`stats` 去重（同路径两次 `write` 计 1 个文件）；`groupCanvas` 的条目序列（父行在首个子行处、消息夹在子行之间且 `open=false` 时仍在原位、运行轮默认 `open=false`、`retry` 静态行属子行）。
- `tests/components/TurnGroup.test.tsx`：父行是轮尾（子行容器在它之前）、运行轮也有 disclosure（默认 `aria-expanded=false`）；点开后子行 `aria-expanded=false`；`Esc` 回焦；`data-*` 同步；运行中标题逐字等于 `derivePhase` 相位词、结束后为聚合标题；空闲时不出现相位词。
- `tests/components/ToolRow.test.tsx`：运行中 `正在运行命令 · bash · {首行}`、定稿 `已执行命令 · bash`、`data-name` 恒 `bash`。
- `tests/components/KapokIcon.test.tsx`、`tests/phase-clock.test.tsx`、`tests/elapsed.test.ts`、`tests/clock.test.ts`、`tests/status-shimmer.test.ts`：沿用（键改 `phase:{phase}:{seq}` / `turn:{turn}` / `reasoning:{seq}`）。
- 退役清算：删 `StatusRow.tsx` 与 `StatusRow.test.tsx`；改 `SessionCanvas.test.tsx`（`task-summary` → `turn-group`、折叠粒度按轮）、`transcript.test.ts`（`turn` → `turn-group`）、`stream.test.ts` 与 `Settings.test.tsx`（删开关）、`e2e/s1-conversation.spec.ts` 等既有 E2E 里的 `status-row` / `task-summary` / `turn-row` 断言。
- `e2e/v2-groups.spec.ts`：父行是轮尾且默认折叠；点开后子行仍收起；消息仍在；运行中父标题扫光（`1.6s linear infinite`）、旧轮标题无动画；子行图标 x 对齐展开体；滚动时父行不吸顶；`reducedMotion` 静止且 `···` 仍在；状态行随相位换词且不存在第二条状态元素。

## 9. 判据的可执行细节

- 「同拍」不再需要：相位状态与轮父标题是同一个元素（`turn-group-title`），没有第二条要同步的标题。
- 「不吸顶」：E2E 滚动会话后取 `turn-group` 的 `getBoundingClientRect().top`，断言它随滚动位移（与滚动前差值 ≈ 滚动量），且其 `position` 不是 `sticky`/`fixed`。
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
