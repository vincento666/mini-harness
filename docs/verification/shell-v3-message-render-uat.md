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
| U3.1 | 围栏闭合前后同一实例、画布不跳 | 流式窗口（mock 无延迟，帧在毫秒级发完）独立代理无法取样 | **未判定** | `MarkdownText.test.tsx`「流式追加不重挂载」与 `v3-render.spec.ts` 流式用例已断；需要人跑或在 devtools 里放慢才可 UAT |
| U4.1 | HTML 全部字面、无新增节点 | `imgCount: 0`；`<img src=x onerror=…>` 与 `<script>` 以文本出现；页面 script 全是壳自身产物 | PASS | 两个独立代理分别核实 |
| U4.2 | `javascript:` 无锚点 | `a[href*="javascript"]` 计数 0，点击无脚本、无跳转 | PASS | 独立代理点击观测 |
| U5.1 | 纯图标有 `aria-label` + `title` | 「发送」「复制正文」「跳到事件」`textContent` 为空、`aria-label` 非空 | PASS | 代理 DOM 观测 |
| U5.2 | Tab 焦点环可见、无布局位移 | 第三轮代理选错会话并未给出结论，未形成观测 | **未判定** | 待人工或下一轮 UAT |
| U5.3 | 危险动作仍为文字 | 未在 UAT 现场核对关闭确认与审批接管条 | **未判定** | 单测判据在 `verification-contract.md`；现场未看 |
| U6.1 | 外链新窗、内链定位第 3 行 | 点「内链」右栏打开 `notes.txt` 并显示 1/2/3 三行；外链新窗由单测与 E2E 断 | PASS | 独立代理截图 `page-2026-12-12T15-13-59-041Z.jpg` |
| U7.1 | 减少动效无位移动画、回显仍工作 | 需要浏览器媒体模拟，独立代理没有该能力 | **未判定** | E2E 断 `animation-duration`/`transition-duration` 与 `animationName`；`index.css` 的 reduced-motion 分支只有静态扫描 |

## 判决

- **未闭合的场次**：U3.1（流式观感）、U5.2（焦点环）、U5.3（危险动作文字）、U7.1（减少动效）。四项都有测试判据兜底，但按 ADR-0025 它们不是 UAT 判决，本 change 在补齐这四项之前不得归档。
- 判决者：独立浏览器代理（U1/U2/U4/U5.1/U6）＋ 本表作者记录（未判定项）
- 日期：2026-12-12
- 证据目录：`docs/verification/shell-v3-message-render-uat-evidence/`（截图在系统临时目录，本目录留链接与结论）
