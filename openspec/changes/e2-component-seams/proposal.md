# E2 组件接缝（首批：三个策略组件 + 清单记录）

## Why

M 轨核心、E1 基线都已就位，但策略仍写死在 `turn_loop.py` 的过程代码里：上下文装配（`fold` + `budget_reading`）、压缩触发与遮蔽范围（`_compact_if_over_line`）、provider 失败重试（`_recover_overflowed_request`）都无法在会话之间替换。R3（模块级 harness 进化）与服务化分支要的「换一个组件、A/B、归因、回滚」缺少可寻址的接缝；E2 是它们的前置。

## 一手调研（DSH，`841f76d3c51966375ebed9b25512ebce4ac02079`）

- `packages/core/README.md`：`core` 只拥有可替换的主干（session / system-prompt / tools / agent / agent-loop），可运行的组合放在 `packages/bundle`，两者分开。
- `.agents/notes/implemented/architecture/2026-06-13-capability-seams.md`：一个接缝由 **Service Definition / Service Provider / Consumer** 三角色组成；角色只在独立演进时才拆包，**不预先拆**。
- `packages/context/README.md`：context 是一组可挂载插件，默认只挂 `agent-instructions`；注入的指令作为 user-role 内容进入会话历史，可持久化、可 replay、可压缩。
- `packages/compaction/README.md`：压缩是「共享契约 + 多个 provider」的家族（basic / tool-result-pruner / image-offload），契约与实现分离。

**对齐结论**：`aligned` 于「契约与实现分离、组合与会话级选择」；**simplified** 掉 Cordis 的服务图 / fiber / HMR / 插件市场（ADR-0035 的既定窄化）。代价：没有运行中热插拔与远程组件，换组件只发生在会话边界。

## What Changes

- 新增 `src/mini_harness/components.py`：
  - `ComponentInfo{id, version, config_hash}` 与 `SessionComponents`（`provider` / `approval` / `context` / `compaction` / `failure` 的清单 + 策略对象）。
  - 默认实现 `DEFAULT_CONTEXT_POLICY` / `DEFAULT_COMPACTION_POLICY` / `DEFAULT_FAILURE_POLICY`，行为与现状逐点一致。
- `SessionEnv` 增加必填 `components`（由各入口在组合之后传入，不依赖 `settings` 的默认值）；轮循环改为经 `env.components` 调用，不再直接写死 `fold` / `_shadowed_range` / overflow 判定。
- `session/start.payload.components` 记录 `[{id, version, config_hash}]`；不写路径、不写密钥。
- `Prepared` 带上组合；CLI / host / 子会话把同一组合传进 `SessionEnv`（子会话继承父会话组合）。
- 新增 ADR-0051：组件组合是会话级的，不是 HMR。

## Impact

- 代码：`src/mini_harness/components.py`（新）、`loop/turn_loop.py`、`session/assembly.py`、`cli/main.py`、`session/host.py`、`tools/subagent.py`。
- 规格：`session` delta（新增组件清单与接缝调用要求）；`config-layering` 不动（本轮不做文件发现与 overrides）。
- 测试：三个策略各一个 fake 替换判据 + `session/start` 清单判据 + 同进程两套组件判据；都在 seam ① 与 ④。
- 文档：`docs/adr/0051-session-scoped-component-composition.md`；E2 接缝说明补「本轮范围」。

## Non-goals（本轮明确不做）

- 不做 HMR、文件 watch、运行中会话内替换。
- 不做插件市场、远程加载、依赖求解、签名/供应链。
- 不做多租户 / 多 worker / 多用户隔离。
- 不做通用 DI 容器或事件总线；组件之间只经显式接口组合。
- 不改 A–F 不变量、日志事件词表、停止理由、围栏与 CAS 语义。
- 不抽 `MemoryStore` / `SkillCatalog` / `SubagentPolicy` / `Verifier` / `ToolPolicy` / `CommandRunner`，也不做 RSI 实验。
- 不做组件目录发现与 CLI overrides（`$MINIHNS_HOME/components`、`--component` 均 deferred）。

## 人裁决（阶段六问，2026-12-03）

1. **非目标**：按 E2 文档边界（不做 HMR / 插件市场 / 多租户 / DI 容器 / RSI 实验）。
2. **最易「做完但不对」的判据**：**伪替换**——「换 fake 组件不改 `turn_loop.py`」实际靠改默认构造或猴子补丁也能过。对策：fake 必须从 `SessionEnv.components` 注入，判据断言模型请求 / 日志的**可观察差异**，并检查 `turn_loop.py` 的 diff 不含 fake 分支。
3. **一手调研**：先核对 DSH 组合根一手实现（已在上节列出）；A–F 不动，只新增 `session/start.payload.components`。
4. **预授权简化与范围上限**：首批只抽 `ContextPolicy` / `CompactionPolicy` / `FailurePolicy`，并为 `Provider` / `ApprovalGate` 记录清单；≤6 个实现切片，遇到设计分叉就停。
