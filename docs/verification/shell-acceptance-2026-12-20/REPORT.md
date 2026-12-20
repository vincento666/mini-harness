# Shell 三支 change 独立验收报告

- 验收角色：测试工程师（独立会话、独立上下文，不引用开发自述）
- 验收日期：2026-12-20
- 基线：`c0a16c1`（nightly-20261220，三个 change 的共同起点）
- 被测：`change/session-continuation@7ebdfcb`、`change/portal-turn-header-spacing@db50b9f`、`change/portal-composer-selection-feedback@9ff7ce4`
- 方式：四个独立导出树（base / s1 / s2 / s3），各自构建 shell，起真实 `minihns host` + `minihns web`，用 Playwright Chromium（1.65.2，1280×720）驱动真实浏览器；另跑三支自带的 e2e 与 vitest/tsc 作佐证。
- 纪律：不合并、不推代码、不改产品代码；本目录之外工作区无新增跟踪文件（仅本目录为 untracked）。

## 结论

| # | change | 结论 | 一句话 |
|---|---|---|---|
| 1 | session-continuation@7ebdfcb | **PASS** | 旧会话不再出现「会话已结束」；composer/发送按钮可用；续聊拿到回复并进入会话流；缺密钥仅横幅、不锁输入；子代理仍只读。基线在文案与缺密钥可用性上不达标。 |
| 2 | portal-turn-header-spacing@db50b9f | **PASS** | 门户首轮结束出现「已完成，用时 …」静态标题且不可点；置顶新消息上间距 = 首条消息上边距 = 10px。基线两者均不达标。 |
| 3 | portal-composer-selection-feedback@9ff7ce4 | **PASS**（附 1 条非阻塞观察） | 模型/权限芯片、勾选、`data-active` 立即更新；建会话 payload 分别携带 `provider_id` 或档案端点四项 + 权限两轴。基线不达标。 |

未验证项：无（三条判据均在真实浏览器完成）。限制：LLM 侧用宿主 mock fixture，未接真实模型端点；本批 change 只改壳层，不影响该结论。

---

## 1. change/session-continuation@7ebdfcb

### 判据与结果

| 判据 | 基线 `c0a16c1` | 目标 `7ebdfcb` | 结论 |
|---|---|---|---|
| 打开旧会话不出现「会话已结束」 | 页面无该串 | 页面无该串 | 通过 |
| composer 可用、有发送按钮 | 可用（成功恢复路径） | 可用 | 通过 |
| 发消息能收到回复并进入会话流 | `继续任务` → `第二答`，行数 2→4 | 同左 | 通过 |
| 侧栏/会话头「可继续」 | ended 态显示「已结束」 | ended 态显示「可继续」 | 通过 |
| provider 缺密钥：只横幅、不锁输入 | 横幅有；输入**禁用**，placeholder「会话已结束」 | 横幅有；输入**可用**、发送按钮在，placeholder「输入消息…」 | 通过 |
| 子代理 depth>0 仍只读 | 输入禁用、占位「子代理会话（只读查看）」、无活流/resume | 同左 | 通过 |

### 关键证据

- 目标成功续聊请求序列：`POST /resume` ×1 → `GET /events?snapshot=1` → `GET /events` → `POST /messages`；无 `/history/events` 只读回放（见 `s1/result-1a.json`）。
- 目标缺密钥横幅原文：`INVALID_ARGUMENT: 环境变量 ACC_MISSING_KEY 未设置或为空：--provider deepseek 需要密钥`；同时 `composer-input` enabled、`composer-send` visible、会话头「可继续」（`s1/result-1b.json`）。
- 基线缺密钥：`enabled=false`、`sendVisible=false`、`placeholder=会话已结束`、会话头「已结束」（`baseline/result-1b.json`）。
- 目标自带 e2e：`resume-on-open.spec.ts` 4 passed（`s1/e2e-resume.log`）。

### 口径说明（非缺陷）

自动恢复**成功后**宿主把会话置回 `idle`，侧栏/会话头按规格转为「空闲」（web-shell 规格：以响应 `SessionEntry` 替换条目、状态转 idle）。因此「可继续」在 **ended 态**可见（打开前侧栏、恢复失败时头部），恢复成功后不再显示——这是规格要求的状态事实，不判失败。证据：目标 `itemBefore="可继续…"`、`headerLate="空闲"`；基线 `itemBefore="已结束…"`。截图 A 是续聊完成后（头部「空闲」）；ended 态「可继续」见截图 B 头部与 `s1/result-1a.json` 的 `itemBefore`。

### 证据文件

- [目标截图 A：旧会话续聊](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/s1/A-old-session.png)
- [目标截图 B：缺密钥只横幅不锁输入](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/s1/B-missing-provider-key.png)
- [目标截图 C：子代理只读](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/s1/C-subagent-readonly.png)
- [目标原始结果 1a](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/s1/result-1a.json) / [1b](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/s1/result-1b.json)
- [基线截图 A](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/baseline/A-old-session.png) / [B](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/baseline/B-missing-provider-key.png) / [结果 1a](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/baseline/result-1a.json) / [1b](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/baseline/result-1b.json)

**B 场景构造说明（可复核）**：先由真实宿主创建 mock 会话并跑完一轮、关闭，再把该会话日志的 `session/start` 与 `model/request` 中 provider 改为 `deepseek`、`api_key_env` 改为未设置的 `ACC_MISSING_KEY`、删除 fixture，重启宿主后用真实浏览器打开。失败由宿主装配层真实返回，不是浏览器路由伪造。

---

## 2. change/portal-turn-header-spacing@db50b9f

### 判据与结果

| 判据 | 基线 `c0a16c1` | 目标 `db50b9f` | 结论 |
|---|---|---|---|
| 门户首轮结束出现「已完成，用时 …」 | 无任何 `turn-group-title` | `已完成，用时 1 秒` | 通过 |
| 标题静态不可点 | 无标题 | `data-static="true"`，`turn-title-button` = 0 | 通过 |
| 首条消息上边距 = 10px | 10px | 10px | 通过 |
| 新消息置顶上间距 = 首条消息上边距 | `pinnedGap=0`（相差 10px） | `pinnedGap=10`，`scrollTop=195` | 通过 |
| 两轮都留静态标题 | 0 | 2 | 通过 |

### 关键证据

- 目标量测：首轮 `{firstInset:10, pinnedGap:10, scrollTop:0}`；第二轮置顶 `{firstInset:10, pinnedGap:10, scrollTop:195}`（`s2/result-2.json`）。
- 基线量测：第二轮置顶 `{firstInset:10, pinnedGap:0, scrollTop:175}`，标题文本为空（`baseline/result-2.json`）。
- 目标自带 e2e：`portal-session.spec.ts` + `v13-viewport-and-rate.spec.ts` 共 6 passed（`s2/e2e.log`）。

### 证据文件

- [目标截图](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/s2/portal-turn-header-spacing.png) / [原始结果](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/s2/result-2.json) / [e2e 日志](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/s2/e2e.log)
- [基线截图](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/baseline/portal-turn-header-spacing.png) / [基线结果](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/baseline/result-2.json)

---

## 3. change/portal-composer-selection-feedback@9ff7ce4

### 判据与结果

| 判据 | 基线 `c0a16c1` | 目标 `9ff7ce4` | 结论 |
|---|---|---|---|
| 选模型后芯片文案立即更新 | 仍「选择模型」 | `deepseek/deepseek-chat` | 通过 |
| 模型菜单勾选态 | `data-active=false`、无 selected、check opacity 0 | `data-active=true`、`selected`、check opacity 1 | 通过 |
| 选权限后芯片文案立即更新 | 仍「—」 | 「只读」 | 通过 |
| 权限菜单勾选态 | `data-active=false`、check opacity 0 | `data-active=true`、`selected`、check opacity 1 | 通过 |
| 建会话 payload：`provider_id` 路径 | 落到默认档案（`provider:openai…`），无 `provider_id` | `{"sandbox":"read-only","approval":"ask","provider_id":"…"}`，无端点四项 | 通过 |
| 建会话 payload：档案端点四项 | 选中的第二档案未生效，仍是第一档案 | `provider/model/base_url/api_key_env` = 所选 `openrouter/qwen-2.5-72b/…/ACC_OTHER_KEY` | 通过 |
| 权限两轴 | 随默认档（碰巧 `workspace-write/ask`） | `read-only/ask` 与 `workspace-write/ask` 均按显式选择 | 通过 |
| 门户选择不发会话内 `/model`、`/permission` | 是 | 是 | 通过 |

### 非阻塞观察（OBS-1）

- 现象：门户选「宿主 provider 记录」后再把思考强度选为 `low`，建会话 payload 仍只有 `provider_id`，**丢失 `reasoning_effort`**（实测 `{"sandbox":"workspace-write","approval":"ask","provider_id":"…"}`）。
- 范围：仅 provider 记录路径；档案路径会把 `reasoning_effort` 带进四项之外。
- 判断：不在本次三条验收判据内，不影响 PASS；属于壳层 `portalProviderOverride` 在 `provider_id` 分支未合并强度字段的缺口，建议后续 change 处理。证据见下文命令 `script-extra` 输出。

### 证据文件

- [目标 provider_id 截图](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/s3/portal-selection-provider-id.png) / [档案截图](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/s3/portal-selection-profile.png)
- [目标原始结果](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/s3/result-3.json) / [e2e 日志](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/s3/e2e.log)
- [基线 provider_id 截图](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/baseline/portal-selection-provider-id.png) / [基线结果](computer:///workspace/mini-harness-nru9o67g/docs/verification/shell-acceptance-2026-12-20/baseline/result-3.json)

---

## 门禁佐证（非本次验收判据，供参考）

| 项 | 基线 | s1 | s2 | s3 |
|---|---|---|---|---|
| `npm run typecheck` | 0 | 0 | 0 | 0 |
| `npm run test`（vitest） | 746 passed | 749 passed | 746 passed | 750 passed |
| 自带 e2e | 未跑（旧规格） | 4 passed | 6 passed | 1 passed |

说明：首次运行 vitest 时四个树都在 `tests/core/kernel-diff.test.ts` 因 `uv run --project ..` 重新解析依赖（`aiohttp>=3.14.5` 被 yank）失败；设置 `UV_NO_SYNC=1 UV_PROJECT_ENVIRONMENT=<已同步 venv>` 后四树全绿。这是本机 uv 索引解析环境问题，基线同样复现，非 change 回归。

## 复现步骤（摘要）

1. `git archive <sha> | tar -x -C <dir>` 导出四棵树；`uv sync --frozen`；`npm ci`；`npm run build`。
2. 每棵树起真实宿主与 Web：
   `minihns host --http --port <p> --fixture e2e/fixtures/two-turns.json --allow-auto-approval --allow-danger-full-access --workspace … --session-dir …`
   `minihns web --port <p> --upstream … --static-dir dist`
3. 独立 Playwright 脚本（`script1a/1b`、`script2`、`script3`）以 localStorage 注入 Web token 后操作真实页面，断言与量测写入 `result-*.json`、截图 PNG。
4. 建会话 payload 用浏览器 `page.route` 截获（只截获、不改选择逻辑）；其余场景不 mock 网络。

## 附：变更范围

- s1：`Composer.tsx`、`SessionCanvas.tsx`、`session-view.ts`、`stores/app.ts`、`web-shell` 规格、相关单测/e2e（14 文件）。
- s2：`App.tsx`、`TurnGroup.tsx`、相关单测/e2e（10 文件）。
- s3：`Composer.tsx`、`core/workspaces.ts`、`stores/app.ts`、新 e2e 与单测（6 文件）。
