# Tasks

- [x] 1.1 `Chevron.tsx` + `shell.css`：12px / 1.7 / `label-tertiary`，折叠 0° 指右、展开 90° 指下；先红（旧箭头 16px 槽、`-90°`）→ 转绿
- [x] 1.2 `ProcessRow` / `ReasoningRow` / `ToolRow`：箭头紧跟标题（6px），meta 计数与计时只在展开后同一行出现；折叠态不渲染正文；长串 `overflow-wrap:anywhere`
- [x] 1.3 `TurnGroup` / `SessionCanvas`：删除 `turn-preview` 与自动摊开；统计 `nowrap` 单行；箭头进标题按钮，点箭头也开合
- [x] 1.4 `EventTimeline` / `CompactionRow`：折叠态不渲染 payload 与条数/token；箭头与过程行同款；hover 只升文字与箭头
- [x] 1.5 单测与既有 E2E 改红转绿（`vitest run`、全量 Playwright 90 条）
- [x] 1.6 新增 `e2e/collapse-rows.spec.ts`：几何断言 + 三态截图，`E2E_EVIDENCE=1` 写 `docs/verification/main-area-collapse-alignment/`
- [x] 1.7 同步 `docs/prototype` 完成轮标题与箭头/hover 规则
- [ ] 1.8 真实端点：接真实 provider 回放一轮含思考 + 工具 + 压缩的会话，确认折叠/展开/悬停与 mock 一致（**2026-12-19 独立验收 BLOCKED**：本沙箱无 `OPENROUTER_API_KEY` / `~/.config/minihns/openrouter.env`，`minihns run` 退出 2；证据见 `docs/verification/main-area-collapse-alignment-real-endpoint.md`）
- [ ] 1.9 UAT：独立代理按 `docs/verification/main-area-collapse-alignment/README.md` 的截图与几何判据复判（**2026-12-19 已完成独立复判，结论 ISSUES**：D1 完成/停止行底部发丝线未渲染、D2 事件行箭头间距 8px；证据见 `docs/verification/main-area-collapse-alignment-uat.md`）
- [x] 1.10 变异一轮：分别改坏箭头角度、计数显示条件、`overflow-wrap`、hover 颜色，确认至少一条测试变红；记录到 `docs/verification/main-area-collapse-alignment/mutation.md`
- [x] 1.11 Learning Gate：把本轮可复用教训写入 `docs/lessons.md` 收件箱，无则写 `NO-PROMOTION`
- [x] 1.12 人裁补充：恢复「已完成，用时 …」轮标题；`ABORTED` 渲染静态「已停止」；删除轮标题/助手消息头系统图标，自然左对齐；统计仍只在展开后出现
- [x] 1.13 原型同步：去掉手形图标与 assistant 图标缩进，补「已停止」静态行与分割线，重出三态截图
