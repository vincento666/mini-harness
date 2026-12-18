# interaction-summary-collapse：交互级折叠与总标题

> **2026-12-18 层级合并修订（本文件以下初版描述已被取代）**
>
> UAT 反馈两处结构问题：交互总标题与轮标题叠了两层，收起态还带「已完成/用时/统计」；轮内又插了一层「步骤 N」占位，既没有事件语义，也把正文与过程一起折叠。按 dsh 的会话区改为**两层**：`轮标题（唯一 disclosure）→ 过程行（思考/工具/尝试/重试直接平铺）`。
>
> - **为什么合并**：交互总标题没有独立事件语义，只是轮标题的聚合；步骤层只在日志里有 `step/start`，画布上没有可读标题。两层叠起来后，用户要点两次才看到过程，且中间正文被藏进总标题，违反「有正文就直接打出来」。
> - **谁承接统计**：统计收进轮标题的展开体（`N 步 · N 次工具调用 · N 个文件` + 回合平均 token/s；「1 轮」是常量，2026-12-18 独立验收后删除）；收起态只留「事件语义图标 + 标题 + 箭头」，且只有标题文字响应悬停与点击。不再维护交互级指标。
> - **正文**：所有 `message-row` 与轮标题同级常驻，不参与折叠；折叠只作用于过程行。
> - **自动收起**：初版的 500ms grace / goal complete 立即收起随交互容器一起删除；轮标题默认折叠，运行中无预览行时摊开。
>
> 规范以 `specs/web-shell/spec.md` 的「轮标题与过程行（两层）」为准；下文「做什么」中的总标题、步骤层、用时/指标行属于历史描述，保留用于追溯，不再作为实现判据。

> 基线：`integration/nightly-2026-12-17` @ `25a5470`。分支 `change/interaction-summary-collapse`。只改 `shell/`；`src/` 零改动，不动 0.1.1 发布线。

## 做什么

一次**交互** = 一条人类 `user/message` 到该交互的最终 stop，可能包含 1..n 个 kernel turn。

- **进行中**：交互总标题展开；每轮 step 默认折叠，轮标题行下只留一行「当前正在执行的动作」（只有该行扫光）。
- **结束时**：执行内容收进总标题并自动收起（`turn/end` 后 500ms grace；goal `phase == complete` 立即收起；grace 内出现新 `turn/start` 保持展开）。最终总结正文与总标题**同级**，留在外面。
- **总标题指标**（按 kernel 事件算，不按 UI 分组算）：轮数（`turn/start`）、步数（`step/start`）、工具调用数（`tool/call`）、修改文件数（`write`/`edit` 成功结果去重路径）、读/写/命令数（`read` / `write`+`edit` / `bash` 调用数）、总用时（交互首轮 `turn/start.ts` → 最后 `turn/end.ts`；进行中取当前时间）。
- **层级**：总标题展开 → 按时间顺序的轮标题 + 该轮过程正文（含中间 step 的非空正文）；轮标题再展开 → 该轮的推理/工具等 step 动作行。
- **没有最终总结时不硬造**：末轮以 `MAX_STEPS` / `ABORTED` / `PROVIDER_ERROR` / `FENCE_DENIED` / `CONTEXT_WINDOW_EXCEEDED` 收口时，总结位置显示「没有最终总结：本轮以「…」收口」，最后一段非空 `model/response.content` 归入过程内容。
- **轮标题收口状态**按 `stop_reason` 区分：`MODEL_COMPLETED` / `TOOL_CALLS` →「已完成」，`MAX_STEPS` →「已达步数上限」，`FENCE_DENIED` →「被围栏拒绝」，`ABORTED` →「已中止」，`PROVIDER_ERROR` →「模型出错」，`CONTEXT_WINDOW_EXCEEDED` →「上下文超限」。
- **goal 注入的 `user/message` 不是用户发言**：不渲染用户气泡，只给 goal round 分隔线；文案由 `[轮 n/cap]` 改为 `[目标轮 n/cap]`，与 kernel turn 的「轮」区分。
- **新用户消息抢先到来**：上一个交互还在跑时先收口并标「交互已中断」，不把两个交互的 turn 混在一个容器里。
- **键盘可达**：总标题是原生 `button`，Enter/Space 开合、`aria-expanded`/`aria-controls` 齐备、Esc 收起并回焦；折叠状态只存客户端，切会话重置。

## UAT-A 框架/布局（0.1.1 UAT 反馈 A 组）

- **整页不滚**：`html`/`body`/`#root` 锁 `100dvh` + `overflow: hidden`，滚动只发生在主会话区 / 会话列表 / 右栏内部；`≤999px` 右栏转覆盖层、`≤720px` 左栏转覆盖层，composer 常驻。
- **标题栏**：会话标题 +「对话 / 事件 / 轨迹」左对齐置顶且移出滚动区，底边发丝线；右栏开关进同一标题栏、与标题同高，开合位置不变。
- **三栏拖拽**：左栏 / 右栏可拖拽调宽，夹取给主会话区留最小宽度，宽度落 localStorage。
- **左栏**：「分组视图」改成菜单（按分组 / 平铺）；新建分组加 Electron 原生目录选择器（`dialog.showOpenDialog`），浏览器保留手填。
- **会话目录**：桌面壳起 host 时用 `MINIHNS_HOME` 指到 `~/.mini-harness`，不再落安装目录的 `runtime/<version>/data`；便携脚本在未传该变量时行为不变。

## 不做什么

- 不改 `src/mini_harness` 内核，不新增宿主事件或端点（指标全部由既有 durable 事件算）。
- step 级标题层本轮补（见 tasks 4.1–4.3）：轮展开后先看到该轮各 step 的标题，再展开 step 看动作行。
- 不改 0.1.1 发布线（`pyproject.toml` / `src/mini_harness/__init__.py` / `desktop/package.json` 版本号与 release 流程）。
- 不做跨会话持久化（不改 `localStorage` 形状），不做「关闭自动折叠」开关。

## kernel 口径（已由人只读核对，本 change 仅消费）

- session → turn → step 三层：一个 turn 内多个 step（每个 step = 一次 model 请求 + 一批工具），轮内上限 `max_steps`（默认 8）。
- 下一 turn 只在 goal active + 已武装 + 未超 `max_rounds` + 未停滞时续；**没有 goal 时一条用户消息就是一轮**，不假设一定多轮。
- 最终总结不是独立事件，就是最后一个 step 的 `model/response.content`；中间 step 的非空正文也是过程正文。
- loop 事实见 `src/mini_harness/loop/turn_loop.py` 的 `run_turn`（`turn/start` → 可选 `user/message` → steps → `turn/end`）与 `StopReason` 词表。

## DSH 对照

- **DSH 这么做**：本 change 是壳层交互形态，`docs/dsh-reference/` 里没有交互摘要/多轮折叠的 UI 锚点，未取得一手依据。
- **mini 版选择**：按本产品的人裁形状实现（总标题 + 轮标题两级、指标按 kernel 事件）。是否要再对齐 DSH 的会话摘要形态，作为 `deferred` 开放项留给人裁决；`docs/dsh-reference/` 只做索引，未按章节逐条比对。

## 风险与代价

- 交互折叠后，过程里的错误横幅、工件卡、围栏卡都在总标题内；错误横幅（`error/*`、`CONTEXT_WINDOW_EXCEEDED`）单独留在总标题外，避免安全信号被收起。
- 折叠状态是组件内 state：刷新或切会话回到默认（进行中展开、结束收起），不做跨刷新记忆。
- 500ms grace 是时间常量：宿主侧 goal 续轮若慢于 500ms，会出现「先收起、再展开」的一次抖动。
- 会话目录改到 `~/.mini-harness` 后，老安装的 `runtime/<version>/data/sessions` 不自动迁移：升级后会话列表为空，旧日志仍在原目录。
