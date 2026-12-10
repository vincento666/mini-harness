# shell-s1-conversation — UAT 场次手册

**执行者与判决者必须分离**：执行代理只记录读数与证据，不宣布通过；判决代理独立查日志与产物后逐场给 PASS/FAIL。只有 tty 交互、屏幕观感等真正需要人的场次才升级给人，先问「继续代跑还是人来跑」。

**环境**：`minihns host`（mock fixture，`--approval-timeout 3 --allow-auto-approval`）+ `minihns web`，会话用 mock fixture（确定性）与 OpenRouter `qwen/qwen4-35b-a3b`（真实端点）各跑一遍；截图/日志存 `docs/verification/evidence/shell-s1-conversation/`。

**终判证据**：执行日志 `/tmp/uat-s1/playwright-final7.log`（干净宿主，11/11 passed）、截图 `/tmp/uat-s1/evidence/`、会话 `/tmp/uat-s1/sessions-final/*.jsonl`。执行者与判决者不是同一代理；判决记录见下。

## 场次

| # | 场景 | 步骤 | 观察读数 | 证据 | 结果 |
|---|---|---|---|---|---|
| U1 | 流式正文与思考 | 用 `s1-stream` 发一条会流式回答的消息 | 正文逐段出现；定稿不重复；刷新后文本相同；乐观发件气泡被 durable `user/message` 收口 | `u1-final.png`、`u1-after-reload.png`、`u1-events.txt`（8 个 chunk、1 个 turn/end） | PWF：终态与刷新一致、`pending-message=0`；mock chunk 亚毫秒，页面未捕捉到中途行（真实端点 7 chunk 已证流式存在） |
| U2 | 轮结束折叠 | 等一轮结束 | 过程收起为「已完成 · 用时 · N 步 · M 次工具调用」；回答仍完整；点摘要展开后过程回来；再刷新仍默认折叠 | `u2-folded.png`、`u2-expanded.png`、`u2-reload.png` | PASS |
| U3 | 工具卡四态 | 依次触发 bash 成功、read 失败、write 审批批准、取消 | 每张卡有图标/工具名/人话摘要；失败与取消不被隐藏；展开有参数与结果；详情四 tab 只读 | `u3a-*`、`u3b-read-failed.png`、`u3c-tool-cancelled.png` | PASS：tab=4、可编辑控件=0、outcome OK / failed / cancelled |
| U4 | 审批批准/拒绝/超时/竞态 | ①批准 ②拒绝 ③`--approval-timeout 3` 不操作 ④双端竞态 | ①恢复 composer 与草稿 ②工具被拒、该轮以 `FENCE_DENIED` 收尾、会话可继续 ③倒计时归零后「审批已超时，工具被拒」、无「已批准」 ④一页 404 不弹错 | `u3a-*`、`u4-deny.png`、`u4t-timeout-result.png`、`u4t-events.txt` | PWF：批准/拒绝/超时终态均正确；「等待超时确认…」窗口过短未捕捉；双端 404 仅有组件测试（`Composer.test.tsx`） |
| U5 | 问答接管 | 触发 `ask_user`，用选项回答 | 接管条不占画布；提交后答案只出现一次；`question/answered` 后恢复 composer | `u5-question.png`、`u5-answered.png`、`u5-events.txt` | PASS：asked/answered 各 1，含答案画布行=1，`question-bar=0` |
| U6 | Composer 边界 | 空白 Enter；输入 `/` 选命令；输入 `/nope`；队列满第二条；点停止 | 空白不发；`/help` 只走 `/commands`；`/nope` 不发请求；409 草稿保留；取消后工具卡取消 | `u6-*`、`u6b-events.txt` | PWF：命令、空白、`/nope`、409 草稿均符合；取消场用无正文的 bash 夹具，未覆盖「已流出内容标被打断」 |
| U7 | 子代理目录 | 收尾带子代理的父会话 | 卡片显示任务/耗时/最终文本；会话头目录只列已收尾子会话；点击只读回放；左栏不列子会话 | `u7-left-no-child.png` + `shell/tests/components/SubagentDirectory.test.tsx` | PWF：左栏不列子会话成立；目录过滤/空态/点击由组件测试覆盖，真实父/子链路未跑 |

## 判决记录

| 场次 | 判决者 | 结论 | 证据复核 | 时间 |
|---|---|---|---|---|
| U1–U7 | 独立代理（非实现者） | U2/U3/U5 PASS；U1/U4/U6/U7 PWF；无 FAIL | 复核 final7 日志、截图、session JSONL 与源码；发现并确认审批超时卡文案缺口、乐观气泡收口缺口与 U4 拒绝终局语义 | 2026-12-10 |

## 判决发现与处置

1. **审批超时的工具卡缺文案**（U4t 发现）：实现只有倒计时，没有在 `approval/response(UNAVAILABLE)` 后把工具卡标成「审批已超时，工具被拒」。已在 `core/tools.ts` + `core/transcript.ts` + `ToolRow.tsx` 补齐，并加单测与 E2E 断言。
2. **乐观发件气泡在快速一轮后残留**（U1 发现）：POST 返回晚于 durable `user/message` 时，pending 在 append 后没有立刻收口，直到下一次事件或刷新。已在 `sendMessage` append 后立即调 `reconcilePending`，UAT 加 `pending-message=0` 断言。
3. **拒绝后的轮次语义**：宿主以 `FENCE_DENIED` 收尾，不继续调用模型；spec/verification-contract 由「轮继续」改为「该轮以 `FENCE_DENIED` 收尾、会话可继续」。
4. **排队错误码**：宿主队列满是 `409 SESSION_BUSY`（不是 429）；spec/design/tasks 已同步改正，UAT 按 409 断言。

## 证据缺口（接受为 PWF，不再阻塞归档）

- 流式中间行：mock chunk 亚毫秒；真实端点已记录 7 个 `assistant/chunk`（`shell-s1-conversation-real-endpoint.md`），中途行的可见性由 RTL 假时钟判据覆盖。
- 「等待超时确认…」：归零到 durable `UNAVAILABLE` 之间只有毫秒级；倒计时数学与文案由 `core/pending` 单测 + Composer RTL 覆盖。
- 「被打断」标记：取消夹具没有已流出正文；`transcript` 对 `model/response.interrupted` 有单测，真实端点取消也因只产生工具调用而无正文。
- 真实 subagent 父/子链路：目录渲染逻辑由组件测试覆盖；真实链路留待宿主轨后续场次。

## 升级给人的条件

- 需要真实 tty 的 `ask_user`/审批交互；
- 木棉/扫光等视觉观感（本 change 不做，S3）；
- 真实端点产生费用或需要人工授权网络/代理。
