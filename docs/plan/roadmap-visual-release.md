# 到「可分发可用」：change 清单、里程碑与关键路径（2026-12-16）

> 只读规划文档：不含代码改动、不改 `docs/roadmap.md`、不新增 ADR、不归档 change。
> 基线：`main` = `dd45448`。本文件是**计划**，不是承诺；凡与 `docs/CURRENT.md`、`docs/roadmap.md` 冲突，以后两者为准。

## 0. 结论先行

- **还剩 18 个工作项**：16 个新 change + 2 个存量分支收尾（`change/ci-noise-and-red`、`change/shell-session-start`）。
- **3 个里程碑**：`D1` 解压一条命令起得来并走通首次引导 → `D2` 全量视觉对齐 → `D3` 可发布（签名 + 更新检查 + 发布门禁全绿）。
- **最快**：`D1` 3 个工作日、`D2` 8 个工作日、`D3` 12 个工作日（证书已在手、无外部阻塞）。
- **现实档**：`D1` 6–8 天、`D2` 20–23 天、`D3` 27–31 天。
- **单点最大风险不在代码量，在两条外部依赖**：① `main` 与 `trial/agent-rd` **没有共同祖先**（见 §1.4），沙箱轨只能重放，不能合并；② 签名/公证卡在用户侧证书。
- **最便宜的杠杆**：`P1`（`minihns start`）约 12 agent 小时就能把「四件事手工拼」变成「一条命令」，是 `D1` 的全部技术价值所在。

### 0.1 与需求口径的命名偏差（需人裁）

需求里的 `M1 / M2 / M3` 与 `docs/roadmap.md` 已占用的内核里程碑 `M1`–`M15`（M1 = 事件日志与回合循环，已 tagged）**同名不同义**。本文件改用 `D1 / D2 / D3`（Distribution-Ready）指代，对照关系：

| 需求口径 | 本文件 | 含义 |
|---|---|---|
| M1 | **D1** | 解压一条命令能起来并走通首次引导（不要求全量视觉对齐） |
| M2 | **D2** | 全量视觉 token / 圆角 / 边距 / 按钮 / hover / 布局对齐 dsh |
| M3 | **D3** | 可发布：签名 + 更新检查 + 发布门禁全绿 |

若人裁要求沿用 `M1–M3` 字面，需同时给内核里程碑改号；本文件不擅自定案。

---

## 1. 现状核实（2026-12-16，本机 clone 实测）

### 1.1 分支与提交

| ref | SHA | 与 `main` 的关系 | 备注 |
|---|---|---|---|
| `main` | `dd45448` | — | 单一根提交（2026-12-16 10:03 建的压缩历史） |
| `origin/trial/agent-rd` | `c1fbdfe8` | **无共同祖先**（§1.4） | 沙箱轨 S2–S5 在此，未进 `main` |
| `origin/change/shell-session-start` | `637922d7` | 领先 `main` 17 个提交 | 含 `provider_store.py`（282 行）与 `StartDialog.tsx` |
| `origin/change/shell-ui-visual-alignment` | `49f0dcaf` | 领先 `main` 4 个提交 | S0：两轮颜色 token + 截图证据 |
| `origin/change/ci-noise-and-red` | `c6237f5a` | 领先 `main` 6 个提交 | 三端矩阵 + auto-pr + 触发面收窄 |
| `origin/change/host-read-surface` | `22aa8636` | — | 与本计划无关，未评估 |

**偏差（相对交接口径）**：`change/shell-session-start` 现为 `637922d7`，交接里写的 `c0dc69c` 是它的**祖先**（`c0dc69c4` 之后还有两个修复提交：`637922d7` 清界面实现说明 + 修按钮组，`c0dc69c4` 遮罩 `backdrop-blur-md`）。引用该分支成果时应指 `637922d7`。

### 1.2 设计文档不在 `main`

`docs/design/dsh-alignment-mini-signature.md`（S0–S8 迁移顺序 + 12 场景截图验收 + §4 mini 签名层）**只存在于 `origin/trae/agent-e0b209dd282dd40b`**，`main`、`trial/agent-rd`、三个 `change/*` 都没有 `docs/design/`。

→ 这是 `D2` 的**第 0 号前置**：设计文档必须先落 `main`（否则 8 个视觉 change 没有可引用的判据源）。

### 1.3 壳门禁不在 CI 里

`main` 与 `change/ci-noise-and-red` 的 `.github/workflows/gates.yml` **只有 Python 四道**（pytest / coverage / mypy / ruff），`windows` + `ubuntu`（ci 分支加到 `macos`）。壳的 `typecheck` / `vitest` / `build` / Playwright 只在本地 `scripts/shell-gates.sh` 跑（525–536 vitest、48–52 E2E）。

→ 「三端 CI 全绿」目前**不覆盖 UI 回归**。`G1` 是 `D2` 的真实前置，不是可选项。

### 1.4 `main` 与 `trial/agent-rd` 无共同祖先

```
git merge-base origin/main origin/trial/agent-rd   # 退出码 1，无输出
main 根提交：dd454487a615…
trial 根提交：0b27bdbba505…
main 独有 1 个提交；trial 独有 1332 个提交；两树内容互有出入（101 文件、+4069/−2761）
```

→ 沙箱轨（S2 网络隔离 / S3 读隔离 / S4 Windows ACL / S5 macOS CI）**无法 merge 进 `main`**，只能按 change 重放。若 `D3` 的目标包含「远程/非 loopback 可达」，必须先补这一步，否则 `--os-write-deny` 在 main 上不完整（`write_deny_windows.py` 在 trial 有、main 无）。

### 1.5 一次 `start` 现在要手工拼四件事（实测）

```
uv run minihns host --http --port 19410                      # 进程 1，需 MINIHNS_HOST_TOKEN ≥32
MINIHNS_HOST_TOKEN=… MINIHNS_WEB_TOKEN=… uv run minihns web \
  --port 19420 --upstream http://127.0.0.1:19410 --static-dir shell/dist   # 进程 2
（还要先 npm run build 出 shell/dist）
（浏览器里再粘一次 web token）
```

其中 `MINIHNS_HOST_TOKEN` 是**服务令牌**（web 用它对 host 发请求，host 用它校验），`MINIHNS_WEB_TOKEN` 是**浏览器令牌**；两枚都 ≥32 字符（`cli/host.py:72`），代码只禁止「同一族内 previous 等于 current」，两枚互不相同是本计划建议而非现状约束。

源码依据：`src/mini_harness/cli/main.py:262-318`（两个子命令各自的 flag 表）、`cli/web.py:181-190`（`--upstream` 必填、非 loopback 必须 TLS）、`cli/web.py:136-156`（两枚 token 都要求 ≥ `MIN_TOKEN_LENGTH`=32，见 `cli/host.py:72`）、`cli/host.py:196-200`（`prepare_static_root(None)` 直接返回「不挂静态路由」）。

### 1.6 token 落点的口径修正（实测）

`shell/src/runtime/http.ts:33-41`：`readToken()` / `writeToken()` 用的是 **`localStorage`（`TOKEN_KEY`）**。所以「token 不落 localStorage」指的是**模型 provider 的 token**（宿主侧持有，壳只读 `has_token`，见 `shell/src/runtime/prefs.ts:88`），**不是**访问令牌。

→ 计划里必须写清：首屏仍要粘一次访问令牌，除非做 §5 的 `--open` 免粘（`D1` 可选任务，属壳写域）。

### 1.7 打包数字的来源

便携包 25.2 MB / onefile 22.8 MB / 启动 677 ms / `libpython3.12.so` 可删 / onefile 缺 `sys._MEIPASS/ui`（约 10 行）——这些来自上一轮调研，**本仓库当前没有任何打包报告文件**（全分支 `git grep -i pyinstaller` 无命中）。

→ 标注为 `继承（上一轮实测，仓库内无报告）`；`P2` 的第一个 task 就是**复测并落一份报告**，不复用未复核的数字做验收阈值。

---

## 2. change 清单

三条线共 **16 个新 change**。工时单位为 **agent 小时（单 lane，含 propose → 契约复核 → apply → 四道门禁 → 真实端点/UAT → 变异 → 归档 的全周期）**；8 agent 小时 ≈ 1 人日。

### 2.1 A 线：视觉对齐（S1–S8，基 `change/shell-ui-visual-alignment`）

前置：§1.2 的设计文档落 `main`；S0 已在该分支（不做重复）。

| ID | change | 目标 | 非目标 | 可执行验收 | 依赖 | 写域 | 工时 | 并行性 |
|---|---|---|---|---|---|---|---|---|
| **V1** | `shell-visual-s1-surfaces` | 落 S1：底色/主文/次文/caption 四档 + 描边四档半透明 + 发丝 + `elevation-soft` | 不动组件几何、不改圆角、不上品牌色 | `shell/tests/tokens.test.ts` 逐 token 断言计算值与设计表 §1.1 相等；`theme-contrast` 全绿（正文 ≥4.5:1、大字 ≥3:1）；场景 1/2 深浅 4 张并排「底色/层级」一项判 PASS | 设计文档在 `main` | `shell/src/index.css`、`shell/tailwind.config.js`、`shell/tests/tokens.test.ts` | 8h | 基座，**必须最先** |
| **V2** | `shell-visual-s2-composer` | 输入卡 radius 28 + `input-major` 底 + 发丝 + soft；发送/停止 `action-fill` 蓝；chip 28/13-20/radius 8；统计行 12/20 | 不改发送状态机、不改卡内内距（8/12/36 已对齐） | computed style：卡 `border-radius:28px`、`focus-within` 时发丝 l2→l4 且无外环；发送钮 32 圆底 `#7aaaff`（深）/`#4176e6`（浅）；T-State 六态两两可辨；场景 1/2/9 通过 | V1 | `Composer.tsx`、`UsageBar.tsx`、`index.css` | 10h | 与 **V4** 并行（文件不交） |
| **V3** | `shell-visual-s3-sidebar` | 侧栏 280 + `sidebar-fill` + 会话行 radius 8 与 hover/active 底 + 分组标题 13/20 + 去右侧硬线 | 不改 <720 抽屉（归 V6） | 1440 下侧栏 rect 宽 `280±1`；会话行高 28、radius 8、hover 有底；focus ring `outline-offset:-2px` 不溢出；场景 1/2 通过 | V1 | `SessionSidebar.tsx`、`App.tsx`、`tailwind.config.js` | 8h | 与 V2/V4 并行；**锁 `App.tsx`** |
| **V4** | `shell-visual-s4-content` | 气泡 20（浅色 `#edf3fe`）、工具行 13/24 图标右距 6、展开体包卡 radius 16、Popover 16 + 毛玻璃、Dialog 28 | 不改折叠/投影语义、不改 `MarkdownText` 解析 | 展开前后工具行 rect 高度相等（`max-height` 不推布局）；工具卡 radius 16；Popover `backdrop-filter` 生效；场景 2/3/5 通过 | V1 | `SessionCanvas.tsx`、`ToolRow.tsx`、`ProcessRow.tsx`、`Popover.tsx`、`Dialog.tsx` | 12h | 与 **V2** 并行 |
| **V5** | `shell-visual-s5-settings-page` | 设置由浮窗改全页（`APP` 路由态），`Dialog` 保留给确认框 | 不改设置项语义与持久化键；不动通知区逻辑 | 设置页可达、Esc/返回回到原会话；初始焦点落首控件；Tab 循环仍在；场景 5/10 通过 | V3（`App.tsx` 冲突） | `SettingsPanel.tsx`、`App.tsx` | 10h | 串行于 V3、V6 |
| **V6** | `shell-visual-s6-responsive` | 720 断点抽屉（`mask` + 300ms）、460 单列、右栏 dock 320 / overlay 280 | 不引入手势；不改断点之外的布局 | 720/460 下无横向滚动、无文字截断、无重叠；抽屉开合有遮罩且可 Esc 关；场景 9/10/11 通过 | V3 | `App.tsx`、`SessionSidebar.tsx`、`RightRail.tsx` | 10h | 与 **V7** 并行；与 V5 串行 |
| **V7** | `shell-visual-s7-empty-error` | 空态 hero（品牌语 24/32 + 版本/工作区 chip + 卡上限 774）、工具错改行内红字、审批改 composer 上方浮卡、首屏骨架 | 不新建工作区选择状态机（复用 V4 已有动作）；不做声音/触感/签名插画 | 工具错为行内 `error`（结构不变、重试在行尾），协议错仍横幅；审批浮卡在且 composer 仍可聚焦但禁发；骨架尺寸等于真实行、消失不引起重排；场景 1/6/7/8 通过 | V2、V4 | `NewSessionPanel.tsx`、`SessionCanvas.tsx`、`Composer.tsx`、`ToolRow.tsx` | 12h | 与 **V6** 并行（文件不交） |
| **V8** | `shell-visual-s8-acceptance` | 12 场景 × 深浅 = 24 张冻结 + 几何/对比度自动化 + 「3 轮停手」规则脚本化 | 不搭像素 diff 服务、不做视觉回归 SaaS | `scripts/ui-visual-gate.sh` 在 ubuntu/macOS 可跑；24 图 + 结论表落 `docs/verification/`；P0 差异 0、P1 差异登记 | V1–V7 | `scripts/ui-visual-gate.sh`、`docs/verification/*` | 8h | 轨道收尾，串行 |

A 线工时合计 **78h**。

### 2.2 B 线：分发与更新

| ID | change | 目标 | 非目标 | 可执行验收 | 依赖 | 写域 | 工时 | 并行性 |
|---|---|---|---|---|---|---|---|---|
| **P1** | `start-one-command` | `minihns start` 一条命令起 host + web（同事件循环）；默认 UI 根（`sys._MEIPASS/ui` → `shell/dist`）；两枚 token 自动生成并 0600 落盘复用 | 不做安装器、不做自更新、不改鉴权语义、`protocol` 仍为 1 | 无任何环境变量下 `minihns start` 退出码 0 且 ≤3s 出现 listening；`curl /` 200 且含 `id="root"`；`curl /api/health -H "Authorization: Bearer <自动 token>"` 回 `protocol:1`；token 文件 0600、重启复用不重生成；`minihns web` / `host` 旧行为逐点不变（回归）；`tests/test_cli_start.py` 绿 | 无 | `cli/start.py`(新)、`cli/ui_root.py`(新)、`cli/token_store.py`(新)、`cli/main.py`、`cli/web.py`、`cli/host.py`、`tests/test_cli_start.py`(新) | 12h | 与 A 线任一并行（只碰 `src/`） |
| **P2** | `portable-bundle` | PyInstaller onefile + 内置 UI；只出 **tar.gz**（zip 会实体化符号链接、体积翻倍）；冒烟脚本；复测并落打包报告 | 不打包 Node、不内置模型权重、不做 Windows 安装器 | `bash scripts/build-portable.sh` 产出 `dist/minihns-<ver>-linux-x86_64.tar.gz`；解压到空目录 `./minihns start` 起来、首页 200、`/api/health` 200；`scripts/smoke-portable.sh` 5 条全绿；报告落 `docs/verification/portable-bundle-measured.md`（体积/启动/可删文件三项实测） | P1 | `packaging/minihns.spec`(新)、`scripts/build-portable.sh`(新)、`scripts/smoke-portable.sh`(新)、`.gitignore`、`docs/host-remote-deployment.md` | 12h | 串行于 P1；与 A 线并行 |
| **P3** | `macos-sign-notarize` | ad-hoc 签名 → Developer ID + 公证，产物限定 `.app`/`.dmg` | 不做 App Store、不做每次提交自动公证 | `codesign -dv` 显示 Developer ID；`spctl -a -vv` 为 accepted；`xcrun stapler validate` 通过；新用户首次打开无「无法验证开发者」 | P2 + 用户侧证书 | `packaging/macos/*`(新)、`scripts/sign-macos.sh`(新) | 12h（含 2 次公证往返） | 串行；**卡用户** |
| **P4** | `windows-authenticode` | 便携包 Authenticode 签名 | 不做 MSI/MSIX 安装器 | `Get-AuthenticodeSignature` Status=Valid；发布页标注「首次运行仍可能有 SmartScreen 提示（信誉需积累）」 | P2 + 用户侧证书 | `packaging/windows/*`(新)、`scripts/sign-windows.ps1`(新) | 8h | 与 P3 并行；**建议本轮 deferred**（见决策项 D-3） |
| **P5** | `version-and-update-check` | `--version` 与包内版本同源；启动时查新版，只提示下载并给 URL | 不自更新、不静默下载、不上传遥测；便携包不原地改文件 | `minihns --version` 等于 `packaging/version-manifest.json`；离线/检查失败静默且退出码不变；有新版只打印一行含 URL；运行后目录零新增文件；`--no-update-check` 可关 | P2 | `cli/start.py`、`version.py`(新)、`packaging/version-manifest.json`(新)、`tests/test_cli_update_check.py`(新) | 8h | 与 P3/P4 并行 |

B 线工时合计 **52h**（含 P4；不含则 44h）。

### 2.3 C 线：门禁与存量收尾

| ID | 项 | 目标 | 可执行验收 | 依赖 | 写域 | 工时 | 并行性 |
|---|---|---|---|---|---|---|---|
| **G-1** | `change/ci-noise-and-red` 合入 | 触发面收窄 + 三端矩阵 + auto-pr | PR 三端 `gates` 全绿；草稿 PR 的 run 为 skipped 且不占 runner；`change/**` 推送自动建 draft PR | 无 | `.github/workflows/*` | 4h（人审为主） | 最先，其它门禁项的前置 |
| **G0** | `shell-session-start` 收尾 | 给已 PASS 的 mock 门禁补三端 CI + 真实端点 UAT + 变异 + Learning Gate 后合入 | 三端 `gates` 全绿；`docs/verification/shell-session-start-{real-endpoint,uat,mutation}.md` 三份填完；UAT 由**独立代理**判 PASS；变异全杀 | G-1（才有 macOS 端） | `docs/verification/*`、`openspec/changes/archive/*` | 12h | 与 P1 并行（写域不交） |
| **G1** | `shell-gates-in-ci` | 壳 `typecheck`/`vitest`/`build` 进三端矩阵；Playwright E2E 只 ubuntu | CI 日志出现三步且退出 0；故意改坏一条 shell 断言后 CI 红（用一次性 draft PR 验证后关掉）；单端总时长 ≤20 分钟 | G-1 | `.github/workflows/gates.yml`、`shell/package.json` | 8h | 串行于 G-1；建议早于 D2 |
| **G2** | `release-real-endpoint-uat` | 用**便携包产物**接真实端点走发布判据 | 解压 → `start` → 首次引导配真实 provider → 发一句收到回答 → 重启后会话仍在 → 日志零明文密钥；观察表全 PASS | P2、G0 | `docs/verification/release-*` | 10h | D3 前 |
| **G3** | `release-mutation` | 发布面变异一轮（≥8 个），含 `_MEIPASS` 分支 | 每个变异都被至少一条测试杀死；改坏 `default_ui_root()` 的 frozen 分支必须红 | P1、P2、P5 | `docs/verification/release-mutation.md`、`tests/*` | 8h | D3 前，与 G2 并行 |

C 线工时合计 **42h**。

### 2.4 汇总

| 线 | 新 change 数 | 存量收尾 | 工时 |
|---|---|---|---|
| A 视觉对齐 | 8 | — | 78h |
| B 分发与更新 | 5 | — | 52h（含 P4） |
| C 门禁与收尾 | 3（`G1`/`G2`/`G3`） | 2（`G-1`/`G0`） | 42h |
| **合计** | **16** | **2** | **172h ≈ 21.5 人日（单 lane）** |

---

## 3. 里程碑与完成判据

### D1「解压一条命令能起来并走通首次引导」

**门槛 change**：`G-1` → `G0` → `P1` → `P2`（`G1` 建议同批，理由见 §1.3）。**不含**视觉对齐（除已在分支上的 S0）、签名、更新检查。

完成判据（全部可执行）：

1. 干净用户目录（或容器）里 `tar xzf minihns-*.tar.gz && cd minihns && ./minihns start` → 退出码 0，≤3s 打印监听地址。
2. 浏览器打开打印的 URL → 首屏是**访问令牌入口或首次引导**（不是空白/报错），后续进入 provider 引导。
3. 引导内填真实 provider（端点 + key）→ 发一句话 → 收到回答，用量落账。
4. `Ctrl-C` 后重启 `start` → 会话列表仍在，**token 不需要重新生成**（只可能需要重新粘一次访问令牌，见决策项 D-2）。
5. `uv run pytest tests/test_cli_start.py -q` 绿；PR 三端 `gates` 全绿（含 G1 后的壳三步）。

### D2「全量视觉对齐」

**门槛 change**：`V1`–`V8` + `G1`。

1. 24 张场景图（§设计文档 5.1）落库，P0 差异 **0**、P1 差异已登记在 `docs/verification/`。
2. `shell/tests/tokens.test.ts` 与设计表 §1.1–1.4 逐值相等；`theme-contrast` 全绿。
3. `scripts/shell-gates.sh` 全绿 + `scripts/ui-visual-gate.sh` 在 ubuntu 与 macOS 各跑通一次。
4. 三端 CI 绿（含壳三步）。

### D3「可发布」

**门槛 change**：`P3`、`P5`、`G2`、`G3`（`P4` 视决策项 D-3）。

1. macOS：`spctl -a -vv` accepted、`stapler validate` 通过。
2. `minihns --version` 与 manifest 同源；有新版时只打印一行含下载 URL，零文件写入。
3. `G2` 观察表全 PASS（便携包 + 真实端点）。
4. `G3` 无存活变异。
5. `openspec validate --all --strict` 全绿；PR 三端 + 独立验收 PASS + 人审合并。

---

## 4. 关键路径与并行度

### 4.1 串行骨架（不可绕）

```
G-1 ──► G0 ──────────┐
   └──► G1 ──────────┤
P1 ──► P2 ───────────┴──► D1 ──┬──► P3（证书等待）──┐
                               ├──► P5 ────────────┤
                               ├──► G2 ────────────┼──► D3
                               └──► G3 ────────────┘

V1 ──► {V2 ∥ V4 ∥ V3} ──► {V6 ∥ V7} ──► V5 ──► V8 ──► D2
```

### 4.2 能同时做（写域不交）

| 并行组 | 为什么安全 |
|---|---|
| `P1` ∥ `G0` ∥ `V1` | `src/cli/*` vs `docs/verification/*` vs `shell/src/index.css`，三处零交集 |
| `V2` ∥ `V4` ∥ `V3` | Composer/UsageBar、SessionCanvas/ToolRow/Popover/Dialog、SessionSidebar 各不相交（V3 只碰一次 `App.tsx`） |
| `V6` ∥ `V7` | `App/Sidebar/RightRail` vs `NewSessionPanel/SessionCanvas/Composer/ToolRow` |
| `P3` ∥ `P4` ∥ `P5` | `packaging/macos`、`packaging/windows`、`version.py` 三处独立 |
| `G2` ∥ `G3` | 一个是真实端点观察表，一个是测试判据 |

### 4.3 必须串行

- `V3 → V6 → V5`：三者的同一文件是 `shell/src/App.tsx`，写域相交禁止并行。
- `V1 → 其余 V*`：token 层是所有组件落点的前置。
- `P1 → P2 → P3/P4`：打包要吃掉 `start` 的默认根逻辑。
- `G-1 → G0/G1`：没有 `macos-latest` 就谈不上「三端」。
- `V7 → V8`：截图验收必须在组件改完之后。

### 4.4 卡在用户侧（agent 不能自推）

| 卡点 | 影响 | 需要的动作 |
|---|---|---|
| **PR 合并权仅用户** | 每个 change 都要一次人工合并，合并窗口即节拍器 | 按 09:00 / 18:00 固定窗口批合并 |
| **分支保护设置** | required check 名只有在 CI 首跑后才出现 | `G-1` 合并并跑出三端 check 后，由用户填 `gates (ubuntu-latest)` / `(windows-latest)` / `(macos-latest)` |
| **Apple Developer ID 证书 + 公证** | `P3` 完全阻塞；无证书只能 ad-hoc（仍会弹「无法验证开发者」） | 提供证书与 app-specific password；公证每次往返 5–30 分钟机器等待 |
| **Windows 代码签名证书** | 决定 `P4` 是否在本轮范围 | 人裁（决策项 D-3） |
| **真实端点密钥/配额** | `G2`、`G0` 的 UAT 会撞 429 | 提供可用 key 与配额；仓库规则要求真实端点不进 CI |
| **4 个决策项**（§6） | 决定 `D1` 是否免粘 token、`D3` 范围 | 18:00 汇报时拍板 |

---

## 5. 日历估算（两档）

### 5.1 假设

两档共用：一个 change 的工时已含 propose → 契约复核 → apply → 四道门禁 → 真实端点/UAT → 变异 → 归档；不含 `docs/roadmap.md` 里内核轨（H1/M10/M11/M14/MEM…）与 E1 的工作；不含把 `trial` 重放回 `main`（§1.4，若要做另加 15–20h）。

**乐观档**：3 个 agent 真并行（2 UI + 1 CLI）、夜间无人值守推进（无 429、无平台故障）、每天 **1 次**合并窗口、用户 18:00 决策不超时、**证书已在手**、每个 change 一次过 UAT。

**现实档**：单 lane 串行、每天 **2 次**合并窗口、含约 25% 损耗（人审等待 / 上下文重载 / 门禁重跑 / 429 / UAT 回合）、证书需申请、视觉 3 轮上限内可能触发一次「P0 停手上报」。

### 5.2 结果（工作日）

| 里程碑 | 乐观 | 现实 | 现实档的主要拉长项 |
|---|---|---|---|
| **D1** | **3–4** | **6–8** | `G0` 的独立 UAT + 变异各一轮；`P2` 冒烟返工 |
| **D2** | **8–10** | **20–23** | 8 个视觉 change 串成 5 波；每波都有 UAT 与截图轮 |
| **D3** | **12–15** | **27–31** | 公证往返 ×2；`G2` 真实端点；证书申请（若需）另加 5–10 天 |

### 5.3 逐档拆解（便于核对）

乐观（每日一个合并窗口，波次即节拍）：

| 日 | 内容 |
|---|---|
| 1 | 合 `G-1`；起 `P1`、`V1`、`G0` 收尾 |
| 2 | 合 `P1`/`V1`/`G0`；起 `P2`、`V2`、`V4`、`V3` |
| 3 | 合 `P2` → **D1 达成**；起 `V6`、`V7` |
| 4 | 合 `V2`/`V3`/`V4`；合 `V6`/`V7` |
| 5–6 | 合 `V5`；起 `V8`；`G1` 并入 |
| 7–8 | `V8` 收口 → **D2 达成**；起 `P3`、`P5` |
| 9–12 | `G2`、`G3`、`P3` 公证往返 |
| 12–15 | **D3 达成** |

现实（单 lane，172h ÷ ≈6 有效 h/日 ≈ 29 日）：

| 里程碑 | 累计工时 | 换算（≈6 有效 h/日） |
|---|---|---|
| D1 | `G-1` 4 + `G0` 12 + `P1` 12 + `P2` 12 = 40h | 6–8 日 |
| D2 | + `G1` 8 + `V1–V8` 78 = 126h | 20–23 日 |
| D3 | + `P3` 12 + `P5` 8 + `G2` 10 + `G3` 8 = 164h | 27–31 日（含 `P4` 则 172h / 29–32 日） |

---

## 6. 待裁决的决策项

| # | 决策项 | 选项 | 建议 |
|---|---|---|---|
| **D-1** | 里程碑命名 `M1–M3` 与既有内核 `M1–M15` 撞号 | (a) 用 `D1–D3`；(b) 内核改号；(c) 混用 | 取 (a)，本文件已按 (a) 写 |
| **D-2** | `D1` 是否要求「不用手粘访问令牌」 | (a) 只做「一条命令起服务」，首屏粘一次（现状 + `P1`）；(b) 加 `--open` 传 `#token=`，壳读一次后清 URL（约 +15 行，进壳写域） | 取 (b)；否则「一条命令」在体验上仍差一步。若取 (a)，`D1` 少 0.5 日 |
| **D-3** | 本轮是否出 Windows 便携包 | (a) 只出 Linux + macOS；(b) 出 Windows 但不签（SmartScreen 红）；(c) 出并签 | 取 (a) 或 (c)；取 (b) 等于把「不可用」发出去 |
| **D-4** | 是否把 `trial` 的沙箱轨（S2–S5）重放进 `main` | (a) 本轮不做（本地 loopback 单用户够用）；(b) `D3` 前做（+15–20h） | 取 (a)，但要在 `D3` 的「非目标」里写明「不含远程/多人」 |

---

## 7. `D1` 的最小改动集（最具体的一节）

目标：**一条命令**把今天的四件手工拼装收成一件，并让打包后的产物能找到 UI。

### 7.1 新增文件

| 文件 | 约行数 | 内容 |
|---|---|---|
| `src/mini_harness/cli/ui_root.py` | 40 | `default_ui_root() -> Path \| None`：`getattr(sys, "_MEIPASS", None)` 存在则 `<_MEIPASS>/ui`；否则 `<repo>/shell/dist`；都不存在返回 `None`（退化为不挂静态路由，与今天同）。**这就是 onefile 缺的那 ~10 行。** |
| `src/mini_harness/cli/token_store.py` | 60 | `load_or_create(name, env) -> str`：先读 env（保持现语义）；缺失则读/写 `$MINIHNS_HOME/<name>.token`（`0700` 目录、`0600` 文件）；都没有就 `secrets.token_urlsafe(32)` 落盘；长度校验复用 `MIN_TOKEN_LENGTH`。 |
| `src/mini_harness/cli/start.py` | 140 | `start_main(args)`：组 host 参数（`127.0.0.1` + `--port`/`--host-port`）、取两枚 token、`create_task(serve_host(...))`、同 loop `await web._serve(...)`（`upstream=http://127.0.0.1:<host_port>`、`static_root=default_ui_root()`）、打印 URL、（`--open` 时）打开浏览器、`SIGINT` 统一收两个服务。 |
| `tests/test_cli_start.py` | 150 | seam ⑥ 黑盒：subprocess 跑 `minihns start`，端口用「先 bind 再释放」取的空闲端口（现有校验只接受 1–65535，不吃 `0`）；断言打印两行 listening、`/` 200 含 `id="root"`、`/api/health` 200、token 文件 0600、`Ctrl-C` 退出码 0；另加「`shell/dist` 不存在时退化为不挂静态路由」一条。 |

### 7.2 改动文件

| 文件 | 改什么 | 为什么不能只改一处 |
|---|---|---|
| `src/mini_harness/cli/main.py` | 注册 `start` 子命令（`--host` / `--port` / `--host-port` / `--ui-dir` / `--open` / `--no-update-check` 预留），`args.command == "start"` 分派 | 现有 `run/serve/host/web/chat/replay/usage/goal` 八个子命令，没有可直接复用的「起两个」入口 |
| `src/mini_harness/cli/host.py` | ① `_serve_loop(..., external_stop: asyncio.Event \| None = None)`：有外部 stop 时不再自装信号处理器（≈8 行）；② 把 `host_main` 的启动校验段抽成 `prepare_host(args, environ) -> Prepared \| error`（纯搬移 ≈30 行，供 `start` 复用，不复制校验） | 两处都要，否则 `start` 要么重复实现校验（漂移），要么抢信号处理器（`Ctrl-C` 只关掉一个） |
| `src/mini_harness/cli/web.py` | ① `--upstream` 缺省 `http://127.0.0.1:{DEFAULT_HOST_PORT}`；② `--static-dir` 缺省 `default_ui_root()`；③ `read_tokens` / `read_service_token` 在 env 缺失时回落 `token_store` | 今天的 `validate_startup` 把 `--upstream` 当必填（`web.py:181-184`），`prepare_static_root(None)` 直接不挂静态路由（`host.py:198-199`） |

### 7.3 明确不改

`protocol` 仍为 `1`；`/health` 键集合不变；host/web 的鉴权语义、来源栅栏、限流、TLS 强制、`--os-write-deny` 规则全部不动；壳源码（除 D-2 取 (b) 时的 15 行）不动。

### 7.4 验收命令

```bash
# 1. 开发态一条命令（无任何环境变量）
uv run minihns start
# 期望 stderr：host 监听 http://127.0.0.1:19410 / web 监听 http://127.0.0.1:19420
# 期望 stdout：一行带 token 的访问地址

# 2. 静态 UI 与反代（token 从 $MINIHNS_HOME/web.token 读）
T=$(cat "${MINIHNS_HOME:-$HOME/.mini-harness}/web.token")
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:19420/          # 200
curl -s http://127.0.0.1:19420/api/health -H "Authorization: Bearer $T"   # protocol:1
stat -c '%a' "${MINIHNS_HOME:-$HOME/.mini-harness}/web.token"             # 600

# 3. 打包态（P2 之后）
tar xzf dist/minihns-0.1.0-linux-x86_64.tar.gz -C /tmp/minihns-smoke
cd /tmp/minihns-smoke/minihns && ./minihns start &
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:19420/          # 200

# 4. 门禁
uv run pytest tests/test_cli_start.py -q
uv run ruff check src tests && uv run mypy --strict src
```

---

## 8. 与既有台账的关系

- 本文件**不改** `docs/roadmap.md`（内核里程碑仍以它为准）；`D1–D3` 是发布轨的独立编号，人裁通过后可回写一行指针。
- 视觉判据源是 `docs/design/dsh-alignment-mini-signature.md`（当前只在该 trae 分支，见 §1.2）。落 `main` 之后，`V1–V8` 的验收引用它的 T-Geo / T-Radius / T-Color / T-Type / T-State 代号，不复制数值。
- 「一进一出」：本文件新增 `docs/plan/` 目录，属新文档不是流程文档；`docs/process/` 净增仍须 ≤0。
