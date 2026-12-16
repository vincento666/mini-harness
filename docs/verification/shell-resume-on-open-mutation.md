# shell-resume-on-open：变异测试（一轮）

- 时间：2026-12-15（GMT+8 22:30 前后）
- 判据：`npx vitest run tests/stores/resume.test.ts tests/components/Composer.test.tsx tests/components/ComposerPermission.test.tsx`（M8 只跑 Composer）
- 范围：自动恢复分流 / 失败回退与分类 / 竞态守卫 / 去重守卫 / 重试守卫 / 子会话只读
- 结果：**8/8 全杀**；每次变异后用文件快照还原，工作树保持干净（`git status` 无残留改动）

| # | 变异 | 期望被杀原因 | 判决 |
|---|---|---|---|
| M1 | `startStream` 子会话分流改成 `if (false && depth > 0)`（子会话误走自动恢复/活流） | 「子代理子会话即使条目为 idle 也只读查看」：`requestResume` 被调用、`replayHistory` 未调用 | KILLED |
| M2 | 顶层 ended 分支跳过 `resumeSession`（直接当失败回退） | 「顶层会话自动恢复并只走活流路径」：`requestResume` 调用数 0 | KILLED |
| M3 | 去掉 `resumeTasks` 在途去重（重入各发一个 POST） | 「恢复中重入不发第二个请求、共享同一结果」：`requestResume` 两次 | KILLED |
| M4 | 成功路径去掉「当前会话是否仍是它」守卫（晚到成功接回旧流） | 「等待期间切走会话：不把旧会话的流接回当前画布」：`connectLiveSession(ID)` 被调用 | KILLED |
| M5 | `SESSION_BUSY` 文案改「会话已在运行」 | 「SESSION_BUSY 与 WORKSPACE_MISSING 不混淆」：`resumeError` 精确文案断言失败 | KILLED |
| M6 | `readonlyReason` 恒为「会话已结束」（子会话 chip title 错） | 「子代理子会话按 depth 只读」：模型/权限 `title` 断言失败 | KILLED |
| M7 | 子会话 placeholder 改「会话已结束」 | 同上：placeholder 断言失败 | KILLED |
| M8 | `resume-retry` 的 `disabled={resuming}` 改 `disabled={false}` | 「恢复中重入不发第二个请求」相关组件断言：`resuming` 时按钮应 disabled | KILLED |

## 观察

- 组件与 store 单测已能独立杀死四类守卫的变异，不需要动 E2E（E2E 在 `shell-gates` 的第三套 `playwright.resume.config.ts` 里另有黑盒证据）。
- M3/M8 由同一条「恢复中重入」判据双重覆盖（store 断调用次数、组件断按钮禁用），符合契约逐条可证伪。
