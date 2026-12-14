# session-model-switch：proposal

> 基线：`docs/prd-web-shell.md` §3.3（composer 模型选择原为「会话级、会话内不可换」）、§4.4（composer）、`docs/roadmap.md` P1.5 之后。**人裁（2026-12-14）：改为「会话内可切换、下一条消息起持续生效」，对齐 Claude Code / TRAE / DSH 的 composer 下拉；本轮同时补宿主端点、内核装配与 composer 模型控件，审批轴留给 V5b。**

## 术语

- **模型选择（selection）**：本次会话接下来每条消息要用的 `provider` / `model` / `base_url` / `api_key_env` / `window` / `reserve`；`provider=mock` 时是 `fixture`。它是**装配输入**，不是日志里的一条独立事实。
- **每轮重建**：每个轮（turn）开跑之前，用当前选择重建 `Provider` 与 `SessionSettings.endpoint/window/reserve`；组件组合（`SessionComponents`）不重建，运行中的轮不被打断。
- **选择真相**：`model/request.payload` 里的 `provider` / `model` / `base_url` / `api_key_env` / `window` / `reserve`。一条请求记录它**实际用了**什么，而不是「打算用什么」。
- **回落**：读没有这些字段的旧 `model/request` 时，按 `session/start.payload` 的 endpoint 解释，不视为损坏、不写盘。

## Why

- **壳没法换模型，是真实使用痛点**：现在模型烘进装配期实例，`Provider.generate()` 不吃 model，`POST /messages` 只收 `content`；换模型只能关会话重建（丢上下文、丢日志连续性）。PRD §3.3 当时以「多模型路由不做」为由禁止会话内换模型，但**切模型**与**自动路由/fallback** 是两件事——人裁（2026-12-14）确认后者仍不做，前者要做。
- **日志现在答不出「这一轮用的哪个模型」**：`model/request` 只有 `{step_id, tools}`，`model/response` 也不带 provider/model；一旦允许切换，A/F 两条不变量（日志唯一真源、全程可观测）就漏了最关键的记账。
- **窗口预算会随模型变化**：`window` 现在是会话设置。切到最大上下文更小的模型后仍按旧窗口压缩，就会在真墙之前或之后才失败。人裁要求 `window` 随模型配置走，压缩与溢出按新窗口判定。
- **规格层面必须先改口径**：`web-shell` 的「工作区与工作区默认值」明写「换模型 = 新会话」，「会话头」的模型组合只读 `session/start`；不改规格就动实现会两轴不一致。

## What Changes

- **宿主新端点（加法，`protocol` 仍 1）**：`POST /sessions/{id}/model`，请求体 `{provider, model?, base_url?, api_key_env?, window?, reserve?, fixture?}`；返回生效后的选择与 `cursor`。运行中的会话 SHALL 接受（下一次请求装配生效），已结束会话 404。校验失败是 `MODEL_UNAVAILABLE`（未知 provider / 非 mock 缺 model 或缺密钥 / 非法 base_url / mock 缺 fixture），**fail-loud、不回落、不重试**。切换 MUST NOT 改变出口代理（`--proxy` 是宿主启动期事实，ADR-0006）。
- **装配层**：从 `assemble` 抽出「按端点三条建 Provider」的单一实现，装配期与切换期共用；`HostSession` 记 `selection`（当前）与 `pending`（下次生效），在 `_begin_turn` 里替换 `env.provider` 与 `env.settings.endpoint/window/reserve`，再起轮。切换在**轮边界**生效，MUST NOT 改动正在跑的轮。
- **日志**：每条 `model/request`（含 `purpose: compaction`）补 `provider` / `model` / `base_url` / `api_key_env` / `window` / `reserve`（mock 另有 `fixture`）；旧记录缺字段时由读取方回落 `session/start`，`fold` / `replay` / 预算结果不变。切换本身**不落独立事件**（ADR-0065）。
- **resume**：`_reassemble_session` 用日志里**最后一条带选择字段的 `model/request`** 覆盖 `session/start` 的 endpoint 与 `window/reserve`，保证跨重启后「持续生效」不回退。
- **壳**：
  - `Settings.profiles` 每条模型配置补 `window`（该模型的最大上下文）与可选 `reserve`；新建会话请求体带 `window`。
  - composer 增模型选择控件：显示当前选择（最后一条带选择字段的 `model/request` → `session/start`），下拉列出 `profiles`；选中后 `POST /api/sessions/{id}/model`，在下一轮 `model/request` 落地前显示「待生效」；已结束会话禁用；失败 fail-loud 显示人话，不回落。
  - 会话头的「模型组合」改取同一来源（最后一条请求 → `session/start`），与 composer 一致。
- **ADR**：新增 `0065`（选择以 `model/request` 为每调用真相，不新增 durable 事件类型）与 `0066`（`window` 随模型选择、由客户端携带，无服务端 catalog）。
- **规格**：`session` ADDED（会话内模型选择与每轮重建）、`host-api` ADDED（选择端点）+ MODIFIED（错误码固定映射补 `MODEL_UNAVAILABLE` 400）、`host-protocol` MODIFIED（冻结端点清单 + 载荷加法兼容口径）、`event-log` ADDED（`model/request` 记录选择）、`context-budget` MODIFIED（窗口预算每轮可变、创建值只作快照）、`web-shell` MODIFIED（工作区默认值不回溯的口径、会话头、设置面板档案形状、计量条占用分母）+ ADDED（composer 模型选择与会话内切换）。

## 明确不做

- **不做审批/沙箱热切换**：审批轴同样烘焙在装配期且受 `--allow-auto-approval` / `--allow-danger-full-access` 门控，与模型轴分开立 V5b；本轮 composer MUST NOT 出现审批控件（避免半成品）。
- **不做服务端模型目录 / `routable` / 可用性探测**：DSH 的 `session.models` 会回 provider 分组目录并判 `routable`；mini 没有服务端 catalog，模型清单由壳侧 `profiles` 提供，服务端只校验「形状 + 密钥在场」。记 deferred。
- **不做 reasoning effort 切换**：`reasoning_effort` 仍只由配置文件给（既有口径），切换端点不接受它。
- **不做部署默认选择**：DSH 会把接受的选择存成部署默认；mini 无 config 持久化入口，记 deferred。
- **不做模型能力差异校验**（vision / tool-calling / 上下文表）：窗口由客户端配置给，服务端不维护模型→窗口表；填错由压缩/溢出路径如实暴露。
- **不做多模型路由、fallback 与重试策略**（既定不做）。
- **不做切换历史视图**：切换的可观测性靠 `model/request` 逐条记录，不另做时间线条目。
- **不做 V5a/V5c/V5d**（侧栏浮层化、流光、视觉 token）：本 change 只碰 composer 的模型控件与会话头字段来源。

## DSH 对齐（一手，2026-12-14 调研；结论只用 aligned / simplified / deferred）

来源：`@deepseek-ai/dsh-agent-default-model@0.1.0-rc.6`（npm 包 README）与 `@hydra1902/harness-host-apiproxy@0.1.1-rc.2`（deepseek-harness fork 镜像 README，非官方上游，须注明）。

- **aligned**：选择解析层级（进程内选择 → 最近一条请求头 → 默认）；切换对**下一次 prompt assembly** 生效；`session.selectModel` 在轮运行中仍可调用（composer 禁用只是客户端 affordance）；校验不过返回 `model-unavailable`，`session.prompt` 同样在开轮之前拒绝——**不回落、不重试**；当前选择与 provider 分组目录分两个来源（mini 只有前者，目录归壳侧 `profiles`）。
- **simplified**：DSH 的 `session.models` 返回目录与 `routable`，mini 没有服务端 catalog（→ deferred）；DSH 校验 adapter-owned reasoning effort，mini 不切换 effort（→ deferred）；DSH 把接受的选择存为部署默认，mini 不存（→ deferred）；DSH 的选择载体是「最近一条落盘的 `request/header`」，mini 是 `model/request` 的 payload，切换入口是 HTTP 端点而不是 RPC 方法。
- **语义差（人裁接受）**：切换后若没有下一条请求，日志里不会出现这次切换（DSH 同样以请求头承载，但它有进程内选择层可读；mini 的端点响应只回显生效选择，不落盘）。代价记 design §8 与 ADR-0065。
- **无对照（主动加法）**：① 非 mock 缺密钥/缺 `model`/缺 `base_url` 在切换时当场拒绝——一手 README 明确「does not validate catalog membership … the consumer that actually opens a model request owns availability diagnostics」，mini 把可用性诊断前移到端点；② `model/request` 同时记 `window` / `reserve`，让「窗口随模型」在日志里可审计，DSH 的 request header 是否记窗口未在一手资料中确认。

## 人裁记录（2026-12-14）

- 切换粒度：**持续生效**（下一条消息起，直到再次切换或会话结束），对齐 Claude Code / TRAE；不是「仅这一条消息」。
- 选择真相：**`model/request` 带头（选项 1）**，不新增 durable 事件类型；旧日志缺字段回落 `session/start` 已确认不破坏 durable 语义（只读回落、不改写、不新开会话）。
- 窗口：**随模型选择携带**，压缩/剪枝按新窗口；切到更小窗口且超阈值时**先报 `CONTEXT_WINDOW_EXCEEDED`**，账记 ADR-0066 与 `docs/CURRENT.md`，后续再参考其他 harness 的做法。
- 范围：**协议 + 内核 + composer 模型控件**；审批等级控件与管理面留 V5b。
- 端点形状：`POST /sessions/{id}/model`（与既有 `/messages`、`/cancel` 同族），加法演进、`protocol` 仍 `1`。
