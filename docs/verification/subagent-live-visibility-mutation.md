# subagent-live-visibility：变异一轮（2026-12-19）

分支 `change/subagent-live-visibility`，基线 `e87cfcb1`。每个变异改一处实现 → 跑定向判据 → 记录哪些测试变红 → `git checkout --` 还原并确认回到基线。**还原前都先看过 `git status`**，没有把当轮未提交改动一起回滚。

## 结果

| # | 变异 | 改法 | 变红的判据 | 结论 |
| --- | --- | --- | --- | --- |
| M1 | ① 子会话也走根路径 | `_handle_events` 里 `child is not None` 分支直接 `_error(404)`，不进 `_child_events` | `test_a_running_child_streams_its_own_durable_records`、`test_a_running_child_stream_carries_no_delta_frames`（`assert 404 == 200`） | 杀 |
| M2 | ② backlog 与订阅之间不去重 | `for record in backlog: if record.seq >= 0`（`after` 失效，重发已发过的记录） | `test_a_running_child_streams_its_own_durable_records`（`assert 0 == 7`，游标与 `id` 对不上） | 杀 |
| M3 | ③ 收尾不发终止帧 | 活登记表里查不到子会话时 `sleep + continue`，不写 `stream/end` | `test_a_child_stream_ends_when_the_child_finishes`（`httpx.ReadTimeout`，客户端挂着不结束） | 杀 |
| M4 | ④ 收尾后仍 200 但不再发帧 | 同 M3 的构造（不写帧、继续循环） | 与 M3 同一条判据、同一失败签名 | **dud（与 M3 同轴，不重复跑）** |
| M5 | ⑤ `turns` 恒 0 | `ChildEntry.view()` 把 `turns=self.live_turns()` 改回 `turns=0` | `test_a_running_childs_turns_follow_its_log`（`assert 0 == 1`） | 杀 |
| M6 | ⑥ 活条目状态写成 `ended` | `ChildEntry.view()` 的 `status` 改成 `SESSION_ENDED` | `test_a_running_child_is_listed_before_its_parent_turn_ends`、`test_a_running_childs_turns_follow_its_log`（都是「名下没有出现 running 的子会话」） | 杀 |
| M7 | ⑦ 壳对 `running` 子会话走回放 | `startStream` 的条件还原成 `depth > 0` | `resume.test.ts` 的两条（运行中 → 应连活流却回了放；收尾 → 断言 chain 不成立） | 杀 |

## 两处记录

- **① 的原始写法（子分支订阅 `handle.stream` 产生 delta/chunk 帧）在当前结构里不可达**：子会话没有 `HostSession`，没有 `stream` 可订阅。按「变异必须改变可观察行为」的口径，硬造 delta 帧属于伪造而非实现变异，所以换成同轴的 M1（子流退回根路径 / 没有直播）。`test_a_running_child_stream_carries_no_delta_frames` 本身在 M1 下也红（404 而非 200），说明它钉的是「子流这条路活着且只送 durable 帧」，不是「帧类型集合恰好等于某六个」。
- **④ 与 ③ 是同一可观察轴的两种写法**：客户端看到的都是「连接不结束」。保留为 dud 记录，不为了凑数量再跑一遍。

## 还原后基线

`git status --short` 干净；`test_cli_subagent.py` 14 passed、`resume.test.ts` 17 passed（还原后复跑）。
