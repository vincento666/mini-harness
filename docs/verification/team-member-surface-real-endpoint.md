# team-member-surface（C-06）真实端点验收

**状态**：**已跑**（2026-12-21）。真实 provider `deepseek` / `deepseek-chat`，基线 `change/subagent-live-entry-shape@cc33c62`，实现头 `c5f0105`。

**结论**：真实端点下 `GET /sessions` 对一条真实派生的子会话先报 `running`、收尾后报 `ended`；读面十键、`protocol=1`、`features` 两项、`capabilities` 五键全部与改动前一致。**带名字成员的 roster 三态无法经真实端点观察**——C-06 只交付派生函数与投影，命名入口是 C-10 的 `team_spawn`（见 §4）。

## 1. 怎么跑的

```bash
export MINIHNS_HOST_TOKEN=<随机 32 字节>
uv run --frozen minihns host --http --port 7823 --provider deepseek \
  --proxy "$HTTPS_PROXY" \
  --session-dir /tmp/c06-real-endpoint/sessions --workspace /tmp/c06-real-endpoint/ws \
  --allow-auto-approval
# POST /sessions {"workspace": ..., "provider": "deepseek", "approval": "auto"} → 201
# POST /sessions/{root}/messages {"content": "用 subagent 工具派一个子代理，任务写：
#   先用 bash 执行 sleep 3，然后只回答 2。派完拿到它的回答后，回复我「父结束」。"} → 202
# 之后每 150 ms 拉一次 GET /sessions，直到子会话 `ended` 且父会话不再是 running
```

**出口**：沙箱没有直连出口（不带 `--proxy` 时 `error/model PROVIDER_TIMEOUT: 无法联网：https://api.deepseek.com 超时`，日志 seq 6），所以显式传 `--proxy`。环境里的 `HTTPS_PROXY` 对 harness 无效是既有设计，本条只是证明它确实没被偷读。

## 2. 观察值（measured）

| # | 观察点 | 值 |
| --- | --- | --- |
| R1 | 子会话出现（父轮还在跑） | `session_id=2c74e12719754d2c816ab23910ac0f89`、`status=running`、`parent_session_id=d2f6151…`、`depth=1`、`parent_tool_call_id=call_00_X4YV3rP94hSBY9sNpV278535` |
| R2 | 同一子会话收尾后 | `status=ended`、`GET /sessions/{id}` 与列表逐项相同、`last_seq=15`、`turns=1` |
| R3 | 父会话 | `status=idle`（收尾后回 `idle`）、`depth=0`、`parent_tool_call_id=null` |
| R4 | 读面键集 | 恰为十键：`created_at`、`depth`、`last_seq`、`parent_session_id`、`parent_tool_call_id`、`session_id`、`status`、`title`、`turns`、`workspace`；**没有** `name` / `preset` / `roster_root` |
| R5 | `/health` | `protocol=1`、`features=["delta","chunks"]`、`capabilities` 五键（`allow_danger_full_access`、`allow_auto_approval`、`max_sessions`、`queue_depth`、`approval_timeout_seconds`） |
| R6 | 子会话标题 | 派发入参的折叠截断（`先用 bash 执行命令 \`sleep 3\`…`），收尾前后逐字一致（C-03 的判据在真实端点上仍成立） |

原始证据（本次会话的两轮，第二轮完整）：`observed` 里同一条 `2c74e12…` 先 `running` 后 `ended`，中间没有出现第三个状态。

## 3. 和任务书 4.1 的差异

任务书 4.1 写的是「根会话派两个**带名字**的成员 → 查 roster 三态 → 一个收尾后 roster 只剩一个活成员」。

**这一半不可达**：C-06 的改动白名单里没有 `tools/subagent.py`，也没有 `team_spawn`；`name` / `preset` 只有 `register_child_started(..., name=…)` 一个入口，而唯一的调用点是宿主的 `on_child_started` 回调，它按 M12 口径只传四个参数、不传名字。所以「带名字的成员」在 C-06 里**没有端到端生产者**，与 `idle` 同一类：本 change 只交付派生函数，端到端生产者是 C-10（`team_spawn` / Team 策略）。

按「判据只钉值不钉形状」的纪律，这里不擅自把 4.1 改小，只记录：

- 能跑的一半已跑（§2 的 R1–R6：真实端点 + `running → ended` + 冻结面 + 零回归）；
- 不能跑的一半（命名成员 + roster 三态）**转 C-10 的真实端点场次**，C-10 的 UAT 必须包含本 change 的三态判据。

## 4. 未做 / 风险

- **`idle` 端到端不可达**（design §7 已知代价 1）：真实端点只观察到 `running` 与 `ended`；`idle` 的证据在函数级判据（`tests/test_subagent.py::test_member_status_reads_the_child_log_tail`）。
- 真实端点**不进 CI**、不替代四道门禁；本次输出不含任何密钥（`DEEPSEEK_API_KEY` 只经环境变量传入子进程，日志里只有变量名 `api_key_env`）。
