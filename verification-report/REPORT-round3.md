# 第三轮复审：`change/session-hierarchy-dsh` @ `11d857a`

- 对象：head `11d857a9839c9248688c0bfef8efea83537bb4d0`（3 个修复提交：`6611ac94` / `116be4dd` / `11d857a9`）
- 复审判据：上一轮 I-1 ~ I-4 + token 补齐 + 门禁 + 试合
- 环境：干净 clone / node 22.23.4 / uv 0.12.5 / Playwright chromium-1255；验收侧自写探针与慢端点，未改产品代码

## 结论：**ISSUES（仅 1 项文档级，上一轮 5 项全部关闭）**

上一轮的 I-1 / I-2 / I-4 / token 补齐全部修好并有执行证据；I-3 的四组 Requirement 真实存在且与实现一致。**唯一未闭合的是 I-3 里的一条 Scenario 与实现相反**：

| # | 问题 | 级别 |
|---|---|---|
| N-1 | `spec.md` Scenario「未定稿与坏样本剔除」要求「没有可用样本时 MUST NOT 显示 TTFT 组」，与同一需求里 Scenario「流式中独立给占位」（显示 `…`）在同一状态上互相矛盾；实测按后者执行 | 文档级（不改代码，改 Scenario 措辞） |

另外一条不算缺陷的观察：无 usage 的流式态底部是「— … … 」，两个 `…` 分别来自速率与 TTFT，只靠图标区分，文字上读不出哪一个是 TTFT。

---

## 1. I-1 TTFT 流式态可达 —— **PASS**（真流式验证，不是看代码）

做法：验收侧自造慢端点（`slow-stub.mjs`，OpenAI 兼容 SSE，首个 chunk 故意迟到 6s），用 `POST /api/sessions` 建一个 `provider=openai` + `base_url=http://127.0.0.1:19531/v1` 的**真会话**，发消息后在 6 秒窗口里轮询页面。

```json
LIVE_DURING  {"ttft":1,"text":"…","state":"running","empty":"—"}
LIVE_SETTLED "TTFT 均值 6.1 s"
✓ 真实流式态：首块未到且无 usage 时 TTFT 组显示「…」且 data-state=running (6.9s)
```

- 流式中：TTFT 组**存在**（`usage-ttft` 计数 1）、文本 `…`、`data-state="running"`，同时 `usage-empty` 仍是「—」。
- 流完后收敛成 `TTFT 均值 6.1 s` 且 `data-state="settled"`。
- 存盘会话同状态（只有 `model/request` 的悬空步）：回放落定后 `STORED_SNAP {"seen":"…|running","bar":"—\n…\n…"}` —— 也显示 `…`。
- 「确实无样本才不显示」仍成立：全定稿但都缺首块的会话（`dddd…`）无 `usage-ttft` 元素，也没有 0。
- 边界回归照旧：缺首块 1.0 s、时钟回拨 400 ms、定稿 2000 ms + 一步在跑 `2.0 s/running`（与独立复算一致）。

> 上一轮记为「不可达」的原因是 `UsageBar.tsx:104` 的 `!hasUsage` 分支不渲染 TTFT；本轮把 `ttftSpan` 提到分支外，两条路径都渲染。

## 2. I-2 规格文本 —— **PASS（含一处历史节保留）**

| 文件 | 结果 |
|---|---|
| `specs/web-shell/spec.md:145` | 「`N 步`、`N 次工具调用`、`N 个文件`（「1 轮」是常量，**MUST NOT 出现**）」✔ |
| `specs/web-shell/spec.md:150` | Scenario「不含常量「1 轮」」✔ |
| `specs/web-shell/spec.md:102` | 轮标题改为「轮标题行（**行容器** `turn-group`，持 `data-turn`/`data-running`/`data-open`）」✔ |
| `specs/web-shell/spec.md:131/232` | 「唯一可点区域是包着标题文字的**内层 button**（`turn-title-button`，持 `aria-expanded`/`aria-controls`），行容器本身 MUST NOT 可点，图标与箭头 `pointer-events:none`」✔ |
| `tasks.md:36/40` | M3 注明「1 轮」已删；M7 记「行容器改 `div`、内层 `button`」✔ |
| `proposal.md:8` | 「『1 轮』是常量，2026-12-18 独立验收后删除；只有标题文字响应悬停与点击」✔ |
| `design.md` | §11（现役）写「两层、`N 步 · N 次工具调用 · N 个文件`」✔；§6 旧图里仍有 `1 轮 · 4 步 …`，但第 59 行已显式标注「2026-12-18 起 §5–§9 是合并前的历史设计…现行设计见 §11」——按历史节保留，可接受 |

`openspec validate interaction-summary-collapse` → **退出码 0**，仅 2 条「>500 字符」长度告警（上一轮那条 ADDED 长文本告警已随拆分成多条 Requirement 消失）。

## 3. I-3 四组 Requirement —— **PASS（除 N-1）**

新增/存在的需求（`specs/web-shell/spec.md`）：`底部 TTFT 指标`(L3)、`左侧交互记录时间轴`(L22)、`动效时长 token`(L51)、`轮标题的可点区域`(L129)、`轮标题的展开统计`(L143)。

与实测逐条对齐：

| 需求里的判据 | 实测 |
|---|---|
| TTFT：已完成回合均值、流式中占位、坏样本剔除 | 2.0 s / `…`+running / 缺首块与回拨被剔除（独立复算）✔ |
| 时间轴：三档严格递增 + 过渡不为 0s | 5px→9px→13px，`transition-duration 0.1s` ✔ |
| 时间轴：气泡只在 hover、键盘只焦点环、点击定位 | hover 出、移开消失、`aria-current` 选中不出气泡；Tab `:focus-visible` 1px outline；点击落位 offset 12px ✔ |
| 动效 token：`.timeline-dash` 与 `.turn-chev` 不为 `0s` | 两者 `0.1s` ✔ |
| 可点区域：只有标题文字开合、整行无 hover 底色 | 坐标点击图标/箭头/行内空白/行尾空白均不切换；五处 hover 背景 `rgba(0,0,0,0)` ✔ |
| 展开统计：「1 轮」不出现 | `turn-stats` = `1 步 · 1 次工具调用 · 0 个文件 · 回合均值 60 token/s` ✔ |

**N-1（唯一问题）**：同一个需求内两条 Scenario 在「只有 `model/request`、首块未到、且没有其它样本」这一状态上给出相反期望——

- Scenario「流式中独立给占位」（L12–15）：此时底部出现 TTFT 组并显示 `…`。
- Scenario「未定稿与坏样本剔除」（L17–20）：「没有可用样本时 **MUST NOT 显示 TTFT 组**，而不是显示 0」。

实现与实测站在前者（`…`）。建议把后者限定为「**已定稿**但缺首块 / 回拨」的步（实测 `dddd…` 那种会话确实不显示 TTFT 组），否则同一状态两条判据互相打架。

## 4. I-4 过渡时长 —— **PASS**

```json
DASH_TRANSITION {"duration":"0.1s, 0.1s","property":"width, background-color","timing":"cubic-bezier(0.4, 0, 0.2, 1), cubic-bezier(0.4, 0, 0.2, 1)"}
CHEV_TRANSITION {"duration":"0.1s, 0.1s","property":"transform, opacity"}
```

`--duration-fast: 100ms` 已在 `shell/src/index.css` 的非颜色 token 层定义（上一轮同一位置是 0 个定义），过渡属性从 `all` 恢复成真实属性列表。

## 5. token 补齐与守卫 —— **PASS**

- `--font-mono`：`index.css` 已定义，`shell.css` 7 处引用；7 处逐个在页面里合成节点读 computed，**全部**解析为 `ui-monospace, …, monospace`：

```
profile-path / session-meta-code / msg-body-code / artifact-path / step-code / approval-code / settings-card-desc
→ "ui-monospace, SFMono-Regular, \"SF Mono\", Menlo, \"Cascadia Mono\", …, monospace"
```

- `--text-l2` / `--text-l3`：全仓已无引用（0 处）；两处自造色改走 label 梯级后 computed 为 `.skill-layer rgb(173, 178, 184)`（`--label-tertiary`）、`.skill-body rgb(207, 211, 214)`（`--label-secondary`）。
- 修复前状态取证：`a1f567a` 时 `--font-mono` 定义 0 处 / 引用 7 处，`--text-l2|l3` 定义 0 处，`--duration-fast` 定义 0 处。
- **守卫变异验证**（`shell/tests/shell_tokens.test.ts`，2 条用例）：

| 变异 | 结果 |
|---|---|
| 删 `--font-mono:` 定义 | `2 failed`（「每个 var() 都有定义」+「等宽族收尾」都红） |
| 删 `--duration-fast:` 定义 | `1 failed`（只有「每个 var() 都有定义」红，mono 用例保持绿） |
| 还原 | `2 passed`，`git status` 干净 |

守卫生效，覆盖「`var()` 指向未定义 token」这一类。已知边界（不影响本轮结论）：只扫 `index.css` + `shell.css` 两股文本，不扫 TSX 内联 `style` 里的 `var()`；`var(--x, fallback)` 视为合规。

## 6. 门禁复跑 —— **PASS**

| 门禁 | 命令 | 实际数字 |
|---|---|---|
| 类型 | `npx tsc --noEmit` | 退出码 **0** |
| 构建 | `npm run build` | 退出码 **0** |
| 单测 | `UV_FROZEN=1 npx vitest run` | **88 文件 / 697 用例全过**（上一轮 87/694，新增 `shell_tokens.test.ts` + UsageBar 流式用例） |
| e2e | `UV_FROZEN=1 npx playwright test -c playwright.config.ts` | **82 passed / 5 skipped**，退出码 **0**，3.6 分钟 |
| 工作区 | `git status --porcelain` | **0 行**；`docs/verification` 无改写 |

验收侧独立探针：4 个 spec / 7 条用例全过（`live-ttft`、`stored-live`、`styles3`、`styles2`、`verify`）。

## 7. 合入可行性 —— **PASS**

```bash
git merge-base HEAD origin/integration/nightly-2026-12-18  → 24db8fe4c7a796a719b05400f5f79d68056c0195
git rev-parse origin/integration/nightly-2026-12-18        → 1b15bcda3afa166b3c68f183073c5a59ecbf0964（未前进）
git merge-tree --write-tree HEAD origin/integration/nightly-2026-12-18
→ 退出码 0，树 0143e38379be20d6b7a2b715818a8b181715a49c
```

- 试合树复跑：`npx tsc --noEmit` → **0**；`UV_FROZEN=1 npx vitest run` → **88 文件 / 697 用例全过**。
- nightly 独有的 6 个提交仍是应用图标/打包，不碰 `shell/`。
- `turn-group` 从 button 改 div 的兼容面：本轮 3 个提交没有动 `TurnGroup.tsx`；试合树里 `turn-group` 仍是 `div` + 内层 `turn-title-button`。全仓（107 个远端分支）没有任何用例把 `turn-group` 当按钮用（无直接 `.click()/press()/focus()`、无 `getByRole` 计数、无 `tagName`/`aria-expanded` 断言落在它身上）；试合树里 `turn-group-meta` 仅剩 `v2-groups/v5-interaction/v13/v14` 的「必须不存在」反向断言（`toHaveCount(0)`）。
- 仍未合入 nightly 的其它分支（`agent-team-roadmap-baseline`、`app-auto-update` 等）在各自树里仍正向断言 `turn-group-meta`，轮到它们合并时要各自改——与本分支无关，但别把「merge-tree 干净」当成「语义干净」。

## 8. 未验证项

1. 真实 provider 端点（本轮用本地慢端点走真 HTTP+SSE，但没有打公网模型）。
2. Python 侧四道门禁（pytest / 覆盖率 / mypy / ruff）与变异测试正式记录、独立代理 UAT 场次表。
3. 三端 CI（GitHub `gates`）与人眼观感。
4. `openspec validate --all --strict` 里 `composer-attachments-vision` 那条真 ERROR（上一轮 I-5）本轮未复查是否已修——不在本次派单范围。

## 9. 复现

```bash
source /trae/shared/agv2_dc7d3d02ebdd6693d52c04b674c427764ef2f6e8/ssh-rd/env.sh
git clone git@github.com:vincento666/mini-harness.git repo && cd repo
git checkout change/session-hierarchy-dsh    # 11d857a9
cd shell && npm ci --no-audit --no-fund && cd .. && uv sync --frozen
cd shell && npx tsc --noEmit && npm run build && UV_FROZEN=1 npx vitest run \
  && UV_FROZEN=1 npx playwright test -c playwright.config.ts
# 验收侧探针（自起 host/web/慢端点，端口 19511/19521/19531）
python3 evidence/make.py && UV_FROZEN=1 npx playwright test -c evidence/playwright.probe.config.ts
# 守卫变异
sed -i '/--font-mono:/d' shell/src/index.css && UV_FROZEN=1 npx vitest run tests/shell_tokens.test.ts   # 应红
git checkout -- shell/src/index.css
```
