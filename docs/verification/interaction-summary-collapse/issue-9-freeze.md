# issue #9：执行任务过程中界面卡死（复现与修复对比）

## 复现步骤（自动化，`shell/e2e/v9-responsive.spec.ts`）

1. 宿主用 mock provider 建会话，夹具现场生成在 `.e2e/v9-long-stream.json`：
   - 前 10 条小回合（每条一句正文）→ 攒出 10 次交互的历史，画布可滚动；
   - 第 11 条消息对应的回合：400 段思考 → `read` 工具 → 200 段思考 → `bash sleep 4` → 200 段流式正文。
2. 打开该会话（壳会先回放全部 durable 记录，再接活流）。
3. 在页面内装探针：`requestAnimationFrame` 采帧间隔、`PerformanceObserver('longtask')` 采长任务；
   每 120ms 真点一次「交互总标题」并滚动一次画布，记录点击 → `aria-expanded` 翻转的延迟。
4. 用 composer 发出第 11 条消息，等交互从 `running` 收口到 `done` 后停止探针。
5. 指标落盘到 `issue-9-metrics.json`；判据见 spec 末尾（`maxGap < 250ms`、`gapsOver200 ≤ 2`、
   `maxLongTask < 250ms`、交互共 11 个、没有 `stream-end`）。

同样的步骤在 0.1.5 修复前后各跑一次：修复前用 `git stash` 只回退 5 个实现文件，其余不变。

## 修复前后对比（同一台机器、同一夹具）

| 指标 | 修复前 `issue-9-before.json` | 修复后 `issue-9-after.json` |
| --- | --- | --- |
| 最大帧间隔 | **766.6 ms** | **33.3 ms** |
| 超过 200ms 的帧间隔 | 3 次 | 0 次 |
| 长任务条数 / 总时长 / 最长 | 4 / **1612 ms** / **768 ms** | 0 / 0 / 0 |
| 点击开合延迟（p95 / max） | 3.0 / 3.3 ms | 2.5 / 2.9 ms |
| 滚动可滚 / 采样帧数 | 是 / 205 | 是 / 290 |

修复前 766ms 的帧间隔就是「点了没反应」的那一下：一次 `assistant/chunk` 会触发整棵画布重算 +
整表重渲（`transcript`/交互/分组/围栏/文件/相位/目标全量派生），长思考时一秒钟能来几百条。
修复后同样的流式压力下主线程没有超过 250ms 的空档，滚动与开合都在 3ms 内响应。

## 改了什么（只动壳，`src/` 零改动）

1. **帧合批**：`stores/app.ts` 把 SSE durable 帧先入队，按动画帧合批调 `applyFrames`；
   `core/reduce.ts` 新增 `reduceMany`（一次追加、一次分页），语义与逐帧 `reduce` 相同（判据在
   `tests/core/reduce.test.ts`）。换会话/断流时旧队列作废，终态前把余帧落盘。
2. **派生收敛**：`SessionCanvas` 的可见行、交互、分组、分段、围栏归属、文件、相位、目标全部
   `useMemo`，不再随每秒时钟或 composer 状态重算。
3. **渲染收敛**：`MarkdownText` 变 `memo`（正文不变就不重渲染整棵 Markdown 子树），`openFile`
   用 `useCallback` 固定引用。
4. **resize 去抖**：`App.tsx` 的窗口 resize 按动画帧合并一次夹取，拖窗口不再每个事件重排三栏。

## 备注

- 探针里的「点击延迟」在修复前也不高：主线程被长任务占住时，`performance.now()` 的起点已经
  在解冻之后，所以真正能说明卡死的是帧间隔与长任务；点击延迟用来看修复后交互链路本身没退化。
- 夹具里的 `sleep 4` 提供稳定的「执行中」窗口；流式段数（400/200/200）刻意压在宿主
  1024 条慢消费者阈值以下，避免把「合成突发」当成产品缺陷。

## 第二轮：长 bash + 长流式正文，rAF 停摆时仍会攒到结束

第一轮修的是「每来一条 chunk 就整棵重渲」，判据是帧间隔与长任务；但用户实测长任务仍会
「卡住，然后突然整段输出」。换用按节奏吐的桩（`shell/e2e/stub-openai.mjs` 的 `/paced/v1/*`）
重新复现，用例在 `shell/e2e/v11-stream-liveness.spec.ts`：

1. 40 片思考（20ms/片）→ `bash sleep 6` → 400 片正文（20ms/片），前面先攒 10 轮历史；
2. 探针按「正文行文本长度变化」记增长节奏（次数、间隔、单次增量占比），另采帧间隔与长任务；
3. 第二条用例把 `requestAnimationFrame` 换成只记账不回调的空实现，模拟窗口被遮挡、
   标签页在后台时 rAF 停摆。

| 指标 | rAF 正常（1440×900） | rAF 停摆 |
| --- | --- | --- |
| 首字（思考行） | 144.7 ms | 修复前整轮 0 次落投影 |
| 正文首字 | 7086.5 ms（含 `sleep 6`） | 修复后停摆 1.5s 内增长 14–15 次 |
| 正文增长次数 / 每秒 | 381 / 46.8 | — |
| 相邻两次增长的最大停滞 | 49.3 ms | ≈100 ms（墙钟上界） |
| 单次最大增量占总字符 | 0.5% | 0.5% |
| 最大帧间隔 / 长任务 | 33.3 ms / 0 条 | — |

- **根因**：合批只挂了 `requestAnimationFrame`。rAF 在后台标签页、被遮挡的窗口、以及被长任务
  饿死时都不回调，帧队列就一直攒着；恢复或整轮结束时一次 `applyFrames` 全落下去。
- **改法**：`stores/app.ts` 在 rAF 之外再挂 100ms 墙钟上界（`FLUSH_MAX_DELAY_MS`），谁先到谁落；
  `discardQueuedFrames` 两条调度一起取消。`src/` 零改动。
- **回归判据**（不只看 `maxGap`）：`growthSteps ≥ 20`、`maxStall < 1s`、`maxSharePct < 60`、
  rAF 停摆期间 1.5s 内增长 ≥ 5 次；`maxGap < 250ms` 与长任务只作主线程兜底。
