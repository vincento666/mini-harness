# Tasks

壳测试三层（vitest core/runtime、组件 RTL、Playwright E2E）；**不新增 Python 缝、不改 `src/`、不新增运行时依赖**。顺序：纯投影 → 组件 → 设置/主题 → E2E → 门禁。每条判据先红后绿；一次提交只覆盖同一 seam 上相邻的 1–2 个 task。

## 1. 计量与窗口预算（core）

- [x] 1.1 判据：同一 `step_id` 后写替换、四桶求和、`input_tokens` 缺省按 `prompt_tokens - cache_read`、`output_tokens` 缺省取 `completion_tokens`、compaction 计入、无 usage 为 `—`；step 集合与内核一致（vitest，`shell/tests/core/metering.test.ts`）
- [x] 1.2 实现 `core/metering.ts` 的 `usageFromResponse` / `collectUsage`，到 1.1 绿
- [x] 1.3 判据：窗口占用分子取最近带 usage 的 `model/response`，`window/reserve` 来自 `session/start`；80%/95% 阈值；缺 `window`/usage 不画条；步末速率用首末 chunk `ts`，无 duration 不显示（vitest）
- [x] 1.4 实现 `windowOccupancy` / `stepSpeeds`，到 1.3 绿
- [x] 1.5 判据：把一份**含多步 usage 的真实会话日志**（`sessions/483e4e3213ea4796bba98e3e848fb2c3.jsonl`，OpenRouter qwen/qwen3.8-27b，3 轮/9 响应/15 工具调用）复制为 `shell/tests/fixtures/usage-real.jsonl`，运行 `uv run minihns usage` 得到字面四桶 `{input_uncached:38854,cache_read:42368,cache_write:0,output:17920}` 与 9 个 step 写入 `usage-expected.json`；core 断言逐桶相等、step_id 集合相同（vitest）

## 2. 记忆徽标（core）

- [x] 2.1 判据：每 scope 取最新 `memory/loaded`、`removed: true` 移除 scope、压缩后重发替换旧记录不累加、零注入隐藏、多 scope、索引 topic 去重计数、非索引只看文件名、`truncated` 标记、坏 payload 降级不崩（vitest，`shell/tests/core/memory.test.ts`）
- [x] 2.2 实现 `core/memory.ts`，到 2.1 绿

## 3. 压缩、上下文与轨迹（core）

- [x] 3.1 判据：`compaction/summary` 生成单条折叠行（`{start,end}` 区间内记录条数、`tokens_before → tokens_after`、可展开摘要、非法区间不可展开）；该行不随 `turn/end` 折叠；`error/context` 生成专用横幅且通用 `error-row` 为 0（vitest，`shell/tests/core/compaction.test.ts`）
- [x] 3.2 实现 `core/compaction.ts` 与 `transcript.ts` 接缝，到 3.1 绿
- [x] 3.3 判据：Turn/Step 分组、非 compaction `model/request` 才开 Step、chips 四项计数正确、工具参数/结果配对、未知类型不崩（vitest，`shell/tests/core/trajectory.test.ts`）
- [x] 3.4 实现 `core/trajectory.ts`，到 3.3 绿

## 4. 计量、记忆与压缩组件

- [x] 4.1 判据：UsageBar 四桶分列、reasoning 后缀、`—`、80/95 阈值与 reserve 线；MemoryBadge 零隐藏/计数/展开/截断；CompactionRow 折叠/展开/不可展开；ContextBanner 逐字文案（RTL）
- [x] 4.2 实现 `UsageBar.tsx`、`MemoryBadge.tsx`、`CompactionRow.tsx`、`ContextBanner.tsx` 与挂载，到 4.1 绿

## 5. 轨迹视图与回放

- [x] 5.1 判据：轨迹页签按 Turn/Step 渲染、chips 数值、五种角色标签与可见区分、工具行内联 JSON→结果、点击打开右栏工具详情；「对话 / 事件」行为不变（RTL）
- [x] 5.2 实现 `TrajectoryView.tsx` 与 SessionCanvas 第三页签，到 5.1 绿
- [x] 5.3 判据：`runtime/replay.ts` 以非 chunk 记录为节拍按 seq 前缀推进且可停止；1x/2x/4x 节拍；回放中 composer 禁用；停止恢复完整投影；期间 live 帧无丢失；切换会话/卸载后假时钟无待触发 tick；零网络请求（vitest + RTL）
- [x] 5.4 实现 `runtime/replay.ts` 与 store `replay` 状态、回放控件，到 5.3 绿

## 6. 设置、主题与新建默认值

- [x] 6.1 判据：`runtime/prefs.ts` 设置读写与坏值回落（`profiles=[]`、`preset=standard`、`autoCollapse=true`、`theme=system`）；`stores` 不碰 localStorage（vitest + 边界扫描）
- [x] 6.2 实现设置形状与持久化，到 6.1 绿
- [x] 6.3 判据：`resolveTheme` 三种取值与坏值回落；system 监听 `prefers-color-scheme`；根元素 `data-theme`/`color-scheme`；主题切换零请求（vitest + RTL）
- [x] 6.4 实现 `core/theme.ts`、`runtime/theme.ts` 与根元素施加，到 6.3 绿
- [x] 6.5 判据：设置面板四组；无密钥值控件；档案预填新建面板；自动折叠开关改变轮末过程行可见性；宿主状态来自 `/health` 且缺字段 `—`（RTL）
- [x] 6.6 实现 `SettingsPanel.tsx`、新建面板预填与自动折叠接缝，到 6.5 绿
- [x] 6.7 判据：`tailwind.config.js` 的 `neutral` 映射 CSS 变量，`index.css` 深浅两套中性色；现有组件无需逐类改 `dark:` 即可随主题变化；用 `getComputedStyle` 断言根元素 `data-theme`/`color-scheme` 与背景/文本变量值；对比度观感留给 R2-3 人跑（vitest + Playwright 主题用例）

## 7. E2E、真值 fixture 与门禁

- [x] 7.1 判据：Playwright mock E2E 覆盖计量分列与阈值、记忆徽标、压缩行、context 横幅、轨迹分组与角色标签、回放推进/停止/恢复、设置预填、主题切换；全程零意外请求（E2E）
- [x] 7.2 判据：`usage-real.jsonl` 与 `usage-expected.json` 断言四桶与 step 集合（两份文件必须提交，源 `sessions/` 被 gitignore）；记忆最新值/压缩行用合成 payload 的单测覆盖（真实日志无这两类事件）；轨迹 chips 用 `usage-real.jsonl`；非法/未知 payload 不崩；`scripts/shell-gates.sh` 全绿（vitest + 边界扫描 + E2E）
- [x] 7.3 实现/补齐 E2E、fixture 与 shell-gates 文档，到 7.1/7.2 绿

## 8. 收尾（固定四项）

- [x] 8.1 真实端点验收（OpenRouter `qwen/qwen4-35b-a3b`：记忆徽标、计量与 `minihns usage` 零误差、压缩行/context 横幅、轨迹与回放、主题切换；记录 `docs/verification/shell-s3-finish-real-endpoint.md`）
- [x] 8.2 UAT 验收（独立代理跑与独立判决，非实现者；R2 折叠/展开视觉三场按 `docs/verification/shell-s3-finish-uat.md` 由人跑，其余由代理跑；表填完才可归档。R2 首轮人跑 R2-2/R2-3 FAIL 后按「任务=整个会话、只折叠过程行」返工，复验 PASS，另补 D1–D3 三个线上缺陷）
- [x] 8.3 变异测试一轮（记录 `docs/verification/shell-s3-finish-mutation.md`；至少覆盖 step 后写替换、窗口阈值、记忆每 scope 最新、压缩区间条数、轨迹 chips、回放前缀、主题坏值回落）
- [x] 8.4 Learning Gate（教训写 `docs/lessons.md` 收件箱；可执行项带执行器，判断类一进一出）
