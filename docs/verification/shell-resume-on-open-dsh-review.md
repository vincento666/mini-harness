# shell-resume-on-open：契约与对齐复核（§0.4 第一道）

- 变更：`openspec/changes/shell-resume-on-open/`
- 复核者：独立子代理（与撰写/实现者不共享上下文），两轮中第一轮出具完整 GAPS，第二轮闭合确认因平台额度 429 中断（PWF，见下）
- 一手对照：`/tmp/dsh/workspace_workspace.md`（DSH 0.3.0-rc.2，§Hiding and restoring sessions「continues the conversation from a regularly ended log」）

## 第一轮结论：GAPS（0 blocker / 2 major / 3 minor）

### G1（major）E2E 缺 `SESSION_NOT_FOUND` 场景

契约要求「恢复失败且没有历史可回退」（404 `SESSION_NOT_FOUND`：文案「宿主里找不到这个会话」、画布为空不崩、可重试），E2E 只有 store 单测覆盖。
**修复**：`shell/e2e/resume-on-open.spec.ts` 新增「自动恢复返回 SESSION_NOT_FOUND」用例（`page.route` 同时 404 `/resume` 与 `/history/events*`）：断言 `resume-error` 精确文案、`message-row` 0、`canvas-current` 仍在、placeholder「会话已结束」、`resume-retry` 可见、无旧只读 UI。

### G2（major）E2E「发送可达」判据可被首轮内容满足

原断言 `filter({hasText:"你好，我是 mock 回答。"})` 在首轮 `runTurn` 后已存在，发送失败也能过。
**修复**：改为断言消息行 2→3、新用户消息「继续任务」可见、`POST /messages` 计数恰 1（`calls` 记录）。

### G3（minor）ended 态模型 chip `title` 无测试

design 承诺组件断言，实际只有权限 chip 有。
**修复**：`shell/tests/components/Composer.test.tsx`「没有模型档案…已结束会话禁用」用例补 `title` 精确断言「会话已结束：无法切换模型（模型：mock）」；另补子会话 chip `title` 断言。

### G4（minor）delta 保留了与实现矛盾的旧场景

「活会话发送与排队」里残留主规格漂移场景「无选中会话 → placeholder『先新建或选择一个会话』」，而 `App.tsx` 无会话不渲染 Composer。
**修复**：删除该场景，改为「只读与失败态占位说明禁用原因」并明写「无选中会话时不渲染 Composer（空态由 `canvas-empty` 表达）」。

### G5（minor）子会话只读只按 `status === "ended"` 分流

delta 的子代理只读是无条件 MUST NOT `/resume`，实现却以 ended 为前提；伪造的 `idle/depth:1` 条目会被当活会话打开。
**修复**：`startStream` 改为 `depth > 0` 无条件只走 `replayHistory`；`resumeSession` 对 `depth > 0` 返回 `no-session` 不发请求；Composer 以 `childReadOnly = depth > 0` 禁用输入/发送/模型/权限控件，placeholder「子代理会话（只读查看）」、title 带只读原因；delta 三处（活会话发送、模型/权限、子代理目录）同步改为按 `depth` 判定。单测补「子代理子会话即使条目为 idle 也只读查看」。

### 其余核对（第一轮）

per-session `resumeTasks` 去重、晚到成功/失败不污染新会话、失败回退 `replayHistory` 不置 `history_complete`、`resume-retry` 在 `resuming` 时 disabled 且错误行保留、depth 缺省按 0、主规格无残留互斥 MUST、PRD S4/F2/F13 与实现一致、`git diff main...HEAD -- src/` 为空——均通过。

## DSH 对齐十项

按 `docs/reference/dsh-alignment-checklist.md`：形状 / 机制 / 语义 / 不变量 / 面 / 失败与降级 / 组合与扩展 / 资源与约束 / 信任与授权 / 回放与确定性——**均为「无对照」**（DSH 一手文档只有一句「隐藏会话恢复后继续对话」，不提供打开即自动 `POST /resume`、只读徽标、继续按钮等同名机制）。proposal 已如实声明无对照，未冒充 aligned。

## 第二轮闭合确认：PWF（平台额度）

第二轮独立子代理在核验 5 条闭合时遭遇平台 429 额度中断（`01a27a13…`，未产出判决）。按环境受限记 **PWF**，闭合证据改由可复核产物承担：

| Gap | 闭合证据 |
|---|---|
| G1 | `resume-on-open.spec.ts`「自动恢复返回 SESSION_NOT_FOUND」用例（独立配置下 4/4 通过） |
| G2 | 同文件「打开已结束会话自动恢复」用例行数 2→3 + `POST /messages` 计数断言 |
| G3 | `Composer.test.tsx` ended 模型 title 断言（vitest 536 全绿） |
| G4 | delta「活会话发送与排队」场景已替换（`openspec validate --strict` 通过） |
| G5 | `resume.test.ts`「即使条目为 idle 也只读查看」+ `Composer.test.tsx`「子代理子会话按 depth 只读」（变异 M1/M6/M7 被杀） |

补充复核（闭合后由门禁与变异兜底）：`shell-gates` 三套 E2E（主 48 + p15 8 + resume 4）全绿；变异 8/8 全杀覆盖分流/去重/守卫/重试；真实端点 U1/U3/U5 与独立 UAT U1–U6 全 PASS。

**总结论**：第一轮 GAPS 全部闭合；第二轮独立确认 PWF，证据链由测试/变异/真实端点/UAT 补齐。不阻塞归档。
