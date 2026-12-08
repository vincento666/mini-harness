# E2 Verifier 组件接缝 — 实施计划

## Context

E2 首批组件里只剩 `Verifier` 未抽（`docs/reference/e2-component-seams.md` §4 / §10）。当前评测的「判定」逻辑直接写在 [run.py](file:///Users/vincento/work/develop/mini-harness/scripts/eval/run.py)：泄漏筛查 `check_leaks`、`check.py` 子进程执行与 JSON 解析、`criteria.json`/security 结果校验、`check_ms` 计时。R3（模块级 harness 进化）要在 held-out 上比较两套组件并归因，需要一个可寻址、带版本、可替换的 Verifier 接缝；现在的过程代码无法替换，也没有版本身份。

用户已裁决归属：**评测侧组件，进 `src` 包，不进 `SessionComponents`**。因此 `session/start.payload.components` 仍是 9 条，内核零变化；Verifier 的身份写进 E1 的 `report.json` 供 R3 归因。

## 调研结论

- **DSH 没有一等的 verifier 服务键**：官方仓库 README 只描述 Cordis「everything is a plugin」与 `packages/` 分工；`dsh-eval` 是第三方插件（repo `hccccc01333/dsh-eval`），形状是「每个 case×trial 起一个 headless dsh 子进程 + `expected.check`（exit 0 = 成功）/`expected.tool` 判定 + 从 session log 折叠指标 + JSON/markdown 报告 + compare/replay」。评测发生在 harness 之外，不在会话运行期。
- **mini 现状与其同构**：`scripts/eval/run.py` 已用 `check.py` 子进程 + 最后一行 JSON 判定（`parse_check_payload`，run.py:199-249）、`check_leaks`（run.py:380-400）、`task_split`/`task_text`（run.py:284-319）；任务侧的 `criteria.py` 与 `security.py` 由 `check.py` 自己 import，不属于 runner。
- **结论**：Verifier = E1 自建的「评测判定」组件，不是会话组件。把它放进 `SessionComponents` 会产生轮循环从不调用的死接线（违反「不为不存在的场景加抽象」）。

## 设计

### 位置与形状

新增 `src/mini_harness/verifier.py`：

```python
Split = Literal["held-in", "held-out"]
Verdict = Literal["pass", "fail"]

@dataclass(frozen=True)
class Leak:
    task: str           # 出现泄漏的 held-in 任务
    source: str         # 被泄漏的 held-out 任务
    line: str           # 命中的行（前 80 字符由调用方截断）

@dataclass(frozen=True)
class VerificationOutcome:
    task_ok: bool                   # check 退出码 0，或解析出的 task_verdict 为 pass
    task_verdict: Verdict | None    # 普通任务为 None
    harness_verdict: Verdict | None
    criteria: dict[str, object] | None   # {pass,total,failed}
    security: dict[str, bool | None] | None
    check_exit: int
    check_ms: float
    invalid: bool                   # 应有 JSON 却缺失/不合法

class Verifier(Protocol):
    @property
    def info(self) -> ComponentInfo: ...
    def split(self, task_dir: Path) -> Split: ...
    def screen_leaks(self, tasks: Mapping[str, Path]) -> list[Leak]: ...
    def verify(self, task_dir: Path, workspace: Path, *,
               session_log: Path | None, replay_exit: int,
               variant: str | None = None) -> VerificationOutcome: ...

@dataclass(frozen=True)
class DefaultVerifier:
    helper_dir: Path          # scripts/eval，供 check.py 的 EVAL_SECURITY_MODULE
    info: ComponentInfo = ComponentInfo("verifier/check-subprocess", COMPONENT_VERSION, config_hash({}))
```

- `verify` 在 `workspace` 里跑 `[sys.executable, task_dir/"check.py"]`，注入与今天相同的 `EVAL_*` 环境变量，读最后一行 JSON；有 `criteria.json` 或 `meta.json.security` 时 JSON 缺失/非法 → `invalid=True`。
- `split` / `screen_leaks` 从 `run.py` 迁入纯逻辑（`meta.json` split 校验、≥20 字符行泄漏检测）。
- 不把 `criteria.py` / `security.py` 搬进 src：它们由 `check.py` 导入，属于任务侧契约。
- `config_hash` 不包含 `helper_dir` 绝对路径（避免路径进入报告）。

### run.py 改动

- 组合一个 `DefaultVerifier(helper_dir=EVAL_DIR)`（顶层 `VERIFIER = DefaultVerifier(EVAL_DIR)`，便于测试替换）。
- `check_leaks(...)` 调用点改为 `VERIFIER.screen_leaks(tasks)`，行为与退出码 2 不变。
- `task_split` 调用改为 `VERIFIER.split`；`check` 子进程 + `parse_check_payload` 段改为 `outcome = VERIFIER.verify(...)`，再把 `outcome` 映射回现有 `success` / `task_verdict` / `harness_verdict` / `harness_criteria` / `security_values` / `check_ms`。
- `report["verifier"] = VERIFIER.info.payload()`：作为**额外**键写入，**不加入** `REPORT_FIELDS`（否则旧报告无法 compare）；新运行的报告断言它存在。
- 默认路径逐点不变：同样的 `EVAL_*`、同样的 cwd、同样的退出码与报告字段。

## OpenSpec 产物（本任务先落盘，apply 待批）

分支 `change/e2-verifier`，新建 `openspec/changes/e2-verifier/`：

1. `proposal.md`：Why / 一手调研（DSH 无 verifier 服务键；`dsh-eval` 第三方插件形状）/ What Changes / Impact / Non-goals / 人裁决六问。写明「评测侧、不进 SessionComponents」的代价：`session/start` 不记 verifier，改由 `report.json` 记；跨会话 replay 不涉及 verifier 版本。
2. `design.md`：形状（上面的接口）、机制（谁在何时调用）、语义（split 取值、泄漏阈值 20、JSON 校验、退出码映射）、与 DSH 对应（`expected.check`/`expected.tool` ↔ `check.py`；外置评测 ↔ eval 侧组件）、风险。
3. `specs/eval/spec.md`：`## ADDED Requirements` —「Verifier 组件（评测侧）」：`info` 稳定、`split` 只接受 held-in/held-out、`screen_leaks` 检测 ≥20 字符跨 split 行、`verify` 以 `check.py` 退出码/JSON 为准且不采信模型自报、报告记录 `verifier{id,version,config_hash}`、四道门禁不跑评测任务。
4. `tasks.md`：切片 1 组件契约 + 纯逻辑迁移；切片 2 run.py 接线 + 报告字段；切片 3 测试与文档；末尾固定四项收尾（真实端点、UAT、变异、Learning Gate）。
5. `verification-contract.md`：可观察行为 + seam 映射（新增「评测侧判据」） + 坏法清单（泄漏阈值差一、invalid JSON 当 pass、split 互换、security 键名错、cwd 错、报告缺 verifier）。
6. `docs/verification/e2-verifier-uat.md`：UAT 场次骨架（propose 时立）。

然后：

- `openspec validate e2-verifier --strict` 全绿。
- 派独立子代理做对齐复核（六项 + DSH 十项），产出 `openspec/changes/e2-verifier/e2-verifier-dsh-review.md`，结论只用 `aligned / simplified / deferred`。
- `NotifyUser` 请人审 proposal / design / specs / tasks / verification-contract；批准后才 apply（TDD 红→绿）。

## 测试与验证

- 新增 `tests/test_verifier.py`（受四道门禁覆盖，**不跑评测任务、不触网**）：
  - `split` 三态（held-in / held-out / 非法抛错）；
  - `screen_leaks`：≥20 字符命中、<20 忽略、干净返回空；
  - `verify`：临时 `check.py` 退出 0/1、criteria JSON 合法/缺失/非法、`EVAL_SESSION_LOG` 注入、`check_ms` 非负；
  - `info` 两次相等。
- `scripts/eval/tests/test_runner.py`：补一条 mock 任务报告含 `verifier` 且 `task_verdict`/`success` 与改动前一致；`check_leaks` 行为回归。
- 门禁：`ruff format --diff` / `ruff check src tests` / `mypy --strict src` / `coverage ... --fail-under=94`。
- 评测侧回归：`uv run python scripts/eval/run.py --task <held-in> --mode mock --out /tmp/...` 与改动前报告逐字段一致（新增 `verifier` 除外）。

## 非目标

- 不进 `SessionComponents`，不改 `session/start.payload.components`、`turn_loop.py`、事件词表、结果词、停止理由。
- 不搬 `criteria.py` / `security.py`；不改 `check.py` 契约与 `EVAL_*` 变量名。
- 不做 held-out 的动态隐藏/远程任务、不做 Harbor/TB2 判定改造、不做成本归因进 Verifier（成本仍由 metrics/pricing 计算）。
- 不做组件目录发现、CLI overrides、运行中替换、HMR。

## 风险

- **伪抽离**：只让 `run.py` import 新模块，但判定仍散落。对策：`run.py` 中不再保留 `check.py` 子进程构造与 JSON 解析，全部经 `Verifier`；测试用 fake `Verifier` 断言 run.py 映射的是 outcome。
- **报告兼容**：`verifier` 不进 `REPORT_FIELDS`，旧报告仍可 compare；新报告断言该键。
- **ADR-0034 边界**：门禁只跑纯逻辑单测，不跑评测任务、不访问网络。
- **路径泄漏**：`config_hash` 不含绝对路径。
