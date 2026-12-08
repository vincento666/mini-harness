# host-tool-gating：DSH 对照复核（tasks 0.1 / 0.2）

**证据等级**：`docs/dsh-reference/` 是二手汇编，只作索引；本机没有 `S:\Develop\agent_harness\re\verified\dsh\`
一手副本，因此凡只有汇编证据的条目一律标 `deferred`，不当作一手结论。结论只用
aligned / simplified / deferred。

## D1 工具面由「入口模板 + 预设」决定 → deferred（只有二手证据）

`DSH逆向分析报告.md` 记录启动模板是入口级的组合（`dsh-app-boot/lib/index.js:529-535`）：

| 模板 | 组合 |
|---|---|
| acp | dsh-base + dsh-acp-app |
| web | dsh-base + dsh-web-app（当前会话） |
| headless | dsh-base + dsh-headless |
| sdk | dsh-base + dsh-sdk-app |
| sdk-minimal | dsh-sdk-minimal |

`tool-ask-user`、`present` 出现在 web 侧的 `presets/standard.patch.yml` 插件表里
（报告 §5.2 的表格），而不是 base。也就是说：**宿主形态决定工具集**，不是所有宿主同一张表。

对应到 mini：`entry`（`run` / `chat` / `serve` / `host` / `subagent`）是模板的等价物，
且装配期已经知道这次是哪个入口。但上面的赋值点（`dsh-app-boot/lib/index.js` 与
`presets/standard.patch.yml`）只在本机二手汇编里出现，一手文件不可达；按引用纪律，
**结论只能记 `deferred`**。能力来源用 `entry` 是**人裁**（design §4），不是「已对齐」。**

## D2 `toolUpdate` 是 prefix cache 路由，不是 schema 延迟加载 → deferred

`DSH运行时架构剖析.html:612` 的语义是：工具声明变化是否触发 prompt 合并，取决于路由是否缺
`toolUpdate`；支持它的路由可以「追加新 prompt 并激活新工具，而不重写更早的消息」。
同页 `:620` 把 `systemPromptUpdate` / `toolUpdate` 明确归入 **provider 侧 prefix cache 的
更新策略**。没有任何证据表明 DSH 会先发目录、再按需加载完整 schema。

**结论：deferred。** 「目录 + tool_search」是 mini 自造协议，属另一条设计，不能写成「照 DSH」。

## D3 宿主能力没有独立声明事件 → simplified

DSH 的能力差异由 boot 模板与 patch 的组合在启动时定死，没有看到「会话启动时发一条能力声明」
的机制。mini 不需要新事件形状：`session/start.payload` 已经写 `entry` 与 `tools`，
把「本次声明的能力集合」写进同一份 payload 即可审计。

**结论：simplified。** 新增 `session/start.payload.capabilities`（字符串数组），回放不依赖当前宿主。

## D4 provider 原生 deferred tools → deferred

mini 的 provider 面是 OpenAI 兼容接口（`provider/openai_compat.py`），工具面是
`tools: [{name, description, parameters}]` 完整数组，一次请求全量发送；验收模型
`qwen/qwen3.8-27b` 经 OpenRouter 走同一协议。当前没有可用的 provider 原生 deferred tools
声明面（Anthropic tool search 是另一家协议，不能直接套）。

**结论：deferred。** 延迟加载若要做，只能是 mini 自造目录协议，且必须先在真实端点验证
模型是否真的会调用 `tool_search`，否则直接违背「模型看得见才会用」。

## 汇总

| 项 | 结论 | 依据 |
|---|---|---|
| 工具面按入口裁剪 | deferred（二手） | DSH 模板 + 预设，一手赋值点不可达 |
| 能力声明来源 = `entry` | 人裁 | 无对照；design §4 第 1 条 |
| `session/start.payload.capabilities` | simplified | mini 自己的审计面（无对照） |
| 缺失工具默认省略 | deferred（二手） | DSH `disabled: true` 的插件不存在于工具面 |
| `toolUpdate` 型延迟加载 | deferred | 它是 cache 路由，不是 schema 懒加载 |
| provider 原生 deferred tools | deferred | OpenAI 兼容面无此能力 |
| mini 自造目录 + `tool_search` | deferred | 无一手依据，需真实端点另验 |
