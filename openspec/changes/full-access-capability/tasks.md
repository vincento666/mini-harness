# Tasks

## C1 壳侧能力位读取与文案

- [x] 1.1 先红（seam：核心纯函数）`shell/tests/core/workspaces.test.ts`：单缺 `allow_auto_approval` 时 `fallbackReason` 只点名 `--allow-auto-approval`；`capabilities=null` 时说明「尚未读到」→ 绿：`fullAccessUnavailableReason` 与 `planSessionBody` 共用它
- [x] 1.2 先红（seam：组件）`shell/tests/components/ComposerPermission.test.tsx`：单缺时项 `disabled`、`title` 与行内原因点名缺的 flag；双开时可选且无原因行 → 绿：`Composer.tsx` 改用同一 helper，删掉重复常量

## C2 便携包启动器

- [x] 2.1 先红（seam：desktop Node 单测）`desktop/test/portable-permissions.test.mjs`：两个启动脚本的 host 命令必须含 `--allow-danger-full-access` 与 `--allow-auto-approval` → 绿：`scripts/portable/start.sh` / `start.cmd` 补参数

## 收尾（change 末尾固定）

- [x] 3.1 真实端点验收：真实 host 以与 `start.sh` 相同的参数启动，贴 `/health` 与 `session/start` / `turn/start` 原始 payload，并在 1440×720 壳截图里验证「完全访问」可选。证据：`docs/verification/full-access-capability-real-endpoint.md`
- [ ] 3.2 UAT 验收：独立代理跑与独立判决（`docs/verification/full-access-capability-uat.md`），实现者不判决
- [x] 3.3 变异测试一轮：改坏能力位判定 / 启动器 flag，确认对应判据变红并还原。证据：`docs/verification/full-access-capability-mutation.md`（3/3 杀死）
- [ ] 3.4 Learning Gate：可复用教训写进 `docs/lessons.md` 收件箱（没有就 `NO-PROMOTION`）
