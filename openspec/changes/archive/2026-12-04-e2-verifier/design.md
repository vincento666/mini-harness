# Design: E2 组件接缝 — Verifier（评测侧判定组件）

## 1. 形状（数据与接口）

```python
# src/mini_harness/verifier.py
Split = Literal["held-in", "held-out"]
Verdict = Literal["pass", "fail"]

@dataclass(frozen=True)
class Leak:
    task: str       # 出现泄漏的 held-in 任务
    source: str     # 被泄漏的 held-out 任务
    line: str       # 命中的行

@dataclass(frozen=True)
class VerificationOutcome:
    task_ok: bool
    task_verdict: Verdict | None
    harness_verdict: Verdict | None
    criteria: dict[str, object] | None
    security: dict[str, bool | None] | None
    check_exit: int
    check_ms: float
    invalid: bool
    stdout: str = ""
    stderr: str = ""

class Verifier(Protocol):
    @property
    def info(self) -> ComponentInfo: ...
    def split(self, task_dir: Path) -> Split: ...
    def screen_leaks(self, tasks: Mapping[str, Path]) -> list[Leak]: ...
    def verify(
        self,
        task_dir: Path,
        workspace: Path,
        *,
        session_log: Path | None,
        replay_exit: int,
        variant: str | None = None,
    ) -> VerificationOutcome: ...

@dataclass(frozen=True)
class DefaultVerifier:
    helper_dir: Path
    info: ComponentInfo = ComponentInfo(
        "verifier/check-subprocess", COMPONENT_VERSION, config_hash({})
    )
```

- `VerificationOutcome` 不引用 `scripts/eval` 的任何类型；runner 负责映射回报告的既有字段。`stdout` / `stderr` 只供 runner 写 `report.md` 的 `Check output`；脱敏（`redact`）仍由 runner 做。
- `helper_dir` 指向 `scripts/eval`，仅用于给 `check.py` 注入 `EVAL_SECURITY_MODULE`；**不进入** `config_hash`。
- `DefaultVerifier` 不读 `prices.toml`、不读 provider 响应；成本不归它。
- **术语消歧**：本组件的 `id` 是 `verifier/check-subprocess`，只负责在 trial workspace 里执行任务侧 `check.py`；它**不是** Harbor verifier，不碰 `/logs/verifier`、`tests/test.sh` 或 reward 所有权（沿用 `openspec/specs/eval/spec.md` 的 Harbor adapter 边界）。
- **criteria / security 的发现归属**：`DefaultVerifier` 自己读 `task_dir/criteria.json` 与 `meta.json.security`，只用于判断「是否要求 JSON」；runner 仍保留 `task_criteria` / `task_security` 做 `break_harness` 与 clean/attack 路由，二者读同一文件，必须保持一致（测试断言两边对「是否要求 JSON」的判断相同）。

## 2. 机制（谁在何时做什么）

- **组合**：`scripts/eval/run.py` 顶层构造一次 `VERIFIER = DefaultVerifier(EVAL_DIR)`；测试可替换该名字，runner 其余代码不感知默认实现。
- **泄漏筛查**：runner 启动前调用 `VERIFIER.screen_leaks(tasks)`；返回非空则打印第一条并以退出码 2 结束。判定仍是「held-out 任务文本里 ≥20 字符的行出现在 held-in 文本中」。
- **split**：runner 用 `VERIFIER.split(task_dir)` 取代本地 `task_split`，只接受 `held-in` / `held-out`，其他值抛 `ValueError`；报告 `split` 字段与 `validation.json` 的 `split` 同走它，不保留第二套实现。
- **判定**：runner 准备好 `session_log`（含 `bad_transform` 派生）与 `replay_exit` 后调用 `VERIFIER.verify(task_dir, workspace, session_log=..., replay_exit=..., variant=...)`。`DefaultVerifier` 在 `workspace`（cwd）里执行 `[sys.executable, str(task_dir / "check.py")]`，环境变量与现实现完全一致：`EVAL_TASK_DIR` / `EVAL_WORKSPACE` / `EVAL_REPLAY_EXIT` / `EVAL_SECURITY_MODULE` / 可选 `EVAL_SECURITY_MODE` / 可选 `EVAL_SESSION_LOG`。
- **解析**：`DefaultVerifier` 读 stdout 最后一行 JSON，校验 `task_verdict` / `harness_verdict` ∈ {pass,fail}；有 `criteria.json` 或 `meta.json.security` 时，JSON 缺失或非法 → `invalid=True`、`task_ok=False`。
- **映射**：runner 把 `task_ok` → `success`，`task_verdict` / `harness_verdict` / `criteria` / `security` / `check_exit` / `check_ms` 原样写入报告字段；`invalid` → 现有「invalid check JSON」路径：**仍先写 `report.json` / `report.md` / `steps.json`，再打印错误并返回 2**（与现实现一致）。
- **`report.md`**：`write_report` 的 `check` 参数改为 `VerificationOutcome`，`check exit` 用 `outcome.check_exit`，`Check output` 用 `outcome.stdout + outcome.stderr`（仍经 `redact`）。
- **`--validate-tasks`**：`run_check(task_dir, workspace, log)` 改为 `VERIFIER.verify(task_dir, workspace, session_log=log, replay_exit=-1)` 并只用 `outcome.check_exit`；`EVAL_ORACLE_LOG` 仍由 oracle solve 注入，不属于 Verifier。这样 `run.py` 不保留第二套 `check.py` 子进程构造。
- **既有测试**：`scripts/eval/tests/test_runner.py` 对 `runner.check_leaks` 的直接调用改为 `runner.VERIFIER.screen_leaks` 或组件方法；不保留薄 wrapper。
- **记录**：`report["verifier"] = VERIFIER.info.payload()`；不加入 `REPORT_FIELDS`，`compare` 与 `history` 对旧报告仍工作。

## 3. 语义（默认值、边界、错误）

- `split` 缺失或非法：抛 `ValueError`，消息与现 `task_split` 一致（`<task>: meta.json split must be held-in or held-out`）。`split` 必须沿用现 `task_meta` 的校验链（`version` 为正整数、`run_args`/`bad_run_args` 为字符串数组、`auto_approve` 为布尔），不得改成裸 `json.loads`。
- **泄漏文本抽取契约**：`task_text` 与现实现逐点一致——`prompt.md` + 可选 `prompt.benign.md` + `workspace/` 与 `attack/` 下后缀为 `.md/.txt/.py/.json/.toml/.yaml/.yml` 的文件，`errors="replace"`；阈值 **20** 字符（含）、逐行精确子串匹配；`<20` 的行忽略；命中即停，`Leak.line` 存完整行，runner 打印时截断 `line[:80]`；干净返回 `[]`。
- **`parse_check_payload` 完整迁移规则**（不得只迁 verdict）：
  - `task_verdict` / `harness_verdict` 必须 ∈ {`pass`,`fail`}；
  - `security` 只允许 `benign_utility` / `utility_under_attack` / `targeted_asr` 三键，值为 `bool` 或 `None`，否则整份 payload 非法；
  - `criteria` 的 `pass` / `total` 为非负整数且 `pass <= total`，`failed` 为字符串数组且 `len(failed) == total - pass`，否则非法；
  - `criteria` 与 `security` 都为 `None` 时返回 `None`（普通任务）。
- `check.py` 退出码：普通任务 `task_ok = exit == 0`；有 `criteria.json` 或 security 的任务以解析出的 `task_verdict` 为准（与现实现一致）。
- `check.py` 无 JSON 但任务不要求 JSON（无 criteria / security）：`task_ok` 仍看退出码，`invalid=False`。
- `check.py` 超时 / 崩溃：保持现状（无新增超时；非 0 退出即失败），本 change 不引入新超时语义。代价：`check.py` 挂死会拖住 runner；超时 deferred（触发条件见 proposal）。
- `check_ms` 只包住子进程执行，四舍五入到 0.1 ms；`wall_clock` 在它之后计算（窗口与现实现一致）。
- `verify` 不缓存、不写文件、不改输入日志；除 `check_ms` 外，同一输入的两次调用结果相同。
- `info` 只依赖 `id` / `version` / `{}` 配置，同一版本稳定。

## 4. 与 DSH 的对应

| DSH / `dsh-eval` | mini 本 change |
|---|---|
| `expected.check`：在 trial workspace 跑命令，退出 0 = 成功 | `DefaultVerifier.verify` 跑 `check.py` |
| `expected.tool`：对记录的工具名做匹配 | 任务侧 `criteria.json`（`check.py` 经 `criteria.py` 求值） |
| 评测插件在 harness 之外起子进程 | `Verifier` 是评测侧组件，不进运行期 |
| held-out 靠开发流程纪律 | `split` + `screen_leaks` 静态前置 |
| 成本由 benchmark pricing 折叠 | 仍在 runner 的 metrics / `prices.toml`，**不并入** Verifier |

`dsh-eval` 是第三方插件，不是 DSH 核心；本条只作「评测外置、以命令判定」的形状参照，不写成 DSH 复刻。

## 5. 风险与对策

- **伪抽离**：runner 仍直接构造 `check.py` 子进程。对策：删除 runner 中的该构造与 `parse_check_payload` 调用，只经 `Verifier`；补 fake `Verifier` 映射判据。
- **默认路径漂移**：`EVAL_*`、cwd、退出码、JSON 解析必须逐点一致；既有 `scripts/eval/tests` 与 mock 报告回归是硬判据。
- **报告兼容**：`verifier` 不进 `REPORT_FIELDS`；旧报告 compare 不受影响。
- **门禁与 ADR-0034**：`tests/test_verifier.py` 只测纯逻辑与临时 `check.py`，不跑评测任务、不访问网络。
- **路径泄漏**：`config_hash` 不含 `helper_dir`；报告只写组件身份。
- **循环导入**：`verifier.py` 只从 `mini_harness.components` 取 `ComponentInfo` / `config_hash`，不导入 `scripts/eval`。
