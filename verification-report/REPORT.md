# 独立验收报告：`change/session-hierarchy-dsh` @ `a1f567a`

- 验收人：测试工程师（独立上下文，未参与实现；只读代码与执行证据，不改产品代码、不推送）
- 验收对象：`change/session-hierarchy-dsh` head `a1f567a8`（与派单给的一致）
- 对比基线：`origin/main` @ `dd45448`（merge-base）、`integration/nightly-2026-12-18` @ `1b15bcda3a`
- 验收环境：干净 clone（`git clone git@github.com:vincento666/mini-harness.git`，SSH 部署密钥取自 `.../ssh-rd/env.sh` 的 `GIT_SSH_COMMAND`），node v22.23.4 / npm 10.9.9 / uv 0.12.5 / Python 3.13.5 / Playwright chromium-1255
- 本报告所有结论只引用命令输出与页面 computed style；不接受开发自述

## 结论：**ISSUES**

六项改动本身的行为全部可复现地成立（下面「逐条判定」1–8 均为实测通过），门禁四道全绿，试合干净。判 ISSUES 的原因是四处**未被门禁覆盖的缺口**：

| # | 问题 | 严重度 | 是否阻塞本轮合入 |
|---|---|---|---|
| I-1 | TTFT 的「…」在实际流式状态下不可达：无 usage 时底部只渲染「—」，TTFT 整组不出现 | 中 | 需人裁（行为与判据/自述不一致，但不算「显示 0」） |
| I-2 | 规格 ↔ 实现漂移：`interaction-summary-collapse` 仍要求展开态统计含 `1 轮`、仍把 `turn-group` 写成按钮 | 中 | 是（该项目「规格 ↔ 实现」是归档门禁） |
| I-3 | TTFT 均值与左侧时间轴：`openspec` 无任何规格增量（无 Requirement / Scenario） | 中 | 需人裁（违反「规格先行」） |
| I-4 | 本轮新增控件的过渡声明全部失效（`--duration-fast` 在出货 CSS 未定义 → `all/0s`） | 低 | 否 |
| I-5 | `openspec validate --all --strict` 仍有 1 条真 ERROR（`change/composer-attachments-vision`），不在本轮 6 项范围但挡住「全绿」 | 中 | 是（归档条件写的是 `--all --strict` 全绿） |

---

## 一、逐条判定与证据

### 1. TTFT 计算 —— 通过（含边界样本），但「…」可达性见 I-1

**独立复算**（不引用仓库任何实现）：`evidence/recompute.py` 只读 jsonl，按「每步首个 `model/request` → 该步首个 `assistant/chunk`」算墙钟差，只取已定稿步（有 `model/response` 或 `step/end`），负值剔除。

```bash
python3 recompute.py   # 输出（节选）
{"file":"fedcba...jsonl","samples":[1000.0,3000.0],"mean_ms":2000,"running":false}
{"file":"aaaa1111....jsonl","samples":[1000.0],"mean_ms":1000,"running":false, steps:[["s1","缺一端"],["s2","计入 1000ms"]]}
{"file":"bbbb2222....jsonl","samples":[400.0],"mean_ms":400,"running":false, steps:[["s1","时钟回拨 -5000ms"],["s2","计入 400ms"]]}
{"file":"dddd4444....jsonl","samples":[],"mean_ms":null,"running":false}
{"file":"ffff6666....jsonl","samples":[2000.0],"mean_ms":2000,"running":true}
```

**页面读数**（自建探针 `evidence/verify.spec.ts`，自起 host/web，端口 19511/19521）：

| 合成会话（验收侧自造，未用仓库夹具） | 事件日志事实 | 页面 `usage-ttft` | 判定 |
|---|---|---|---|
| `fedcba…`（仓库 accounting 夹具） | 1s + 3s | `TTFT 均值 2.0 s`，`data-state=settled` | 与复算一致 |
| `aaaa…` 缺首块 | s1 无 chunk 被剔除，s2=1000ms | `TTFT 均值 1.0 s` | 缺首块不进均值 ✔ |
| `bbbb…` 时钟回拨 | s1 首块早 5000ms 被剔除，s2=400ms | `TTFT 均值 400 ms` | 回拨不进均值 ✔ |
| `9999…` 定稿缺首块 + 一步未定稿 | 无样本、`running=true` | `…`，`data-state=running` | 不是 0 ✔ |
| `dddd…` 全部定稿但都缺首块 | 无样本、`running=false` | 无 `usage-ttft` 元素 | 不是 0 ✔ |
| `ffff…` 定稿 2000ms + 一步在跑 | 2000ms + 未定稿 | `TTFT 均值 2.0 s`，`data-state=running` | 只对已定稿步求均值 ✔ |
| `cccc…` 唯一步首块未到、无 usage | 无样本、`running=true` | **无 `usage-ttft`；整行只剩「—」** | **I-1** |

`cccc…` 的页面实况（探针日志原文）：

```
LIVE_USAGE_BAR "—"
LIVE_TTFT_COUNT 0
LIVE_EMPTY_COUNT 1
```

原因在实现里可定位：`shell/src/components/UsageBar.tsx:104` 在 `report.hasUsage === false` 时只渲染 `usage-empty`（「—」）与速率，TTFT 组整块不渲染。也就是说「首块还没到」这个最常见的流式瞬间，用户看到的不是「…」而是没有 TTFT。只有「已有带 usage 的定稿步 + 还有一个未定稿步 + 定稿步都缺首块」这种组合才走得到 `…`。

### 2. 轮标题响应范围 —— 通过

坐标点击（`page.mouse.click`，1440×900，`0123…` 会话含工具轮）：

| 点击位置 | `data-open` / `aria-expanded` |
|---|---|
| 事件语义图标中心 | 保持 `false` ✔ |
| 箭头中心 | 保持 `false` ✔ |
| 标题与箭头之间的行内空白 | 保持 `false` ✔ |
| 整行行尾空白（块右缘 -12px） | 保持 `false` ✔ |
| 标题文字 | `false → true → false` ✔ |

- `aria-expanded` 只挂在标题按钮：`turn-block` 内带 `aria-expanded` 的元素数 = **1**，`turn-group` 自身 `aria-expanded` = `null`。
- 整行 hover 无背景色：图标 / 箭头 / 行内空白 / 行尾空白 / 标题文字五处 hover，`getComputedStyle(turn-group).backgroundColor` 全程 `rgba(0, 0, 0, 0)`；CSS 侧 `shell.css` 中 `.turn` / `.turn-head` 没有任何 `:hover` 规则。唯一的 hover 反馈是标题文字升色（`label-secondary → label-primary`），且只在指针落在文字按钮上时发生。

### 3. 时间轴 —— 通过

| 判据 | 实测 |
|---|---|
| 三档长度 | 常态 **5px** → hover **9px** → 选中 **13px**（`getBoundingClientRect().width`，带 `expect.poll` 等过渡落定）✔ 选中 > hover > 常态 |
| 气泡只在 hover | 常态 `timeline-preview` count=0；hover 出现；点击后把指针移开 → count=0 且 `aria-current/ data-selected=true` ✔ |
| 气泡排版 | 时间在顶部（`time.top < user.top < answer.top`）、三者左缘差 <1px、用户摘要 `font-weight 400 / 12px`、回答摘要 `11px` 且颜色弱化为 `rgb(129,133,140)`、`text-align: left` ✔ |
| 点击定位 | `SCROLL_STATE {"beforeScroll":629,"scrollTop":565,"offset":12}`，目标行落在画布上缘 12px 处 ✔ |
| Tab 聚焦只有焦点环 | 键盘 Tab 落到刻度上：`:focus-visible=true`、`outline 1px solid rgb(173,178,184)`（= `--label-tertiary`）、`outline-offset 2px`、`background rgba(0,0,0,0)`、无气泡 ✔ |

气泡内时间文案实测为 `12 月 10 日 08:00`（`stampTime` 带日期），已提交证据图 `timeline-hover-1440.png` 中同样是「12 月 18 日 12:24」置顶。

### 4. 证据开关 —— 通过

- 不带 `E2E_EVIDENCE=1` 跑全量 e2e 后：

```
git status --short          → 空（0 行）
git status --porcelain docs/verification | wc -l → 0
git status --ignored 里只有 shell/dist、shell/.e2e、shell/test-results、__pycache__
```

- 反向确认开关有效：`E2E_EVIDENCE=1 npx playwright test -c playwright.config.ts session-hierarchy-audit` → `5 passed`，且只重写了 `hierarchy-1440.png`、`hierarchy-720.png` 两张（其余 provider/settings 图字节相同）。验证完已 `git checkout -- docs/verification` 还原，`git status` 回到 0 行。

### 5. 门禁复跑（实测数字）

| 门禁 | 命令 | 结果 |
|---|---|---|
| 类型 | `npx tsc --noEmit` | 退出码 **0** |
| 构建 | `npm run build` | 退出码 **0**；dist：`index.css 75.22 kB`、`index.js 395.97 kB`，`✓ built in 1.93s` |
| 单测 | `UV_FROZEN=1 npx vitest run` | **87 文件 / 694 用例全过**（40s 左右） |
| e2e | `UV_FROZEN=1 npx playwright test -c playwright.config.ts` | **82 passed / 5 skipped，退出码 0**，3.5 分钟 |

补充说明（不是缺陷，但必须写清）：
- 直接 `npx vitest run`（不带 `UV_FROZEN=1`）会红 1 条：`tests/core/kernel-diff.test.ts` 调 `uv run --project ..`，本机 uv 重新解析依赖时因上游 `aiohttp 4.0.0a0` 被 yank 报 `No solution found`。**`origin/main` 上 `uv lock --check` 与 `uv run` 同样失败**（已在 main worktree 复现），且 `gates.yml:165` 本就写明这道门禁带 `UV_FROZEN: "1"`。属环境性，不是本分支引入。
- 5 skipped 全部来自 `shell/e2e/session-hierarchy-audit.spec.ts`（`test.skip(!EVIDENCE)` 的 5 条证据用例），与「默认不写盘」一致。

### 6. 规格校验 —— 通过（就判据本身）

```bash
npx --yes @fission-ai/openspec@2.4.1 validate interaction-summary-collapse
→ Change 'interaction-summary-collapse' is valid       退出码 0
   ⚠ ×3  Requirement text is very long (>500 characters)

npx --yes @fission-ai/openspec@2.4.1 validate interaction-summary-collapse --strict
→ Change 'interaction-summary-collapse' has issues      退出码 1
   ⚠ …「轮标题与过程行（两层）」
   ⚠ …「过程状态行与轮完成折叠」
   ⚠ …「Goal 目标区与轮次」
   无任何 [ERROR]
```

即：`--strict` 的失败**只剩**「Requirement 文本 >500 字符」这一类长度告警，与开发自述一致；`8af36696` 补回的场景（`点开父行不解开子行`）确实让结构 ERROR 消失。

但结构校验管不到语义，实测到的漂移见 I-2 / I-3。

### 7. 视觉（computed style 逐项对表）—— 通过

| 元素 | 实测 computed | 源码声明 | 判定 |
|---|---|---|---|
| `.timeline-dash` 常态 | `5px / 2px / radius 1px / rgb(129,133,140)` | `5px、2px、1px、rgb(var(--label-caption))` | ✔ |
| 同上 hover | `9px / rgb(207,211,214)` | `9px、rgb(var(--label-secondary))` | ✔ |
| 同上选中 | `13px / rgb(249,250,251)` | `13px、rgb(var(--label-primary))` | ✔ |
| `.timeline-preview` | `bg rgba(48,49,54,0.9) / radius 10px / padding 8px 10px / 内描边 0.5px` | `var(--menu-fill)`=同一值、`10px`、`8px 10px`、`inset 0 0 0 0.5px var(--border-l2)` | ✔ |
| `.timeline-time/user/answer` | `11px / 12px 400 / 11px`，颜色 `caption / primary / caption` | 同 | ✔ |
| `.timeline-tick` | `14×12 / radius 3px / padding 0` | 同 | ✔ |
| `.turn-head` | 背景 `rgba(0,0,0,0)`、`padding-top 2px`、`gap 8px`、`min-height 24px` | 同 | ✔ |
| `.turn-title` / `.turn-mark` / `.turn-chev` | `13px 500 rgb(207,211,214)` / `16×16 rgb(207,211,214)` / `16×16 rgb(129,133,140)` | 同 | ✔ |
| `.turn-stats` | `padding-left 24px / 11px / rgb(129,133,140) / gap 4px` | 同 | ✔ |
| 标题按钮 focus 环 | 键盘聚焦后 `:focus-visible=true`、`outline 1px solid rgba(255,255,255,0.16)`（=`--border-l3`）、`offset 2px`、`radius 4px` | 同 | ✔ |
| 刻度焦点环 | 同上，`rgb(173,178,184)`、`radius 3px`、无 box-shadow | 同 | ✔ |

颜色全部落在 `shell/src/index.css` 的主题 token 上（`--label-primary 249 250 251` / `--label-secondary 207 211 214` / `--label-tertiary 173 178 184` / `--label-caption 129 133 140` / `--menu-fill rgba(48,49,54,0.9)`），没有裸色值。证据截图在 `docs/verification/session-hierarchy-dsh/`（10 张 + `verification.md`），已抽看 `hierarchy-1440.png`（底部有 `TTFT 均值 5 ms`、轮标题左对齐图标+文字+箭头）与 `timeline-hover-1440.png`（刻度、时间置顶、用户摘要亮、回答摘要弱）。

**但过渡不生效（I-4）**：

```
DASH_TRANSITIONS {"property":"all","duration":"0s","timing":"ease"}
TURN_TRANSITIONS {"chev":{"property":"all","duration":"0s"}}
```

`transition: width var(--duration-fast) …` 里的 `--duration-fast` 在出货 CSS（`shell/src/index.css`）**从未定义**——全仓只有 `docs/prototype/tokens.css:67` 定义过；`index.css:208` 只有 `--duration-base: 200ms`。变量缺失使整条 `transition` 计算值失效，回落到初始值 `all / 0s`。`shell/src/shell.css` 里共 **32 处**引用它（含本轮新增的 `.timeline-dash` 与既有 `.turn-chev`），提交信息里的「宽度与颜色走过渡」「箭头旋转过渡」等于没生效。

### 8. 合入可行性 —— 通过（文本干净，语义也验过）

```bash
git merge-base HEAD origin/integration/nightly-2026-12-18  → 24db8fe4c7a796a719b05400f5f79d68056c0195
git rev-parse origin/integration/nightly-2026-12-18        → 1b15bcda3afa166b3c68f183073c5a59ecbf0964
git rev-list --count origin/integration/nightly-2026-12-18..HEAD  → 15（本分支独有）
git rev-list --count HEAD..origin/integration/nightly-2026-12-18  → 6（nightly 独有）
git merge-tree --write-tree HEAD origin/integration/nightly-2026-12-18
→ 退出码 0，树 333429b140bd56e4372c28ffb14f8b81fbcdd071（无冲突、无冲突文件清单）
```

- nightly 独有 6 个提交全是应用图标/打包（`49ba8d6a`、`fb240823`、`ac8b590c`、`1b15bcda` 等），`git diff --stat HEAD...nightly -- shell` **为空**，不碰壳层用例。
- 语义侧：把试合树落到临时目录后复跑 `npx tsc --noEmit` → **0**，`UV_FROZEN=1 npx vitest run` → **87 文件 / 694 用例全过**。
- 关于 `turn-group` 从 button 改成 div：全仓（含全部 107 个远端分支）搜索，**没有任何分支**直接用 `getByTestId("turn-group").click()/press()/focus()`、也没有 `getByRole` 计数、`tagName`、`toHaveAttribute("aria-expanded")` 落在 `turn-group` 自身；各处都是 `turn-group` 内再找 `button[aria-expanded]` 或 `turn-title-button`，与 div 结构兼容。`v5-interaction` 那种点 `turn-group-title`（span）的写法靠冒泡仍然成立。
- 需要留意（非阻塞）：`turn-group-meta` 这个 testid 在 merge-base（`24db8fe`）与 main 上还有**正向**断言（`s1-conversation.spec.ts:133`、`v1-visual.spec.ts:231`、`TurnGroup.test.tsx:203/219/222`），本分支已把这些文件改到位（试合树里 `turn-group-meta` 只剩「必须不存在」的反向断言），所以本次与 nightly 合并不炸；但**尚未合入 nightly 的其它分支**（逐支 grep 107 个远端分支，`agent-team-roadmap-baseline`、`app-auto-update`、`app-icon`、`attachments-*` 等仍在正向断言它）还是旧结构，轮到它们合并时要各自改，不能假定「merge-tree 干净」等于「语义干净」。

## 二、ISSUES 明细（可直接开问题单）

**I-1 TTFT「…」在真实流式状态不可达**
- 复现：合成会话 `cccc…`（`model/request` 之后既无 `assistant/chunk` 也无 `model/response`，等价于「首块还没到」），打开会话 → 底部只有 `—`，`usage-ttft` 元素不存在。
- 期望：判据与提交自述都是「流式中标 running 并显示「…」」。
- 证据：`evidence/probe.log`（`LIVE_USAGE_BAR "—"` / `LIVE_TTFT_COUNT 0`）；实现点 `shell/src/components/UsageBar.tsx:104`。
- 建议：`hasUsage === false` 分支也要把 TTFT 组渲染出来（值为「…」），或改判据为「无 usage 时不显示 TTFT」。

**I-2 规格 ↔ 实现漂移（`interaction-summary-collapse`）**
- 规格仍要求展开态统计含 `1 轮`：`openspec/changes/interaction-summary-collapse/specs/web-shell/spec.md:49`（SHALL）、`:65`（Scenario）、`tasks.md:36`（M3 打勾）。
- 实现已删除（本轮 `34352171`），实测 `turn-stats` 文本：`1 步 · 1 次工具调用 · 0 个文件 · 回合均值 60 token/s`。
- 规格仍把 `turn-group` 描述成按钮：`spec.md:45`「每条 `turn/start` 产生一个轮标题按钮（`turn-group`）」、`:163` 同义；实现里 `turn-group` 是 `div`，按钮是 `turn-title-button`（`shell/src/components/TurnGroup.tsx:111-145`）。
- 影响：`openspec validate` 通过（只管结构），但本仓「规格 ↔ 实现」两轴是归档门禁；按现状归档等于把错的规格落进主规格。

**I-3 TTFT 与时间轴没有规格增量**
- `grep -rn "TTFT\|时间轴" openspec/specs openspec/changes` 只命中历史归档，本 change 的 delta 里没有 TTFT 均值、没有左侧时间轴刻度的 Requirement/Scenario。
- 影响：两个新用户可见能力没有可判的规格，后续「规格 ↔ 实现」门禁与 UAT 场次表都覆盖不到。

**I-4 过渡声明失效**
- `--duration-fast` 出货 CSS 未定义（定义只在 `docs/prototype/tokens.css`），`shell/src/shell.css` 32 处 `transition: … var(--duration-fast) …` 全部失效。
- 实测：`.timeline-dash`、`.turn-chev` 的 `transition-property/duration = all / 0s`。
- 影响：本轮「刻度宽度与颜色走过渡」「箭头旋转过渡」观感都是瞬变；属存量坏味道，但新代码继续沿用。

**I-5 `--all --strict` 仍有一条真 ERROR（本轮范围外）**
- `openspec validate --all --strict`：`Totals: 8 passed, 31 failed (39 items)`，其中唯一 `[ERROR]` 是
  `change/composer-attachments-vision` 的 `host-protocol` MODIFIED「宿主协议 v1 的冻结面」漏了主规格仍有的场景「注释心跳不改变版本」（同时多加了「附件端点只接受 POST」）。这与 `8af36696` 在 `interaction-summary-collapse` 修的同类问题一模一样，属复发。
- 该项目归档条件写的是 `openspec validate --all --strict` 全绿，因此在它修掉之前，整支分支的归档门禁不满足（与本轮 6 项无因果关系）。

## 三、观察（不计入问题，但需知情）

1. 点击刻度后指针若仍停在刻度上，气泡仍在（因为那是 hover）——「选中不出气泡」按「选中本身不产生气泡」理解成立；移开即消失。
2. `docs/verification/session-hierarchy-dsh/verification.md` 的「重新生成」只写了 `session-hierarchy-audit`，而 `timeline-hover-1440.png` / `timeline-selected-720.png` 由 `v18-timeline.spec.ts` 产出，照该命令重拍不会更新时间轴证据图。
3. e2e 里的 `issue-9` 指标是自带观测输出（`longTasks:0`、`maxStallMs:45.5`），不影响门禁判读。

## 四、未验证项（明确没做，不要当已通过）

1. **真实端点那一半**：本轮判据只列壳层四道，未接真实 provider 端点跑；host 的 mock/fixture 只覆盖单元与冒烟。
2. **Python 侧四道门禁**（`pytest` / 覆盖率地板 / `mypy --strict` / `ruff`）本轮未跑（不在派单的 6 项判据内；该分支改动确实以壳层为主，但 Python 侧仍有文件差异）。
3. **变异测试**与**独立代理 UAT 场次表**（`docs/verification/<change>-uat.md`、`-mutation.md`）本轮未执行，也未核对是否已填。
4. **人眼观感**：只对 computed style 与已提交截图做了核对，未做真人视觉确认（缩放/字体渲染/动画流畅度）。
5. **三端 CI**（`gates (ubuntu/windows/macos)`）只能在 GitHub 跑，本地只跑了 Linux 单端。
6. **`E2E_EVIDENCE=1` 全量**：只对 `session-hierarchy-audit` 做了开/关双向验证，未把带开关的全量套件跑一遍（会把 `docs/verification` 下多个 change 目录一起重写）。

## 五、复现方式

```bash
# 0) 环境
source /trae/shared/agv2_dc7d3d02ebdd6693d52c04b674c427764ef2f6e8/ssh-rd/env.sh
git clone git@github.com:vincento666/mini-harness.git repo && cd repo
git checkout change/session-hierarchy-dsh      # a1f567a8
cd shell && npm ci --no-audit --no-fund && cd .. && uv sync --frozen

# 1) 四道门禁
cd shell && npx tsc --noEmit && npm run build && UV_FROZEN=1 npx vitest run \
  && UV_FROZEN=1 npx playwright test -c playwright.config.ts

# 2) 独立复算 + 页面探针（自起 host/web，端口 19511/19521）
python3 evidence/make.py                       # 造 8 个合成会话
python3 evidence/recompute.py                  # 独立复算 TTFT
UV_FROZEN=1 npx playwright test -c evidence/playwright.probe.config.ts   # 4 条探针

# 3) 规格
npx --yes @fission-ai/openspec@2.4.1 validate interaction-summary-collapse
npx --yes @fission-ai/openspec@2.4.1 validate interaction-summary-collapse --strict

# 4) 试合
git merge-tree --write-tree HEAD origin/integration/nightly-2026-12-18
```

（`evidence/` 下的探针与脚本都是验收侧自写，未放进仓库、未改动任何产品代码；验证期间对 `docs/verification` 的唯一写盘已用 `git checkout --` 还原，`git status` 为空。）
