# Tasks: E2 组件接缝 — CommandRunner

## 1. 组件契约（切片 1）

- [x] 1.1 `tools/command_runner.py`：`CommandRunner` Protocol 增加 `info`；`_SubprocessRunner.info` 返回 `ComponentInfo(f"runner/{platform}", COMPONENT_VERSION, config_hash({}))`（惰性导入避免循环）
- [x] 1.2 `tests/test_command_runner.py`：`info` 三键齐全、同平台两次构造相等、id 随 `platform`；`default_command_runner()` 仍按 `sys.platform` 选 adapter

## 2. 会话组合与 bash 接线（切片 2）

- [x] 2.1 `components.py`：`SessionComponents` 追加末项 `runner`；`payload()` 前 9 项顺序不变、总数 10；`DEFAULT_COMPONENTS` 与 `compose_components` 填 `default_command_runner()`
- [x] 2.2 `tools/bash_tools.py`：有会话上下文 → `context.session.components.runner`；无会话 → 注入的 `runner` 或 `default_command_runner()`；`bash_tool_definitions(runner=...)` 保留为无会话测试注入
- [x] 2.3 `tests/test_components.py`、`tests/test_session_assembly.py`：默认清单 10 条、末项 `runner/<platform>`、`session/start.payload.components` 含 runner；既有 9 项断言改为 10
- [x] 2.4 fake `CommandRunner`（带 `info`）注入组件后 `bash` 经它执行；有会话时注入参数不生效；默认组合仍由平台 adapter 执行且输出不变
- [x] 2.5 `tests/test_cli_runner_unavailable.py`：注入点从打桩 `build_registry` 改为打桩组合期组件（fake 带 `info`），仍断言真实子进程退出码 3 与 `SANDBOX_UNAVAILABLE`

## 3. 规格与文档（切片 3）

- [x] 3.1 `docs/reference/e2-component-seams.md`：§4 `CommandRunner` 行标「OS sandbox adapter deferred」；§5.2 明确 `runner` 已进 `SessionComponents`（`verifier` 仍在外）；§10 补 2026-12-04 后续
- [x] 3.2 `docs/CURRENT.md` 状态与开放缺口（归档时）

## 4. 收尾

- [x] 4.1 真实端点验收：一条 `bash` 真实命令核对 `session/start.payload.components` 含 `runner`、执行结果与改动前一致
- [x] 4.2 UAT 验收（独立代理跑与独立判决，非实现者；场次手册 `docs/verification/e2-command-runner-uat.md`）
- [x] 4.3 变异测试一轮（记录 `docs/verification/e2-command-runner-mutation.md`）
- [x] 4.4 Learning Gate：**`NO-PROMOTION`**。候选信号「伪抽离的两种形态（双来源 / 抽了不用）都要判据」与 L-134（接缝判据要钉注入点）、L-074 同族；收件箱远超 15 条，按纪律先消化再收，本次不新增。
