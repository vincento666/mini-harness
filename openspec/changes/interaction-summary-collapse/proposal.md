# interaction-summary-collapse：交互级折叠与总标题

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

## 不做什么

- 不改 `src/mini_harness` 内核，不新增宿主事件或端点（指标全部由既有 durable 事件算）。
- 不新增 step 级标题层：轮展开后看到的是该轮 step 的动作行（推理/工具），shell 现有投影没有 step 标题，本 change 不造一层。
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
