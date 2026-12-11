# Tasks

## 1. 纯函数：时间、构词与分组

- [ ] 1.1 写 `tests/elapsed.test.ts`：`0 → "1s"`、`999ms → "1s"`、`12_400ms → "13s"`、无前导零、负值夹 0；先红 → 实现 `src/core/elapsed.ts` 转绿
- [ ] 1.2 写 `tests/groups.test.ts` 构词部分：分类映射、计数排序与同数固定顺序、运行三种构词、结束 0/1/2/3/4 类（两类全等 `已执行命令和读取文件`）、标题不含 `\d`、`meta` 格式与统计去重；先红 → 实现 `titleOf` / `metaOf` / 分类表转绿
- [ ] 1.3 写 `tests/groups.test.ts` 分组部分：`CanvasEntry` 序列（父行在首个子行处、消息夹在子行之间且折叠时仍在原位、运行轮默认 `open=false`、静态 `retry` 属子行、纯等待轮父行插在 `turn-group` 自身位置）；先红 → 实现 `groupCanvas` 转绿
- [ ] 1.4 `src/core/transcript.ts`：`{ kind: "turn" }` → `{ kind: "turn-group" }`（`running` / `startedAt` / `endedAt` / `steps` / `toolCalls` / `counts` / `stats` / `liveCategory`），`tool/call` 计数与在跑表、`tool/result`/`tool/cancelled` 清 live、`model/request` 计步、`turn/end` 收尾；同步改 `visibleCanvas` 调用方与 `transcript.test.ts`；转绿

## 2. 父行组件与折叠

- [ ] 2.1 写 `tests/components/TurnGroup.test.tsx`：运行轮也有 disclosure（默认 `aria-expanded=false`）、点开后子行仍 `false` 且无 `role="region"`、`Esc` 回焦、`data-*` 同步、消息在折叠时仍在；先红
- [ ] 2.2 实现 `src/components/TurnGroup.tsx`（复用 `ProcessRow` 几何、不复用其 disclosure）+ 改 `SessionCanvas` 用 `groupCanvas` 渲染（本地 `Set<turn>` 默认空）；删会话级任务头与 `StatusRow` 渲染；转绿（同步改 `SessionCanvas.test.tsx`）

## 3. 子行标题与相位词

- [ ] 3.1 `tests/components/ToolRow.test.tsx`：运行中 `正在运行命令 · bash · {首行}`、定稿 `已执行命令 · bash`、展开体含参数、`data-name` 恒 `bash`；先红 → 改 `ToolRow` 标题分支转绿
- [ ] 3.2 `ReasoningRow`：标题 `正在思考 · {n}s···` / `已深度思考`，图标槽放木棉；静态 `retry-row` 保留为子行；转绿

## 4. composer 状态行

- [ ] 4.1 写 `tests/components/ComposerStatus.test.tsx`：六种相位换词、无相位不渲染、时长 `aria-hidden`、`aria-live` 只在相位词、审批/问答待决显示对应文案、`--shimmer-delay` 落在 `(-1600, 0]`；先红
- [ ] 4.2 实现 `src/components/ComposerStatus.tsx` 并挂到 composer 容器正上方（不放进画布）；转绿（含删除画布内等待/重试渲染）

## 5. 图标、扫光与同拍

- [ ] 5.1 写 `tests/components/KapokIcon.test.tsx`：六条 `path` 的 `d` 与基准 SVG 逐字相等、静态层 0.35、高亮层 0.85 且带 `kapok-sweep`、`data-running`、`aria-hidden`、实例 id 不同；先红 → 实现 `KapokIcon` 转绿
- [ ] 5.2 写 `tests/status-shimmer.test.ts`：三个类与两个 keyframes、`1.6s linear infinite`、只引用 `--fg-muted` / `--fg-secondary`、无十六进制、reduced-motion 三处退化、两端对 `--surface` 两主题 ≥ 4.5；先红 → `index.css` 加样式转绿
- [ ] 5.3 `usePhaseClock(key, nowMs)`（键 `turn:` / `phase:{phase}:{seq}` / `reasoning:{seq}`）与 `clock` 隐藏时不 tick；各自先红后绿
- [ ] 5.4 同拍：模块级 `SHIMMER_EPOCH` 输出 `--shimmer-delay`，父标题与 `composer-status` 共用；RTL 断言 delay ∈ `(-1600, 0]` 且非 0，E2E 先造 ≥400ms 挂载间隔再断言两者换算后 |Δ| < 50ms
- [ ] 5.5 活跃判定：只有最新进行中的轮与其子行标题、以及 `composer-status` 挂扫光；非活跃轮标题 `--fg-muted` 无动画；工具字符图标由 `sweepIcon` 单通道开启，木棉行不叠遮罩

## 6. 退役清算

- [ ] 6.1 删 `StatusRow.tsx` / `StatusRow.test.tsx`；清理 `task-summary` / `status-row` / `turn` 行在 `SessionCanvas.test.tsx`、`transcript.test.ts`、`stream.test.ts` 的断言；删掉 `fold` / `isProcessRow` / `taskExpanded` 及其测试（按轮折叠取代它们）；删「对话流节点自动折叠」开关与偏好键，改 `Settings.test.tsx`
- [ ] 6.2 更新既有 E2E（`s1-conversation.spec.ts` 等）里对 `status-row` / `task-summary` / `turn-row` 的断言与计数

## 7. 浏览器判据与门禁

- [ ] 7.1 写 `e2e/v2-groups.spec.ts`：父行几何与默认折叠、点开后子行仍收起、消息仍在且 `offsetTop` 不变、两条标题同拍、子行图标 x = 展开体左缘 + 12、`reducedMotion` 静止且 `···` 仍在、`composer-status` 随相位换词
- [ ] 7.2 `cd shell && npm run build && npx vitest run && npm run typecheck && SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 全绿；跑 `e2e/v2-groups.spec.ts` 与全部既有 E2E

## 8. 收尾

- [ ] 8.1 真实端点验收（host + web，真实会话里看轮级折叠、构词与同拍；记录 `docs/verification/shell-v2-process-groups-real-endpoint.md`）
- [ ] 8.2 UAT 验收（独立代理跑与独立判决；场次手册 `docs/verification/shell-v2-process-groups-uat.md`）
- [ ] 8.3 变异测试一轮（记录 `docs/verification/shell-v2-process-groups-mutation.md`）
- [ ] 8.4 Learning Gate
