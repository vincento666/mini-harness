# shell-s6-session-mgmt：变异测试

日期 2026-12-13。定向判据集：`tests/core/session-view.test.ts`、`tests/components/SessionHeader.test.tsx`、`tests/components/SessionSidebar.test.tsx`、`tests/components/Replay.test.tsx`（47 条）。

执行方式：临时脚本 `/tmp/s6-mutate.py`，每轮把一处实现改坏 → 跑上述四条文件 → 记录红/绿 → `git -C <绝对仓库根> checkout -- <绝对文件>` 还原 → 下一轮。全部结束后 `git status` 除既有未提交文档外无源码改动。

| # | 变异 | 文件 | 结果 | 变红的判据 |
|---|---|---|---|---|
| M1 | 删掉 `ended` 最高优先分支 | `core/session-view.ts` | KILLED（4 红） | 已结束优先于待决、会话头已结束徽标、侧栏已结束优先 |
| M2 | 「等待审批」与「等待回答」标签互换 | `core/session-view.ts` | KILLED（3 红） | 待决审批压过运行中、待决问答、头部琥珀 |
| M3 | `running` 分支恒假（落入 idle） | `core/session-view.ts` | KILLED（5 红） | 运行中与空闲、非当前会话不推断、头部状态、颜色类 |
| M4 | 工作区回退顺序反转（条目优先于 payload） | `core/session-view.ts` | KILLED（2 红） | 五字段齐全、工作区回退 |
| M5 | 标题回退跳过 id8（直接「会话」） | `core/session-view.ts` | KILLED（2 红） | 标题两档回退、标题为空回退 id8 |
| M6 | 只有 `provider` 也算模型组合 | `core/session-view.ts` | KILLED（1 红） | provider 与 model 缺一即为空 |
| M7 | 已结束行也给「关闭会话」 | `components/SessionSidebar.tsx` | KILLED（1 红） | 关闭会话需二次确认；已结束行菜单只有复制 |
| M8 | 复制操作截断成 id8 | `components/SessionSidebar.tsx` | KILLED（1 红） | 复制完整 id |
| M9 | 会话头改用回放裁剪后的 `shownRecords` | `components/SessionCanvas.tsx` | KILLED（1 红） | 回放中会话头仍按 live 投影显示待决 |

存活 0；语义等价改法（dud）未计入。M9 首轮曾存活：判据先设了 `replay.active` 再渲染，`SessionCanvas` 的 `tab !== "trajectory"` 收尾 effect 先把回放停掉，导致两条记录路径重合；改为「先点轨迹视图、再启回放」后同一变异被杀死（判据已随改动提交）。
