# 验证契约

**日期**：2026-12-10。这是人审的那一页；通过后进入 apply。

## 目标

用户能在浏览器里看见一轮真实对话的过程——正文与思考逐段流入、工具调用可见可控、审批与问答原位接管 composer、轮结束把过程折叠成摘要——且取消、断线或审批超时都不丢失已经发生的事实。

## 可观察行为

1. **流式（seam ⑥ HTTP 黑盒）**：同一回答在 `model/response` 前逐段出现，定稿后不重复；刷新/重连后文本与刷新前一致。
2. **过程行（⑥）**：等首 token 状态行在首 chunk 后消失；连续重试折叠为一行；`turn/end` 后过程折叠、回答保留；取消后保留已流出内容并标「被打断」。
3. **Composer（⑥）**：草稿跨会话与审批接管保留；运行中可停止；`/` 面板选中后走 `/commands`，未知命令不静默发成普通消息；409 队列满不丢草稿。
4. **工具卡（⑥）**：每种已注册工具至少一张卡，四态正确，失败卡不矮于成功卡；详情四 tab 只读。
5. **审批/问答（⑥）**：原位接管、批准/拒绝/回答、超时 fail-closed、`0` 无限等待有退出、404 竞态优雅退场、单待决串行。
6. **子代理（⑥）**：卡显示最终文本；会话头目录只列已收尾子会话，点击只读回放。

## 判据（seam 映射）

| 行为 | 判据 | 证据等级 |
|---|---|---|
| 1 | 同一 `step_id` 的 chunk 累积后文本等于定稿 `blocks`；定稿后迟到 chunk 不追加；重连/刷新文本相等（vitest + Playwright） | 拟推到（vitest）/拟跑到（E2E） |
| 2 | TTFT 行在首 chunk/`tool/call` 后消失；两条 `model/retry` 只有一行；`turn/end` 后过程行不可见、回答行仍在；摘要 `steps`/`tool_calls` 与 payload 相等；`model/response.interrupted` 显示「被打断」（vitest + Playwright） | 拟跑到 |
| 3 | A→B→A 草稿与光标恢复；`POST /cancel` 202 后显示取消中；`/help` 只发 `POST /commands`；`/nope` 零请求且保留草稿；409 队列满后草稿仍在（RTL + Playwright） | 拟跑到 |
| 4 | 12 种工具名 + 1 个未注册名各渲染一张卡；非 `OK` outcome 显示失败色且高度等于成功卡；`tool/cancelled` 显示取消态；详情四 tab 无 Schema（vitest + RTL + Playwright） | 拟跑到 |
| 5 | 批准后 `approval/response(APPROVED)` 恢复 composer；拒绝后 `DENIED_BY_APPROVAL` 且该轮以 `FENCE_DENIED` 收尾、会话可继续；5s 超时后无「已批准」、显示「工具被拒」；`0` 显示无限等待与取消；404 无错误横幅；两个待决按 seq 一次一个（vitest + Playwright） | 拟跑到 |
| 6 | `subagent` 卡展开显示 `tool/result.content`；目录只含 `parent_session_id` 匹配项；点击只发 `/history/events?from=0`；左栏不含子会话（vitest + Playwright） | 拟跑到 |
| 安全/边界 | payload 含 HTML 时按文本渲染、无 `innerHTML`/`dangerouslySetInnerHTML`；只读回放零写请求；`shell-gates.sh` 全绿（E2E + 扫描） | 拟跑到 |
| 零协议改动 | `git diff main...HEAD -- src/` 为空；`openspec validate --all --strict` 全绿 | 拟推到（命令） |

## 坏法清单（变异种子）

1. 同时渲染 ephemeral delta 与 durable chunk，或 `model/response` 后不清缓冲 → 文本重复（行为 1 红）。
2. 定稿时把 `blocks` 追加到流式文本而不是替换 → 重复段落（行为 1 红）。
3. 把 `turn/end` 的折叠应用到回答正文 → 回答消失（行为 2 红）。
4. 重试每个节点各占一行，或不把成功后的行改为「已重试」→ 行为 2 红。
5. 审批超时（`UNAVAILABLE`）后把工具卡标为成功/已批准 → 行为 5 红。
6. 审批/问答 404 时弹错误横幅或保留接管条 → 行为 5 红。
7. 接管结束时清空草稿或不恢复焦点 → 行为 3 红。
8. `/` 未知命令静默走 `POST /messages` → 行为 3 红。
9. 取消后丢弃已流出内容，或收到 `interrupted` 仍显示为完整回答 → 行为 2 红。
10. 工具失败按成功样式渲染或折叠隐藏失败结果 → 行为 4 红。
11. 用户上滚后仍把视口拉到底，或未读计数回底不清零 → 行为 1/2 的观感判据红（E2E）。
12. 子会话出现在左栏，或目录伪造运行中条目 → 行为 6 红。
13. 用宿主时钟/固定 300s 而不读 `capabilities.approval_timeout_seconds` → `0` 场景红（行为 5）。

## 不验什么

- 不验 F8 目标/Todo、F9 diff 全览、F10 工件、F12 计量、F16 设置、`@` 与 inline mention。
- 不验点阵木棉、扫光、暗色、索引轨、Turn/Step 轨迹导航（S3）；S1 只用静态中性样式。
- 不验审批条 write/edit diff 预览、「重新发起」按钮、右栏 Schema tab。
- 不验队列编辑/删除/Steer、通知与移动审批、多用户/账号/归属。
- 不验父画布内嵌子会话实时流、运行中子会话目录项。
- 不验宿主协议/端点/事件改动（本 change 零 `src/` 改动）；若实现中必须改宿主，停下另立 change。

## 待裁决

2026-12-10 已确认四项大分叉：单 change、F4 行为语义优先/动效留 S3、`/` 面板进 S1、F6 子代理固定栏目式。以下简化按建议执行，人审可推翻：

1. 流式只消费 durable `assistant/chunk`，忽略 ephemeral delta。
2. 重试行无倒计时（payload 无 delay），只显示第 n 次与已等待。
3. 工具详情四 tab，Schema 留空/隐藏。
4. 审批条不做 diff 预览；超时「重新发起」只有文字引导。
5. 左栏待决状态点只对当前打开会话生效。
6. 子代理卡不显示子会话 id；目录只列收尾后子会话。

## Attention

归档前必须给出 `Attention` 段（证据最弱、被跳过或事后看冒险之处）；交付前的独立证据审计记录在 `docs/verification/shell-s1-conversation-audit.md`。
