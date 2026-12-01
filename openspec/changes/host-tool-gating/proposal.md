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

- **宿主能力声明**：会话启动时声明它支持哪些能力（至少 `present` / `ask_user`；可能还有流式、
  宿主渲染）。来源待定（`session/start` 事件 / CLI flag / config）。
- **按能力裁剪注册表**：装配时跳过依赖未声明能力的工具；模型看不到不可用工具。缺失工具的调用
  行为（省略 vs 保留并返回 `TOOL_UNAVAILABLE`）待人裁。
- **schema 延迟加载**：先发一份紧凑目录（工具名 + 一句话），按需加载完整 schema；或采用 provider
  原生 deferred tools。协议形状、provider 兼容性与失败语义待人裁。
- **规格**：修改 `assistant-tools`（`present` / `ask_user` 的可用性条件）与 `tool-pipeline`
  （工具面组装、schema 发送）；新增/修改 `host-api` 的会话能力声明。

## Impact

- 代码：`config/assembly.py` 的 `build_registry`、`tools/registry.py` 的 `specs()`、
  `loop/turn_loop.py` 的工具面装配、`session/assembly.py`、`session/host.py`、`cli/main.py`。
- 规格：`assistant-tools`、`tool-pipeline`、`host-api`。
- 测试：present/ask_user 在无宿主场景的注册与结果、schema 目录/按需加载、host 会话能力声明、
  CLI 黑盒帮助与行为。

## Non-goals

MCP / 插件容器、多模型路由与 fallback、权限系统重做、文件工具语义、记忆工具形状、provider 侧
prompt cache 的完整对齐。

## 人裁项（apply 前必须定）

1. 能力声明来源：`session/start` 事件 / CLI flag / config，还是三者组合。
2. 缺失工具的模型侧表现：省略（看不见）vs 保留并返回 `TOOL_UNAVAILABLE`。
3. schema 延迟加载协议：mini 自造「目录 + tool_search」vs provider 原生 deferred tools；前者可控，
   后者要按 provider 分别验证。
4. 未知/未加载工具调用的结果词：`UNKNOWN_TOOL`（新词）vs `TOOL_UNAVAILABLE`（已有词）。
5. 是否把 `present` 从 headless 工具面完全移除，还是保留一个宿主可注入的占位。

## 前置调研（apply 前）

- DSH 一手资料：profile / preset 如何决定工具集、`toolUpdate` 的语义、宿主能力（Electron 外壳 /
  Node 宿主 / SDK / ACP）是否有声明面；找不到就明确写 `deferred`，不拿二手汇编当一手。
- provider 侧：当前 `openai` 兼容接口是否支持 deferred tools；qwen3.8-27b 的实际行为。
