# e1-failure-attribution — 独立 UAT 判决

**判决者/执行者**：独立执行代理（非实现者）。
**日期**：2026-12-02。**分支**：`change/e1-failure-attribution`。**HEAD**：`68ae469 feat(e1): 失败归因五类规则与 judge 门槛`。
**范围**：只执行 `docs/verification/e1-failure-attribution-uat.md` 三场并落证据；未修改实现代码，未提交。

## 总结

| # | 场次 | 判定 | 证据 |
|---|---|---|---|
| 1 | 五类 fixture 轨迹 | **PASS** | `docs/verification/e1-failure-attribution-uat-evidence/scene1/` |
| 2 | compare 失败类别 | **PASS** | `docs/verification/e1-failure-attribution-uat-evidence/scene2/` |
| 3 | 未校准 judge | **PASS** | `docs/verification/e1-failure-attribution-uat-evidence/scene3/` |

三场均 PASS，无 FAIL，无 PWF。

## 场 1 — 五类轨迹（PASS）

**执行**：`uv run python .../scene1/e1_scene1_five_tag_fixtures.py scripts/eval/attribute.py`（importlib 载入规则实现，手工构造 records；退出码 0）。

**读数**（`scene1/output.json`）：

| 用例 | 正例命中 | 反例命中 |
|---|---|---|
| `premature_termination`（末条 response 无 tool_calls） | `["premature_termination"]` | `[]` |
| `premature_termination` MAX_STEPS 截断 | `["premature_termination"]` | `[]` |
| `no_verification`（写结果词 `TOOL_ARGS_INVALID`） | `["no_verification"]` | `[]` |
| `loss_of_context`（压缩前后同一 `file_path`） | `["loss_of_context"]` | `[]` |
| `step_repetition`（同工具同参 3 次） | `["step_repetition"]` | `[]` |
| `reasoning_action_mismatch`（非末条 response 有「我会」无 tool_calls） | `["reasoning_action_mismatch"]` | `[]` |

**findings**：

- 五类逐类精确命中：每个正例的标签列表**只有**目标类别一项，没有连带命中；每个反例均为空列表，无误报。
- `no_verification` 用非 `ERROR` 成员 `TOOL_ARGS_INVALID` 作写结果词仍命中，验证契约 §1「写的结果词不影响本判据」。
- MAX_STEPS 分支的命中前提是末条 `model/response` 有 `tool_calls`（实现先判「末条 response 无 tool_calls」再判 `step/end`）；两种触发方式输出同一标签，与契约的「或」语义在可观察结论上一致，不构成偏差。
- 局限：records 为手工构造，未走真实 JSONL 写入端；`tool/result` 记录在规则中不参与判据，故其 payload 形状未受本场约束。

## 场 2 — compare 失败类别（PASS）

**执行**：`uv run python scripts/eval/run.py --compare <A> /tmp/e1_scene2_B.json --out .../scene2/compare`，退出码 0。

**输入**：A = `docs/verification/e1-failure-attribution-evidence/real/report.json`（真实端点，`failure_tags=["premature_termination"]`）；B = **合成对照臂**（A 副本，仅改 `failure_tags=["no_verification","step_repetition"]`），仅用于检验 compare 的计数差与主因选择，不是真实运行结果。

**读数**（`scene2/compare/compare.json`）：

- `failure.premature_termination = {a:1,b:0,delta:-1}`
- `failure.no_verification = {a:0,b:1,delta:1}`
- `failure.step_repetition = {a:0,b:1,delta:1}`
- `primary_failure = "no_verification"`

**findings**：

- 联合标签集按 `FAILURE_PRIORITY` 排序输出，`delta` 为 B−A，与契约 §4 一致。
- 两个 +1 并列时 `primary_failure` 取实现顺序靠前者 `no_verification`，与「并列时按实现顺序记录」的判据相符。
- `compare.md` 同步给出 Failure 表与 `- primary:` 行，人读路径可回答「差异来自哪类失败」。
- 局限：两侧 `digest`/`commit` 相同（B 是 A 的副本），本场只覆盖 compare 的失败归因算术与主因选择，不覆盖跨 run 的可比性校验。

## 场 3 — 未校准 judge（PASS）

**执行**：`uv run python .../scene3/e1_scene3_judge_fields.py`（退出码 0）。

**读数**（`scene3/output.json`）：

| 入参 | tags | reason | 契约第 2 节 |
|---|---|---|---|
| `None` | `null` | `未校准（无校准产物）` | 一致 |
| `(0.5, 60)` | `null` | `未校准（κ=0.5 < 0.7）` | 一致 |
| `(0.8, 40)` | `null` | `未校准（人标样本 N<50）` | 一致 |
| `(0.8, 60)` | `null` | `已校准但 judge 默认关闭` | 一致 |

真实失败报告（A）字段：`judge_failure_tags=null`，`judge_reason="未校准（无校准产物）"`，`failure_tags=["premature_termination"]`，三字段齐备且可读。

**findings**：

- 四种 reason 与契约逐字一致；`samples` 门槛先于 κ 判定（`(0.8,40)` 报样本不足而非 κ），与契约列出的分支顺序一致。
- `judge_fields` 对达标输入仍返回 `null` 并写「已校准但 judge 默认关闭」，不会被误当结论。

## 结论

三场判据全部满足，判决 **PASS**。证据清单见 `docs/verification/e1-failure-attribution-uat-evidence/README.md`。
