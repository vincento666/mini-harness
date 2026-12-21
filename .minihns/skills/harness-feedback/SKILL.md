---
name: harness-feedback
description: 记录 mini-harness 自身（内核与脚手架）的缺陷、摩擦和用户反馈；带证据、去重、累计复发。不用于用户工作内容的普通 bug。
user-invocable: true
---

# harness-feedback

## 什么时候用

在任务执行中或结束时，发现自己**为完成当前工作而使用的 harness** 有问题，例如：

- 回合循环、工具调用/并发、文件工具、事件日志、provider 流式；
- 上下文预算/压缩、围栏/审批、host/CLI、技能、记忆、评测 runner；
- 文档/流程/门禁脚本与实际行为不一致；
- 用户主动反馈的 harness 意见。

**不要**记录：

- 用户仓库里的业务 bug、需求没实现、用户自己的测试写错；
- 单纯「模型回答不好」但没有 harness 证据的主观评价；
- 已经在 issue/台账里、且证据完全相同的重复项（脚本会判 duplicate）。

拿不准是内核还是工作内容时，用 `--scope unknown` 并写「疑似工作内容」，不要硬判。

## 怎么用

一条命令写一条记录，**必须带证据**：

```bash
uv run --frozen python scripts/feedback/feedback.py agent \
  --scope scaffold --component eval \
  --symptom "eval_daily 缺 valid 字段仍算成功" \
  --expected "缺字段应标 degraded" \
  --actual "静默跳过" \
  --severity major --confidence measured \
  --session-log sessions/<id>.jsonl --session-seq 42
```

- `--scope`：`kernel` / `scaffold` / `eval` / `docs` / `process` / `unknown`；
- `--component`：见脚本 `choices`；
- `--symptom`：一句可复述的症状，不写推测根因；
- `--evidence` 可重复：`issue=<url>`、`pytest:<nodeid>`、`cmd:<命令摘要>`、`<path>#Lx`；
- `--session-log` + `--session-seq` 是最常用的证据；
- `--key`：同一问题换措辞时，用稳定的短 key 帮助归并（如 `compaction-token-reading-stuck`）；
- `--confidence measured` 需要日志/命令/测试/report 证据，否则脚本拒绝。

用户反馈走同一入口，换 `user` 子命令，并带 issue：

```bash
uv run --frozen python scripts/feedback/feedback.py user \
  --scope scaffold --component skills \
  --symptom "项目技能同名时用户级覆盖项目级" \
  --evidence issue=https://github.com/vincento666/mini-harness/issues/1
```

## 累计与升级

```bash
uv run --frozen python scripts/feedback/feedback.py stats --format markdown
```

- 同一 fingerprint 14 天内 ≥3 次且跨天/跨会话，或双渠道各出现，或 blocker → `candidate`；
- `candidate` **不是需求**，只是待人审的候选；不要自行创建 change 或 PR；
- 如果当前会话有 `memory` 工具，把候选压成一行写进记忆：
  `harness-feedback: <component> <symptom>（<fingerprint>，<n> 次）`
  没有 `memory` 工具时，把这一行留给 18:00 汇总。

## 结束前检查

1. 这次任务里有没有 harness 自身的问题？有就写，没有就不写；
2. 每条记录是否至少有一个可回指的证据？
3. 是否误把用户工作内容写进来？
4. `stats` 里是否出现新的 `candidate`？出现就写进当日汇总，不要直接改代码。
