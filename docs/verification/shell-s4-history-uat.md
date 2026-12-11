# shell-s4-history — UAT 场次手册（propose 时立的骨架）

**执行者**：独立验证代理（非本 change 实现者）。**判决者**：同一代理独立判决；涉及屏幕观感/审美的场次先问人「继续代跑还是人来跑」。**环境**：真实 `minihns host --http` + `minihns web`（静态 `shell/dist`）+ 真实模型；令牌与端口见启动命令；另用已结束会话做只读回放 → 续聊。证据另记 `docs/verification/shell-s4-history-real-endpoint.md`。

**记录规则**：逐场填「观察 / 判决 / 证据」；判决只写 `PASS` / `FAIL` / `BLOCKED`。FAIL 写可复现步骤；BLOCKED 写缺什么。**此表未填完，change 不得归档、不得合入 main。**

## A. 功能场次（代理代跑）

| # | 场次 | 操作 | 预期 | 观察 | 判决 | 证据 |
|---|---|---|---|---|---|---|
| U1 | 只读回放态 | 打开一个 `ended` 会话 | 会话头有「只读回放」徽标；composer 禁用且有「继续此会话」 | 打开 `e311899f…`（UI「关闭」→DELETE 200 置 ended）后：徽标「只读回放」；`composer-input` disabled；发送/停止按钮 count 均为 0；「继续此会话」可点；只读期间只有一次 DELETE，没有任何 POST /messages。 | PASS | `GET /history/events?from=0` 取回放；截图 `/tmp/uat-s4/shots/u1-ended.png`；原始记录 `/tmp/uat-s4/u12.json` |
| U2 | 同进程续聊 | 点「继续此会话」并发一句话 | resume 成功、composer 恢复、回答流式到达；列表项转 idle | resume 200、徽标消失、输入恢复、列表转 idle / `2 轮`、`POST /messages` 202；日志里 `turn/end`（seq 101，`MODEL_COMPLETED`，模型只回「收到」）确实落盘、轮询随后显示 `3 轮`，**但界面永远不出现这条回答**：用户消息卡在 pending，画布下方出现 `stream-end`「会话已结束」，此后 `/events` 每次都在回放完历史后立即发出 `stream/end {"reason":"session_ended"}`，新轮次帧全部丢失。 | FAIL | 复现：对任意 idle 会话「关闭」→ 点该项 →「继续此会话」→ 发一句；`curl /sessions/{id}/resume` 后再 `curl -N /sessions/{id}/events`，尾部恒为 `event: stream/end` / `{"reason":"session_ended"}`（`/tmp/uat-s4/u2-repro-events.txt`，第 545 行）；截图 `/tmp/uat-s4/shots/u12-error.png`。根因：`src/mini_harness/session/host.py` 的 `close_session` 置 `handle.stream_ended = True`，而 `resume_session`（约 717–725 行）只重置 status/stopping/ended_by_failure/queue，未清 `stream_ended`；`src/mini_harness/cli/host.py` 的 `_events`（约 954 行）据此立即收流 |
| U3 | 跨重启续聊 | 重启 host 后打开磁盘索引会话并续聊 | resume 重装配成功，续轮内容正确 | 用 API 建临时会话 `4a02e6ae…`（workspace `/tmp/uat-s4/ws`，真实模型跑 1 轮后 DELETE）；`kill` 19451 的 host 后按同一命令重启（补 `MINIHNS_HOST_TOKEN` 与 `source ~/.config/minihns/openrouter.env`），`/health` 200；该会话仍在列表且为 `ended`、`1 轮`、分组 `/private/tmp/uat-s4/ws`；UI 打开→「只读回放」→ resume 200→ 发「只回复两个字：重建后」→ 真实回答「重建后」流式到达，列表 `idle`/`2 轮`，无 `stream-end`、无 pending。 | PASS | `/tmp/uat-s4/u3.json`；截图 `/tmp/uat-s4/shots/u3-list-after-restart.png`、`u3-resumed.png` |
| U4 | resume 失败文案 | 对一个仍在运行的会话（或伪造 409）点续聊 | 显示「会话仍在运行，无法恢复」，界面不静默、不重复提交 | ① 真实失败：`0123456789ab…` 的工作区 `/tmp/s3-view` 已不存在，点续聊得到 409 `WORKSPACE_MISSING`，红字为 `WORKSPACE_MISSING: 恢复的工作区不存在：/tmp/s3-view（…）`，徽标仍在、输入仍禁用、只发 1 次 resume、无 `/messages`，**未误报运行中**。② 伪造 409 `SESSION_BUSY`：红字「会话仍在运行，无法恢复」，徽标仍在、输入仍禁用，1.2s 后 resume 请求数仍为 1，无发送。③ 伪造 409 `WORKSPACE_MISSING`：文案 `WORKSPACE_MISSING: 工作区不存在`，不含「仍在运行/无法恢复」。 | PASS | `/tmp/uat-s4/u45.json` 的 `u4` 段；截图 `u4-workspace-missing-real.png`、`u4-session-busy-forged.png`、`u4-workspace-missing-forged.png` |
| U5 | 列表信息 | 观察左栏多个会话 | 显示状态点、标题、相对时间、`turns` 徽标（0 省略）；加载时有文案 | 加载期文案「正在加载会话…」；4 条会话每条都有状态点（ended 灰点 `rgb(212,212,212)`、idle 灰点 `rgb(82,82,82)`）、标题、相对时间（刚刚 / 2 分钟前 / 1 天前 / 15 天前）、命中区 28px；有轮次的显示「2 轮」「3 轮」，0 轮会话（`a2eaed21…`）不渲染 turns 徽标；按 workspace 分 3 组。 | PASS | `/tmp/uat-s4/u45.json` 的 `u5` 段；截图 `u5-list.png` |
| U6 | 窄屏底线 | 375px 与 900px 视口打开会话 | 中栏 ≥ 300px（自定阈值）；左栏默认收起可由「会话」打开；右栏展开覆盖不挤压 | 375：中栏 `canvas-scroll` 335px（≥300），左栏默认隐藏、「会话」按钮可见、点击后左栏覆盖展开且遮罩可点关，无横向溢出；900：左栏常显，中栏 620→660px（右栏改绝对定位后不再占位，未挤压），右栏贴视口右缘 right=900，遮罩可关；1440：左栏常显、「会话」按钮隐藏，右栏内联占位，中栏 1160→880px，无遮罩。 | PASS | `/tmp/uat-s4/u67v1.json` 的 `u6` 段；截图 `u6-375-sidebar-open.png`、`u6-900-rail-open.png`、`u6-1440-rail-open.png` |
| U7 | 对比度与焦点 | 双主题采样次级文本对比度；Tab 遍历 | 次级文本 ≥ 4.5:1；焦点环可见 2px | 浅色：20 个样本最低 5.5:1，无低于 4.5；深色：时间戳 `.text-neutral-600`（`rgb(122,122,122)`）落在列表项 `bg-neutral-900/50` 合成出的 `rgb(17,17,17)` 上只有 **4.42:1**，4 个样本低于 4.5（`theme-contrast.test.ts` 只核对 600 对 `--n-950` 的 4.61，未覆盖 900/50 合成背景）。焦点环两主题下 Tab 到的按钮与 textarea 均为 `outline: 2px solid`。 | FAIL | `/tmp/uat-s4/u67v1.json` 的 `u7_dark` / `u7_light`；截图 `u7-dark.png`（可复现：深色主题看左栏「1 分钟前 / 3 分钟前 / 1 天前 / 15 天前」） |

## B. 观感场次（先问人）

| # | 场次 | 操作 | 预期 | 观察 | 判决 | 证据 |
|---|---|---|---|---|---|---|
| V1 | 抽屉与断点手感 | 拖动窗口跨 720/1000px，开合左右栏 | 断点切换不闪烁、遮罩可关、中栏始终可读 | 719：左栏隐藏、「会话」在、右栏绝对覆盖、遮罩可关、中栏布局宽 719、无横向溢出；720：左栏常显、按钮隐藏、右栏绝对覆盖；999：同上，右栏 absolute；1000：右栏转 static 占位、遮罩消失、中栏 440px。四个边界各连测两次尺寸稳定、无控制台报错；开合时只有一次重排，未见闪烁或跳变；中栏在所有边界下可见宽度 ≥ 300px。 | PASS | `/tmp/uat-s4/u67v1.json` 的 `v1` 段；截图 `v1-719.png`、`v1-720.png`、`v1-999.png`、`v1-1000.png` |
| V2 | 主题观感 | 浅色/深色切换后看次级信息密度 | 次级文字可读、层级仍分明 | 浅色：白底 + 灰阶层级清楚，时间戳与工作区分组标题明显弱于标题但不糊；深色：黑底 + 灰阶层级同样分明，主标题/状态/时间三层可辨，唯时间戳略暗（见 U7 的 4.42:1）。整体观感可接受。 | PASS | 截图 `u7-light.png`、`u7-dark.png`；像素抽样：浅色侧栏 `rgb(250,250,250)`、深色侧栏 `rgb(17,17,17)` |

## 结论

- 总判决：**FAIL**（U2、U7 不通过；其余 A/B 场次 PASS）。U2 是功能性阻断：同进程 resume 后宿主未清 `stream_ended`，`/events` 立即以 `session_ended` 收流，新轮次回答只进日志不进界面，且界面停在「会话已结束」+ 输入可用的矛盾态。U7 是深色主题次级文本对比度 4.42:1，低于 4.5 门槛。
- 未覆盖/降级项：① 真实 `SESSION_BUSY` 未能在界面上自然制造（对 idle 会话 resume 会成功、对 running 会话点不到「继续此会话」），按手册用 `page.route` 伪造 409 验证文案，并另用真实 `WORKSPACE_MISSING` 409 验证「非运行中失败不误报」；② 跨重启只覆盖磁盘索引里尾部闭合的临时会话 `4a02e6ae…`；原 `e311899f…` / `730fdfff…` 在 `kill` 重启后因日志尾部是 `turn/end` 而非 `session/end`（按 `_scan_session_index` 的尾部闭合规则）不再出现在列表，属规格内行为，需 CLI `--resume`；③ 断点「闪烁」无法用无头浏览器量化，只按逐边界稳定尺寸 + 截图判断；④ 所有场次为代理代跑（人已授权），观感结论以截图与像素/计算值为准。
- 环境副作用（供后续接手）：`e311899f…` 已由本场次关闭并续聊，日志到 seq 101 / 3 轮；`730fdfff…` 与它一样在重启后不在 host 索引；新增临时会话 `4a02e6ae…`（2 轮，idle）与 `a2eaed21…`（0 轮，ended）。
