# shell-v3-message-render：真实端点验收

**日期**：2026-12-12 · **端点**：OpenRouter（`deepseek/deepseek-chat`）· **形态**：`minihns host` 19430 + `minihns web` 19440 + `shell/dist`，`approval=auto`，工作区 `/tmp/v3-real/ws`。

## 跑了什么

1. 建会话后发一条要求「只输出 Markdown 样例：二级标题、两级列表、2 列 3 行表格、粗体与行内码、ts 代码块」的消息。
2. 再发一条「只输出一个 ts 代码块（三个反引号开头收尾）」。
3. 用独立浏览器代理打开 `http://127.0.0.1:19440`，输入令牌后打开该会话，核对渲染与 DOM。

## 结果

| 观察 | 结果 | 证据 |
|---|---|---|
| 二级标题 | PASS | 快照 `heading "样例文档" level=2`，截图中为大号粗体 |
| 两级列表 | PASS | `list` 下「一级列表项」含「二级列表项 A/B」，缩进正确 |
| 表格 | PASS | `table` 含列头「列1/列2」与 3 行数据，非字面管道语法 |
| 粗体与行内码 | PASS | `strong`/`code` 节点存在，文字为「粗体」「行内代码」 |
| 无字面标记 | PASS | 页面 `innerText`/`textContent` 均不含 `##` 与 `**` |
| 原始 HTML 不成元素 | PASS | `imgCount: 0`；页面 3 个 `script` 全是壳自身的构建产物，非消息内容 |
| 真实模型的围栏代码块 | **未复现** | 该模型两次输出都把三个反引号吞掉（事件里 `model/response` 的文本以 `markdown` / `typescript` 开头、无围栏标记），因此这轮真实端点没有产生代码块；`fenced → CodeBlock` 由 mock 的真实帧（E2E `v3-render.spec.ts` 与 UAT 会话）覆盖 |

## 结论

正文 Markdown 子集在真实端点链路（provider → 事件 → 投影 → 壳）上端到端成立，安全底线成立。**真实端点的围栏代码块未被这次模型输出覆盖**，缺口如实记录，不当作已验收。
