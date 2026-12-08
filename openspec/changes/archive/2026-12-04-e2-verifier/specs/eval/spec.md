# Spec Delta: eval

## ADDED Requirements

### Requirement: Verifier 是评测侧的可替换判定组件

系统 SHALL 提供 `Verifier` 组件，封装评测判定：`info`（`id` / `version` / `config_hash`）、任务划分校验 `split`、跨划分泄漏筛查 `screen_leaks`，以及在隔离工作区执行 `check.py` 并解析其结果的 `verify`。`Verifier` MUST 属于评测侧，MUST NOT 加入 `SessionComponents`，MUST NOT 改变 `session/start.payload.components` 或会话运行期行为。`verify` MUST 以 `check.py` 的退出码与最后一行 JSON 为准，MUST NOT 采信被测模型自报；带 `criteria.json` 或 `meta.json.security` 的任务，JSON 缺失或不合法时 MUST 标记为无效判定，runner MUST 以非 0 退出且不把该次运行标为成功。runner MUST 只经 `Verifier` 做上述判定，MUST NOT 保留第二套直接执行 `check.py` 或解析其 JSON 的路径。

#### Scenario: 组件身份稳定且不进会话清单

- **WHEN** 两次构造默认 `Verifier`
- **THEN** 两次 `info` 的 `id` / `version` / `config_hash` 相等
- **AND** 任一 `session/start.payload.components` 都不含 `verifier` 项，清单仍为 9 条

#### Scenario: split 只接受两种划分

- **WHEN** 任务的 `meta.json` 的 `split` 为 `held-in` 或 `held-out`
- **THEN** `split` 返回该值
- **AND** 缺失或为其他值时有可读错误，runner 以退出码 2 结束且不产出有效报告

#### Scenario: 泄漏筛查按 20 字符行

- **WHEN** 某 held-out 任务文本中长度 ≥20 的行出现在某 held-in 任务的 prompt 或工作区文本里
- **THEN** `screen_leaks` 返回一条指向该 held-in 任务与被泄漏 held-out 任务的记录
- **AND** 长度 <20 的行不命中；全部干净时返回空

#### Scenario: 判定以 check 为准

- **WHEN** `check.py` 退出码为 0
- **THEN** `verify` 返回 `task_ok=True`
- **AND** 退出码非 0 时返回 `task_ok=False`；模型在回复里声称通过不影响判定

#### Scenario: 无效判定不报成功

- **WHEN** 任务带 `criteria.json` 或 security 配置，但 `check.py` 没有输出合法 JSON
- **THEN** `verify` 返回 `invalid=True` 且 `task_ok=False`
- **AND** runner 仍写出 `report.json` / `report.md` / `steps.json`，随后以退出码 2 结束；报告 `success` 为 `false`、`valid` 为 `false`

#### Scenario: 报告记录判定组件

- **WHEN** runner 完成一次运行并写出 `report.json`
- **THEN** 报告含 `verifier{id,version,config_hash}` 键
- **AND** 该键不参与报告必需字段校验，缺少它的旧报告仍可被 `compare` 读取

#### Scenario: 不存在第二套判定路径

- **WHEN** 审查 runner 源码
- **THEN** 不出现 `def task_split` / `def check_leaks` / `def parse_check_payload`，也不出现对它们的调用或 import
- **AND** 不出现 `[sys.executable, str(task_dir / "check.py")]` 构造，包括 `--validate-tasks` 的 `run_check`
- **AND** 注入 fake `Verifier` 时，`report.split`、泄漏筛查退出、`success` / verdicts / security 与 `validation.json` 的 oracle/null 退出码都随 fake 结果改变

#### Scenario: 默认路径与改动前一致

- **WHEN** 对同一 mock 任务在改动前后各跑一次
- **THEN** 除新增 `verifier` 键与计时字段外，`success` / `task_verdict` / `harness_verdict` / `harness_criteria` / security 字段与退出码逐值一致；`check_ms` 非负
- **AND** `report.md` 的 `check exit` 与 `Check output` 与改动前一致
- **AND** 泄漏任务仍在启动前以退出码 2 拒绝
