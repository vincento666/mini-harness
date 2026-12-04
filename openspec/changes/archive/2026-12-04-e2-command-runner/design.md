# Design: E2 组件接缝 — CommandRunner

## 1. 形状（数据与接口）

```python
# src/mini_harness/tools/command_runner.py
class CommandRunner(Protocol):
    @property
    def info(self) -> ComponentInfo: ...
    platform: str
    async def run(self, command: str, *, cwd: Path, timeout_seconds: int) -> CommandResult: ...

class _SubprocessRunner:
    platform: str
    @property
    def info(self) -> ComponentInfo:
        # 惰性导入，避免与 components.py 的模块级循环导入
        from mini_harness.components import COMPONENT_VERSION, ComponentInfo, config_hash
        return ComponentInfo(f"runner/{self.platform}", COMPONENT_VERSION, config_hash({}))

class Win32CommandRunner(_SubprocessRunner):  platform = "win32"
class PosixCommandRunner(_SubprocessRunner):  platform = "posix"
def default_command_runner() -> CommandRunner: ...  # 现状不变
```

```python
# src/mini_harness/components.py
@dataclass(frozen=True)
class SessionComponents:
    provider: ComponentInfo
    approval: ComponentInfo
    tool: ToolPolicy
    context: ContextPolicy
    compaction: CompactionPolicy
    failure: FailurePolicy
    memory: MemoryStore
    skill: SkillCatalog
    subagent: SubagentPolicy
    runner: CommandRunner          # 新增末项

    def payload(self) -> list[dict[str, str]]:
        # 前 9 项顺序不变；runner 追加在最后
        ...
```

- `CommandRunner` 是已在 `tools/command_runner.py` 定义的 Protocol；本轮只给它补 `info`，与其它行为组件（`ToolPolicy` / `MemoryStore` / `SkillCatalog` / `SubagentPolicy`）同形。
- `info` 的 `id` 只表达平台 adapter（`runner/posix` / `runner/win32`），不含路径、可执行文件或密钥；`version` = `COMPONENT_VERSION`，`config_hash({})`。
- **循环导入的取舍**：`components.py` 在模块级 import `command_runner`（为了 `DEFAULT_COMPONENTS` / `compose_components` 能构造默认 adapter）；`command_runner` 只在 `TYPE_CHECKING` 与 `info` 属性内部取 `components`，避免模块级互相 import。代价是 `info` 里有一次惰性 import（只读常量），运行期无热路径开销。
- 无会话直接派发的测试注入 `runner` 仍是 `CommandRunner` 的结构子类型；测试 double 不必实现 `info`（`mypy --strict` 只跑 `src`，且它们不进组件）。

## 2. 机制（谁在何时做什么）

- **组合**：`session/assembly.py` 的 `compose_components(...)` 在会话开始时构造 `SessionComponents`，`runner=default_command_runner()`。`DEFAULT_COMPONENTS` 同样填默认 adapter。`replace` / `bind_tool` / `with_approval` / 子会话的 `replace` 都保留该字段。
- **执行**：`run_bash(args, context, runner=None)` 解析执行器：
  ```python
  def _resolve(context, injected):
      session = context.session
      if session is not None:
          return session.components.runner      # 真实会话：唯一来源
      return injected or default_command_runner()  # 仅测试辅助的直接派发
  ```
  - 真实会话（`context.session is not None`）**忽略** `bash_tool_definitions(runner=...)` 的注入，只认组件。这与 `skill` 工具「无会话上下文才回落装配期快照」的规格例外同形。
  - 无会话上下文（`dispatch_call` 等测试辅助）才用注入或平台默认。
- **子会话**：`DefaultSubagentPolicy.spawn` 用 `replace(parent.components, ...)` 派生 `child_components`，`runner` 随父组件继承；子会话的 `bash` 因此用同一个执行器。
- **不可用**：`run` 抛 `SandboxUnavailable` 时，派发层维持现状塌成 `DENIED_BY_FENCE` / `SANDBOX_UNAVAILABLE`，CLI 退出码 3，**不回退**到未受限执行（沿用 `tool-pipeline` 既有要求）。
- **记录**：`session/start.payload.components` 追加末项 `runner`。

## 3. 语义（默认值、边界、错误）

- **默认路径逐点不变**：默认组合的 `runner` 就是现在的 `default_command_runner()` 返回值；同一命令的输出、退出码、超时、spill、`TOOL_TIMEOUT`、取消收树行为都不变。
- **平台选择**：仍按 `sys.platform` 在组合期选一次（`win32` → `Win32CommandRunner`，其余 → `PosixCommandRunner`）；不再在工具层每次调用重选。POSIX 的 `# pragma: no cover` 分支保持。
- **清单顺序**：`provider / approval / tool / context / compaction / failure / memory / skill / subagent / runner`，前 9 项与 `version` / `config_hash` 不变，总数 10。
- **注入优先级**：有会话 → 组件；无会话 → 注入 > 平台默认。有会话时注入参数静默不生效（不是错误，因为生产装配从不注入）。
- **`info` 稳定**：同一平台两次构造相等；`config_hash` 只哈希空配置，与 `helper_dir` / 路径无关。
- **`DEFAULT_COMPONENTS` 的 runner** 必须是真实默认 adapter（不是空实现），否则使用 `DEFAULT_TEST_COMPONENTS` 跑 `bash` 的既有测试会全红。
- **不引入新结果词 / 新异常**：`SandboxUnavailable` 与退出码 3 不变。
- **`mypy` 边界**：`SessionComponents.runner: CommandRunner` 要求 `_SubprocessRunner` 有 `info`；测试 double 未实现 `info` 不进 `src` 类型检查范围。

## 4. 与 DSH 的对应

| DSH（二手汇编锚点） | mini 本 change |
|---|---|
| 服务键 `subprocess` / `shell`（`DSH逆向分析报告.md:455-461`） | 单一 `SessionComponents.runner` 组件 |
| 存档 `2026-07-26-subprocess-seam`（`:490`） | `CommandRunner` 早已是缝；本轮把它接进会话组合 |
| `dsh-sandbox-local` 平台 runner + `dsh-bash-sandbox` 包装（`:628-648`） | `Win32` / `Posix` adapter 进组件；受限 adapter 属 M15b |
| 探针失败 ⇒ `SANDBOX_UNAVAILABLE`（`:607`） | 沿用 `SandboxUnavailable` → `SANDBOX_UNAVAILABLE` / 退出码 3 |

以上只作**形状**参照；mini 不做 DSH 的 OS 级隔离与 sandboxPolicy profile。锚点来自本仓库二手汇编，未重新抓取 DSH 上游 commit——复核须标注这一点，不得写成「DSH 复刻」。

## 5. 风险与对策

- **伪抽离**：`run_bash` 仍先 `default_command_runner()`、组件字段形同虚设。对策：判据「有会话时注入 fake 组件 runner，`bash` 实际调用它」+「有会话时注入参数不生效」。
- **默认路径漂移**：adapter 选择时机从「每次调用」改为「组合期一次」；同一进程内 `sys.platform` 不变，因此无可观察差异。既有 bash / 进程收容 / CLI 退出码 3 测试是硬判据。
- **清单顺序破坏**：把 runner 插在中间会改动前 9 项的位置；本轮只追加末项。
- **`DEFAULT_COMPONENTS` 漏填**：会导致默认测试组合的 `bash` 走错/空执行器；判据覆盖默认组合。
- **循环导入**：见 §1 惰性 import 取舍；import 顺序测试（现有 import graph）应仍绿。
- **测试注入点迁移**：`test_cli_runner_unavailable.py` 改为打桩组合期组件，保证它测的仍是「真实会话只经组件」。
