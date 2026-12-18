# scheduled-tasks UAT

**执行者**：独立代理（非实现者）。**判决者**：独立代理。**人专场次**：需要真实睡眠/唤醒与真实 provider 花费的场次先问人。

环境准备：`MINIHNS_CONFIG_DIR` 指向临时目录，`minihns host --http` + `minihns web` 各起一个，壳用 `shell` 构建产物；真实 provider 用 OpenRouter（`qwen/qwen3.8-27b`），token 走环境变量。

**本轮执行基线**：调度栈顶 `783bef32`（20 支 `scheduler-0.1.5-v2-*` 线性栈）。取基线时 nightly 头 `c25a8cfc` 尚未合并；2026-12-18 16:12 的双亲 merge `08ed1b75`（父 `c25a8cfc` 与栈头 `783bef32`）已将其合入 nightly，`git merge-base --is-ancestor 783bef32 08ed1b75` 为真；因此验收所依据的代码与 nightly 中的该栈一致，未重开分支。壳为 `npm run build` 产物，宿主用 mock provider + 临时配置目录，`minihns web` 把 `/api` 反代到宿主；所有命令与原始输出在 `docs/verification/scheduled-tasks-uat-evidence/`。

| # | 场次 | 操作 | 观察点 | 原始证据 | 判决 |
|---|---|---|---|---|---|
| U1 | 能力门控 | 旧宿主（不带 `schedules` 键）打开壳 | 左栏没有时钟图标；不发 `/api/schedules` | `scheduled-tasks-uat-evidence/u1-old-host.txt`：`schedules-open count: 0`、`/api/schedules requests: []`；截图 `u1-old-host.png`。**用 Playwright 拦截 `/api/health` 删键模拟旧宿主**，判决按模拟记 | PASS（模拟） |
| U2 | 新建任务 | 点时钟图标 → 新建 → 填名称/内容/工作目录，保留默认权限 → 创建 | 列表出现该行；`GET /api/schedules` 只有一次；`permissions` 三项为 false | `u2-u5-u9.txt`：`POST status: 201`、`permissions` 三项 false、打开面板与创建后 `GET` 计数都是 1；截图 `u2-created.png` | PASS |
| U3 | 下次运行与结果 | 观察行内「下次运行」与「最近一次」 | 时间是本地时区；未运行时显示「还没有运行过」 | `u2-u5-u9.txt`：`下次运行：2026/12/19 09:00:00`（Asia/Shanghai）、`最近一次：还没有运行过` | PASS |
| U4 | 启停 | 关掉开关再打开 | 每次都只发一次 `PATCH`；`GET` 次数不变；行状态跟随 | `u2-u5-u9.txt`：两次 `PATCH status: 200`、`PATCH count: 2`、`GET count: 1`、`toggle checked: true` | PASS |
| U5 | 警示 | 新建表单勾选「完全访问」「自动批准」 | 两条警示都出现，文案含「完全访问」「自动批准」 | `u2-u5-u9.txt` 两条警示原文；截图 `u5-warnings.png`（两个勾选 + 两条黄色警示）；取消后 `POST` 计数不变 | PASS |
| U6 | 真实触发 | 建一条 `interval 1m` 任务（真实 provider），等下一次 | 新会话出现；该会话 `user/message.payload.trigger` 为 `{"kind":"schedule","id":...}`；任务行显示成功与下次运行 | 本环境无 provider 密钥，未执行。补跑命令与三条判据见 `docs/verification/scheduled-tasks-real-endpoint.md`。**旁证**：U8 的 mock 会话日志确有 `"trigger": {"kind": "schedule", "id": "a78ee65b"}`，但不含真实模型往返 | BLOCKED |
| U7 | 重启持久化 | 停宿主再起，打开面板 | 任务仍在，启用态与表达式不变 | `u7-restart.txt`：重启后 API 仍有 `expression: 0 9 * * *`、`enabled: true`；界面 `U7 row` 与 `U7 enabled: true`；文件 `600`、目录 `700`；截图 `u7-restart.png` | PASS |
| U8 | 补一次 | 建一条 `interval 1m`，停宿主三分钟再起 | 只补跑一次（会话只多一个），不是三次 | `u8-catchup.txt`：创建 `16:27:54`、停机 `16:27:54`、重启 `16:31:04`（停 3 分 10 秒）；`sessions_after_restart=1`，再过一个 tick `sessions_after_next_tick=1`；`last_run.result=success`、下次运行推进到 `08:32:05Z` | PASS |
| U9 | 说明文案 | 打开面板 | 含「应用运行时执行」与「睡眠……补一次」 | `u2-u5-u9.txt`：`应用运行时执行；睡眠或关掉应用期间错过的时刻，唤醒后只补一次。`；截图 `u9-panel.png` | PASS |

判决列填 `PASS` / `PASS WITH FINDINGS` / `FAIL`；原始证据写命令输出、截图路径或日志片段，不接受「已实现」这类自述。

## 结论

- **PASS 8 场（U1 为模拟旧宿主 + U2–U5 + U7–U9）**，**BLOCKED 1 场（U6）**。
- 无 FAIL、无 PASS WITH FINDINGS。
- U6 不能以 U8 的 mock 触发冒充；真实端点通过前，`tasks.md` 7.1 保持未勾、本 change 不满足归档条件。
