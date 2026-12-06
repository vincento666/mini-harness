# 验证契约：MEM4 会话流水召回

**一句话目标**：让模型只在**当前项目**（定义为发现根 = 启动目录，不是 git root）的历史会话里做字面召回，结果带 `session_id#seq`、片段已脱敏，并且默认关闭、可用日志审计。

**进入条件现状**：触发证据 0/2（未满足）；隐私边界待人工裁决。两项未过审前，本契约的判据不得进入 apply。

## 必须验证

1. **默认关闭**：没有 `[memory]` 或 `recall = false` 时，模型工具面与 `session/start.payload.tools` 都不含 `recall`；调用得到 `UNKNOWN_TOOL`。开启时两处都含，且不需要额外审计字段。
2. **项目过滤（默认模式）**：**不传 `--workspace`**，在 `/p` 下开会话；同目录放四份日志——同项目、`project_root` 指向 `/other` 的其它项目、`project_root=/p2` 的相似前缀项目、没有 `project_root` 的旧日志——查询词四份都有。结果只来自同项目；其它三份的 `session_id` 与独有字符串一次都不出现；后三份计入跳过计数。**不得**用 `workspace` 兜底：故意让同项目旧日志的 `workspace` 与当前会话不同，仍必须召回。
3. **项目定义限制可见**：明确记录并验证「项目 = 发现根」——从 `/p/a` 与 `/p/b` 启动的会话因 `session_dir` 不同而互不召回；真正复现已接受限制的是**同一 `cwd=/p`、不传 `--workspace` 的两次会话分别处理 `/p/a` 与 `/p/b` 的内容**（日志都落 `/p/sessions`、`project_root` 都是 `/p`），此时一条能召回另一条。UAT 必须观察并如实记录这一限制。
4. **当前会话排除**：当前会话日志含查询词时，结果的 `session_id#seq` 不含当前会话。
5. **锚的值与入口**：默认模式下 `project_root` = 启动目录，`workspace` = `$MINIHNS_HOME/workspaces/<sid>`；显式 `--workspace` 时两者相同；`run` / `chat` / `serve` / `host` / `subagent` 都写，子会话继承父值；旧日志 replay 逐点相等；发现根缺失时省略字段而不是写 `workspace`。
6. **形状与上限**：每条含 `session_id#seq`、类型、`ts`、片段；片段 ≤ 200 码点、空白折叠；`limit` 默认 5、上限 20、越界 `TOOL_ARGS_INVALID`；结果按 `ts` 倒序（naive 按 UTC、坏时间置后）；最多扫 200 份（mtime 最新），第 201 份计入跳过且不返回；零命中文案精确为 `OK 没有命中（扫描 N 份会话）`。
7. **匹配语义**：字面、大小写不敏感、空白弹性；查询内部多个空白能命中原文换行/多空格；正则元字符按字面处理（查询 `a.*b` 不匹配 `axxb`）；查询去首尾空白后 200/201 码点、20/21 个空白片段、含 NUL 各一条。
8. **可搜字段边界**：`user/message`、`tool/result`、`model/response` 各一条正例；`tool/call`、`session/start`、`compaction/summary` 等其它记录类型不召回（`compaction/summary` 的正文在 `summary` 字段，不在 `payload.content`）；`user/message` 的注入来源（技能目录 / 工作区契约 / goal）按同一规则参与。
9. **脱敏**：六类各一条（`sk-`、键值对、Bearer、AWS `AKIA`、GitHub `gh[pousr]_`、PEM 私钥块）都替换为 `[REDACTED]`；普通文本不误改；原始日志字节不变；**密钥起点在窗口前、终点在窗口后**与 **PEM 块超过 200 码点**两种跨边界仍不漏（窗口切到的标记残片整体去掉，不要求出现完整 `[REDACTED]`）；查询词只出现在密钥里时不命中；截断不切断 `[REDACTED]`；当前会话的 `tool/result.content` 是脱敏后的片段。
10. **失败面**：单份坏 JSON / 所需字段缺失 / 读取失败只跳过该份并计数，其余命中仍返回；`schema_version` 不同但所需字段齐全时照常召回；会话目录不存在是 `OK 没有命中（扫描 0 份会话）`；目录整体不可读是 `TOOL_IO_FAILED`；空查询与非法 `limit` 是 `TOOL_ARGS_INVALID` 且不读日志。
11. **只读**：`read-only` / `ask` / 计划模式下都正常返回，不产生 `approval/request`、`DENIED_BY_FENCE`、`DENIED_BY_PLAN`；不写任何文件。
12. **配置形状与提示面**：单元层断言 `validate_config` 返回 `CONFIG_UNKNOWN_KEY` / `CONFIG_INVALID_VALUE`；黑盒层断言退出码 2 与 stderr `INVALID_ARGUMENT`，且不建日志。`tools = ["recall"]` 或 preset 引用 `recall` 而开关关闭时是 `UNKNOWN_TOOL_NAME`。工具描述 MUST 含「尽量 / best-effort」类措辞，且 MUST NOT 含「保证移除全部密钥」类承诺（断言描述文本）。

## 坏法清单（做完但不对的样子）

- 用 `session/start.workspace` 当项目锚：默认模式每个会话的 workspace 都不同，于是「同项目」永远只剩当前会话，recall 静默变成空功能；或者反过来把会话目录上级当项目，倒出别的项目。
- 项目过滤只比字符串前缀：`/p` 与 `/p2` 互相当成同项目，或大小写/符号链接不同被误判。
- 先截片段再脱敏：跨窗口边界的密钥被截半，正则匹配不到；或 `[REDACTED]` 被 200 码点切断。
- 把「坏日志跳过」实现成「静默当空」，结果里不计数，用户与模型都不知道有一份没读。
- 默认关闭实现成「工具在、执行时拒绝」：模型仍能看见 `recall`，违反默认关闭。
- 把 `recall` 做成会改动或走审批：在 `read-only` 下被拒，或在 `ask` 下要求批准。
- 用 `ts` 字符串直接排序却混入非 ISO 格式，或 naive/aware 混用，导致旧日志排到最前或抛异常。
- 只对某个项目用 `project_root` 过滤、另一个入口漏写，导致同项目日志被静默排除。

## 不验证（明确写出）

- 不验证召回质量（相关性、排序好坏、该不该召回）：这是模型行为，由 UAT 观察，不作确定性判据。
- 不验证 FTS5 / 向量 / 语义排序 / 分页游标 / UI 内容搜索与防抖（deferred）。
- 不验证跨项目或跨用户检索（明确不做）。
- 不验证脱敏的完备性：只验证六类已知形状；无标签高熵密钥是已知残余风险，由 UAT 与人工评审记录。

## 隐私评审项（人工裁决）

1. 可搜字段是否含 `model/response`（当前设计含）。
2. `user/message` 的注入消息（技能目录 / 工作区契约 / goal）是否也参与召回（当前设计参与）。
3. 片段 200 码点与 `limit` 20 是否足够小。
4. 六类脱敏正则是否接受；是否需要追加自定义模式。
5. 旧日志（无 `project_root`）一律不可召回是否接受。
6. **项目 = 发现根（启动目录）而非 git root** 是否接受；共同父目录启动共享项目边界。
7. 默认关闭 + 仅配置文件开关是否接受（无 CLI flag）。
8. 脱敏后的片段进入当前会话日志（`tool/result`）是否接受。

## 真实端点与 UAT

- 真实端点按 `docs/CURRENT.md` 的 provider 配置；场景：预置两份同项目旧会话（一份含发布命令、一份含密钥样串）与一份其它项目会话 → 新会话问「上次怎么发布」→ 观察只召回同项目、片段已脱敏、当前会话不出现。
- UAT 场次手册：`docs/verification/mem4-transcript-recall-uat.md`；执行与判决都由独立代理完成。
- **关键场次先问人**：涉及跨项目隔离、共同父目录启动与密钥样串的场次，开跑前 MUST 先问人「继续代跑还是人来跑」；人未确认前不得记这些场次为通过。
