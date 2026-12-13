## ADDED Requirements

### Requirement: 代码片段格式写进内置系统提示

系统 SHALL 在内置常量系统提示（`SYSTEM_PROMPT`）里声明输出格式的最小约定：回答用 GitHub 风格 Markdown；代码样本与多行代码片段 MUST 用三反引号围栏包住、SHALL 尽量带语言标注；命令、路径、环境变量、代码标识符 SHALL 用行内反引号包住；MUST NOT 只写一行语言名来代替围栏。该约定 MUST 位于受保护头部、在 `--append-system-prompt` 之前，MUST NOT 可被追加文本覆盖。

措辞来源：照 Codex CLI 的两条（`gpt_5_codex_prompt.md`：“Code samples or multi-line snippets should be wrapped in fenced code blocks; include an info string as often as possible.”；`gpt_5_2_prompt.md`：“Wrap all commands, file paths, env vars, code identifiers, and code samples in backticks”）。DSH 没有此类条款，靠客户端只渲染围栏——mini 的壳同样只渲染围栏，因此这里显式补上契约（属 mini 追加，不是 DSH 对齐项）。

#### Scenario: 新会话的头部带格式约定

- **WHEN** 开一个不传 `--append-system-prompt` 的新会话并读首条 `context/assembled`
- **THEN** 头部含「GitHub 风格 Markdown」「三反引号围栏」「语言标注」「行内反引号」「不要只写一行语言名」，且它在 `append_system_prompt` 之前

#### Scenario: 追加文本覆盖不了

- **WHEN** 用 `--append-system-prompt "随便写"` 开新会话
- **THEN** 格式约定仍在头部，追加文本排在它之后

#### Scenario: 折叠重算一致

- **WHEN** 用同一份日志重复折叠当前上下文
- **THEN** 系统消息逐字相同（约定是常量，不随时钟或进程状态变化）

#### Scenario: 渲染层不做启发式修补

- **WHEN** 模型回复里出现「单独一行 `python` + 缩进代码」而没有围栏
- **THEN** 壳按正文渲染（不猜成代码块），与 DSH / Codex 一致；只有真正的围栏才出代码块
