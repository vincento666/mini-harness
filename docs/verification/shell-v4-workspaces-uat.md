# shell-v4-workspaces：UAT 场次与观察表（骨架，propose 时立）

**执行与判决**：独立浏览器代理（Playwright）跑并独立判决（实现者不参与观察）。复验环境与首轮 fixture 修正见下方「环境」小节；场次用 mock fixture 建工作区，U3 用真实端点。

## 场次

| # | 场景 | 预期 |
|---|---|---|
| U1 | 新建工作区（路径从「已知工作区」下拉选）→ 在组头点「＋」 | 零表单进入空态，焦点在 composer；`POST /api/sessions` 请求体字段与工作区默认值一致且带 `workspace=<工作区路径>`；该工作区同时成为选中工作区 |
| U2 | 连建三个工作区，并在三个工作区与「未分组」组各建 7 个会话 | 顺序：三个工作区按建立顺序在前、「未分组」恒在末；组内最近在前，每组首屏 5 条 + 「显示更多」；「未分组」组头**没有任何按钮**（无「＋」、无「…」菜单，hover 也不出现）；工作区组头无 chevron、点击不折叠 |
| U3 | 工作区默认值设为预设「标准」+ 真实端点，发一句任务 | 会话在工作区目录里真实跑完一轮，回答出现在画布；工作区设置未被动过 |
| U4 | 刷新页面；然后把 `shell:workspaces:1` 依次改成 `not json`、`{"version":2}`、以及一个含相对路径/越界 preset 的工作区后各刷新一次 | 第一次工作区/顺序/选中态不变；后三次页面照常启动、非法条目被丢弃、无未捕获异常 |
| U5 | 改一个工作区默认模型，打开该工作区下的旧会话 | 旧会话模型组合不变；新建会话才用新模型 |
| U6 | 移除一个仍有会话的工作区 | 会话出现在「未分组」组；目录仍在磁盘；网络面板无 `DELETE` |
| U7 | 先点某工作区组头，再刷新页面，点顶部「新会话」；然后点「未分组」组头，再点顶部「新会话」 | 第一次（刷新前后一致）请求体 `workspace` 等于该工作区路径、会话落该组；第二次请求体不含 `workspace` 键、会话落「未分组」 |
| U8 | 悬停某工作区组头，逐个检查「＋」与「…」按钮的可访问名 | 两个按钮都只在 hover 时出现，且都能读出中文可访问名（`aria-label` 与 `title` 一致）；「未分组」组头读不到任何按钮 |

## 执行环境与偏差（执行者记）

- 浏览器驱动：`@playwright/test`（`shell/node_modules`）的 Chromium，headless，视口 1280×900/1000，每场一个全新 context（localStorage 空）；token 只经 `localStorage["minihns.web.token"]`（`addInitScript`），其余全为点击/输入/hover；`page.on("request")` 记录 `POST /api/sessions` 请求体与 `DELETE`，`pageerror`/`console error` 全量收集。
- mock 环境：web `http://127.0.0.1:19442` → host 19432。**首轮执行时该 host 的 fixture 路径是坏的**（`--fixture e2e/fixtures/turns.json` 相对仓库根解析、`e2e/` 不存在，任何零表单新建返回 `400 INVALID_ARGUMENT ... No such file or directory`），执行者临时建 `e2e -> shell/e2e` 符号链接跑通首轮、跑完即删；**复验（commit 919b238 后）host 已重启为 `--workspace /tmp/v4-uat/ws1 --session-dir /tmp/v4-uat/sessions --fixture shell/e2e/fixtures/turns.json`**，零表单新建正常。
- 真实端点环境：web `http://127.0.0.1:19441` → host 19431（openrouter / `deepseek/deepseek-chat`，`--allow-auto-approval`，无 `--allow-danger-full-access`），工作区 `/private/tmp/v4-real/ws-real`（即题面的 `/tmp/v4-real/ws-real`）。
- 并发上限：mock host `capabilities.max_sessions=4`。每建一个会话后即用 `DELETE /api/sessions/<id>` 释放额度；**DELETE 只把会话标 `ended`，索引条目仍在列表里**（宿主语义），所以后几场的「未分组」组会累积前几场留下的 ended 会话（U2 当场那一刻仍是干净的 7 条）。U2 场次另有 6 条本文件首次失败尝试（未及时释放额度，被 `429 TOO_MANY_SESSIONS` 挡住）留下的 ended 会话，落在工作区 A 组，故 A 组显示「共 13 条」。
- macOS `/tmp` 是 `/private/tmp` 的符号链接，宿主回报的 `session.workspace` 是 realpath（`/private/tmp/...`）。壳按字符串比较、不做 realpath（design 已裁为可接受代价），所以本表一律用 `/private/tmp/...` 作为工作区路径，避免把这条已知代价混进本场判据。
- 首轮 U2 的三工作区与 U5 的默认模型改动在产品 UI 里没有入口（见「判决」D1/D2），当时只能用 `page.evaluate` 写 `localStorage["shell:workspaces:1"]` 后刷新（测试手段，不是产品代码）；复验时两者已可从 UI 完成，未再写存储。
- 只读性：未修改 `src` / `tests` / `openspec` / `shell/src`；临时脚本（`shell/.uat-*.mjs`）与上面的符号链接在跑完后删除。

## 观察表

| # | 预期 | 实测 | 判决 | 证据 |
|---|---|---|---|---|
| U1 | 见上 | 零工作区时「自定义…」内联「新建工作区」（此时**没有**「已知工作区」下拉：known 列表为空故不渲染）；填绝对路径 + 标题、预设保持默认「标准」→ 组头出现。组头「＋」：无表单直接进空态（`new-session-panel` 计数 0），`document.activeElement` 即 `composer-input`；`POST /api/sessions` body 恰为 `{"sandbox":"workspace-write","approval":"ask","workspace":"/private/tmp/v4-uat/ws1"}`（= `defaults.preset=standard` 展开 + `workspace`，空字段缺席，与 `settings.defaults.preset=standard`、无 profile 一致）；组头 `data-selected="true"`，`lastSelectedWorkspaceId` 写为该 uid，会话落该组（未分组 0 条）。<br>**复验（D1 修复后，commit 919b238）**：已有工作区 A 时点侧栏底部「新建工作区」（`new-workspace-open`，可见）→ 面板打开，「已知工作区」下拉（`new-workspace-known`）**出现**，选项为 `手动输入` + `/private/tmp/v4-uat/ws1`；`selectOption` 选 A 后绝对路径输入被填成 A；再填 `/private/tmp/v4-uat/ws11` + 标题「工作区B」提交 → 组序 `工作区A → 工作区B → 未分组`，`order` 与 `workspaces[].path` 均按建立顺序落盘，面板自动收起，零 console/pageerror。 | PASS | 首轮：`U1.png`、`U1-step0-panel.png`、`U1-step1-after-create.png`；复验：`U1b.png`、`U1b-step0-known-dropdown.png` |
| U2 | 见上 | 建完第 1 个工作区后再开「自定义…」：`new-workspace-panel` 计数 0、`new-workspace-known` 计数 0 —— UI 没有第二个工作区入口（D1），故按上文用 localStorage 预置 A/B/C（order 同建立顺序）后跑观察项。组序 `A → B → C → 未分组`；每组渲染 5 条并出现「显示更多」（B/C/未分组「共 7 条」，A「共 13 条」）；DOM 顺序与 API `created_at` 倒序一致（三组 `newestFirst=true`）；点「显示更多」A 由 5 → 10 条；「未分组」组头 hover 前后 `button` 恒为 1（就是组头自身，`aria-label` 为 null），`new-session-in-*` / `workspace-menu-*` 计数 0；工作区组头 `svg path[d="m6 3.5 4.5 4.5L6 12.5"]` 计数 0，点组头前后渲染条数 5 → 5（不折叠）。28 次 `POST /api/sessions` 的 `workspace` 分别等于三组路径，未分组 7 次不含 `workspace` 键。 | PASS | `U2.png`、`U2-step1-three-groups.png`、`U2-show-more.png`、`U2-step0-no-second-workspace-entry.png` |
| U3 | 见上 | 真实端点 19441：建工作区只填路径/标题，「标准」`data-active="true"`，落盘 `defaults={"preset":"standard"}`；组头「＋」body = `{"sandbox":"workspace-write","approval":"ask","workspace":"/private/tmp/v4-real/ws-real"}`（201），composer 获得焦点。发「请只回复四个字：工作区测试通过」→ **4.0 s** 后日志出现 `turn/end(MODEL_COMPLETED)`，画布依次显示用户消息、「工作区测试通过」、「已完成分析 用时 4s · 1 步 · 0 次工具调用」；日志 `session/start` 为 `workspace=/private/tmp/v4-real/ws-real`、`provider=openrouter`，`model/response.content="工作区测试通过"`。回合后 `defaults` 仍为 `{"preset":"standard"}`（未被改动，无 `model` 键被顺手写入）。 | PASS | `U3.png`；会话日志 `/tmp/v4-real/sessions/<sid>.jsonl` |
| U4 | 见上 | 普通刷新：组序（工作区0/1/2 → 未分组）、`data-selected`（组 1 为 true）、storage 原文逐字不变（含 `order` 与 `lastSelectedWorkspaceId=uat-1`）。`"not json"` → 只剩「未分组」，无 pageerror/console error；`{"version":2}` → 同上；混合非法（`./work` 相对路径 + preset `yolo` + 一条合法 `readonly`，`order` 混入 `ghost` 并漏掉合法项，选中指向非法项）→ 只渲染「合法」，顺序修复、选中回落未分组，storage 原文未被改写，全程无未捕获异常。 | PASS | `U4.png`、`U4-not-json.png`、`U4-version-2.png` |
| U5 | 见上 | 先建工作区并零表单建旧会话 s1、跑完一轮（`turns=1`，`session/start` 1 条、13 行）。首轮「改默认值」只有预设三档、0 个文本输入（D2），故当时用 localStorage 写 `defaults.model="mock-next-model"` 代跑；打开旧会话：新增 `POST` 0 次、`DELETE` 0 次，`GET /api/sessions/<id>` 视图逐字段相同，`session/start` 仍 1 条、日志仍 13 行（未重新装配），画布仍是原对话；随后组头「＋」新建 body = `{"sandbox":"workspace-write","approval":"ask","model":"mock-next-model","workspace":"/private/tmp/v4-uat/ws7"}`。<br>**复验（D2 修复后，commit 919b238）**：「…」→「改默认值」出现 `workspace-defaults-model-<id>`（placeholder `model（留空回落全局默认）`，预设三档仍在，计数 3）→ 填 `mock-next-model` 点「保存」→ 落盘 `defaults={"preset":"standard","model":"mock-next-model"}`；组头「＋」新建的 `POST /api/sessions` body = `{"sandbox":"workspace-write","approval":"ask","model":"mock-next-model","workspace":"/private/tmp/v4-uat/ws13"}`（`body.model === "mock-next-model"`）；再打开旧会话 s1：新增 `POST` 0、`DELETE` 0，日志 13 行/`session/start` 1 条不变（未重新装配），视图逐字段不变，画布仍是「你好 / 你好，我是 mock 回答。」+「已完成分析」。清空 model 保存后 `defaults.model=""`，新建 body 不含 `model` 键（回落全局默认/宿主默认）。注：mock 日志不记录每会话的 `model` 值，「旧会话组合不变」以「零创建请求 + 未重新装配 + 视图不变」为证。 | PASS | 首轮：`U5.png`、`U5-step0-defaults-ui.png`；复验：`U5b.png`、`U5b-step0-model-input.png` |
| U6 | 见上 | 工作区下先有 2 个会话（组内 2 条，目录存在）。菜单显示 `改名 / 改默认值 / 设为默认工作区 / 移除（不删目录与会话）`，点移除后：工作区组消失（计数 0）；2 个会话 id 双双出现在「未分组」组；目录仍在磁盘（`fs.existsSync` true，仍是空目录）；网络里 `DELETE` 计数 **0**；`shell:workspaces:1` 变为 `{"version":1,"workspaces":[],"order":[]}`。 | PASS | `U6.png`、`U6-step0-before-remove.png` |
| U7 | 见上 | 点工作区组头 → `data-selected="true"`；刷新 → 仍为 true；顶部「新会话」body = `{"sandbox":"workspace-write","approval":"ask","workspace":"/private/tmp/v4-uat/ws9"}`（201），新会话 id 出现在该工作区组、不在未分组。点「未分组」组头后再点顶部「新会话」→ body = `{"sandbox":"workspace-write","approval":"ask"}`（**无 `workspace` 键**，201），新会话落在未分组组；此时 storage 里 `lastSelectedWorkspaceId` 已删除。 | PASS | `U7.png`、`U7-step1-workspace.png` |
| U8 | 见上 | 未悬停（鼠标移到别处）：两按钮自身 `display:inline-flex`，但父容器 `display:none`、boundingBox 0×0、`getByRole(...).isVisible()` 均为 false；hover 后父容器 flex、24×24、`isVisible()` 均 true。`aria-label` 与 `title` 逐字相同：`在「悬停工作区」新建会话` / `「悬停工作区」工作区菜单`，可用 `getByRole("button", {name: 中文名})` 取到。未分组组头 hover 后 `new-session-in-*` / `workspace-menu-*` 计数 0；组头自身仍是 1 个 `button`（可访问名来自文本「未分组」，无 `aria-label`），这符合规格「点它的组头即取消选中」。 | PASS | `U8.png`、`U8-ungrouped.png` |

## 判决

- **U1–U8 全部 PASS**（8/8，无 FAIL、无 BLOCKED）；其中 U1、U5 在 D1/D2 修复（commit 919b238）后**复验 PASS**。
- **判决者**：独立代理（非实现者）。
- **日期**：2026-12-13（首轮）；2026-12-13 复验（D1/D2）。
- **证据目录**：`docs/verification/shell-v4-workspaces-uat-evidence/`（U1–U8 主图 + 步骤图，共 23 张，含复验 `U1b*.png` / `U5b*.png`）。

### 首轮发现的两处偏差：均已修复并复验 PASS

- **D1（已修复）**：首轮 U1「路径从「已知工作区」下拉选」与 U2「连建三个工作区」在产品 UI 里不可达 —— `NewWorkspacePanel` 只在 `workspaces.length === 0` 时内联，且「已知工作区」下拉要求 known 非空，两条合起来使该下拉任何时刻都不渲染。commit 919b238 在侧栏底部新增「新建工作区」入口（`new-workspace-open`，已有工作区时也渲染 `NewWorkspacePanel`）。复验：入口可见、`new-workspace-known` 下拉出现且列出已有路径、`selectOption` 能预填绝对路径、用该入口建第二个工作区后组头与落盘（`order`/`paths`）按建立顺序正确、面板自动收起、零异常。复验结论 **PASS**（`U1b.png`、`U1b-step0-known-dropdown.png`）。
- **D2（已修复）**：首轮「改默认值」只提供预设三档，改工作区默认模型无 UI 入口。commit 919b238 在同一处新增 `workspace-defaults-model-<id>` 输入（留空回落全局默认）。复验：保存后 `defaults.model="mock-next-model"`，组头「＋」新建的请求体 `model` 等于该值；旧会话零创建请求、未重新装配、视图与画布不变；清空后 `defaults.model=""` 且新请求体不含 `model` 键。复验结论 **PASS**（`U5b.png`、`U5b-step0-model-input.png`）。
- 说明：U2 的行为判据（组序 / 首屏 5 条 + 显示更多 / 未分组无按钮 / 组头不可折叠）本就通过，其「连建三个工作区」的前置步骤在 D1 修复后已可由 UI 完成，本表未重跑 U2（修复只增加入口、未改分组与列表逻辑）。

### 仍存的环境侧偏差（非产品缺陷）

- 首轮 mock host 的 `--fixture` 相对路径坏（见「执行环境与偏差」）；复验时已由实现者以 `shell/e2e/fixtures/turns.json` 重启修正，未再复现。
- **观察（不判）**：`/tmp` 工作区的会话在宿主侧回报 `/private/tmp/...`，壳不做 realpath，因此真实用户若把工作区路径填成 `/tmp/x` 而宿主回报 `/private/tmp/x`，会话会落进「未分组」——这是 design 已裁决接受（第 125 行）的代价，本表按 `/private/tmp/...` 取证，未计入判据。
