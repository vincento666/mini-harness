# shell-resume-on-open：两轴 code-review 与交付前证据审计

- 固定点：`main`（`d958085817b2b1a6bba94b58c689dc8d1fa82b29`）
- 审查范围：`git diff main...HEAD`，6 个实现提交；标准源为 `AGENTS.md`（仓库无 `CODING_STANDARDS.md` / `CONTRIBUTING.md`）
- 契约源：`openspec/changes/shell-resume-on-open/{proposal,design,verification-contract,tasks}.md` 与 `specs/web-shell/spec.md`
- 独立子代理状态：**PWF（平台额度）**。两轴子代理均因 429「额度已用尽」中断，未产出独立判决；本节按 `devops-loop.md` §4.6 退回同上下文自审，明确标注「未隔离」，不冒充独立复核。

## Standards

**结论：PASS（0 findings；未隔离自审）**

- 变更只触及壳 `components/`、`stores/`、测试、E2E、门禁与文档；`git diff --name-only main...HEAD -- src/` 为空，未越界改宿主核心。
- `startStream` 分流与 `resumeSession` 去重/守卫集中在既有 store seam；未引入单次使用抽象、可配置项或新运行时依赖。
- 组件只删除旧只读 UI，并按 `depth` / `ended` / `resuming` 派生禁用原因；未顺手重构相邻模块。
- 判据钉可观察值：请求次数、成功路径零 `/history/events`、精确错误文案、placeholder、chip `title`、消息行数与 `/messages` 次数；`git diff --check main...HEAD` 通过。
- Fowler 基线检查未发现需要 blocking 的 Mysterious Name、Duplicated Code、Feature Envy、Data Clumps、Primitive Obsession、Repeated Switches、Shotgun Surgery、Divergent Change、Speculative Generality、Message Chains、Middle Man 或 Refused Bequest；`resumeTasks` 与 `ResumeResult` 均服务于既有恢复契约，非推测性抽象。

## Spec

**结论：PASS WITH FINDINGS（1 major / 1 minor，均已修复；未隔离自审）**

### S1（major，已修复）决策证据被写成已获用户明确批准

- 位置：`openspec/changes/shell-resume-on-open/proposal.md:5-10`、`verification-contract.md:3,50`、`specs/web-shell/spec.md:512`
- 问题：原文写「人裁决」「并在弹窗选定两条」「人裁两条已定」，但 AskUserQuestion 因 502 中断，没有取得明确选择。这会把实施推荐默认误记为人工批准。
- 处置：改为「决策状态与实施默认」，明确弹窗未完成、后续继续指令按继续推进处理，不追写为弹窗选定或人裁已定；验证契约与 REMOVED Requirement 的同步措辞一并修正。

### S2（minor，已修复）验证契约未同步子会话无条件只读规则

- 位置：`openspec/changes/shell-resume-on-open/verification-contract.md:13,27`
- 问题：契约仍写「`depth > 0` 的 ended 子会话」，而 delta 与实现已按 G5 改为「`depth > 0` 无论 status」；`idle/depth=1` 的反例未被契约覆盖。
- 处置：行为 3 与判据表改为无论 `status`，并补 `resumeSession(depth=1) -> no-session`、模型/权限禁用与 `idle` 条目只读判据。

### 其余逐条核对

| 契约 | 证据 | 结论 |
|---|---|---|
| 顶层 ended 打开自动恢复一次，成功走活流、不走 history | `shell/tests/stores/resume.test.ts`；`shell/e2e/resume-on-open.spec.ts`；真实端点 U1/U2 | PASS |
| 失败分类、history 回退、无 `history_complete`、重试去重 | store 单测 + 组件单测 + E2E；真实端点 U3 | PASS |
| 子会话按 depth 无条件只读，不发 resume/活流/变更请求 | `resume.test.ts` 的 `idle/depth=1` 反例；`Composer.test.tsx`；E2E U5 | PASS |
| 切会话竞态与晚到响应不污染新会话 | `resume.test.ts` 成功/失败/切走再切回三组；UAT U4 | PASS |
| 移除旧只读徽标/条/继续按钮，失败显示重试 | `SessionHeader.test.tsx`、`Composer.test.tsx`、E2E 与 UAT U1–U6 | PASS |
| 零 `src/` 与协议改动 | `git diff --name-only main...HEAD -- src/` 为空；真实 host `/health` `protocol: 1` | PASS |
| 门禁与验收 | vitest 536/536；shell-gates 主 48 + p15 8 + resume 4；变异 8/8；真实端点 U1/U3/U5；独立 UAT U1–U6 | PASS |

## 交付前证据审计（Attention）

1. `docs/verification/shell-resume-on-open-real-endpoint.md`：真实 OpenRouter 端点与真实 `WORKSPACE_MISSING`，U1/U3/U5 全 PASS。
2. `docs/verification/shell-resume-on-open-uat.md`：独立代理执行并判决，U1–U6 全 PASS；Attention 审计记录完整。
3. `docs/verification/shell-resume-on-open-mutation.md`：M1–M8 全 KILLED。
4. `docs/verification/shell-resume-on-open-dsh-review.md`：第一轮 G1–G5 已闭合；第二轮独立确认因 429 PWF。
5. `docs/lessons.md` L-196 已补 `MAX_SESSIONS=4` 与自动恢复重新注册活句柄的收尾教训；`check-lessons.py` 通过。
6. 本文件两轴自审的 2 条发现均已修复；无未处置 blocker / major / minor。

**总结论**：Standards 0 findings；Spec 2 findings 全处置。独立子代理复核 PWF，自审未隔离；证据链完整，不阻塞归档。
