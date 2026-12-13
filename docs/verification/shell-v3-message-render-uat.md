# shell-v3-message-render：UAT 场次与观察表

**执行与判决**：独立浏览器代理（实现者未参与观察）。环境：`minihns host` 19430 + `minihns web` 19440 + `shell/dist`；U1/U4 用真实端点（OpenRouter `deepseek/deepseek-chat`），U2/U5/U6 用 mock fixture（`shell/e2e/fixtures/v3-uat.json`，499 行代码块 + HTML + 危险链接 + 内链）。

## 观察表

| # | 预期 | 实测 | 判决 | 证据 |
|---|---|---|---|---|
| U1.1 | 子集元素齐全且无字面标记 | `heading level=2`「样例文档」、两级列表、表格、粗体、行内码齐全；`innerText` 无 `##`/`**` | PASS | 独立代理快照与截图 `/var/folders/…/trae/screenshots/session_463a9699.jpg` |
| U1.2 | 标题最多两级字号、列表两级 | 标题 18px 两级、列表两级缩进正确 | PASS | 同上 |
| U1.3 | 表格表头/分隔/单元格成形 | 2 列 3 行表格成形，无字面管道 | PASS | 同上 |
| U2.1 | 语言标签与 `text` 缺省 | 代码块头部显示 `ts`；无语言围栏由 E2E 断 `text` | PASS | `code-lang` = `ts` |
| U2.2 | 复制全文、对勾 1s 回显 | 点击后 `aria-label` 变「已复制」，随后自动恢复「复制代码」；代理目测约 1s（E2E 用计算样式断 `animationDuration === 1s`） | PASS | 代理 DOM 观测 + `v3-render.spec.ts` 计算样式 |
| U2.3 | 长代码块折叠与展开不跳位置 | 底部「显示全部（共 499 行）」（夹具实际 499 行）；点击后 `scrollHeight` 7212→8994，页面滚动仍为 0，按钮消失 | PASS | 代理 DOM 观测 |
| U2.4 | 横向滚动只在代码块内 | `scrollWidth 1787 > clientWidth 1158`，`scrollHeight == clientHeight`，页面无横向滚动 | PASS | 代理 DOM 观测 |
| U3.1 | 围栏闭合前后同一实例、画布不跳 | 首轮真实端点回复无围栏（日志 0 个反引号）→ 输入不成立；改用显式请求「用三个反引号围栏包住」的同一模型重跑：**10.4s 出现唯一代码块**（`code-lang=python`、`code-copy` 可点），全程 `message-row` 数量稳定、页面无重挂载，画布无跳动（截图 `u3-stream-first-code-block.png` / `u3-final.png`，采样 `u3-samples.json`） | PASS | `docs/verification/shell-v3-message-render-uat-evidence/`；会话 `417ac1d3…` |
| U4.1 | HTML 全部字面、无新增节点 | `imgCount: 0`；`<img src=x onerror=…>` 与 `<script>` 以文本出现；页面 script 全是壳自身产物 | PASS | 两个独立代理分别核实 |
| U4.2 | `javascript:` 无锚点 | `a[href*="javascript"]` 计数 0，点击无脚本、无跳转 | PASS | 独立代理点击观测 |
| U5.1 | 纯图标有 `aria-label` + `title` | 「发送」「复制正文」「跳到事件」`textContent` 为空、`aria-label` 非空 | PASS | 代理 DOM 观测 |
| U5.2 | Tab 焦点环可见、无布局位移 | 人跑：每个按钮按 Tab 顺序逐个遍历选中，焦点环可见 | PASS | 2026-12-13 人跑（本表作者记录） |
| U5.3 | 危险动作仍为文字 | 人跑：会话关闭确认里「关闭 / 取消」仍是带可见文字的按钮，非纯图标（截图） | PASS | 用户截图 2026-12-13，`docs/verification/shell-v3-message-render-uat-evidence/` |
| U6.1 | 外链新窗、内链定位第 3 行 | 点「内链」右栏打开 `notes.txt` 并显示 1/2/3 三行；外链新窗由单测与 E2E 断 | PASS | 独立代理截图 `page-2026-12-12T15-13-59-041Z.jpg` |
| U7.1 | 减少动效无位移动画、回显仍工作 | 首轮因会话没有代码块无法观察；补到代码块后实测发现**真缺陷**：`@media (prefers-reduced-motion: reduce)` 把 `.copy-feedback` 的动画压到 `0.01ms`，于是 `animationend` 立刻触发、回显瞬间消失（`feedbackExists:false`）。修掉该覆盖（它的 keyframes 两端都是 `opacity:0`，只是 1s 复位计时器，不构成位移）后复测：`prefers-reduced-motion: reduce` 下回显仍在、`animationDuration=1s`、`transform=none` | PASS（修复后） | 新 E2E `v3-render.spec.ts`「减少动效下复制回显仍然可见」；截图 `u7-reduced-motion.png` |

## 代码块缺失排查（2026-12-13）

现象：真实端点（OpenRouter `deepseek/deepseek-chat`）连续两轮都只回「`typescript` + 代码正文」，没有 ``` 围栏。

已排除：

1. **壳的解析/渲染**：`core/markdown.ts` 的 `FENCE` 分支与 `CodeBlock` 在 mock 会话 `98ad2bf0`（11102 字符、含 ```ts）正常出块，U2.1–U2.4 全 PASS。
2. **日志写入**：`model/response.content` 与 327 条 `assistant/chunk` 是同一份拼接结果，两处都没有反引号；`src/` 内没有任何剥离 ``` 的代码（grep 三反引号零命中）。
3. **harness 请求体**：用同一把 key 直连 OpenRouter 复现——同一请求体连发多次，**有时带围栏、有时不带**（`python\n…` 开头），说明是上游/模型侧的输出差异，不是我们丢字符。

结论：U3.1/U7.1 要用**能产生围栏的那次真实回复**重跑；如果重跑仍不稳定，就用 mock 会话看动画、用真实会话判内容，两条分开记录。本 change 不为此改渲染器。

## 判决

- **全部闭合**：U1–U7（U5.2/U5.3 由用户 2026-12-13 现场跑；U3.1/U7.1 用显式围栏提示的真实端点会话重跑并留证；U7.1 顺手修掉「减少动效吞掉复制回显」的真缺陷并加 E2E 反例）。
- 一并记录的输入问题：OpenRouter `deepseek/deepseek-chat` 在**不带**「用三个反引号包住」这类显式要求时，经常把围栏吃掉只留语言名（同请求体直连也会时有时无），这是模型侧输出差异，壳按文本如实渲染；UAT 与夹具需显式要求围栏。
- 判决者：独立浏览器代理（U1/U2/U4/U5.1/U6）＋ 用户现场（U5.2/U5.3）＋ 独立 Playwright 脚本（U3.1/U7.1，2026-12-13）
- 日期：2026-12-13
- 证据目录：`docs/verification/shell-v3-message-render-uat-evidence/`
