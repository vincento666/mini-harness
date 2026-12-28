# shell 启动 / 新建会话 / 设置 对齐（S1–S3）验收证据

- 分支：`change/shell-session-start`（stacked 于 `change/shell-ui-visual-alignment@49f0dcaf`）
- 范围：`shell/` + 必要的规格/测试；未改 `main`、`trial/*`、宿主实现（S4 仅补规格/测试）
- 截图环境：桌面 Chrome（computer-use 会话），web `127.0.0.1:19445` → host `127.0.0.1:19435`，空会话目录 + `--fixture e2e/fixtures/turns.json`

## 截图

| # | 状态 | 截图 | 观察 |
|---|---|---|---|
| 01 | 首次启动 provider 引导 | [01-start-onboarding.png](shell-session-start-evidence/01-start-onboarding.png) | 居中浮窗；预设 DeepSeek、model 预填、高级折叠；无 session id、无密钥值输入 |
| 02 | 引导高级区展开 | [02-start-onboarding-advanced.png](shell-session-start-evidence/02-start-onboarding-advanced.png) | `base_url` / `api_key_env` / `proxy` 可改，空则回落预设 |
| 03 | 切到 OpenRouter 预设 | [03-start-onboarding-openrouter.png](shell-session-start-evidence/03-start-onboarding-openrouter.png) | model / base_url / api_key_env 同步重填 |
| 04 | 单入口新建会话 | [04-single-entry-new-session.png](shell-session-start-evidence/04-single-entry-new-session.png) | 点一次 `+` 直接建会话，无多字段表单；左栏出现会话，画布与输入区可用 |
| 05 | 设置页 | [05-settings.png](shell-session-start-evidence/05-settings.png) | 「模型服务」显示默认 provider / model / 端点 / 环境变量名；下方是新会话默认值 |
| 06 | 720 窄态 | [06-narrow-720.png](shell-session-start-evidence/06-narrow-720.png) | 左栏 + 中栏 + 折叠右栏可用；会话可选中并显示画布 |

原始测量：[facts.json](shell-session-start-evidence/facts.json)。

## 首开改为 provider 引导（追加）

首次打开（无令牌、无 provider 配置）不再先显示访问令牌窗：`app-start` 的应用骨架被既有 `Dialog` 遮罩压暗，`start-dialog` 直接出现；令牌窗只在引导提交或关闭后仍无令牌时出现，两者不同时存在。

| # | 状态 | 截图 | 观察 |
|---|---|---|---|
| S1 | 打开页面首屏（1214） | [S1-first-open-1214.png](shell-session-start-evidence/S1-first-open-1214.png) | 首屏只有「连接模型服务」；背景是压暗的应用骨架，不是白底整页；`token-modal` 数量 0 |
| S2 | 模态（高级展开 + OpenRouter） | [S2-start-modal.png](shell-session-start-evidence/S2-start-modal.png) | 预设 / model / 高级折叠 / 保存并开始 / 稍后 全部保留 |
| S3 | 720 窄态首屏 | [S3-first-open-720.png](shell-session-start-evidence/S3-first-open-720.png) | 模态完整落在 720 视口内，背景骨架与遮罩正常 |

测量：[first-open-facts.json](shell-session-start-evidence/first-open-facts.json)（`tokenModal=0`、`startDialog=1`、遮罩 `rgba(0,0,0,0.5)`）。

## provider 引导 v2：宿主存 token、预设/自定义两模式（本轮最新）

S1–S3 是上一轮「字段版」引导的证据；本轮改成两套互斥模式，S4 起为最新界面。截图环境：桌面 Chrome（computer-use 会话），web `127.0.0.1:19445` → host `127.0.0.1:19435`，`MINIHNS_CONFIG_DIR=/tmp/uat-start/config`（空 provider）、空会话目录；自定义端点的模型列表来自本机 OpenAI 兼容桩 `127.0.0.1:19431`。

| # | 状态 | 截图 | 观察 |
|---|---|---|---|
| S4 | 720 首开（预设） | [S4-start-preset-720.png](shell-session-start-evidence/S4-start-preset-720.png) | 模态完整落在 720×900 内；`start-dialog=1`、`token-modal=0`；遮罩 `rgba(0,0,0,0.5)` |
| S5 | 1214 首开（预设只要 token） | [S5-start-preset-1214.png](shell-session-start-evidence/S5-start-preset-1214.png) | 预设 DeepSeek、端点写死并只展示；只有一个 token 密码框，没有 `api_key_env` / base_url / model 可编辑项 |
| S6 | 高级 chevron 展开 | [S6-start-advanced-chevron.png](shell-session-start-evidence/S6-start-advanced-chevron.png) | 内联 SVG chevron 旋转 90°，`aria-expanded=true`；高级区只有 proxy 与「端点写死」说明 |
| S7 | 自定义模式 | [S7-start-custom.png](shell-session-start-evidence/S7-start-custom.png) | base_url / model / token（本地可空）与 proxy；与预设互斥，切换清空另一侧 |
| S8 | 模型列表（端点拉取） | [S8-provider-models.png](shell-session-start-evidence/S8-provider-models.png) | 来源「模型列表来自端点 /models」；下拉是桩端点返回的 `stub-model` / `stub-model-2` |
| S9 | 关闭按钮 hover | [S9-start-close-hover.png](shell-session-start-evidence/S9-start-close-hover.png) | 24×24、radius 8px；hover 有底色（浅色主题 `rgb(240,240,240)`） |
| S10 | 关闭按钮键盘 focus | [S10-start-close-focus.png](shell-session-start-evidence/S10-start-close-focus.png) | `:focus-visible` 命中，描边 `2px solid rgb(102,102,102)`、offset 2px |

测量：[provider-facts.json](shell-session-start-evidence/provider-facts.json)（含 `close` 几何、`closeFocus` 描边、模型列表来源与选项、`localStorage` 里没有 provider token）。

### 本轮差异（改动前 → 改动后）

| 区域 | 改动前 | 改动后 | 证据 |
|---|---|---|---|
| 启动引导字段 | 预设 + model + 高级里的 base_url / api_key_env / proxy，结果写 `settings.profiles[0]` | 预设（只填 token，端点写死）/ 自定义（base_url/model/token/proxy）两套互斥模式；切模式清空另一侧 | S5–S7；`ProviderForm.tsx`；`StartDialog.test.tsx`；`start-onboarding.spec.ts` |
| token 归属 | 只收环境变量名，密钥在进程环境里 | token 只提交给宿主，落 0600 `providers.json`（目录 0700）；`GET /api/providers` 只回 `has_token`；不写 localStorage、不回显、不进日志 | S10 后的 `provider-facts.json`；`provider_store.py`；`test_cli_host_providers.py`；E2E「token 不落 localStorage」 |
| 模型列表 | 无 | 保存后宿主用记录里的 token 拉 `{base_url}/models`；失败回落静态列表并说明，不阻断保存 | S8；`fetch_models`；`test_cli_host_providers.py` |
| 新建会话 | 请求体带 provider/model/base_url/api_key_env | `settings.default_provider_id` → 请求体只带 `provider_id`，端点与 token 由宿主解析 | `planSessionBody`；`workspaces.test.ts`；E2E「单入口新建引用 provider」 |
| 设置 | 档案编辑器（provider/model/base_url/api_key_env/proxy） | 宿主侧 provider 列表（名称/端点/模型/`has_token`、编辑、删除、设为默认、新增），与启动引导共用两模式表单；`api_key_env` 只作后端兼容保留 | `SettingsPanel.tsx`；`Settings.test.tsx` |
| 关闭按钮 / 高级 | `▸ 高级` 文本 + 默认关闭图标 | chevron 内联 SVG（16px、1.5 stroke、`aria-expanded`、100ms 旋转）；关闭按钮 24×24、radius 8、hover 底色、键盘 2px 描边 | S6、S9、S10 |

### 本轮门禁（实测）

- `UV_FROZEN=1 SHELL_GATES_SKIP_INSTALL=1 scripts/shell-gates.sh`：边界扫描、typecheck、vitest **554**、主 E2E **47**（首轮 2 红：`s1` 取消用例偶发超时、`s6` 白名单缺 `/api/providers`；补白名单后重跑 11/11 绿）、P1.5 **8**、resume **4**、start **9** 全绿。
- `UV_FROZEN=1 npx playwright test -c playwright.start.config.ts`：**9 passed**（含预设空 token 拒绝、自定义互斥、无令牌首开补令牌后仍能选模型、静态回落、provider_id 新建、设置 token 不回显、720）。
- `uv run ruff format --diff src tests`：165 files already formatted；`ruff check`：All checks passed；`mypy --strict src`：61 files 无问题。
- Python 全量 `coverage run -m pytest -q`：**1526 passed, 29 skipped, 1 failed, 1 error**，TOTAL **94.03%**（地板 94）。失败仍是 `tests/test_write_deny.py::test_seatbelt_profile_lists_exactly_the_writable_roots`（Linux 没有 macOS `sandbox-exec`）；error 是 `test_cli_web.py::test_user_token_cannot_open_data_plane` 在截图服务抢占资源时被 SIGTERM，单独重跑 **1 passed**（1.64s），非代码回归。
- `openspec validate --all --strict`：本沙箱未安装 `openspec` 命令（`uv run openspec` 也不可用），未能在本地跑这道门禁。

### 本轮已知 / 未处理

- 首开会话的「补宿主令牌 → 存 provider → 选模型」跨 `no-token → checking → ready` 三个相位：`App` 用 `guidePinned` 让引导由人关闭，避免中途卸载表单；这是为修正「保存后模型列表被吞」而加的最小状态，不是通用向导框架。
- 预设模式的模型列表走官方端点：本沙箱网络打不通时等满 5s 超时后回落静态列表（`deepseek-chat` / `deepseek-reasoner`），E2E 已钉住这条回落路径。
- 高级区只保留 proxy；窗口/预留（`window` / `reserve`）已从启动引导与设置 UI 移除，旧档案里的值仍被读取但不展示。

## 独立验收问题修复（2026-12-16，二轮）

按独立验收问题单逐条修复；只动 `shell/`、`openspec/specs/web-shell/spec.md` 与 `.gitignore`，未改宿主实现、`main`、`trial/*`。

| # | 问题 | 改法 | 判据 |
|---|---|---|---|
| P1 | 首屏遮罩只有 `rgba(0,0,0,0.5)`、`backdropFilter: none` | 目标：`Dialog` 遮罩加 `backdrop-blur-md`，背景保留 50% 黑。但二轮实际只加了 `data-testid="dialog-scrim"`（`bfe7d9d`），类名没落盘——`git grep -n "backdrop-blur" -- shell/src` 在 `a942ba0` 无命中；三轮才补上 | `start-onboarding.spec.ts` 量 computed：`backgroundColor === "rgba(0, 0, 0, 0.5)"`、`backdropFilter !== "none"`（默认 Desktop Chrome 视口 1280×720 与 720×900 各一条）；缺类时分别红在 `:53` 与 `:147`（三轮实测，见末节） |
| P2 | 骨架只画 438px 宽，侧栏标题行 29 → 33px | 骨架改 `flex-1` 按真实三栏铺满；标题行图标槽改 24×24，与 `IconButton dense` 同高 | E2E 量 `start-backdrop` 宽高 = 视口（1280×720）；骨架标题行高 = 真壳 `sidebar-header` 高；去掉 `flex-1` 得 438（红），去掉 `h-6 w-6` 后行高不等（红） |
| P2 | 点 `+` 原样显示 `--provider mock 需要 --fixture` | 空壳保留 `configure-provider` 入口（复用同一张引导）；缺 provider 的创建失败换成可读引导；`loadProviders` 吸收宿主 `default_provider_id`，换浏览器/清缓存不再落空 | 单测 + E2E：`create-error` 含「还没有配置模型服务」且不含 `fixture`；`+` 与入口两条路径都覆盖；adoption 用 localStorage 的 `default_provider_id` 钉值 |
| P2 | 保存失败只显示「保存失败」；预设下拉混入非法 `custom` | 表单改读失败后的 `providersError` 并去掉 `CODE:` 前缀；`PROVIDER_PRESETS` 只留宿主接受的三个预设 | 单测/E2E：`provider-error` 含 `preset 只接受 …`、不含「保存失败」与 `INVALID_ARGUMENT`；下拉 option 恰为 DeepSeek / OpenRouter / OpenAI |
| P2 | 预设间切换 token 不清空 | 预设 `onChange` 清空 token（模式切换原本已清） | 单测 + E2E：填 `sk-draft-typed` 后切 OpenRouter，token 为空、端点变 `https://openrouter.ai/api/v1` |
| P2 | `9fcef214` 的 `.attachments/*.png` 仍在 HEAD | 新增删除提交清掉，`.attachments/` 加入 `.gitignore`（不改写历史） | `git ls-tree -r HEAD` 不再有该文件；根提交未改写 |

### 本轮门禁（实测）

- `npx tsc --noEmit`：通过。
- `UV_FROZEN=1 npx vitest run`：**76 files / 560 tests 全绿**（新增 6 条：预设三项、切预设清 token、可读失败原因、空壳入口与友好错误、宿主默认 absorption）。
- E2E：主套件 **47**、P1.5 **8**、resume **4** 全绿；start 套件该轮**不是 13 全绿**——缺 `backdrop-blur-md` 时首条用例红在 `:53`，serial 模式下其余 12 条不跑（三轮实测）；补类后 **13 passed**（见末节）。
- `uv run ruff format --diff src tests`：165 files already formatted；`ruff check`：All checks passed；`mypy --strict src`：61 files 无问题（本轮未改 Python）。
- 变异复核（改坏→红→还原）：去掉 `flex-1`（宽 438 ≠ 1280）、去掉 `h-6 w-6`（行高不等）、加回 `custom` 预设、去掉切预设清 token、读旧闭包/兜底文案、去掉默认吸收、把 mock 技术错误映射改坏（对应单测各红一条）。二轮自述里的「去掉 `backdrop-blur-md`」不成立——该类名当时不在代码里，没有可去掉的东西，本轮不计入变异；三轮的实测见末节。
- 环境说明：本沙箱 `npx playwright install chromium` 从 CDN 下载过慢未完成，E2E 用系统 Chrome（临时 config 加 `channel: "chrome"`，未入库）；入库的 config 仍用 Playwright 自带 chromium。
- `openspec validate --all --strict`：本沙箱仍未安装 `openspec` 命令，未能在本地跑这道门禁；本轮只改既有 Requirement 文本并新增 2 个 Scenario，未新增 Requirement/头。

## 差异表（改动前 → 改动后）

| 区域 | 改动前 | 改动后 | 证据 |
|---|---|---|---|
| 启动 | 无 provider 引导；无令牌时先显示访问令牌窗 | 无令牌且未配 provider 时直接显示 `start-dialog`（压暗应用骨架，不叠令牌窗）；提交/关闭后仍无令牌才显示令牌窗。有令牌但无会话时同样先引导 | S1–S3；`App.test.tsx`；`token-gate.spec.ts`；`start-onboarding.spec.ts` |
| 左栏标题行 | 4 个图标（含「自定义新建」） | 3 个图标：新建会话 / 新建分组 / 设置；删除自定义新建面板 | 04、05；`SidebarLayout.test.tsx`；`permission-switch.spec.ts` |
| 新建会话 | 自定义面板可覆盖全部请求体字段；顶部单入口未选中工作区时不带 `workspace`；工作区组头另有「＋」 | 只保留顶部 `new-session-open` 一个入口，组头「＋」与自定义面板均删除；`settings.defaults.workspace` 会规范化后进入创建请求；未配才不带 `workspace` | `workspaces.ts`；`workspaces.test.ts`；`sessions.spec.ts`；`v4-workspaces.spec.ts` |
| 创建失败 | 未分组 400 只写入不可见的 `workspaceErrors.ungrouped` | 未分组失败显示 `create-error`；工作区失败仍走组内错误 | `sessions.spec.ts`「顶部新建 400…」 |
| 设置 | 含宿主状态（protocol / features / max_sessions / queue_depth / approval timeout）与 `defaults` 数值项 | 只留长期配置：模型服务、新会话默认值、对话显示、通知；workspace 空 = 宿主自动生成；无密钥值输入 | 05；`Settings.test.tsx` |
| S4 host | 规格未点名 `session_id` | 规格明确 `session_id` 非白名单 → 400 `INVALID_ARGUMENT` 且不建日志；补测试；协议仍为 1 | `openspec/specs/host-api/spec.md`；`test_cli_host_protocol_surface.py` |

## 门禁

- `UV_FROZEN=1 SHELL_GATES_SKIP_INSTALL=1 scripts/shell-gates.sh`：边界扫描、typecheck、vitest 550、主 E2E 47、P1.5 8、resume 4、start 6 全绿。
  - 本沙箱在已有 `node_modules` 上跑 `npm ci` 会 `EAGAIN: rmdir`；`rm -rf node_modules && npm ci` 可正常装齐（246 packages），随后跳过重复安装跑其余门禁。这是沙箱文件系统行为，不是门禁放宽。
- `uv run ruff format --diff src tests`：163 files already formatted。
- `uv run ruff check src tests`：All checks passed。
- `uv run mypy --strict src`：Success, 60 files。
- `uv run pytest tests/test_cli_host_protocol_surface.py -q`：27 passed（含新增 `test_create_session_rejects_session_id_without_creating_log`）。
- Python 全量 `coverage run -m pytest -q`：**1515 passed, 29 skipped, 1 failed**，TOTAL 覆盖率 **94.20%**（地板 94）。唯一失败是 `tests/test_write_deny.py::test_seatbelt_profile_lists_exactly_the_writable_roots` 在 Linux 上找不到 macOS 的 `sandbox-exec`，与本次改动无关；新增 S4 测试全绿。

## 已知 / 未处理

- 720 窄态 `document.scrollWidth=706`、`clientWidth=705`，截图底部可见 1px 级横向滚动条；这是既有多栏布局的滚动条取整差异，本次未改 `index.css` 或全局布局。
- 未触碰 `shell/src/index.css` 与 token 分支已有样式/测试改动；`SettingsPanel` / `SessionSidebar` 的必要改动是在其现有 token 类名之上做结构与文案调整。

## 三轮复验修复（2026-12-16，三轮）

第三轮独立复验判 ISSUES，理由是二轮自述与代码不符。查证与修复：

| # | 事实（命令实测） | 改法 | 实测 |
|---|---|---|---|
| R1 | `git grep -n "backdrop-blur" -- shell/src` 在 `a942ba0` **无命中**（退出码 1）；`bfe7d9d` 只加了 `data-testid="dialog-scrim"` 一行 | `shell/src/components/Dialog.tsx` 遮罩类名补 `backdrop-blur-md`（背景仍 `bg-black/50`） | 同上命令 → `shell/src/components/Dialog.tsx:44: ... bg-black/50 backdrop-blur-md`；start 套件 **13 passed / 0 failed** |
| R2 | `playwright.start.config.ts` 是本分支新增，它写的 `shell/.e2e-start/` 没进 `.gitignore`，跑完 start 会留未跟踪目录 | `.gitignore` 的「壳（shell/）」分组补 `shell/.e2e-start/` | `git check-ignore -v shell/.e2e-start/config/providers.json` → `.gitignore:47:shell/.e2e-start/`；跑完 start 后 `git status --short` 不含 `.e2e-start/` |
| R3 | 二轮写的「start 13 全绿」与「去掉 `backdrop-blur-md` 后两条都红」都不成立 | 更正上文两处 | 见 R1 与本节实测 |

### start 套件实测

命令：`UV_FROZEN=1 npx playwright test -c playwright.start.config.ts --reporter=line`（13 条用例；本沙箱实际用未入库的临时 config，与入库版只差 `channel: "chrome"`，见下）。

- 修前（遮罩类名等于 `a942ba0` 原样，无 `backdrop-blur-md`）：**1 failed / 12 did not run**。首条用例红在 `start-onboarding.spec.ts:53`（`expect(scrim.blur).not.toBe("none")`）；该文件开头是 `test.describe.configure({ mode: "serial" })`，失败后其余用例不跑。单独跑 `720 首开遮罩同样有背景模糊` 红在 `:147`。复验单上写的是 11 passed / 2 failed——两条红线的位置与本沙箱一致，但 serial 级联下本轮实测只有首条真的失败、其余不跑。
- 修后：**13 passed / 0 failed**。
- 环境说明：本沙箱 `npx playwright install chromium` 从 CDN 下载无进展，实跑用系统 Chrome（临时 config 加 `channel: "chrome"`，未入库）；入库的 `playwright.start.config.ts` 未改。
- `UV_FROZEN=1 npx vitest run`：**76 files / 560 tests 全绿**。
- 本轮**没有**做新一轮变异复核，本节不写未发生的结论。
