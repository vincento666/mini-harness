# host-session-title：会话标题进列表（A③）

## Why

壳的侧栏要显示可读的会话条目，但 `GET /sessions` 只有 `session_id`、时间与轮数（PRD OQ2，
A 账第三项）；现在壳只能显示 id 前 8 位。索引扫描本来就逐条读完整日志，顺带取首条人类消息
做标题近似零成本；不做也能开工，只是侧栏可读性差。

DSH 对照只有二手线索：分析报告里出现 `sessionTitle` 服务名，框架剖析 HTML 另有
`readTitleSnapshots` / `sessionListMetadata` 与「三来源（fallback / provider / user）最新者
胜出、user 来源钉住、只有**人类** `user/message` 的文本块合格、标题不进模型输入」的语义
线索；但都没有上游 URL + commit 的赋值点。十项结论一律记 `deferred`，不声称对齐。
「只认人类消息」这条线索本 change 采纳为工程依据，但不作为对齐声明。完整表见
`docs/verification/host-session-title-dsh-review.md`。

## What Changes

- `GET /sessions` 与 `GET /sessions/{id}` 的每条会话新增 `title: string`，永远非空；
  `resume` / `delete` 复用 `view()` 的响应也带同一个字段。
- 标题来源（按优先级）：
  1. 首条**人类** `user/message.payload.content`（`payload.source.kind == "user"`，或缺少
     `source` 的旧日志）；注入的 `workspace-instructions` / `skill-catalog`（`source` 是
     字符串）与目标轮次消息（`source.kind == "goal"`）MUST NOT 参与；
  2. 若该首条消息是技能命令展开的 `<skill_content …>` 正文，改取此前最近一条
     `command/run.payload.raw_input`（如 `/review 检查一下`）；
  3. `session/start.payload.prompt`（`run` / 子会话的开场提示只在这里）；
  4. 兜底 `session_id` 前 8 位。
- 摘要规则：任意空白（含换行）折叠为单个空格并去首尾；折叠后为空则跳过该候选；超过
  80 个码点截为前 80 个码点并追加 `…`（U+2026）；不保证字素簇完整（emoji 可能被切开）。
- 活会话：首条消息被接受前标题回落 id 前 8 位；接受后固定为该消息（或技能命令
  `raw_input`）的派生标题，此后不再变化；被拒绝的消息不占用标题。已结束 / 子会话：标题
  在索引扫描或子会话登记时从日志派生。
- 只读派生，不新增事件、不改日志、不写盘、不新增端点。
- 规格：`host-api` 的「会话列表与状态」补 `title` 与派生规则。

## Impact

- 代码：`session/host.py`（派生函数、`_session_entry`、`HostSession.title`、创建 / 提交 /
  技能命令 / 索引扫描 / 子会话登记）、`cli/host.py` 无形状改动（沿用 `view()`）。
- 规格：`host-api`。
- 测试：seam ⑥ 黑盒（活会话、技能命令、重启后的索引会话、`run` 会话、子会话、截断与
  空白折叠、注入消息排除）。
- 文档：`docs/prd-web-shell.md` OQ2 记落地结论；`docs/CURRENT.md` 归档条目。

## Non-goals

- 不做模型生成的「智能标题」、不做手动改名 / pin（DSH `sessionTitle` 无一手细节）。
- 不做会话内容搜索、摘要全文、关键词高亮。
- 不改 `GET /sessions` 的其它字段、排序或过滤；不改 `last_seq` / `turns` 语义。
- 不把标题写进日志或新事件；重启后从既有日志重算，结果稳定。
- 不做本地化 / 语言检测 / 字素簇感知；标题就是原文的空白折叠与码点截断。
- 不对标题做密钥脱敏（见取舍 5）。

## 人裁与取舍（2026-12-08）

1. **标题取首条人类消息摘要，而不是只给 id 前 8 位**：PRD OQ2 的 P1 选项；索引与活句柄
   都已经有原文，收益明显、成本低。代价是首条消息被接受后标题从兜底值变成摘要一次。
2. **只认 `source.kind == "user"`**：`run` / `serve` / `subagent` 会注入
   `workspace-instructions` 与 `skill-catalog` 消息，目标轮次也会写 `source.kind == "goal"`
   的消息；不限定来源会把 AGENTS.md 或技能目录正文当标题。这条同时与 DSH 的二手线索一致。
3. **截断 80 码点 + `…`**：不按字节截断，避免多字节字符坏码点；不保证字素簇完整，壳用
   `text-overflow` 兜显示。代价是 ZWJ emoji 可能被切开。
4. **技能命令取 `command/run.raw_input`**：`expand_skill_command` 投递的是
   `<skill_content …>` 展开体，直接取正文会让标题变成 XML 开头。取 `raw_input` 与活会话
   路径一致；空指令时标题是 `/skill`，可接受。
5. **标题是用户内容回显，不脱敏**：主规格「MUST NOT 返回密钥」指服务端配置密钥；用户把
   密钥贴进首条消息不在本 change 的处理范围。
