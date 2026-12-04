# E2 组件接缝：CommandRunner（命令执行缝提升为会话组件）

## Why

E2 首批组件的运行时部分只剩 `CommandRunner` 未接进会话组合（`docs/reference/e2-component-seams.md` §4 / §10）。现状：`bash` 的 `run_bash` 在 `runner or default_command_runner()` 处**按调用时的进程平台临时取**执行器（`src/mini_harness/tools/bash_tools.py:80`），会话装配（`config/assembly.py`、`session/assembly.py`）从不选择也不记录它。后果：

1. **不可寻址**：`session/start.payload.components` 只记 9 个组件，看不出这次会话实际用的是哪个命令执行器（posix / win32，未来还有 M15b 的受限 adapter）。
2. **不可替换**：R3 要按会话比较两套执行器（例如受限 adapter 与基线），只能改源码或打桩 `default_command_runner`，不能像 `ToolPolicy` / `MemoryStore` 那样在组合期换。
3. **两处判断同一件事**：`default_command_runner()` 读 `sys.platform`，而平台事实已经通过 `platform_facts()` 记进 `session/start`；执行器选择散落在工具层，不与组件清单同源。

本 change 把已经存在的 `CommandRunner` 缝（M10 已实现）提升为会话组件：组合期选一次、记一次，运行期 `bash` 只经组件取执行器。**不新增执行能力**，只产生可替换性与可复现。

## 一手调研（DSH）

- DSH 官方仓库 `deepseek-ai/deepseek-harness`：运行期是 Cordis「everything is a plugin」，服务键里含 `subprocess` / `shell` / `shellEnv` / `sandbox` / `sandboxPolicy`（本仓库二手汇编 `docs/dsh-reference/DSH逆向分析报告.md:446-464` 的 91 个服务键清单）。其架构存档里另有一份 `2026-07-26-subprocess-seam`（同文件 `:490`），说明「子进程是独立 seam」在 DSH 里是既定设计，不是本仓库发明。
- DSH 的沙箱是**两层**：`dsh-sandbox-local` 提供平台 runner（macOS Seatbelt、Linux bwrap→Landlock、Windows 受限令牌 + ACL），`dsh-bash-sandbox` / `dsh-pwsh-sandbox` 是按工具分别挂载的包装层，平台间用 `disabled:` 严格互斥（`docs/dsh-reference/DSH逆向分析报告.md:628-648`）。探针失败 ⇒ `SANDBOX_UNAVAILABLE`（同文件 `:607`）。
- 引用状态：以上为**二手汇编锚点**；本轮没有重新抓取 DSH 上游 commit 与源码文件路径，对齐复核须标出这一点。`subprocess` 服务键与「平台 runner + sandbox policy 分层」是可引的形状事实；本 change **只借形状**（命令执行是一个可注入、平台相关的缝），不借 DSH 的 OS 级隔离实现——那属 M15b，mini 现在没有。

**对齐结论**：**行为 aligned**——外部命令经平台 adapter 执行、不可用即 `SANDBOX_UNAVAILABLE` 且不回退。**结构 simplified**——DSH 用多个服务键（`subprocess` / `shell` / `sandbox` / `sandboxPolicy`）分工，mini 收敛为单一 `CommandRunner` 组件，sandbox 策略留在围栏（`fences.py`）与 M15b，不进本组件；代价是组件只表示「怎么起进程」，不携带隔离档位。**deferred**：OS 级写拒绝 / 受限 adapter（M15b）、`shellEnv` 注入、PTY / 长驻终端、沙箱策略 profile——都不在本轮。

### 与 `e2-component-seams.md` §4「抽什么」的对照

| §4 `CommandRunner` 行 | 本轮 |
|---|---|
| win32 / posix adapter | aligned（已存在，补 `info` 与组件化） |
| OS sandbox adapter | deferred（M15b / M15a 受限 adapter；本组件只留 shape） |

## What Changes

- `src/mini_harness/tools/command_runner.py`：
  - `CommandRunner` Protocol 增加 `info: ComponentInfo` 属性；`_SubprocessRunner` 实现 `info`，id 为 `runner/<platform>`（`runner/posix` / `runner/win32`），`version` / `config_hash` 沿用 `ComponentInfo`。为避开与 `components.py` 的循环导入，`info` 在属性内部惰性取 `ComponentInfo` / `COMPONENT_VERSION` / `config_hash`。
  - 两个 adapter、`default_command_runner()`、进程收容行为**零变化**。
- `src/mini_harness/components.py`：
  - `SessionComponents` 增加末项 `runner: CommandRunner`；`payload()` 由 9 条增至 10 条，前 9 项顺序与内容不变。
  - `DEFAULT_COMPONENTS.runner = default_command_runner()`；`compose_components(...)` 同样填入 `default_command_runner()`。`replace` / `bind_tool` / `with_approval` 天然保留它。
- `src/mini_harness/tools/bash_tools.py`：
  - `run_bash` 解析执行器的优先级：**有会话上下文 → `context.session.components.runner`（唯一来源）**；无会话上下文（仅测试辅助的直接派发）→ 注入的 `runner` 或 `default_command_runner()`。`bash_tool_definitions(runner=...)` 的注入参数保留，只在无会话时生效。
- 测试：
  - `tests/test_command_runner.py`（或并入既有 bash 测试）：`info` 三键稳定、id 随平台、默认路径逐点不变。
  - `tests/test_components.py` / `tests/test_session_assembly.py`：默认清单 10 条、末项 `runner/posix`（按平台）、`session/start.payload.components` 含 runner。
  - 组合期注入 fake `CommandRunner`（带 `info`）后，`bash` 经它执行；默认组合仍用平台 adapter。
  - `tests/test_cli_runner_unavailable.py` 的注入点从「打桩 `build_registry` 注入 runner」改为「打桩组合期组件」，保证「真实会话只经组件」这条判据被测到。
- 文档：`docs/reference/e2-component-seams.md` §4 / §5.2 / §10 补本轮后续；`docs/CURRENT.md`（归档时）。

## Impact

- 代码：`tools/command_runner.py`、`components.py`、`tools/bash_tools.py`；测试与 `tests/test_cli_runner_unavailable.py`。
- 规格：`session` delta（组件清单 9 → 10、新增 runner 场景）；`tool-pipeline` delta（`bash` 只经组件取执行器）。
- 兼容：默认路径的模型请求、工具面、命令输出、退出码、停止理由、事件序列逐点不变；唯一可观察新增是 `session/start.payload.components` 多一条 `runner`。
- 主规格既有场景里「清单总数为 9」的表述由本 change 的 delta 改写为 10。

## Non-goals（本轮明确不做）

- 不做 OS 级隔离 / 受限 adapter（Landlock / Seatbelt / Windows ACL）；不引入 `sandboxPolicy` profile。那是 M15b；本组件只表示「怎么起进程」。
- 不做 `shellEnv` 注入、PTY / 长驻终端 / 交互 shell；`bash` 仍是「一条命令、一次结果」（ADR-0009）。
- 不改 `fences.py` 的沙箱档位（read-only / workspace-write / danger-full-access）与 approval 语义。
- 不改 `CommandResult`、`SandboxUnavailable`、进程收容（`process_containment.py`）与退出码 3 的映射。
- 不做组件目录发现、CLI `--component` / overrides、运行中替换、HMR。
- 不改既有 9 项组件的顺序、id 或语义；不把 `Verifier` 拉回 `SessionComponents`。

## Deferred 与触发条件

- **OS 级受限 adapter（M15b）**：触发——无人值守评测需要 OS 级写拒绝 / 网络隔离，而围栏的两轴 `workspace-write` 不够；届时新增一个 `CommandRunner` 实现并让它进组件组合，`bash` 无需改。
- **`shellEnv` / 环境变量注入**：触发——出现必须控制子进程环境（而非继承父环境）的真实任务；届时定义 `CommandRunner` 的环境契约，不顺手加不可配置常量。
- **PTY / 长驻终端**：触发——出现需要交互式会话或流式终端的壳场景；届时应加新工具与新组件字段，而非把 `bash` 改成流式。
- **组件目录发现 / CLI overrides / 运行中替换**：触发——出现第二个 `CommandRunner` 实现且需按会话或 CLI 选择；届时按 ADR-0051 与组件目录设计接入。
- **`default_command_runner()` 的运行时平台快照**：触发——同一进程需要在运行期切换平台口径（现在只按 `sys.platform` 在组合期定一次）。当前不需要。

## 人裁决（阶段六问，2026-12-04）

1. **非目标**：只把已存在的 `CommandRunner` 接进会话组合；不加隔离、不加环境注入、不改围栏。
2. **最易「做完但不对」的判据**：**伪抽离**——`run_bash` 仍先调 `default_command_runner()`，组件字段只是记了个身份、没被真正使用。对策：判据要求「有会话上下文时注入 fake 组件 runner，`bash` 实际调用它」；并断言有会话时注入参数不生效。
3. **一手调研**：DSH 有 `subprocess` / `shell` / `sandbox` / `sandboxPolicy` 分层与 `subprocess-seam` 存档；本轮只借「命令执行是可注入缝」的形状，OS 隔离 deferred。引用为二手汇编锚点，复核须标注未重抓上游 commit。
4. **不变量**：A–F 不动；组件只影响「谁执行命令」，不碰日志格式、结果词、停止理由、围栏两轴。
5. **预授权简化**：只加 `SessionComponents.runner`；不做组件目录 / overrides；无会话直接派发保留测试注入例外（与 `skill` 工具同形的规格例外）。
6. **范围上限**：3 个实现切片；出现「需要改 `CommandResult` / `SandboxUnavailable` / 围栏档位」「需要引入 OS 隔离」「需要改无会话派发语义」的设计分叉就停。
