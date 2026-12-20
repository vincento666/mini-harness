# team-member-surface：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-20）**：propose 已落盘，**未开工**；等 proposal / design / specs 人审与 F1–F4 裁定后再 apply。`openspec` 不在 PATH，用 `npx -y @fission-ai/openspec@2.4.1` 代跑。

## 0. 开工前置

- [ ] 0.1 归档序对齐：确认 1.1 已归档（主规格含「运行中子会话的活登记」），且 C-03 / C-04 已合入或已 rebase；本 change 的 delta 在 apply 前一天按当时的 `openspec/specs/subagent-delegation/spec.md` 复核一次（1.1 写的「`status` 恒为 running」由本 change 取代）
- [ ] 0.2 F1–F4 裁定落盘：把四个分叉的结论写回 design §6，未裁定的不进入 apply

## 1. 成员条目与三态派生（seam ⑦ 委派 / ④ 日志）

- [ ] 1.1 `ChildEntry` 加 `name` / `preset` / `roster_root`（判据：登记后从条目读得到，`view()` 仍是九键、不含这三样）；先红 → 转绿
- [ ] 1.2 `derive_member_status`：末条 `turn/end` → `idle`，其它 → `running`；按 `last_seq` 缓存（判据：同一 `last_seq` 连查三次结果相同且不写记录）；先红 → 转绿
- [ ] 1.3 `view().status` 改取派生值；无活条目走索引 `ended`（判据：收尾后列表只剩 `ended`、无 `running` 残留）；先红 → 转绿

## 2. roster 与命名（seam ⑦）

- [ ] 2.1 `roster_of(state, root)` 只读投影：`name` / `session_id` / `status` / `preset` / `last_seq` / `started_at`（判据：两个成员各自独立日志、投影条数等于活条目数、不写任何记录）；先红 → 转绿
- [ ] 2.2 查重：同 `roster_root` 内重名登记返回 `False` 且不产生条目（判据：第一个成员状态不受影响；跨根的相同名字互不影响）；先红 → 转绿
- [ ] 2.3 名字可复用：成员 `ended` 之后同名可再登记成功（判据：同名两次的 `session_id` 不同、旧条目不在 roster 里）；先红 → 转绿
- [ ] 2.4 扁平：成员（`depth == 1`）不能成为 roster 根，`roster_of(member_id)` 返回空（判据：成员节点下的投影为空，不抛异常）；先红 → 转绿

## 3. 额度与冻结面（seam ⑦ / ⑥）

- [ ] 3.1 `maxMembers` 引用 `MAX_ACTIVE_SUBAGENTS`（判据：两者相等且等于 8；改常量则两者一起变）；先红 → 转绿
- [ ] 3.2 超限：第 9 个并发成员返回 `ACTIVATION_LIMIT_REACHED`、不产生条目、不留 `running` 残留；先红 → 转绿
- [ ] 3.3 冻结面：`protocol=1`、`features` 两项、`capabilities` 五键、`GET /sessions` 九键、端点清单不新增路径、父 SSE 帧序列逐帧不变（复用既有判据，零改动）；先红 → 转绿
- [ ] 3.4 普通 subagent 零回归：不取名时成功 / 失败 / 派发前失败三类 `tool/result` 与三段文本逐字不变；先红 → 转绿

## 4. 收尾

- [ ] 4.1 真实端点验收（记录 `docs/verification/team-member-surface-real-endpoint.md`）：真实端点下跑一次「根会话派两个带名字的成员 → 查 roster 三态 → 其中一个收尾后 roster 只剩一个活成员、索引里那条是 `ended`」；mock 全绿不算完成
- [ ] 4.2 UAT 验收（记录 `docs/verification/team-member-surface-uat.md`；独立代理跑与独立判决，非实现者；需人的场次先问人）
- [ ] 4.3 变异测试一轮（记录 `docs/verification/team-member-surface-mutation.md`）：按 design §5 的六个种子逐个改坏，确认每个都至少被一条测试杀死；还原前先看 `git status`
- [ ] 4.4 Learning Gate：把本轮可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱（「`idle` 无生产者」至少要进判断类），没有就写 `NO-PROMOTION`
- [ ] 4.5 归档时 sync delta 进主规格：本 change 的 delta 进 `openspec/specs/subagent-delegation`，`openspec validate --all --strict` 全量重跑；不手改主规格假绿
