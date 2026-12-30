# schedule-write-confirm-card：tasks

> **状态（2026-12-30）**：proposal 阶段，**未实现**；只落规格与验收骨架，待人审后再进 apply。
> 每个任务是一个 red → green 单切片，括号里是它测的 seam；**不新增 seam**（11 §7：落既有 seam ② 工具契约与 ⑥ CLI 黑盒，壳判据落 shell `vitest`）。
> design §9.1 的 2 项待裁未决之前，本 change MUST NOT 进 apply。

## 0. 开工前置

- [ ] 0.1 人审通过本 proposal / design / 三份 spec delta；design §9.1 两项待裁（① 审批门消费确认卡结论的机制、② 卡片载荷落日志的读法）有裁决；§9.2 三项已由 Bunny 2026-12-30 裁（③ delete 行只呈现「是否采纳」、④ UAT 放 `docs/verification/`、⑤ `inbox` / `toInbox` 形状不算改 11 §2），如需推翻一并在此记
- [ ] 0.2 ① 若裁为「路径 Z」，先在 `docs/adr/` 立 ADR 记录「审批门新增确认卡授权来源」及其代价与回滚（AGENTS.md：触及 A–F 不变量须 ADR + 人裁决）；若裁为 Y 或 X，按 design §5 替换 `specs/fences/spec.md` 的那条 Requirement 并同步 design / tasks
- [ ] 0.3 确认实现 change 的写域与分支（不触碰 `schedule-workbench`；不改 `ask_user` 与 `question/*` 既有形状；不动壳 undo 栈与收件箱「待确认区」）
- [ ] 0.4 确认依赖顺序：卡片机制只依赖现有 `GET /schedule/state`，可先落；`toInbox` / `inbox` 通路与 `GET /schedule/items/{id}`（P3）依赖适配层（ADR-0082 + P1–P7），未落地时 `toInbox=true` MUST NOT 降级为直写
- [ ] 0.5 对齐边界：写操作仍 `mutates=True` 走既有审批门（11 §1）；不启用 workbench 侧 proposals / approve / reject / `X-Schedule-Actor: ai`（P6）；`schedule_tools.py` 现状仍发 `X-Schedule-Actor: ai` 并读 `/api/proposals` 的偏差归适配层 / 工具对齐 change，本 change 不顺手改

## 1. A-7 审批内容补齐（卡片前置切片）

- [ ] 1.1 red：三个写工具的审批提问文本为非空、且 `approval/request` 的 `arguments` 含 `reason` 的判据先行（seam ②）；green：三个写工具覆写 `approval_detail()` 并接受 `reason` 入参
- [ ] 1.2 red：非卡片路径的审批载荷带状态 / schema / 上下文 / 改动理由四类摘要的判据（seam ②）；green：工具侧用 `GET /schedule/state` 预读组装并写入载荷
- [ ] 1.3 预读失败时审批仍可问人（不因预读失败而跳过审批门），且失败以结果返回、不抛异常（seam ②）

## 2. 卡片机制（工具 + 事件 + 门 + 宿主端点）

- [ ] 2.1 red：`schedule_confirm_write_plan` 入参校验（0 行 / 51 行 / `rowId` 重复 / `reason` 空 → `TOOL_ARGS_INVALID`、不落 `schedule/plan_asked`）的判据（seam ②）；green：入参模型与校验
- [ ] 2.2 red：发卡载荷含 `plan_id` / `round` / `max_rounds` / `rows` / `defaults`，且 `defaults` 固定两列全选、每行四类信息齐备的判据（seam ②）；green：预读组装 + 落 `schedule/plan_asked`
- [ ] 2.3 red：预读失败 → `NETWORK_ERROR`、不发卡、不提问的判据（seam ②）；green：预读失败路径
- [ ] 2.4 red：问不到人 / 超时 → `QUESTION_UNAVAILABLE`、不落 `schedule/plan_answered`、整批零写入、不伪造答案的判据（seam ② + ⑥）；green：门等待与失败路径
- [ ] 2.5 red：宿主端点 `POST /sessions/{session_id}/schedule-plans/{plan_id}` 形状（`202` / `400` 空意见 / `404` 不存在或重复应答）的判据（seam ⑥）；green：端点与门登记
- [ ] 2.6 red：全盘否定整批零写入（含已勾选）、`reject_all=false` 时逐行结果回传的判据（seam ② + ⑥）；green：应答落 `schedule/plan_answered` 并把结构化结果回给 agent
- [ ] 2.7 red：轮次计数按日志连续 `reject_all=true` 链、换 `plan_id` 不绕过、到上限回 `PLAN_ROUND_LIMIT` 且不再重生成的判据（seam ② + ⑥）；green：轮次计数与上限
- [ ] 2.8 词表登记 `schedule/plan_asked` / `schedule/plan_answered` / `schedule/plan_consumed` 三个事件类型，结果词登记 `PLAN_ROUND_LIMIT`；既有 28 个具体类型与 `error/*` 行为不变（seam ④）

## 3. 审批门与确认卡的关系（按 0.2 的裁决执行）

- [ ] 3.1 red：卡片覆盖的写调用不重复提问、落 `schedule/plan_consumed` 的判据（seam ② + ⑥）；green：审批门按日志核验四条件
- [ ] 3.2 red：未采纳 / 全盘否定 / 伪造引用 / 重复消费 / 未带引用 五种情形照常提问或行为不变的判据（seam ② + ⑥）；green：核验失败一律回提问路径
- [ ] 3.3 red：沙箱 `read-only` 档下确认卡引用 MUST NOT 绕过沙箱轴的判据（seam ②）；green：沙箱轴判定顺序不变
- [ ] 3.4 `approval/request` 载荷加 `plan_id` / `row_id` / `source: "plan_card"`；`approval/response` 仍落盘且 `decision` 为 `APPROVED`（seam ④）

## 4. 写入映射与 inbox 参数

- [ ] 4.1 red：三种结果各自落到「零调用 / 省略或清除 `plainDate` / 带 `plainDate` 直写」的判据（seam ②）；green：写工具接受 `toInbox`（缺省 `false`，缺省时行为逐项不变）
- [ ] 4.2 red：`toInbox=true` 与显式 `plainDate` 同传以 `toInbox` 为准的判据（seam ②）；green：冲突处理
- [ ] 4.3 red：`schedule_delete_item` 传 `toInbox` → `TOOL_ARGS_INVALID` 的判据（seam ②）；green：删除工具不接受该入参
- [ ] 4.4 red：适配层未落地时 `toInbox=true` 返回结构化失败（`retryable=false`）、不降级为直写的判据（seam ②）；green：不降级规则
- [ ] 4.5 red：串行执行、单行失败不阻断后续行、逐条结果如实回报的判据（seam ②）；green：执行顺序与失败处理

## 5. 壳渲染（shell `vitest`）

- [ ] 5.1 red：表格渲染、两列开关默认勾选、每行四类信息可见、不新增面板页的判据；green：pending 位新卡片组件
- [ ] 5.2 red：人改开关后提交的请求体、空意见不可全盘否定、delete 行只有一个开关的判据；green：提交链路
- [ ] 5.3 red：带 `source: "plan_card"` 的 `approval/request` 不渲染成待审批条的判据；green：pending 过滤
- [ ] 5.4 red：`QUESTION_UNAVAILABLE` / `PLAN_ROUND_LIMIT` / `schedule/plan_answered` 三种收口、同一时刻只展示队首的判据；green：收口与队首语义

## 6. 收尾

- [ ] 6.1 真实端点验收（记录 `docs/verification/schedule-write-confirm-card-real-endpoint.md`；适配层未落地时只验 `toInbox=false` 路径与不降级规则，`toInbox=true` 记为未验）
- [ ] 6.2 UAT 验收（独立代理跑与独立判决，非实现者；场次手册 `docs/verification/schedule-write-confirm-card-uat.md`，本目录 `uat.md` 只是指向它的指针）
- [ ] 6.3 变异测试一轮（记录 `docs/verification/schedule-write-confirm-card-mutation.md`；种子见 `verification-contract.md` 坏法清单）
- [ ] 6.4 Learning Gate：可复用教训写进 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`
- [ ] 6.5 归档时 sync delta 进主规格（新建 `openspec/specs/schedule-write-confirm-card/`，`web-shell` 与 `fences` 合入各自主规格），重跑 `openspec validate --all --strict`，不手改主规格假绿
