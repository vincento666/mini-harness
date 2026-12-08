# e2-command-runner 对齐复核

**复核对象**：`openspec/changes/e2-command-runner/{proposal,design,specs/session/spec,specs/tool-pipeline/spec,tasks,verification-contract}.md` 与 `docs/verification/e2-command-runner-uat.md`。
**复核日期**：2026-12-04。
**复核方式**：独立只读子代理核对 proposal / design / spec / tasks / contract ↔ 本仓库一手实现（`components.py`、`tools/command_runner.py`、`tools/bash_tools.py`、`config/assembly.py`、`session/assembly.py`、`tools/subagent.py`、`loop/turn_loop.py`）、被 MODIFIED 的主规格原文、规划口径（`docs/reference/e2-component-seams.md`）、既有测试与同类 change。未修改实现或其它文档。

## 结论摘要

目标单一、形状/机制/语义与判据基本写清；默认路径零变化、payload 9→10、运行期 bash 只认组件、子会话继承、不可用 runner 不失配，五条都与实现和规格一致。文档层无 P0 缺口。唯一需要显式降级的是 **DSH 引用为二手汇编锚点、未重抓上游 commit**——proposal / design 已如实标注，不冒充一手。

**计数**：aligned **14** / simplified **1** / deferred **1**（六项 + DSH 十项合并计）。

## 六项检查

| # | 项 | 结论 | 证据 |
|---|---|---|---|
| ① | 目标单一明确 | aligned | proposal「只把已存在缝接进组合，不新增执行能力」 |
| ② | 形状（数据/接口）写清 | aligned | design §1：`CommandRunner.info`、`SessionComponents.runner`、payload 10 |
| ③ | 机制（谁在何时做什么）写清 | aligned | design §2：组合期选一次、有会话只认组件、无会话例外、子会话继承 |
| ④ | 语义（默认值/边界/错误）写清 | aligned | design §3：默认路径不变、平台组合期一次、注入优先级、退出码 3 |
| ⑤ | 规格↔判据一一对应 | aligned | verification-contract 7 条行为逐条对应 session/tool-pipeline 场景 |
| ⑥ | 非目标与范围上限明确 | aligned | proposal Non-goals + 人裁决第 6 条三个停手分叉 |

## DSH 十项

| # | 项 | 结论 | 说明 |
|---|---|---|---|
| ① | 是否声称 DSH 没有的能力 | aligned | 只复用已有 `CommandRunner`，不新增外部执行能力 |
| ② | 是否把第三方插件说成 DSH 核心 | simplified | 本件不涉及第三方插件；design 只借「命令执行是可注入缝」形状，明确不复刻 OS 隔离 |
| ③ | 术语是否混用 | aligned | 统一 `CommandRunner` / `SessionComponents.runner` / `runner/<platform>`，不搬 DSH 多服务键 |
| ④ | 是否漏关键边界 | aligned | 有会话/无会话、子会话继承、不可用失败路径均覆盖 |
| ⑤ | 简化是否写明代价 | aligned | proposal：多层服务键收敛为单一组件，代价是组件不携带隔离档位 |
| ⑥ | deferred 是否有触发条件 | aligned | proposal 逐项给触发条件（M15b、shellEnv、PTY、组件目录） |
| ⑦ | 引用是否可追溯 | deferred | 仅二手汇编锚点，未带上游 commit；已在 proposal / design 标注，待后续补一手 |
| ⑧ | 是否与既有 ADR 冲突 | aligned | 不改 ADR-0009 的 bash 语义、围栏两轴、结果词；不触碰 ADR-0051 的组合方式 |
| ⑨ | 是否扩大/收窄旧名词外延 | aligned | `CommandRunner` 仍是同一协议；只追加 `info` 与末项 `runner` |
| ⑩ | 先抽空接口再有行为 | aligned | 行为在 M10 已存在；本轮是组件化接入 |

## 七个关键问题的核实

1. **改「有会话只认组件」会破哪些测试**：`tests/test_cli_runner_unavailable.py` 的 subprocess driver 目前打桩 `assembly.build_registry`、把 `Unavailable()` 闭包进 `bash_tool_definitions(runner=...)`；改后真实会话会忽略该注入，必须把注入点迁到组合期组件（tasks 2.5 已写）。其余注入点（`test_bash_tool.py`、`test_vocabulary_reachability.py`）走 `dispatch_call`（`session=None`），仍走无会话例外，不破。
2. **import 是否真循环**：`components.py` 模块级 import `tools.command_runner`；`command_runner.py` 只在 `TYPE_CHECKING` 与 `info` 属性内取 `components`。沿 `tools/__init__ → dispatch → registry → fences` 确认不回到 `components`，无环。惰性 import 必要且正确。
3. **`DEFAULT_COMPONENTS` 填真 adapter**：必须填 `default_command_runner()`；否则 `DEFAULT_TEST_COMPONENTS` 下跑 `bash` 的既有测试全红。与 design §3 一致。
4. **主规格「9 条」表述**：`openspec/specs/session/spec.md` 的 Requirement 正文与「默认组合」场景（前 8 项、总数 9）由本 delta 的 MODIFIED 整段改写覆盖；「配置了 preset」场景同步把末项改为 `runner`。delta 已含。
5. **子会话 replace 是否保留 runner**：`tools/subagent.py` 用 `replace(parent.components, ...)` 派生 `child_components`，`bind_tool` / `with_approval` 也都是 `replace`；frozen dataclass 只替换指定字段，`runner` 随父继承。
6. **伪抽离判据是否够**：够。contract 行为 2/3 要求「注入 fake 组件 runner 后 bash 实际调用它」且「有会话时工具闭包注入不生效、`default_command_runner()` 不被执行」，directly 杀「只记身份不用组件」。
7. **DSH 引用降级表述**：应保持「二手汇编锚点、未重抓上游 commit」或补官方 URL/commit；proposal / design 已按此写，无需改写。

## 必须修改

- **P0**：无文档层 P0。实现侧 P0（`info`、`SessionComponents.runner`、`run_bash` 取组件、子会话保留 runner）已逐条落在 tasks 1.1 / 2.1 / 2.2 与 design。
- **P1**：`tests/test_cli_runner_unavailable.py` 注入点迁移（tasks 2.5）；其余 P1 已覆盖。

## 复核处理（2026-12-04，propose 阶段）

- 六项全 aligned；DSH 第 ② 项 simplified 与第 ⑦ 项 deferred 均为「表述/引用」层面，不改变形状与判据。
- 无 P0 文档缺口需要回填；proposal / design 已把 DSH 引用降级为二手汇编并交代 deferred 触发条件。
- 结论：可进入人审；apply 前先 `openspec validate --strict`（已通过）。
