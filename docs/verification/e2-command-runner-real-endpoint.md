# e2-command-runner 真实端点

**日期**：2026-12-04。本 change 不触 provider，真实端点是**真实 shell / 进程执行**与真实会话装配。用 `--provider mock` + fixture 驱动一次真实 `bash`，断言清单与执行结果：

```bash
uv run minihns run --provider mock --fixture /tmp/e2-cr-real/turns.json \
  --workspace /tmp/e2-cr-real/ws --session-dir /tmp/e2-cr-real/sessions --yes -p "任务"
```

fixture 只声明一次 `bash`：`echo runner-ok`。

## 观察

| 面 | 观察 | 结论 |
|---|---|---|
| `session/start.payload.components` 数量 | `10` | 9 → 10，符合规格 |
| 组件顺序 | `provider/mock, approval/auto, tool/default, context/default, compaction/default, failure/default, memory/file, skill/filesystem, subagent/inherit, runner/posix` | 前 9 项顺序不变，`runner` 为末项 |
| `runner` 载荷 | `{"id":"runner/posix","version":"1.0.0","config_hash":"44136fa355b3"}` | 三键齐全，无路径/密钥 |
| `tool/result` | `OK`，`退出码 0`，内容含 `runner-ok` | 真实 `/bin/sh` 执行成功，与改动前一致 |
| 进程 / 收树 | 命令正常结束，未残留 | 沿用既有 `process_containment` |

## 结论

**通过**：真实 shell 下 `bash` 由 `SessionComponents.runner`（`runner/posix`）执行，会话清单记录第 10 项 `runner`，输出与退出码与改动前一致。provider 用 mock 是本 change 的范围决定（不改 provider），不影响「真实命令执行」这一验收面。

UAT（`docs/verification/e2-command-runner-uat.md`）与变异（`docs/verification/e2-command-runner-mutation.md`）另跑，不由本场替代。
