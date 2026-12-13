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
| U3.1 | 围栏闭合前后同一实例、画布不跳 | 人跑：真实端点会话 `463a9699` 输出全是正文，**没有任何代码块**。查日志 `model/response.content`：三步步的正文首行分别是 `markdown` / `ts` / 一段说明，327 条 `assistant/chunk` 里 **0 个反引号**——模型/上游回来的文本本身就没有围栏，画布只是照实渲染。壳的代码块渲染在 mock 会话（U2）已 PASS | **FAIL（输入不成立）** | `/private/tmp/v3-real/sessions/463a96997e79427babf5ab6af3e37fec.jsonl`；复现见下「代码块缺失排查」 |
| U4.1 | HTML 全部字面、无新增节点 | `imgCount: 0`；`<img src=x onerror=…>` 与 `<script>` 以文本出现；页面 script 全是壳自身产物 | PASS | 两个独立代理分别核实 |
| U4.2 | `javascript:` 无锚点 | `a[href*="javascript"]` 计数 0，点击无脚本、无跳转 | PASS | 独立代理点击观测 |
| U5.1 | 纯图标有 `aria-label` + `title` | 「发送」「复制正文」「跳到事件」`textContent` 为空、`aria-label` 非空 | PASS | 代理 DOM 观测 |
| U5.2 | Tab 焦点环可见、无布局位移 | 人跑：每个按钮按 Tab 顺序逐个遍历选中，焦点环可见 | PASS | 2026-12-13 人跑（本表作者记录） |
| U5.3 | 危险动作仍为文字 | 人跑：会话关闭确认里「关闭 / 取消」仍是带可见文字的按钮，非纯图标（截图） | PASS | 用户截图 2026-12-13，`docs/verification/shell-v3-message-render-uat-evidence/` |
| U6.1 | 外链新窗、内链定位第 3 行 | 点「内链」右栏打开 `notes.txt` 并显示 1/2/3 三行；外链新窗由单测与 E2E 断 | PASS | 独立代理截图 `page-2026-12-12T15-13-59-041Z.jpg` |
| U7.1 | 减少动效无位移动画、回显仍工作 | 人跑：会话里根本没有代码块出现，复制回显动画无从观察——与 U3.1 同一输入问题，不是 `prefers-reduced-motion` 分支失效 | **FAIL（无法观察）** | 2026-12-13 人跑；`index.css` 的 reduced-motion 分支只有静态扫描兜底 |

## 代码块缺失排查（2026-12-13）

现象：真实端点（OpenRouter `deepseek/deepseek-chat`）连续两轮都只回「`typescript` + 代码正文」，没有 ``` 围栏。

已排除：

1. **壳的解析/渲染**：`core/markdown.ts` 的 `FENCE` 分支与 `CodeBlock` 在 mock 会话 `98ad2bf0`（11102 字符、含 ```ts）正常出块，U2.1–U2.4 全 PASS。
2. **日志写入**：`model/response.content` 与 327 条 `assistant/chunk` 是同一份拼接结果，两处都没有反引号；`src/` 内没有任何剥离 ``` 的代码（grep 三反引号零命中）。
3. **harness 请求体**：用同一把 key 直连 OpenRouter 复现——同一请求体连发多次，**有时带围栏、有时不带**（`python\n…` 开头），说明是上游/模型侧的输出差异，不是我们丢字符。

结论：U3.1/U7.1 要用**能产生围栏的那次真实回复**重跑；如果重跑仍不稳定，就用 mock 会话看动画、用真实会话判内容，两条分开记录。本 change 不为此改渲染器。

## 判决

- **已闭合**：U1–U6（含 2026-12-13 人跑的 U5.2/U5.3）。
- **未闭合**：U3.1（真实端点那轮回复无围栏，非壳缺陷）、U7.1（同因无法观察）。两项都有测试判据兜底，但按 ADR-0025 它们不是 UAT 判决；补跑方式见上节。
- 判决者：独立浏览器代理（U1/U2/U4/U5.1/U6）＋ 用户现场（U5.2/U5.3）＋ 本表作者记录（U3.1/U7.1）
- 日期：2026-12-13
- 证据目录：`docs/verification/shell-v3-message-render-uat-evidence/`（截图在系统临时目录，本目录留链接与结论）
