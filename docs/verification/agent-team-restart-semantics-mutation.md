# agent-team-restart-semantics：变异测试（一轮）

**日期**：2026-12-21。基线 `exp/agent-team-0.1.5@7cf9069` + 本 change 提交 `f027500`（分支 `change/agent-team-restart-semantics`）。

## 跑法

```bash
# 每个变异：改一处实现 → 只跑本 change 的判据文件 → 记录哪些变红 → git checkout -- <文件>
uv run --frozen pytest tests/test_team_restart_semantics.py -q
```

判据文件 5 条用例（A1 / A2 / A3 / A4 / A6）。运行器 `/tmp/mutate_bl04.py` 逐条施加、跑测、用
`git checkout -- <文件>` 还原，并在每条之后检查 `git status --short` 为空（避免把未提交改动
一起回滚）。九个变异全部**被至少一条判据杀死**，存活 0。UAT 指出的四条规格覆盖缺口补齐后（提交 `bebb3a1`），同一运行器又跑了一遍，仍是 **9/9 全杀、存活 0**。

## 结果

| # | 变异（改坏的样子） | 改法（文件:符号） | 变红的判据 | 退出码 |
|---|---|---|---|---|
| M1 | 索引条目多加一个键 | `session/host.py::_session_entry` 的返回字典加 `"member_name": None` | A1 十键断言、A2 根视图十键、A4 恢复视图十键 | 1 |
| M2 | 索引丢父链 | `_scan_session_index` 的 `parent_session_id=start.payload.get(...)` → `None` | A1 父链断言；A4 取消面（父链没了 → 落 404） | 1 |
| M3 | 重启后从索引重建 roster（幽灵成员） | `roster_of` 追加索引里带父链的条目 | A2 `roster_of == []` | 1 |
| M4 | `max_members` 清零 | `tools/team_messaging.py::_list_agents` 的 `meta` 改 `0` | A2 `{"agents": [], "max_members": 8}` | 1 |
| M5 | 旧成员名宽容投递 | `_send_message` 把 `TEAM_TARGET_UNKNOWN` 改写成 `OK` | A2 结果词断言 | 1 |
| M6 | 恢复面加父会话守卫（404） | `resume_session` 见父链即 `Failure("SESSION_NOT_FOUND")` | A4 恢复面 `POST /resume` 200 | 1 |
| M7 | 取消面回 404 | `cli/host.py::_cancel_session` 删掉索引成员分支 | A4 取消面（`status == 200` 与 `{"cancelled": false}` 同时断言） | 1 |
| M8 | 放宽尾部闭合口径 | `_scan_session_index` 去掉 `records[-1].type != "session/end"` | A3 硬杀成员不进列表 | 1 |
| M9 | 复活后父链跟着进活句柄 | `_reassemble_session` 用索引的 `depth` / `parent_session_id` 覆盖句柄设置 | A4 恢复视图三键为 `null` | 1 |

## 说明

- **M2 的双重杀伤**是预期收益：父链一丢，取消面立刻从 200 掉到 404——这条正是本 change 主目标的
  两端口径联动。
- **M3 / M4 / M5 跨到工具面**（`tools/team_messaging.py`）只是变异，不是改动；还原后 `git status`
  为空，代码零改动。
- **没有 dud mutant**：九个变异都改变可观察值（读面键/取值、roster 长度、`meta`、结果词、状态码、
  索引成员集合、恢复视图三键），语义等价改法未选。
- 还原后复跑判据 5 passed，回到基线；全量门禁在收尾提交前重跑一次（见 tasks 4.1–4.3）。

## Learning Gate（变异之后、归档之前）

`docs/lessons.md` 收件箱 **15/15**、全文 **259/260 行**，两条预算都到顶（`scripts/check-lessons.py` 当前通过）。本轮**不写入收件箱**，按保守侧记 `NO-PROMOTION`，三条候选先留在这里，等下一次消化（合并/退役旧条目）时再落：

| 类 | 候选 | 处置 |
|---|---|---|
| 可执行 | 本机 `uv run` 会因 `aiohttp>=3.14.5` 在 `python_full_version >= 3.15` 的 split 上重解析失败，门禁与 pre-commit 必须走 `uv run --frozen`（或 `UV_FROZEN=1`），否则 hook 在提交时红 | 下次消化时给 `scripts/pre-commit.sh` / `scripts/gates.sh` 加 `--frozen` 并登记进规则表 |
| 判断 | 同一条索引事实被两个端点消费时（取消面 / 恢复面），口径必须写进规格的一句话；否则下一个 agent 会把其中一端「统一」掉，而两端的既有判据各自都绿 | 本 change 的 session-resume / host-api 两份 ADDED delta 已是执行器；若再遇同类，晋升为「跨端点口径同源」一句 |
| 一次性 | 真实端点验收在本机必须显式传 `proxy=http://127.0.0.1:18080`（harness 按设计忽略环境变量代理），且第一次跑常被沙箱网络拦成 `PROVIDER_TIMEOUT`——那不是产品缺陷 | 记在 real-endpoint 文档的「过程记录」，不入 lessons |

「判断」那条的执行器已在本 change 落地（两份 spec delta + 九颗变异里 M6/M7 分别钉住两端），所以本轮的净增量只是一句可执行约定，等与 `--frozen` 一起入收件箱更省额度。
