# shell-agent-team-mvp：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-21）**：propose 已落盘，**未开工**；等 C-04 / C-10 合入与 F1–F4 裁定。

## 0. 开工前置

- [ ] 0.1 基线对齐：C-04（运行中只读直播）与 C-10（成员生产者）已合入；C-03 的十键条目是本 change 的唯一条目形状。按当时的 `openspec/specs/{host-api,web-shell}/spec.md` 复核本 delta（C-04 会改「子代理呈现与父会话目录」那条，本 change 只 ADD、不改写它）
- [ ] 0.2 F1–F4 裁定落盘；F1 若选「加第 11/12 键」必须退回——C-06 F1 已裁名字不进读面
- [ ] 0.3 确认 C-02 / C-04 的 UAT 判据里「`capabilities` 五键」在归档时改成「五键 + `agent_team`」，本 change 不手改别人的记录

## 1. 宿主端点（seam ⑥ CLI 黑盒）

- [ ] 1.1 `GET /sessions/{id}/team`：十键条目 + `member` 六字段 + `max_members`（判据：键集恰好如此，`GET /sessions` 十键不变）；先红 → 转绿
- [ ] 1.2 边界：未知 id `404 SESSION_NOT_FOUND`；`depth > 0` 的 id 返回空 `members`；查询不写日志（判据：子日志逐字节不变）；先红 → 转绿
- [ ] 1.3 `capabilities.agent_team` 加法键（判据：`protocol=1`、`features` 两项、既有五键值不变）；先红 → 转绿
- [ ] 1.4 `POST /sessions/{id}/cancel` 支持活子会话（判据：子日志以 `aborted` 收尾；根会话路径逐字段不变）；先红 → 转绿

## 2. 壳 core 派生（seam：壳 core 纯函数）

- [ ] 2.1 `memberRowsFrom()`：十键 + `member` → 面板行（判据：缺 `member` 的行被丢弃；`max_members` 透传）；先红 → 转绿
- [ ] 2.2 `cardStateOf()` 三级派生（判据：`running` / `idle` 原样；回执 `status` 次之；`stop_reason` 最后）；先红 → 转绿
- [ ] 2.3 失败态复用（判据：`TEAM_BUDGET_EXCEEDED` → 「团队预算超限」；未知词 → 「未识别结束原因」且断言不是「已完成」）；先红 → 转绿
- [ ] 2.4 `capabilityOn()`（判据：缺键 → 假；`agent_team` 为真 → 真；`protocol != 1` 时按既有 fail-loud 处理）；先红 → 转绿

## 3. 壳 UI（seam：壳 store / E2E）

- [ ] 3.1 面板与空态（判据：有成员显示行；空 roster 显示「还没有成员」一行，无占位假行）；先红 → 转绿
- [ ] 3.2 回退（判据：无能力键时不发 `/team` 请求、不渲染面板；用假 runtime 断言调用次数为 0）；先红 → 转绿
- [ ] 3.3 打开成员（判据：`running` 走 `/events?snapshot=1`、`ended` 走 `/history/events`；composer 只读；无 `POST /messages` / `/resume`）；先红 → 转绿
- [ ] 3.4 停止（判据：只发一次 `POST /cancel`；行随后 `ended`）；先红 → 转绿
- [ ] 3.5 刷新时机（判据：切会话与根会话 `turn/end` 各触发一次；全树无 `setInterval` / `setTimeout` 轮询 roster，边界扫描绿）；先红 → 转绿

## 4. 收尾

- [ ] 4.1 真实端点验收（记录 `docs/verification/shell-agent-team-mvp-real-endpoint.md`）：真实宿主 + 真实 provider 下跑「Lead 建两个成员 → 壳面板看到两行与三态 → 点开运行中成员看直播 → 点停止 → 行变 `ended`」，并把 `capabilities.agent_team` 与 `/team` 的原始响应入档；mock 全绿不算完成
- [ ] 4.2 UAT 验收（记录 `docs/verification/shell-agent-team-mvp-uat.md`；独立代理跑与判决，非实现者；**面板观感与交互属人专场次，先问人「继续代跑还是人来跑」**）
- [ ] 4.3 变异测试一轮（记录 `docs/verification/shell-agent-team-mvp-mutation.md`）：按 design §5 的七个种子逐个改坏，确认每个都至少被一条判据杀死；还原前先看 `git status`
- [ ] 4.4 Learning Gate：可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`
- [ ] 4.5 归档时 sync delta 进主规格（`host-api` / `web-shell`），`openspec validate --all --strict` 全量重跑；不手改主规格假绿
