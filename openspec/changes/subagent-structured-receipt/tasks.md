# subagent-structured-receipt：tasks

> 每个任务是一个 red → green 单切片（括号里是它测的 seam）；一个红绿循环一次提交，一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-21，归档 sync 后）**：1.1 / 1.3 / 1.4 与 2.x / 3.x 已实施且判据绿；**1.2 的 provider 报错那条不勾**（真实端点 `PROVIDER_ERROR` 未验证）；4.2–4.6 完成。**本 change 仍未具备归档条件**：缺 `PROVIDER_ERROR` 真实端点证据。

## 1. 回执形状（seam ② 工具注册与管线）

- [x] 1.1 成功委派：`tool/result.subagent` 恰为八键、`receipt == 1`、`child_session_id` 等于子日志 `session_id`、`stop_reason == "completed"`、`turns` / `steps` 与子日志条数相等（判据钉值，不钉「键存在」）；先红 → 转绿
- [ ] 1.2 失败路径逐条：provider 报错 / 围栏拒绝，`status` 与既有结果词一致、`stop_reason` 非空、`failure_code` 按路径给出（异常族用不显眼的成员，不用 `ERROR`）；先红 → 转绿
  - 2026-12-20 人裁 A：**取消已从回执判据里去掉**（父的取消结果由 `dispatch.py` 兜底产生，没有回执落点；不为回执动 `dispatch.py` 与回合主循环），spec 已写明「取消的父结果不带回执」。provider / 围栏两条判据已落且有「去掉 `stop_reason` 即红」的实测；**勾选等 4.1 真实端点有 key 时一起补**。
  - 2026-12-20 第二轮真实端点：围栏那条已实测（`denied_by_approval` / `FENCE_DENIED` / `APPROVAL_UNAVAILABLE`，计数与子日志相等）；provider 报错那条仍缺（需故障注入），所以本条继续不勾，缺口与 4.1 同一条。
- [x] 1.3 派发前失败（超深度 / 超容量 / 未知 preset）：回执存在、`child_session_id == ""`、`stop_reason is None`、计数 `-1`；先红 → 转绿
- [x] 1.4 子日志坏掉：委派仍按原词表返回、计数 `-1`、不抛（判据用「坏日志」夹具，前后各取一次 `tool/result`）；先红 → 转绿

## 2. 模型可见分段（seam ②）

- [x] 2.1 成功：`content` 第一行是摘要、第二段是最终文本；空最终文本时是固定句「它没有留下收尾文本。」；先红 → 转绿
- [x] 2.2 失败：诊断段与最终文本段分属不同行，且 `completed` 时**没有**诊断段（正反两面都判）；先红 → 转绿
- [x] 2.3 结果词不回归：`OK` / `NETWORK_ERROR` / 既有失败词与改前逐条相同（一张 `status → 结果词` 的表逐项判）；先红 → 转绿

## 3. 黑盒与冻结面（seam ⑥）

- [x] 3.1 真实 host 子进程跑一次单子会话委派：`/history/events` 里能找到该 `tool/result`，`subagent.child_session_id` 与 `GET /sessions` 里的子会话 id 一致；先红 → 转绿
- [x] 3.2 冻结面：`protocol` 仍 `1`、`features` 仍 `["delta","chunks"]`、`capabilities` 仍五键、`GET /sessions` 九键不动（同路径错方法仍 405、未知路径仍 404）；先红 → 转绿（既有判据复用，零改动）
  - 3.2 的 27 条既有判据原样跑绿（`tests/test_cli_host_protocol_surface.py`），回执只进日志、未触碰 HTTP 冻结面。

## 4. 收尾

- [x] 4.1 真实端点验收（`docs/verification/subagent-structured-receipt-real-endpoint.md`）：接真实端点跑一次「父派子、子会话成功 + 一次失败」两条回执；mock 全绿不算完成（缺 key 时记 BLOCKED）
  - 2026-12-20（首轮）：**BLOCKED（本沙箱无 provider 密钥）**，记 **Known Issue**，不阻断 exp；场次表 R1–R3 已写进文档，拿到 key 后跑完才勾，1.2 的勾选与它一起补。
  - 2026-12-20（第二轮，有 key）：**部分完成**——R1 成功回执、R3 不派子代理、三条真实非成功路径（`invalid_args` / `MAX_STEPS` / `APPROVAL_UNAVAILABLE`）实测 PASS（OpenRouter `qwen/qwen4-35b-a3b`）。**缺口：`PROVIDER_ERROR` 需故障注入、未验证**（`subagent` 入参没有 model / base-url / proxy 覆盖，父级 `--proxy` 无法只作用于子会话），故 1.2 的 provider 那条仍不勾。
- [x] 4.2 UAT 验收（`docs/verification/subagent-structured-receipt-uat.md`，独立代理跑与独立判决，非实现者；场次骨架 propose 时立）
  - 2026-12-20：独立代理执行并独立判决 **PASS**（场次 6/6、0 ISSUES）；证据提交 `8609f82`（`docs/verification/subagent-structured-receipt-uat-evidence/`）。
- [x] 4.3 变异测试一轮（`docs/verification/subagent-structured-receipt-mutation.md`）：design §5 的七个种子逐个改坏，确认每个都被至少一条判据杀死；还原前先看 `git status`
- [x] 4.4 Learning Gate：可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱（满 15 条时先折进既有条目），没有就写 `NO-PROMOTION`
  - 收件箱 15/15 不新增：判断类折进 L-181（同构计数的夹具要让取值不同）；可执行类无新增（补的那条判据本身就是执行器）；一次性项已固化进 spec（取消不带回执）。
- [x] 4.5 DSH 对齐复核（`docs/verification/subagent-structured-receipt-dsh-review.md`）：结算通知四段、`SubagentResult` 四字段、`stopReason` 词表、`structured` 的出现条件逐条对一手源码
- [x] 4.6 归档时 sync delta 进主规格：先确认 1.1 / 1.2 的 delta 已 sync，再 sync 本 change 的 `subagent-delegation` MODIFY；`openspec validate --all --strict` 全绿后归档（本机无 `openspec` CLI 时不得手改主规格假绿）
  - 2026-12-20：本机仍无 `openspec` CLI（`command -v openspec` 为空），且 1.1 / 1.2 的 delta 尚未 sync——归档受阻，不得手改主规格。
  - 2026-12-21：**已 sync**（`npx -y @fission-ai/openspec@2.4.1`；1.1 与 1.2 已于同日先 sync）。`openspec/specs/subagent-delegation/spec.md` 的「父子日志只通过 tool 结果相连」已按 delta 落地——结构化回执八键、`receipt` 版本位、派发前失败的空 id / `null` / `-1`、坏日志 `-1` 不让委派失败、`content` 三段、取消不带回执，加五个新 Scenario。`validate --all --strict` 由 **18 passed / 31 failed（49 items）** 变 **19 passed / 30 failed（49 items）**，失败集合逐项比对只少 `change/subagent-structured-receipt` 一行，**无新增失败**；1.1 / 1.2 仍绿。归档模拟（临时副本）：单独 `archive subagent-structured-receipt --yes` 与「1.1 → 1.2 → 1.3」连做三次均报「Specs already in sync; no files changed」，两份主规格逐字节不动。change 目录仍在 `changes/`，移入 `archive/` 留给合入步骤。
  - **仍未验证（不改判据）**：真实端点 `PROVIDER_ERROR` 一条（见 4.1 与 `-real-endpoint.md`）——本 change 不因 4.6 完成而具备归档条件；主规格「spawn 生命周期由 SubagentPolicy 拥有」里仍留着旧句「…没有最终文本」，与本 change 的固定句「它没有留下收尾文本。」并存，属**跨 Requirement 的措辞冲突**，改它等于改判据，留给下一 change 或人裁。
