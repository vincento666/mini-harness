# shell-s4-history — 变异测试一轮

- **日期**：2026-12-11
- **基线**：分支 `change/shell-s4-history`（`17d644b`），Python 1486 passed / shell 215 + 37 E2E 全绿。
- **做法**：每次只改坏一处实现 → 跑对应判据 → 记录哪些测试变红 → `git checkout -- <file>` 还原；每轮结束确认 `git status` 只剩预期的 UAT 文档改动。
- **裁决**：7 个变异全部被杀；无存活变异。

| # | 变异（改法） | 期望被哪条判据杀死 | 实测结果 | 结论 |
|---|---|---|---|---|
| M1 | `stores/app.ts` 删掉 `startStream(sessionId)`（resume 成功但不重开活流） | `tests/stores/resume.test.ts`「成功后替换条目为 idle 并以活流路径重开连接」 | 该用例红（`connectLiveSession` 未调用） | 杀死 |
| M2 | 重入守卫去掉 `|| get().resuming` | 「恢复中重入不发第二个请求、不改状态」 | 该用例红（发起了第二个请求） | 杀死 |
| M3 | `RightRail.tsx` 删掉 `max-[999px]:absolute …`（抽屉仍占位） | E2E「900px 右栏抽屉不挤压中栏」 | 红：中栏 `after=340 < before=620` | 杀死 |
| M4 | `index.css` 暗色 `--n-600` 回退 122 | `tests/theme-contrast.test.ts`「dark 次级对合成背景 ≥4.5」 | 红：4.40:1 | 杀死 |
| M5 | `SessionSidebar.tsx` 把 `turns > 0` 改成恒真 | 「turns=0 时省略徽标」 | 红：0 轮也渲染「0 轮」 | 杀死 |
| M6 | 失败分类改成 `error.status === 409` | 「SESSION_BUSY 与 WORKSPACE_MISSING 不混淆」 | 红：`WORKSPACE_MISSING` 被当成 busy | 杀死 |
| M7 | `session/host.py` 删掉 `handle.stream_ended = False` | pytest「同进程 resume 后活流不立刻 stream/end」 | 红：帧尾出现 `event: stream/end` / `session_ended` | 杀死 |

## 覆盖缺口补记

- M4 第一次运行时判据只核对 `--n-950`，对 122 仍是 4.61 绿 —— 这是 UAT 抓到的真实缺口（合成背景 `--n-900/50` 上 4.42）。已把判据扩到两套背景，再用 122 复跑确认红。
- 未做变异：`sessionsRequest` 竞态守卫与 `snapshot === null` 分支——前者需要人为乱序响应（E2E 才能观察），后者需构造「无 snapshot 帧」的宿主；两者都在真实端点/UAT 中观察过，不在本轮变异集内，记入 lessons 观察项。
