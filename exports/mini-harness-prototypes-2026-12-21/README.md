# mini-harness 原型图 · 最新一版打包（2026-12-21）

**结论**：最新一版原型是 `docs/prototype/` 的树 `243bc796`，最后改动于 **2026-12-20 03:08:43 +0800**（commit `91920d14`），全仓 13 个 ref 指向同一棵树，没有更新的版本。本包以这一版为主集（71 文件），另附唯一覆盖「12 场景」的验收截图组（12 张 + 6 张原型对照 + metrics），并把两套已被取代的旧迭代放进 `history-superseded/` 备查。

打包方式：**只读**。全部通过 `git archive` / `git cat-file` 从远端引用取快照，共享盘文件只做复制；**没有 checkout、没有改仓库里任何已跟踪文件、没有提交、没有推送**。仓库工作树唯一变化是新增本目录（`?? exports/`，未跟踪）。

---

## 1. 「最新一版」怎么判定的

**覆盖标尺**用 `docs/design/dsh-alignment-mini-signature.md` §5.1 的 12 个场景（1440×7、720×2、460×2、1364×1；每场景深/浅各一张，共 24 张为满编）。这份文档本身也随包附在 `docs/design/`。

**时间轴**：git 不保存工作区 mtime，因此用「该文件最后一次被提交的时间」当修改时间；共享盘用文件系统 mtime。只看 `docs/prototype`、`.acceptance`、以及各类 `*.html / *.svg / *.png` 的落点。

**扫描范围**：先 `git ls-remote` 拿到 298 个远端分支，`git fetch` 全部抓成远端引用，再连同本地分支与全部标签逐个取 `docs/prototype` 的树哈希去重。

| 树哈希 | 指向的 ref 数 | 该树对应时间 | 判定 |
|---|---|---|---|
| `243bc796` | 13 | 2026-12-20 03:08:43 | **最新，本包主集** |
| `da598e30` | 3 | 2026-12-20 02:41:37 | 上一轮，被取代 |
| `ed4396f0` | 6 | 2026-12-18 23:25:33 | 更早，被取代 |
| `559ca6f9` | 286 | 2026-12-17 | 12-17 版，被取代 |
| `fc0f649c` | 1 | 2026-12-19 23:20:21 | 单分支中间态（review 分支） |
| `1ac98334` | 1 | 2026-12-17 23:39:43 | 单分支中间态（docs/prototype-sync） |

最新树的 13 个 ref = 6 个 change 分支 + 1 个集成分支 + 6 个 nightly 标签：`change/ui-dsh-residual-alignment`（分支头 `f116fac4`）、`change/portal-composer-selection-feedback`、`change/portal-turn-header-spacing`、`change/prompt-overhead-trim`、`change/session-continuation`、`change/shell-reasoning-effort`、`integration/nightly-2026-12-20`，以及 `nightly-20261220-1b03ee7 / 2f5398d / 68ded2f / 7ebdfcb / c0a16c1 / db50b9f`。

**树内部的修改时间分层**（同一迭代但不是同一天，故在「已知缺口 7」里提示截图与 HTML 不同步）：

| 部分 | 最后一次提交 | 时间 |
|---|---|---|
| `docs/prototype/app.css`、`tokens.css` | `91920d14` | 2026-12-20 03:08:43 |
| `docs/prototype/scenes/*.html` | `9afff7d4` | 2026-12-18 23:25:33 |
| `docs/prototype/screenshots/*.png`、`index.html`、`app.js` | `7eace213` | 2026-12-17 02:21:41 |

---

## 2. 目录结构（保留相对路径）

```
mini-harness-prototypes-2026-12-21/
├── README.md                                   本文件
├── MANIFEST.sha256                             全包 SHA256 清单（219 条，覆盖除自身外全部文件）
├── docs/                                       主集，按仓库原相对路径存放
│   ├── prototype/                              最新一版静态原型（71 文件，3.9 MB）
│   │   ├── index.html                          17 场景索引页
│   │   ├── app.css / app.js / tokens.css / tokens.json
│   │   ├── scenes/                             17 个场景页
│   │   └── screenshots/                        49 张原型截图
│   └── design/dsh-alignment-mini-signature.md  12 场景定义（判定依据）
├── scenario-acceptance-12/                     12 场景验收组（19 文件，1.4 MB）
│   ├── 01..14-*.png                            12 张真实壳截图
│   ├── s05/s07/s10/s13/s14/s16-prototype.png   6 张静态原型对照图
│   └── metrics.json                            采集到的 computed style
└── history-superseded/                         已被取代的旧迭代，仅供比对
    ├── shared-ui-preview-20261217/             共享盘导出（72 文件，4.0 MB）
    └── attachments-proto-20261216/             12-16 导出包解开的 proto/（55 文件，3.9 MB）
```

---

## 3. 来源明细

| 组 | 包内路径 | 来源 ref | commit | 提交时间 | 文件数 | 体积 |
|---|---|---|---|---|---|---|
| 主集：最新原型 | `docs/prototype/` | `origin/change/ui-dsh-residual-alignment`（树 `243bc796`） | `91920d14` | 2026-12-20 03:08:43 +0800 | 71 | 3.9 MB |
| 判定依据 | `docs/design/dsh-alignment-mini-signature.md` | 同上（分支头） | `f116fac4` | 2026-12-20 03:34:57 +0800 | 1 | 22 KB |
| 12 场景验收组 | `scenario-acceptance-12/` | `origin/trae/agent-9bc585891cbcc5e5`（原路径 `.acceptance/shell-ui-dsh-alignment-2026-12-17/`） | `f40c1280` | 2026-12-17 09:28:12 +0800 | 19 | 1.4 MB |
| 旧迭代 A（共享盘） | `history-superseded/shared-ui-preview-20261217/` | 共享盘 `/trae/shared/agv2_8c6f.../ui-preview`，无对应 commit（该副本 32 个文件与最新树不同，属当时沙箱本地改动） | — | 文件 mtime 2026-12-17 00:21–00:25 | 72 | 4.0 MB |
| 旧迭代 B（分支内导出包） | `history-superseded/attachments-proto-20261216/` | `origin/trae/agent-4197a2a3f47e0d08` 的 `.attachments/.../mini-harness-prototype.zip`（3.4 MB） | `d17d2732` | zip 内时间 2026-12-16 10:25–10:28 | 55 | 3.9 MB |

**主集原型 17 个场景页**（`index.html` 可作入口，直接用浏览器打开）：

`01` 首次启动·预设 · `02` 首次启动·自定义 · `03` 首次启动·高级 · `04` 访问令牌弹窗 · `05` 开始页·无会话 · `06` 开始页·窄屏 · `07` 消息流 · `08` 思考与工具运行 · `09` 工具失败折叠 · `10` 审批与沙箱 · `11` 会话列表状态 · `12` 设置·模型服务 · `13` 模型列表三态 · `14` 上下文与用量 · `15` 连接错误 · `16` 完全访问受限 · `17` 新建会话浮窗。

---

## 4. 12 场景 ↔ 包内文件对照

| # | 视口 | 场景 | 验收截图（真实壳） | 原型场景页 | 状态 |
|---|---|---|---|---|---|
| 1 | 1440×900 | 空态 hero | `01-empty-1440.png` | `05-empty-shell-desktop.html` | 有 |
| 2 | 1440×900 | 会话（含工具行/统计行） | `02-chat-1440.png` | `07-chat-message-flow.html`、`14-context-usage.html` | 有 |
| 3 | 1440×900 | 工具卡展开 | `03-tool-expanded-1440.png` | `08-thinking-tool-running.html` | 有 |
| 4 | 1440×900 | 轨迹 | `04-trajectory-1440.png` | **无对应场景页** | 半缺 |
| 5 | 1440×900 | 设置 | `05-settings-1440.png` | `12-settings-model-service.html`、`13-model-list-states.html` | 有 |
| 6 | 1440×900 | 错误（工具级 + 协议级） | **缺** | `09-tool-failed-collapsed.html`（工具级）、`15-connection-error.html`（协议级） | 缺图 |
| 7 | 1440×900 | 审批待决 | `07-approval-1440.png` | `10-approval-sandbox.html` | 有 |
| 8 | 1440×900 | 加载（首屏骨架 + 发送中） | **缺** | **无骨架页**（`08` 只有运行态） | 缺页缺图 |
| 9 | 720×900 | 空态 + 会话 | `09-empty-720.png`、`10-chat-720.png` | `06-empty-shell-narrow.html` | 有 |
| 10 | 720×900 | 设置 / 菜单 | 仅 `06-model-menu-1440.png`（1440） | `12`/`13`（1440 版式） | 720 版缺 |
| 11 | 460×900 | 空态 + 会话 | `12-empty-460.png`、`13-chat-460.png` | 沿用 `06`（720 设计） | 460 版缺 |
| 12 | 1364×980 | 空态 | `14-empty-1364.png` | 沿用 `05`（1440 设计） | 1364 版缺 |

`scenario-acceptance-12/sNN-prototype.png` 是验收时并排用的静态原型对照图（图上带「静态原型 · 非真实运行」角标）。注意文件名里的 `05/07/10/13/14/16` 是**原型场景页编号**（`scenes/05-…` 等），不是上表的 12 场景序号。

---

## 5. 已知缺页 / 缺口

1. **浅色主题整体缺失**：12 场景要求深/浅各一张（满编 24 张），现有 12 张验收图与原型 PNG 全是深色，浅色副本 0 张。
2. **场景 6（错误）没有验收截图**：验收组编号 06 被 `06-model-menu-1440.png` 占用，工具级与协议级错误都没有实拍。
3. **场景 8（加载）既无截图也无原型页**：首屏骨架、发送中两个状态在 17 个场景页里没有对应页面。
4. **场景 4（轨迹）没有原型 HTML**：只有验收截图 `04-trajectory-1440.png`，静态原型未画轨迹视图。
5. **场景 10（720 设置/菜单）**：只有 1440 的模型菜单图，720 断点下的浮层/抽屉没拍。
6. **460 / 1364 没有专门版式**：原型只有 720 窄屏页，460 与 1364 复用 720/1440 场景页渲染。
7. **原型 PNG 与 HTML 不同步**：HTML/CSS 最后改于 2026-12-20 03:08（`app.css`、`tokens.css`、`07/08/09/10/12/14/16` 七个场景页共 9 文件），但 `screenshots/` 下的 PNG 停在 2026-12-17 02:21，这 9 处改动没有新截图。
8. **说明/标注文件在后续迭代中消失**：12-16 导出包里有 `proto/README.md`、`annotations.json`、`features.md`、`flows.md` 四份标注文档，最新树的 `docs/prototype/` 已不含它们，最新版没有等价说明（原件保留在 `history-superseded/attachments-proto-20261216/`）。
9. **没有 SVG 设计稿**：仓库唯一的 SVG 是 `docs/kapok-dot-icon.svg`（应用图标，非界面设计稿），不属于原型图，未纳入。

---

## 6. 未纳入本包的范围项

| 项 | 数量/位置 | 不纳入的理由 |
|---|---|---|
| 12-17 / 12-18 / 12-19 的旧原型树 | `history-superseded/` 之外另有 5 棵旧树 | 已被 12-20 版取代；旧导出只留两份形态不同的做比对 |
| 分析报告 HTML | `docs/analysis-*.html` 5 份 | 调研报告，不是界面原型 |
| DSH 图集/蓝图 HTML | `docs/dsh-reference/*.html` 4 份 | 上游架构图集，不是 mini 原型 |
| 壳的 UAT 截图 | `docs/verification/shell-v1..v6*/` 共 69 张 PNG | 属验收证据而非原型图；需要可另打一包 |
| 应用图标资源 | `docs/verification/app-icon/`、`docs/kapok-dot-icon.svg` | 图标/品牌资源，不是界面原型 |

---

## 7. 文件清单

主集与验收组逐文件列在下方（历史组见 `MANIFEST.sha256`）。

### 7.1 主集 `docs/prototype/`（71 文件）

| 文件 | 大小 |
|---|---|
| `docs/prototype/app.css` | 63KB |
| `docs/prototype/app.js` | 27KB |
| `docs/prototype/index.html` | 9.3KB |
| `docs/prototype/scenes/01-first-run-preset.html` | 11KB |
| `docs/prototype/scenes/02-first-run-custom.html` | 8.4KB |
| `docs/prototype/scenes/03-first-run-advanced.html` | 8.9KB |
| `docs/prototype/scenes/04-access-token-modal.html` | 13KB |
| `docs/prototype/scenes/05-empty-shell-desktop.html` | 44KB |
| `docs/prototype/scenes/06-empty-shell-narrow.html` | 44KB |
| `docs/prototype/scenes/07-chat-message-flow.html` | 56KB |
| `docs/prototype/scenes/08-thinking-tool-running.html` | 56KB |
| `docs/prototype/scenes/09-tool-failed-collapsed.html` | 52KB |
| `docs/prototype/scenes/10-approval-sandbox.html` | 53KB |
| `docs/prototype/scenes/11-session-list-states.html` | 36KB |
| `docs/prototype/scenes/12-settings-model-service.html` | 54KB |
| `docs/prototype/scenes/13-model-list-states.html` | 48KB |
| `docs/prototype/scenes/14-context-usage.html` | 52KB |
| `docs/prototype/scenes/15-connection-error.html` | 45KB |
| `docs/prototype/scenes/16-restricted-access.html` | 53KB |
| `docs/prototype/scenes/17-new-session-panel.html` | 47KB |
| `docs/prototype/screenshots/00-index.png` | 31KB |
| `docs/prototype/screenshots/01-first-run-preset.png` | 100KB |
| `docs/prototype/screenshots/02-first-run-custom.png` | 92KB |
| `docs/prototype/screenshots/03-first-run-advanced.png` | 81KB |
| `docs/prototype/screenshots/04-access-token-modal.png` | 118KB |
| `docs/prototype/screenshots/05-empty-shell-desktop.png` | 66KB |
| `docs/prototype/screenshots/05-flat.png` | 39KB |
| `docs/prototype/screenshots/05-portal-1440.png` | 66KB |
| `docs/prototype/screenshots/05-portal-720.png` | 36KB |
| `docs/prototype/screenshots/05-portal-760.png` | 36KB |
| `docs/prototype/screenshots/05-portal-closeup.png` | 41KB |
| `docs/prototype/screenshots/05-profile.png` | 47KB |
| `docs/prototype/screenshots/05-sidebar.png` | 43KB |
| `docs/prototype/screenshots/06-empty-shell-narrow.png` | 36KB |
| `docs/prototype/screenshots/06-portal-1440.png` | 65KB |
| `docs/prototype/screenshots/06-portal-760.png` | 36KB |
| `docs/prototype/screenshots/07-chat-message-flow-expanded.png` | 144KB |
| `docs/prototype/screenshots/07-chat-message-flow.png` | 127KB |
| `docs/prototype/screenshots/07-collapsed.png` | 127KB |
| `docs/prototype/screenshots/07-fold-arrow.png` | 2.9KB |
| `docs/prototype/screenshots/07-message-flow.png` | 76KB |
| `docs/prototype/screenshots/07-more-menu.png` | 15KB |
| `docs/prototype/screenshots/07-session-head-right.png` | 3.4KB |
| `docs/prototype/screenshots/07-top-right.png` | 16KB |
| `docs/prototype/screenshots/07-turn-collapsed.png` | 8.4KB |
| `docs/prototype/screenshots/07-turn-expanded.png` | 49KB |
| `docs/prototype/screenshots/07-turn-hover.png` | 11KB |
| `docs/prototype/screenshots/07-user-fold.png` | 33KB |
| `docs/prototype/screenshots/08-live-step.png` | 28KB |
| `docs/prototype/screenshots/08-running-collapsed.png` | 103KB |
| `docs/prototype/screenshots/08-running-expanded.png` | 125KB |
| `docs/prototype/screenshots/08-running-label.png` | 11KB |
| `docs/prototype/screenshots/08-running-row.png` | 11KB |
| `docs/prototype/screenshots/08-thinking-tool-running.png` | 103KB |
| `docs/prototype/screenshots/09-tool-failed-collapsed.png` | 89KB |
| `docs/prototype/screenshots/10-approval-closeup.png` | 24KB |
| `docs/prototype/screenshots/10-approval-sandbox.png` | 101KB |
| `docs/prototype/screenshots/11-session-list-states.png` | 81KB |
| `docs/prototype/screenshots/11-sidebar-hover.png` | 46KB |
| `docs/prototype/screenshots/12-profile.png` | 46KB |
| `docs/prototype/screenshots/12-settings-model-service.png` | 113KB |
| `docs/prototype/screenshots/13-model-list-states.png` | 122KB |
| `docs/prototype/screenshots/14-bottom-bar.png` | 65KB |
| `docs/prototype/screenshots/14-context-ring.png` | 19KB |
| `docs/prototype/screenshots/14-context-usage.png` | 104KB |
| `docs/prototype/screenshots/15-connection-error.png` | 95KB |
| `docs/prototype/screenshots/16-restricted-access.png` | 100KB |
| `docs/prototype/screenshots/17-new-session-dialog.png` | 45KB |
| `docs/prototype/screenshots/17-new-session-panel.png` | 100KB |
| `docs/prototype/tokens.css` | 2.8KB |
| `docs/prototype/tokens.json` | 2.1KB |

### 7.2 场景验收组 `scenario-acceptance-12/`（19 文件）

| 文件 | 大小 |
|---|---|
| `scenario-acceptance-12/01-empty-1440.png` | 50KB |
| `scenario-acceptance-12/02-chat-1440.png` | 59KB |
| `scenario-acceptance-12/03-tool-expanded-1440.png` | 68KB |
| `scenario-acceptance-12/04-trajectory-1440.png` | 75KB |
| `scenario-acceptance-12/05-settings-1440.png` | 96KB |
| `scenario-acceptance-12/06-model-menu-1440.png` | 88KB |
| `scenario-acceptance-12/07-approval-1440.png` | 74KB |
| `scenario-acceptance-12/09-empty-720.png` | 31KB |
| `scenario-acceptance-12/10-chat-720.png` | 39KB |
| `scenario-acceptance-12/12-empty-460.png` | 28KB |
| `scenario-acceptance-12/13-chat-460.png` | 35KB |
| `scenario-acceptance-12/14-empty-1364.png` | 50KB |
| `scenario-acceptance-12/metrics.json` | 52KB |
| `scenario-acceptance-12/s05-prototype.png` | 66KB |
| `scenario-acceptance-12/s07-prototype.png` | 127KB |
| `scenario-acceptance-12/s10-prototype.png` | 101KB |
| `scenario-acceptance-12/s13-prototype.png` | 124KB |
| `scenario-acceptance-12/s14-prototype.png` | 104KB |
| `scenario-acceptance-12/s16-prototype.png` | 100KB |

### 7.3 历史组（仅计数，逐文件见 MANIFEST）

| 目录 | 文件数 | 体积 |
|---|---|---|
| `history-superseded/shared-ui-preview-20261217` | 72 | 4.0M |
| `history-superseded/attachments-proto-20261216` | 55 | 3.9M |

---

## 8. 校验与复现

**校验**：包根目录执行 `sha256sum -c MANIFEST.sha256`（除 `MANIFEST.sha256` 自身外全部覆盖）。

**查看**：`docs/prototype/index.html` 是 17 场景索引页，直接双击用浏览器打开即可；原型全是本地静态文件（`app.css` / `app.js` / `tokens.css`），无外部 CDN 依赖，离线可看。页内「反馈」链接指向 GitHub issue 模板、以及 `https://api.deepseek.com` 等示意地址，只作文案，不会发起请求。

**复现**（在仓库工作区的任意只读克隆里执行，不改工作树）：

```bash
git fetch origin '+refs/heads/*:refs/remotes/origin/*'
mkdir -p /tmp/pkg && cd /tmp/pkg

# 主集：最新一版原型 + 12 场景定义
git -C <repo> archive refs/remotes/origin/change/ui-dsh-residual-alignment \
  docs/prototype docs/design/dsh-alignment-mini-signature.md | tar -x -C .

# 12 场景验收组
git -C <repo> archive refs/remotes/origin/trae/agent-9bc585891cbcc5e5 \
  .acceptance/shell-ui-dsh-alignment-2026-12-17 | tar -x -C /tmp/acc
mkdir -p scenario-acceptance-12
cp -a /tmp/acc/.acceptance/shell-ui-dsh-alignment-2026-12-17/. scenario-acceptance-12/
```

**定版复核命令**（换任何新分支后可重跑，判断是否有比 `91920d14` 更新的原型）：

```bash
for r in $(git for-each-ref --format='%(refname:short)' refs/remotes/origin refs/tags); do
  git cat-file -e "$r:docs/prototype" 2>/dev/null &&
    echo "$(git log -1 --format='%ci|%h' "$r" -- docs/prototype)|$r"
done | sort -r | head -5
```
