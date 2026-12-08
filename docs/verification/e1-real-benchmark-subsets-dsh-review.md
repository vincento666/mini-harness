# e1-real-benchmark-subsets — DSH 对齐复核

**日期**：2026-12-02　**结论口径**：`aligned / simplified / deferred`；无对照记 `deferred` 并注明。

## 一手资料

- `deepseek-ai/deepseek-harness@841f76d3c51966375ebed9b25512ebce4ac02079`：无 eval runner、无外部评测集适配（同 `e1-eval-runner-dsh-review.md`）。
- GAIA：数据集卡 <https://huggingface.co/datasets/gaia-benchmark/GAIA>（gated，`gated="auto"`，revision `682dd723ee1e1697e00360edccf2366dc8418dd9`），评测集为 `2023/validation`（165 题）；官方判分归一化取自 leaderboard space `gaia-benchmark/leaderboard` 的 `scorer.py`（revision `9f133d71362e77b3539f1514f31b9c101a545fec`）。
- τ-bench：<https://github.com/sierra-research/tau-bench>，pinned commit `59a200c6d575d595120f1cb70fea53cef0632f6b`，MIT；retail 域 `tasks_test.py`（115 题）、`data/{orders,products,users}.json`、`wiki.md` 政策、`tools/*.py` 与 `Env.calculate_reward` 的 `consistent_hash(to_hashable(data))`。

## 对照结论

| 项 | DSH 一手 | 本 change | 结论 |
|---|---|---|---|
| 形状 | 无评测适配 | `scripts/eval/external/` + 仓库外缓存 + manifest 哈希 | `deferred`（无对照；mini 自定） |
| GAIA | 无 | 从 gated validation split 选 6 题，答案按官方 `scorer.py` 精确匹配 | `deferred`（无对照） |
| τ-bench | 无 | retail 6 题，单轮 `request.md` + `db.py`，按官方 DB 哈希判终态 | `deferred`（无对照） |
| 语义 | 无缓存/许可证约束 | 数据不进仓库，只提交 manifest、哈希、脚本与报告 | `deferred`（无对照） |

## 明确不声称对齐 DSH 的部分

1. 两个真实子集是 E1 自建适配，不能写「对齐 DSH」。
2. τ-bench **不接官方多轮用户模拟器**，输入压成单轮；只判最终 DB 哈希，不判对话动态。选题限定官方 `outputs == []`，避免再用最终答复文本判分。
3. GAIA 只选本地附件或纯推理解题，不选必须联网检索的题；不做官方全量 165 题。
4. 结果与公开榜单不可直接比较，n≥3 只给本 harness 的分布信号。
