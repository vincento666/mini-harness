# e2-verifier 真实端点

**日期**：2026-12-04。`--provider openrouter`（模型 `qwen/qwen3.8-27b`）。命令：

```bash
uv run python scripts/eval/run.py --task fix-tests --mode real \
  --provider openrouter --model qwen/qwen3.8-27b --out /tmp/e2-real
```

## 观察

| 面 | 观察 | 结论 |
|---|---|---|
| `.verifier` | `{id: verifier/check-subprocess, version: 1.0.0, config_hash: 44136fa355b3}` | 与 mock 报告同形，身份稳定 |
| `.success` / `.split` | `true` / `held-in` | 判定与 `check.py` 退出码一致 |
| `report.md` `check exit` | `0` | runner 经 `VerificationOutcome.check_exit` 落盘 |
| `.task_verdict` / `.harness_verdict` / `.harness_criteria` | 均为 `null` | 普通任务不要求 JSON，与改动前一致 |
| `.valid` | `false` | 未做人工复核，预期；不代表判定失败 |
| `.model_snapshot` / `.reproducibility` | `null` / `partial` | 本轮 provider 未回显模型快照，属既有行为 |
| `.replay` / `.check_ms` | `0` / `202.7` | 会话可 replay，check 计时非负 |
| 运行规模 | 6 步 / 6 次工具调用 / 12962 in、495 out tokens | 真实端点往返正常 |

## 结论

**通过**：真实端点下 `Verifier` 组件身份写入 `report.verifier`，`success` 与 `check.py` 退出码一致；普通任务不产 JSON 的语义未被改动。`valid=false` 只因尚未人工复核。

UAT（`docs/verification/e2-verifier-uat.md`）与变异（`docs/verification/e2-verifier-mutation.md`）另跑，不由本场替代。
