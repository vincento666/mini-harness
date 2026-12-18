# 设计：interaction-summary-collapse

## 1. 边界与模块

| 模块 | 职责 | 依赖 |
|---|---|---|
| `shell/src/core/interactions.ts` | 纯函数：交互切分、指标聚合、条目分段（`before`/`body`/`after`/`status`）、折叠时机决策、总标题文案 | `events` / `groups` / `files.normalizePath` |
| `shell/src/components/InteractionGroup.tsx` | 总标题行：标题、指标、`aria-expanded`/`aria-controls`、Esc 收起回焦、展开体 | React、`core/interactions` |
| `shell/src/components/TurnGroup.tsx` | 轮标题（保留 kernel `turn/start`/`turn/end` 分组）；新增折叠态 `turn-preview` 槽位放最新动作行；收口状态按 `stop_reason` 取词 | `core/groups.endLabelOf` |
| `shell/src/components/SessionCanvas.tsx` | 装配：`entries → segmentInteractions → 渲染`，维护交互展开态与 500ms grace 计时器 | 上述三者 |
| `shell/src/core/transcript.ts` | 轮级父行记录 `stopReason`（来自 `turn/end.stop_reason`） | 无 |
| `shell/src/core/groups.ts` | `TurnGroupRow.stopReason`、`stopLabelOf` / `endLabelOf` | 无 |

指标口径只出现在 `core/interactions.ts`，组件不自己算数；`segmentInteractions` 只做归属，不改指标。

## 2. 交互切分

遍历 durable 记录，状态机：

| 事件 | 动作 |
|---|---|
| `turn/start` | 记 `pendingStart`（seq、ts），本轮尚未定归属 |
| 本轮首条 `user/message`（`source.kind == "user"` 或来源字符串不在 `workspace-instructions`/`skill-catalog`） | 先把上一个仍在跑的交互收口并标 `interrupted`，再以该 `turn/start` 开新交互 |
| 本轮首条 `user/message`（`source.kind == "goal"` 或注入来源） | 沿用当前交互，轮数 +1 |
| 本轮第一条非边界事件（`run` 入口无 `user/message`） | 以 `pendingStart` 开新交互（无则沿用） |
| `step/start` / `tool/call` / `tool/result` / `turn/end` | 计入当前交互指标；`turn/end` 写 `stopReason` 并把 `running` 置 false |

交互视图字段：`index`、`startSeq`、`endSeq`、`running`、`interrupted`、`stopReason`、`metrics`。分段靠 `seq` 落区间对齐，不靠数组下标。

## 3. 指标口径

| 指标 | 来源 | 备注 |
|---|---|---|
| 轮数 | `turn/start` 条数 | goal 注入轮也算一轮 |
| 步数 | `step/start` 条数 | 每个 step = 一次 model 请求 + 一批工具 |
| 工具调用数 | `tool/call` 条数 | 含被围栏拒绝的调用 |
| 修改文件数 | `tool/result.outcome == "OK"` 的 `write`/`edit` 去重路径 | 路径做词法归一（去 `./`、折叠 `//`） |
| 读 / 写 / 命令 | `read` / `write`+`edit` / `bash` 的 `tool/call` 条数 | 按调用数，不按成功数 |
| 总用时 | 交互首轮 `turn/start.ts` → 最后 `turn/end.ts`；进行中取 `nowMs` | 向上取整到秒、1s 下限（与 `formatElapsed` 同源） |

## 4. 分段与最终总结归属

`segmentInteractions(entries, views)` 把画布条目按交互切成段，段内再分三块：

- `before`：交互开头连续的用户消息——始终可见，不进总标题。
- `body`：其余条目——收进总标题。
- `after`：结束后留在总标题外的条目。
- `status`：没有最终总结时的状态行文案。

归属规则：

1. 结束态最后一条**非空助手正文**只有在 `stopReason ∈ {null, MODEL_COMPLETED}` 时才切到 `after`（最终总结 = 最后一个 step 的 `model/response.content`）。
2. 其它收口原因不切：最后那段正文留在 `body`（算过程内容），`status` 写「没有最终总结：本轮以「…」收口」。
3. `error` / `context-error` 行始终移到 `after`：错误是安全信号，不随过程收起。
4. 进行中不动任何条目（全部在 `body`，总标题展开即可见）。

## 5. 折叠时机

> **2026-12-18 起 §5–§9 是合并前的历史设计**：交互总标题、500ms grace、交互级指标与步骤层已删除，现行设计见 §11。

默认展开态 = `running`；用户手动开合过的交互记在组件 state 的 `Map<index, boolean>` 里。

`collapseAction(previousRunning, running, deferred, goalDone)`：

| 输入 | 输出 | 行为 |
|---|---|---|
| `running == true` 且有待折叠计时器 / 上一帧是收起的 | `open` | 取消计时器、清手动状态（回到展开） |
| `running == true` 其它 | `none` | 不动 |
| 上一帧 running、现在不跑、goal 未完成 | `defer` | 起 500ms 计时器，到点写「收起」 |
| 上一帧 running、现在不跑、goal `phase == complete` | `collapse` | 立即写「收起」 |
| 首帧就是结束态 | `none` | 按默认收起，不触发动作 |

计时器存 `useRef<Map<number, ReturnType<typeof setTimeout>>>`；切会话与卸载时清空。

## 6. 层级与视觉

```
[交互总标题]  1 轮 · 4 步 · 3 次工具调用 · 1 个文件 · 读 1 · 写 1 · 命令 1 · 13s
   ├ 轮标题（kernel turn）→ 展开：该轮各步骤标题（步骤 n：工具数 · 有无正文）
   │     └ 步骤展开 → 该步动作行（推理/工具/重试/被打断）；轮折叠时只留最新动作预览
   └ 过程正文（中间 step 的非空正文，按时间顺序）
[最终总结正文]            ← 与总标题同级
[状态行]（异常收口时）      ← 与最终总结同级
```

- 总标题图标用中性 `brain`（结构层），轮标题保留既有木棉/动作图标（状态层）。
- 指标一行右对齐、11px、等宽数字，`≤720px` 允许换行；hover 只给标题下划线，不加底色。
- 折叠态 `turn-preview` 缩进与 `.turn-body` 对齐（左 8px），只放最新一条未完成动作行。

## 7. 测试策略（seam）

| 层 | 判据 | 跑法 |
|---|---|---|
| 壳单元（`tests/interactions.test.ts`） | 切分（人类消息/goal 注入/中断）、指标六项、用时、分段四块、异常不造总结、`collapseAction` 四态 | `cd shell && npx vitest run` |
| 壳组件（`tests/components/InteractionGroup.test.tsx`） | 默认收起、点开顺序、Enter/Space、Esc 回焦、六项指标、三种状态字 | 同上（jsdom） |
| 壳回归 | `TurnGroup` / `SessionCanvas` / `Settings` / `GoalSummary` 既有断言按新层级更新 | 同上 |
| E2E（`e2e/v5-interaction.spec.ts`） | 真实交互完整形态：进行中折叠与预览、结束自动收起、最终总结在外、指标数值、键盘展开、轮展开顺序；goal 续轮 2 turn + 目标轮分隔线 | `cd shell && UV_FROZEN=1 npx playwright test` |
| 主/启动 E2E | 既有 52 + 14 条按新层级补「先展开交互」步骤 | 主 `playwright.config.ts`、`playwright.start.config.ts` |

## 8. 代价与偏离

- **多一层折叠**：单轮交互结束后要看过程需先开总标题、再开轮标题；换来长交互（goal 续轮、多个 step）不把画布撑满。
- **指标按事件数**：`读/写/命令` 计调用数而非成功数，失败调用也计；修改文件数只认成功写入，两者口径不同，已写在标题 `title` 之外的本文件里。
- **错误横幅单独留在外面**：异常收口的错误不会被折叠藏起来，代价是它不再严格按事件顺序邻近其所属过程行。
- **步骤层只包动作行**：步骤体里是思考/工具/失败尝试/已重试；中间正文与工件留在轮体（轮标题之后），因为最终总结要从轮体里切出去。代价是步骤 4 这类「只有正文」的步骤展开后是空的，正文在下方或总结位置。

## 9. 步骤层（本轮补）

- 行：`transcript` 在 `step/start` 推一条 `step-group` 行（轮内 1 起编号、`running` 到 `step/end` 或 `turn/end` 落）、按 `tool/call.step_id` 累工具数、按 `model/response` 非空正文或流式正文置 `hasText`。
- 分组：`groupCanvas` 在轮内再分一层，产 `step-footer` / `step-child`；步骤折叠时动作行整段丢弃；轮折叠时步骤标题也不进条目。
- 状态：`SessionCanvas` 用 `Map<turn:step, boolean>` 存手动开合，默认值 `step.running`（正在执行的那一步展开）。
- 拒绝的方案：把步骤折叠态写进 store 或日志——折叠是观感，不新增宿主事件（不变量 A/B）。
- 命名：步骤块类名用 `sgroup-*`，避免与 `ProcessRow` 已有 `.step-*` 撞名（一次真实踩坑：`.step { display:flex }` 把动作行布局压坏了）。

## 10. UAT-A 框架/布局

- **标题栏移出滚动区**：`SessionTopBar` 由 `App` 渲染在 `.canvas` 之前，标题与页签才能贯穿主区宽度并与右栏开关同栏；页签状态从 `SessionCanvas` 局部 state 提到 store（`canvasTab`），避免两处各存一份。
- **右栏开关只有一个**：会话态归标题栏；门户（无会话）仍由右栏自己给悬浮开关，开合不跳高度。
- **宽度夹取一处实现**：`core/layout.ts` 的 `clampSidebar` / `clampRail` / `clampLayout` 同时被拖拽与窗口 resize 调用；把手 7px 宽、左右 -3px 负 margin，不占布局宽度。
- **原生目录选择器按桥降级**：preload 暴露 `minihnsDesktop.pickDirectory`，主进程 `dialog:pick-directory`；浏览器没有桥就不渲染按钮，手填路径保留。
- **会话目录用 env 不动内核**：`scripts/portable/start.sh|cmd` 认 `MINIHNS_HOME` 覆盖，Electron `serviceEnv()` 传 `~/.mini-harness`。代价：老安装的 `runtime/<version>/data` 不自动迁移。

## 11. 层级合并修订（2026-12-18）

- **删除两处结构**：`InteractionGroup`（交互总标题、500ms grace、交互指标）与 `StepGroup`（轮内「步骤 N」层）。规范改为「轮标题 → 过程行」两层。
- **为什么**：交互总标题没有独立事件语义；步骤层没有可读标题，只是日志分层。两层叠加导致用户要点两次才能看过程，且中间正文被收进总标题。合并后轮标题是唯一 disclosure，过程行直接挂在展开体里。
- **统计落点**：`TurnGroupRow` 只保留 `steps`、`counts`、`files` 一份口径；工具调用数 = `counts` 求和，文件数 = 成功 `write`/`edit` 去重路径。展开体显示 `1 轮 · N 步 · N 次工具调用 · N 个文件` 与该轮 token/s；收起态不显示统计。
- **正文**：`message-row` 不进入 `turn-block` / `region`；轮标题折叠只丢弃过程行。
- **异常收口**：`stop_reason` 只在展开体补一行原因；正常收口不写「已完成」。
- **代价**：跨轮（goal 续轮）不再有统一总标题；每轮各自一条标题，轮数多时头部行数增加。


