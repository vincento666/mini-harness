---
status: accepted（2026-12-21，`team-preset-hot-reload` 按此实施：会话级 catalog + 派生门版本检查）
---

# 可热交换的只有 Team 预设表，不是组件、工具 schema 或包

`[team.presets.*]` 的编译产物 SHALL 是唯一允许运行期整表替换的对象：每次成员派生在深度/额度之后、preset 解析之前，对同一个配置文件做一次 `stat` + 内容哈希的懒检查，候选整表（TOML + `[team]` 段 + 全部条目 + 装配期可选 id 覆盖）校验通过才用**一次不可变引用赋值**发布，任一错误保持旧表、零条生效、同一内容版本只记一行进程日志。已派生成员与当前 Lead 的组件、工具 schema、persona 与技能层仍按 ADR-0051 在会话装配时冻结；重载只在「下一次成员派生」被观测到，授权集合（装配期可选 preset id）不随重载变化。

**Considered Options**：① 把组件图/工具 schema 也做成热插拔 —— 否，ADR-0051 的会话级组合边界与日志可复现性都要推翻，且工具 schema 变更等于给运行中的模型换能力面；② 后台 watcher / SIGHUP / 宿主 reload 端点 —— 否，多一个触发面与平台差异，而唯一消费者就是下一次派生；③ 字段级热更或逐条 preset 生效 —— 否，正是「半套表」与「重载说成功、新会话起不来」的来源；④ 派生门懒检查 + 单引用整表交换（本 ADR）—— 是，交换点与消费者同点，证明最短、零新依赖。

**Consequences**：新增一个会话级 catalog（一个 Lead 一份）与每次派生一次 `stat`；坏文件要等下一次派生才被发现；新增/删除/改名 preset 需要新 Lead 会话（删除装配期已授权的 id 会被整表拒绝）；旧表不保留 revision 历史，只留子会话 `session/start.payload.components[subagent].config_hash` 作为「这次派生用了哪版」的审计锚点。ADR-0051 的「不监听文件」据此收窄为「只在派生门做一次版本检查」，其余（不替换组件实例、不重载包、不重载普通 `subagent` preset）不变。不新增 durable 事件、不改 `protocol`、不写 session 日志（不变量 A 仍成立：会话事实只在会话日志里）。
