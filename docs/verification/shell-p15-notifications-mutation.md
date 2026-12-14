# shell-p15-notifications：变异测试

判据：每个变异必须改变可观察行为，且被至少一条测试杀死；语义等价的 dud 不算存活。脚本在 `/tmp/p15-mutate.py` 与 `/tmp/p15-mutate-e2e.py`（用文件备份还原，不用 `git checkout`，避免回滚未提交改动）。

## 第一轮：core / runtime / 设置（vitest）

命令：`cd shell && npx vitest run tests/core/notify.test.ts tests/runtime/attention.test.ts tests/components/Settings.test.tsx --reporter=basic`

| ID | 变异 / 改法 | 哪些测试变红 | 结果 |
|---|---|---|---|
| M3 | `attentionEvents` 去掉 `seen.has(key)` 跳过，同一待决重复通知 | `notify.test.ts`「只报新增未闭合审批与问答…」 | KILLED |
| M4 | 轮尾判定去掉 `next.lastTurnEndSeq !== prev.lastTurnEndSeq`，每次都报轮尾 | `notify.test.ts`「轮尾 seq 变化时…不重复」 | KILLED |
| M5 | `tag` 改用事件 `key`，多轮任务堆叠 | `notify.test.ts`「替换键按会话与类型分组…」 | KILLED |
| M9 | 去掉 `purpose="plan-review"` 映射，计划复核退化成工具名 | `notify.test.ts`「计划复核审批的 detail 用「计划复核」…」 | KILLED |
| M6 | notifier 去掉 `permission !== "granted"` 门，未授权也构造通知 | `attention.test.ts`「未授权时静默、不构造通知」 | KILLED |
| M8 | 通知 `onclick` 不回调 `onClick(sessionId)`，点击不选会话 | `attention.test.ts`「点击通知聚焦窗口并回调会话 id」 | KILLED |
| M7 | 设置开关在 `denied` 时仍写入 `enabled=true` | `Settings.test.tsx`「权限被拒时点击开关不会把通知写为开启」 | KILLED（首轮存活，补该判据后杀） |

首轮 M7 存活的原因：原判据只断言「打开面板时开关显示为关」，没有点击路径；补一条「持久值 false + denied + 点击开关后仍为 false」后 M7 被杀死。

## 第二轮：store 与响应式（Playwright）

命令：
- M1 / M2 / M12：`cd shell && npx playwright test -c playwright.p15.config.ts --reporter=line`
- M10：`cd shell && npx playwright test e2e/s1-conversation.spec.ts --reporter=line`

| ID | 变异 / 改法 | 结果 | 说明 |
|---|---|---|---|
| M1 | store 去掉 `!pageIsOnTop()`，页面在前台也通知 | KILLED（P1.5 套件 1 failed） | 「前台静默」段：切回前台后批准，不再产生 `turn-end` 通知的断言变红 |
| M2 | 基线比较改成 `baseline !== null`，回放历史全部通知 | KILLED（P1.5 套件 1 failed） | 「静默基线」段：刷新后历史 0 通知的断言变红 |
| M12 | 播种用 reduce 之后的投影，吞掉连接后第一条新事件 | KILLED（P1.5 套件 1 failed） | 首轮审批通知缺失，`poll(length).toBe(1)` 变红 |
| M10 | 去掉问答标题行的 `flex-wrap` | **DUD（语义等价）** | 去掉后 `s1-conversation` 9 条仍全绿：问题文本在 flex 子项内部自然换行，77 条的条宽、输入/提交位置与高度都不变，页面级仍 376/375。该 CSS 只改变「标签与问题是否分两行」的观感，不改变本 change 的任何可观察判据；按规则不计存活。保留 `flex-wrap` 是因为 UAT 实测长问题时标签与正文分行的排版更稳，不把它算作判据。 |

## 还原确认

每轮结束都从备份还原并复跑：`BASELINE green`（vitest 477 passed）；Playwright 主套件与 P1.5 套件随后在门禁里全绿。`git status --short` 确认没有把未提交改动回滚。

## 结论

可观察变异 **10 个全部杀死**（7 vitest + 3 Playwright），**0 存活**，1 个 dud（M10，已说明语义等价）。首轮存活的 M7 已补判据并复验。
