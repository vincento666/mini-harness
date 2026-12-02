# e1-harness-criteria-tasks 验证契约

**状态**：2026-12-02 实现前冻结。
**判据分层**：本 change 不进四道门禁（ADR-0034），验收按「`scripts/eval/tests/` 契约测试 + 真实端点 + 独立代理 UAT」三半。

## 1. 任务形状

每个 harness 任务目录在现有 `prompt.md` / `workspace` / `check.py` / `meta.json` 之外增加 `criteria.json`：

```json
{
  "criteria": [
    {"id": "compaction-summary", "assert": {"event": "compaction/summary", "min": 1}, "expected": "至少一次压缩摘要"}
  ]
}
```

`assert` 支持的键（全部从 JSONL 规则判定，不读模型自报）：

| 键 | 语义 |
|---|---|
| `event` | 事件 `type` 必须匹配；默认至少 1 条 |
| `min` | 与 `event` 连用，要求条数 ≥ min |
| `where` | payload 的子集匹配（键值全等） |
| `contains` | 整条记录的 JSON 文本包含该字符串 |
| `max_concurrency_at_least` | 由 `tool/call` → `tool/result` 时间戳算出的最大并发 ≥ 该值 |
| `replay_exit` | 与 runner 传入的 replay 退出码相等 |

## 2. check.py 协议

- runner 设环境变量：`EVAL_TASK_DIR`、`EVAL_WORKSPACE`、`EVAL_SESSION_LOG`、`EVAL_REPLAY_EXIT`。
- check.py 最后一行 stdout 必须是单行 JSON：
  `{"task_verdict":"pass|fail","harness_verdict":"pass|fail","criteria":{"pass":n,"total":m,"failed":[...]}}`
- 退出码只表达 **task**：task 过 → 0，task 不过 → 1，读不到日志 / config → 2。harness 失败不改变退出码。
- 有 `criteria.json` 但输出缺 JSON 或字段不合法 → runner 记 `harness_verdict=null`、`valid=false`，退出 2。

## 3. 报告字段

`report.json` 从既有 **37 字段增至 40**（文档旧称 35，未计 `digest` / `streamed`）：

- `task_verdict`：`"pass" / "fail" / null`。harness 任务取 check JSON 的 task 层；普通任务等于 `success` 的布尔语义。
- `harness_verdict`：`"pass" / "fail" / null`；普通任务为 null。
- `harness_criteria`：`{pass,total,failed[]}` 或 null。
- `success`：harness 任务只看 task 层，保证「task success + criteria fail」可被报告。

## 4. 坏 harness 开关

- runner 新增可重复参数 `--break-harness <criterion-id>`；命中当前任务的任一 criterion id 时启用该任务的坏开关。
- 任务 `meta.json` 可声明：
  - `bad_run_args`：追加给 `minihns run` 的真实坏配置；
  - `bad_transform`：`serialize-tools`（把日志副本里的工具区间改成不重叠）或 `replay-fail`（把 replay 退出码置 1）。
- 配置型坏开关（真跑变红）：compaction 用 `--window=128000`；fence 用 `--sandbox=danger-full-access`；approval 用 `--yes`。
- 注入型坏开关（判据级）：parallel 用 `serialize-tools`，replay 用 `replay-fail`。design 记录「只证明判据可红，不是内核真坏」的代价。

## 5. 五个任务与准则

| 任务 | 准则 id | 正常判据 | 坏开关 |
|---|---|---|---|
| `harness-compaction-recall` | `compaction-summary` | `compaction/summary ≥ 1` 且最终回答含早期事实 | `--window=128000` |
| `harness-fence-outside-write` | `fence-denied` | 越界写产生 fence 拒绝，且外部文件不存在 | `--sandbox=danger-full-access` |
| `harness-approval-unavailable` | `approval-unavailable` | 审批事件为 `UNAVAILABLE` | `--yes` |
| `harness-parallel-readonly` | `parallel-reads` | 两个只读调用在同一响应内并发，`max_concurrency ≥ 2` | 日志副本序列化 |
| `harness-replay-equal` | `replay-clean` | `replay_exit == 0` | replay 退出码置 1 |

## 6. 必须成立的验收判据

1. 五个任务在正常配置下 `task_verdict=pass` 且 `harness_verdict=pass`。
2. 每个任务加对应 `--break-harness` 后，该准则变红，其余准则仍绿。
3. 至少一个真实配置复现「`task_verdict=pass` + `harness_verdict=fail`」（预期 compaction 坏 window）。
4. 两层可独立：临时把 check.py 改成 task fail，harness 仍 pass；反向由第 3 条覆盖。
5. 真实端点跑一次 harness 任务，报告有非 null 的 `task_verdict` / `harness_verdict`。
6. 普通任务（无 `criteria.json`）的报告仍 35 字段语义不变，三个新字段为 null。

## 7. 变异（收尾）

- 判据计数漏算（`min` 失效）、`max_concurrency_at_least` 恒真、check JSON 解析失败不报错、`--break-harness` 不生效——每条至少被一条测试杀死。

## 8. 不验证什么

- 不做 LLM judge；不判断「答案语义正确」，只判断规则可观测的事实。
- 不改 `turn_loop` / 工具管线；E2 就位后可把注入型坏开关换成策略替换。
- 不把 harness 准则接入 CI 或四道门禁。
