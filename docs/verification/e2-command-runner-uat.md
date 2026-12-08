# e2-command-runner UAT

**状态**：已由独立代理执行并判决（2026-12-04）。

环境：`--provider mock` + fixture；证据目录放临时目录。命令形如 `uv run minihns ...`。

## 场次

| 场次 | 动作 | 预期 |
|---|---|---|
| S1 | 用默认审批模式开一次会话，跑一条 `bash`（如 `echo ok`） | `tool/result` 为 `OK` 且含 `ok`；`session/start.payload.components` 10 条，末项 `runner/posix`（或平台对应），三键齐全、无路径/密钥 |
| S2 | 在一次会话里跑一条 `bash`，核对 `session/start.payload.platform` 与实际 shell 形态 | 平台事实与执行器 id 一致（posix 对 `/bin/sh -c`） |
| S3 | 跑一条超时命令（`timeout_seconds` 很小） | `tool/result` 为 `TOOL_TIMEOUT`，不崩会话；进程树被收容 |
| S4 | 用一个不可用的组合期 runner 跑 `bash`（测试注入） | `error/fence.code == SANDBOX_UNAVAILABLE`，CLI 退出码 3，命令没有执行 |
| S5 | 同一会话跑两次 `bash`，比较两次 `session/start.payload.components.runner` | 身份稳定相等 |
| S6 | 触发一次子代理并让它跑 `bash` | 子会话 `components.runner` 与父相同，子 `bash` 用同一执行器 |

## 观察表

| 场次 | 实际观察 | 结论 | 别扭在哪 |
|---|---|---|---|
| S1 | `--provider mock` + fixture 跑 `echo ok`。`session/start.payload.components` 实际 10 条，末项 `{"id":"runner/posix","version":"1.0.0","config_hash":"44136fa355b3"}`，只有三键、无路径/密钥；`tool/result.outcome=OK`，content `退出码 0\nok\n`。 | PASS | `config_hash` 是空配置哈希，所有场景恒等；它证明形状稳定，不证明同一实例。 |
| S2 | 同一会话 `payload.platform={"os":"posix","shell":"/bin/sh -c"}`，与末项 `runner/posix` 一致。 | PASS | 平台事实与执行器 id 分处两个字段，需对照看。 |
| S3 | `bash` 指令 `sleep 5`、`timeout_seconds=1`。`tool/result.outcome=TOOL_TIMEOUT`，content `命令超过 1 秒没有结束：sleep 5`；会话正常收尾（`MODEL_COMPLETED`）；`pgrep -fl "sleep 5"` 无输出。 | PASS | 超时后仍追加 `tool/cancelled`，超时≠取消，读日志的人可能误读；这是既有行为、非本 change 引入。 |
| S4 | `uv run pytest tests/test_cli_runner_unavailable.py`。沙箱内先因写 `~/.mini-harness` 权限失败成退出码 2，非沙箱重跑后：真实子进程退出码 3，`error/fence.code=SANDBOX_UNAVAILABLE`，`tool/result.outcome=DENIED_BY_FENCE`，带副作用的 `echo hi > executed.txt` 未产生文件。 | PASS | 该测试不传 `--workspace`，默认落 `~/.mini-harness`，在受限环境里会先失败成 2；属环境耦合，非组件行为。 |
| S5 | 同一会话两次 `bash`：`session/start` 仅 1 条、components 一份，两次 `tool/result` 均 OK；另开第二会话，两份 `components[-1]` 三键完全相等。 | PASS | 相等是「值相等」而非「对象同一」；对身份稳定已足够。 |
| S6 | 真实 CLI：父 `entry=run`，子 `entry=subagent`、`parent_session_id` 正确；父子 `components[-1]["id"]` 同为 `runner/posix`，父 `subagent` 结果 `OK/子完成`。 | PASS | 父子共享同一 `FixtureProvider` 游标，靠条目顺序隐式编排；真实可跑但脆弱，不属组件契约。 |

**结论**：六场全部 PASS，均由独立代理代跑并判决，无 tty 交互或屏幕观感场次，未升级给人。证据与产物落在 `/tmp/e2-cr-uat`。目标行为成立：`SessionComponents.runner` 进清单末位、共 10 项；运行期 `bash` 经组件取执行器；默认路径（OK / 超时 / 围栏）逐点不变；子会话继承父 runner。

## 附：人跑时可留意

- 本 change 预期无 tty 交互或屏幕观感判据，场次可由独立代理代跑与判决；若出现需人判断的场次，先问「继续代跑还是人来跑」。
- S4 的注入点必须是组合期组件（不是工具闭包），否则测到的不是「真实会话只认组件」。
- S3 只在能真起进程的平台上判；Windows 分支若无法本地验证，标注为未核到。
