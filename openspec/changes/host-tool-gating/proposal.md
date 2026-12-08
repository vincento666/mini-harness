# host-tool-gating：按宿主能力裁剪工具面 + 工具 schema 延迟加载

## Why

当前所有会话共用同一张工具注册表：`present` 与 `ask_user` 在没有宿主的 `run` / headless 场景里也会
注册，模型看得见却用不上——`ask_user` 只能返回 `QUESTION_UNAVAILABLE`，`present` 写的
`present/artifact` 事件无人消费。同时 `ToolRegistry.specs()` 每次请求都把全部工具 schema 发给
provider，工具面越大，固定开销越高。

DSH 的工具面由 profile / preset 组合决定（`dsh-web-app/cordis.patch.yml` 与
`presets/{cordis,minimal,ptc,standard}.patch.yml`），不是所有宿主同一张表；它的 `toolUpdate` 路由
能力只解决「工具声明变化时前缀缓存怎么续」，没有证据表明 DSH 有 schema 延迟加载。Claude Code 的
tool search / 延迟工具是另一条参考。本 change 只提案，不实现；形状以 DSH 一手资料复核后的人裁为准。

## What Changes

- **宿主能力声明**（已裁）：能力来源是**入口**——`chat` 与 `host` 声明 `present` / `ask_user`，
  `run` / `serve` / `subagent` 不声明。能力集合写进 `session/start.payload.capabilities`。
- **按能力裁剪注册表**（已裁）：装配时跳过依赖未声明能力的工具；模型看不到不可用工具；缺失工具
  的调用得到 `UNKNOWN_TOOL`。子会话不继承父的壳能力（含没有 preset 时继承父工具表的路径）。
- **schema 延迟加载**（已裁为 `deferred`，本 change 不做）：DSH 的 `toolUpdate` 只是 prefix cache
  路由，没有 schema 懒加载的一手证据；OpenAI 兼容接口也没有原生 deferred tools。本 change 保持
  全量 schema 发送，自造目录协议另立 change。
- **规格**：修改 `assistant-tools`（`present` / `ask_user` 的可用性条件）与 `tool-pipeline`
  （工具面组装、能力裁剪、`capabilities` 审计）。`host-api` 不改。

## Impact

- 代码：`config/assembly.py` 的 `build_registry` / `_catalog` / `_presets`、
  `tools/registry.py` 的 `ToolDefinition` 与 `filtered()`、`tools/assistant.py` 的定义、
  `session/assembly.py` 的 `assemble`、`session/host.py`、`cli/main.py` 的三处装配入口、
  `tools/subagent.py` 的子会话工具面（含无 preset 的继承路径）。
- 规格：`assistant-tools`、`tool-pipeline`（`host-api` 不改）。
- 测试：present/ask_user 在不同入口的注册与结果、`session/start.payload.capabilities`、
  子会话不继承、白名单与裁剪交叉；现有断言里 `run` 工具面含两者的四处要按新契约更新。

## Non-goals

MCP / 插件容器、多模型路由与 fallback、权限系统重做、文件工具语义、记忆工具形状、provider 侧
prompt cache 的完整对齐。

## 人裁项（已裁，2026-12-08，详见 design §4）

1. 能力声明来源：**`entry`**。
2. 缺失工具表现：**省略（看不见）+ `UNKNOWN_TOOL`**。
3. schema 延迟加载：**本 change 不做**，`deferred`。
4. 未加载/未知工具结果词：**`UNKNOWN_TOOL`**（不新增 `TOOL_UNAVAILABLE`）。
5. `present` / `ask_user`：**仅 `chat` 与 `host` 保留**；`run` / `serve` / `subagent` 移除。
   审批门与默认值不变。

## 前置调研（apply 前）

- DSH 一手资料：profile / preset 如何决定工具集、`toolUpdate` 的语义、宿主能力（Electron 外壳 /
  Node 宿主 / SDK / ACP）是否有声明面；找不到就明确写 `deferred`，不拿二手汇编当一手。
- provider 侧：当前 `openai` 兼容接口是否支持 deferred tools；qwen3.8-27b 的实际行为。
