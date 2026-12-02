# e1-task-validity 验证契约

**状态**：2026-12-02 propose 时立；实现前冻结下面四条口径。
**判据分层**：本 change 不进四道门禁（ADR-0034），验收按「`scripts/eval/tests/` 契约测试 + 真实端点 + 独立代理 UAT」三半。

## 被测对象

`scripts/eval/run.py` 的任务有效性验证入口，以及 `scripts/eval/tasks/<task>/oracle/solve.py`。

## 必须成立的行为（判据）

1. **oracle 可解**：`oracle/solve.py` 以复制后的 workspace 为 cwd 执行，退出 0 后 `check.py` 退出 0。oracle 不得改写任务定义文件（`prompt.md` / `workspace/` / `check.py`）；`--validate-tasks` 在 oracle 前后各算一次 digest，变化即判该任务失败并指出被改的文件。
2. **null 不通过**：`--mode null` 不启动模型、不调工具，直接对复制后的 workspace 跑 `check.py`；退出码必须非 0。任一任务在 null 下通过即 `validation.json` 判该任务失败并退出非 0。
3. **digest 口径**：对 `prompt.md` + `workspace/` 下全部文件 + `check.py` 按 POSIX 相对路径排序后计算 sha256；不覆盖 `meta.json`、`mock.json`、`oracle/`。digest 只写 `validation.json` 与每次运行的 `report.json`，不写 `meta.json`。
4. **compare 拒绝漂移**：两份报告 `digest` 不同 → 退出非 0，stderr 说明 digest 不一致，且不产出 `compare.json`。
5. **version 与 digest 正交**：`meta.json` 只记 `version`（正整数）；改措辞 / fixture / check 时 version 可不变而 digest 必变，改 oracle 时 digest 不变。

## oracle 协议

`oracle/solve.py` 是受信任的参考实现，不是被测对象：

- 由 runner 用 `python oracle/solve.py` 在隔离 workspace 中执行，环境变量 `EVAL_ORACLE_LOG` 给出一条可写的会话日志路径。
- 任务只判最终文件状态时，solve.py 只改文件；任务判轨迹时（`read` 覆盖、审批拒绝、超时、失败退出码），solve.py 把最小正确轨迹写进 `EVAL_ORACLE_LOG`，runner 再以它为 `EVAL_SESSION_LOG` 跑 `check.py`。
- 伪造轨迹的通道不向被测 agent 开放：会话目录在围栏之外，agent 的文件工具与 bash 只能写 workspace。因此该协议不削弱真实运行的 check。
- oracle 不读网络、不读仓库其它任务、不依赖 `mock.json`。

## 测试策略

- `scripts/eval/tests/test_runner.py`：digest 稳定性与覆盖面、null 不通过、validate 成功/失败两种 verdict、oracle 篡改任务文件被判红、compare 拒绝 digest 漂移。
- 变异（收尾）：oracle 篡改 input、null 被误判为通过、digest 漏算 `check.py`、compare 忽略 digest —— 每个变异至少被一条测试杀死。
- 真实端点：至少一个任务跑 oracle / null / 真实三层，结论一致（真实层成功即视为与 oracle 一致；失败则记录，不篡改判据）。

## 不验证什么

- 不把验证挂进 pre-commit、CI 或四道门禁。
- 不重写既有 `check.py` 语义，不新增任务。
- 不引入 LLM judge 判任务有效性。
- 不验证 Harbor / Terminal-Bench 侧的任务有效性。

## 外部依赖与风险

- **真实端点**：`qwen/qwen3.8-27b` 经 OpenRouter，密钥只在环境变量；真实层是「至少一个任务」抽样，不是全量。
- **轨迹型 check**：oracle 写轨迹日志依赖 `check.py` 认的字段形状；schema 变更时 oracle 需同步，属已知维护成本。
