# shell-session-start 独立验收（第二轮，`fca11d4`）

- 验收角色：测试工程师（独立会话，未参与实现；不接受开发自述，只认本机复现）
- 被测对象：`origin/change/shell-session-start` @ `fca11d46`（= `main@dd45448` + 11 个提交，叠加未合入 main 的 `change/shell-ui-visual-alignment@49f0dcaf`）
- 验收环境（本机实测）：

```bash
# host：空 provider、空会话目录（/tmp 下，不碰仓库）
UV_FROZEN=1 MINIHNS_HOST_TOKEN=uat-host-token-0123456789abcdef0123 \
  MINIHNS_CONFIG_DIR=/tmp/uat-r2/config \
  uv run --project . minihns host --http --port 19435 --allow-auto-approval \
  --workspace /tmp/uat-r2/ws --session-dir /tmp/uat-r2/sessions
# OpenAI 兼容桩（自定义端点拉模型列表）
node shell/e2e/stub-openai.mjs 19431
# web：静态产物 + 反代 host
cd shell && npm run build && \
UV_FROZEN=1 MINIHNS_HOST_TOKEN=uat-host-token-0123456789abcdef0123 \
  MINIHNS_WEB_TOKEN=uat-web-token-0123456789abcdef0123 \
  uv run --project .. minihns web --port 19445 \
  --upstream http://127.0.0.1:19435 --static-dir dist
```

浏览器：桌面 Chrome 157 + 自写 Playwright 探针（`evidence/probes/probe1..7.cjs`，逐条对着真实 host/web 跑，不复用开发自带 E2E）。

## 结论：**ISSUES**

新功能主线（预设只填 token、宿主存 token、两模式互斥、跨相位保活、视觉规格）本机可复现通过；上一轮遗留项 **1 条 P1 未修、3 条 P2 未修**，另新增 2 条 P2；门禁里 `openspec validate --all --strict` 在本机跑不通（与 `main` 同基线，属既有门禁缺口，不计为本分支回归）。

| 级别 | 数量 | 摘要 |
|---|---|---|
| P0 | 0 | 无 |
| P1 | 1 | 首屏遮罩仍无毛玻璃（`backdrop-filter: none`），上轮 P1 未修 |
| P2 | 5 | 首屏骨架跳变未修；点 `+` 仍把 `--provider mock 需要 --fixture` 原样透出且触发面更大；保存失败吞掉真实原因 + 预设下拉有非法项；预设间切换 token 不清空；`9fcef214` 的 `.attachments/*.png` 仍在树里 |

## 逐项判定

| # | 判定点 | 结论 | 关键实测 |
|---|---|---|---|
| 1 | 预设只填 token / 官方 base URL 写死 / 保存后拉模型 / 端点不通回落 / 两模式互斥 / 不串值 | **通过**（有 1 条 P2 风险） | 预设态表单只有「预设 select + token」，无可编辑 base_url/model；落库 `base_url=https://api.deepseek.com`；`POST /api/providers/{id}/models` 紧跟保存；断网时 `provider-models-source=拉取不到模型列表，已回落静态列表`、`detail=模型列表拉取失败：ConnectTimeout`，选项 `deepseek-chat/deepseek-reasoner`；自定义端点走桩返回 `stub-model/stub-model-2`（`remote`）；切模式后另一侧输入全空、切回来也是空（`probe2-facts.json`、`probe3-facts.json`、`R2-10`、`R2-15`） |
| 2 | token 不进 localStorage / 响应 / 日志；文件 0600；编辑不回显、留空沿用 | **通过** | `stat -c %a` → 目录 `700`、`providers.json` `600`；`GET /api/providers` 只有 `has_token:true`、无 `token` 字段无值；`localStorage` 只有 `minihns.web.token` 与 `shell:settings:1`（`profiles:[]` + `default_provider_id`），无 `sk-uat-*`；设置收起态 0 个密码框，编辑态 token 值为空、占位「已保存在宿主，留空即沿用」；留空保存后 `has_token` 仍 true、模型 `deepseek-reasoner` 未变（`probe5-facts.json`、`R2-13`、`R2-19`）；另起宿主实测：请求体里的 marker token 在宿主日志出现 **0** 次、在 `providers.json` 出现 1 次（`host-live-token-free.log`） |
| 3 | 跨相位保活 / 只留一个新建入口 / 弹窗无会话 id | **通过** | 无令牌首开：引导里补宿主令牌 → 保存 provider → 模型列表出现（`provider-form` 在 134 帧采样里 0 帧缺席，`provider-models` 于 5321ms 出现），选 `deepseek-reasoner` 后 `provider_id` 落 `settings.default_provider_id`、引导关闭；左栏标题行只有 `new-session-open / new-workspace-open / settings-open` 三个图标，组头无 `+`、无 `new-session-dialog`；引导表单字段只有 `provider-preset`（select）与 `provider-token`（password），无任何 `session_id` 字段/UUID 占位（`probe2-facts.json`、`probe6-facts.json`、`R2-20`） |
| 4 | 视觉：chevron / 关闭按钮 / 720 与 1214 | **通过**（720 有 1px 横向溢出，见观察项） | 关闭按钮 24×24、`border-radius:8px`、hover 底色 `rgb(240,240,240)`、键盘 `:focus-visible` 描边 `2px solid rgb(102,102,102)` offset `2px`；chevron `width/height=16`、`stroke-width=1.5`、`aria-expanded` 同步、展开 `matrix(0,1,-1,0,0,0)`（90°）；1214 弹窗 560×484 居中，720 弹窗 `x=80,y=208,560×484` 完整落在视口内、`scrollWidth=clientWidth=720`（`probe2-facts.json`、`R2-06/07/08/09`） |
| 5 | 遗留项复测 | **未通过**（P1×1、P2×2） | 见问题单 Q1/Q2/Q3 |
| 6 | 分支卫生：`9fcef214` 的 `.attachments/*.png` | **未通过**（P2） | 见 Q5 |
| 7 | `openspec validate --all --strict` | **跑不通 → 门禁缺口** | `npx @fission-ai/openspec@latest`（2.4.1）`validate --all --strict` → `Totals: 7 passed, 27 failed (34 items)`，`ERROR` 计数 **0**、全部是 warning（多为 requirement >500 字符）；同一命令在 `origin/main@dd45448` 上同样是 `7 passed, 27 failed`（warning 117 vs 本分支 120）。**不判为本分支回归，但这道门禁在本机不可作为通过信号** |

## 问题单

### Q1（P1，上轮遗留未修）首屏遮罩仍不是毛玻璃

- 现象：`start-dialog`/`settings-dialog` 共用 `Dialog` 遮罩，仍是 `bg-black/50` 平铺压暗，没有模糊层。
- 实测：`probe1-facts.json` → `overlayClass="fixed inset-0 z-dialog flex items-center justify-center bg-black/50"`、`overlayBackground="rgba(0, 0, 0, 0.5)"`、`backdropFilter="none"`（720/1214 都一样）。截图 [R2-01](shell-session-start-uat-r2-evidence/R2-01-firstopen-1214.png)、[R2-13](shell-session-start-uat-r2-evidence/R2-13-settings-edit.png)。
- 建议：`Dialog` 遮罩加 `backdrop-blur`（并保留不透明度），两处浮窗同源生效；顺带覆盖 reduced-motion/低端设备降级。

### Q2（P2，上轮遗留未修）首屏静态骨架与进入应用后的布局跳变

- 现象：`StartBackdrop` 是父级 `flex` 容器的普通子项（无 `flex-1/w-full`），实际只画出 **398px** 宽的一条（侧栏 240 + 主区 158），右侧 816px 是空底色；进入应用后变成「侧栏 240 + 主区 + 右栏 40」整屏，且侧栏标题行高度 29px → 33px。
- 实测：`probe1-facts.json` → 骨架 `sidebar.w=240, mainHeader.w=158`；应用 `sidebar.w=240, sidebarHeader.h=33`（骨架 29）。截图 [R2-01](shell-session-start-uat-r2-evidence/R2-01-firstopen-1214.png) 与 [R2-04](shell-session-start-uat-r2-evidence/R2-04-app-after-skip.png) 对比可见右侧由空白变为右栏/画布。
- 建议：骨架容器补 `flex-1 min-w-0`（并画出右栏占位）与真实标题行同高，或直接复用真实三栏的空态组件。

### Q3（P2，上轮遗留未修，且触发面比「无 provider」更大）点 `+` 仍把宿主技术错误原样显示

- 现象：请求体没有 `provider_id` 时，宿主 400 `INVALID_ARGUMENT: --provider mock 需要 --fixture 指向 JSON 数组`，壳把 detail 原样拼进红字：「宿主拒绝了这次创建请求：--provider mock 需要 --fixture 指向 JSON 数组」。
- 两种可复现路径（都实测到）：
  1. 宿主没有任何 provider：首开引导 → 点「稍后」→ 点 `+`（`probe1-facts.json` → `createError` 同上，响应 400）。
  2. **宿主已有 provider，但壳 localStorage 里没有 `default_provider_id`**（换浏览器/清缓存/新 profile）：引导不出现（`providerMissing` 只查 host 列表与旧 profiles），点 `+` 直接红字（`probe6-facts.json` → 请求体 `{sandbox,approval}`、`createError` 同上；截图 [R2-23](shell-session-start-uat-r2-evidence/R2-23-app-720.png)）。
- 对照：`settings` 里有 `default_provider_id` 时同一入口正常，请求体 `{sandbox,approval,provider_id}`，会话建成（`probe7-facts.json`，`sessionItems=1`、`canvas=true`、请求体无 `sk-`）。
- 建议：新建会话前若无 `settings.default_provider_id`，回落到 `GET /api/providers` 的 `default_provider_id`；仍无则给出人话（如「先在设置里添加模型服务」）而不是透出 `--provider mock 需要 --fixture`。

### Q4（P2）保存失败吞掉真实原因；预设下拉里混进非法项

- 现象 A：设置/引导里 provider 保存失败时，界面统一显示「保存失败」。实测：选预设下拉里的「自定义（OpenAI 兼容）」→ 端点显示为空（`端点 `）→ 提交，宿主回 400 `preset 只接受 deepseek / openai / openrouter，收到 'custom'`，界面只有「保存失败」（`probe4-facts.json` → `deadendError="保存失败"`；截图 [R2-17](shell-session-start-uat-r2-evidence/R2-17-preset-custom-deadend.png)）。
- 现象 B：`ProviderForm.saveProvider` 失败后 `setError(providersError ?? "保存失败")` 读的是点击时的闭包旧值（`providersError` 尚未更新），所以 `INVALID_ARGUMENT: …` 的 detail 永远到不了界面（`stores/app.ts` 的 `saveProvider` 与 `ProviderForm.submit`）。
- 附带：壳的 `PROVIDER_PRESETS` 有 4 项、宿主 `PRESET_KEYS` 只有 3 项；规格也只列 DeepSeek / OpenAI / OpenRouter，UI 多出的「自定义（OpenAI 兼容）」在预设模式下必然失败。
- 建议：预设下拉移除 `custom` 项（自定义走模式切换）；保存失败时展示 store 里的 `providersError`，不要回落到固定文案。

### Q5（P2）预设之间切换时 token 不清空

- 现象：编辑/新建时先填 token，再把预设从 DeepSeek 切到 OpenRouter，token 仍留着、端点变成 OpenRouter —— 会把 A 家的 key 发到 B 家的 `/models`。
- 实测：`probe6-facts.json` → 填 `sk-draft-typed` 后切 `openrouter`：`token="sk-draft-typed"`、`endpoint="端点 https://openrouter.ai/api/v1"`。
- 说明：规格只要求「切换**模式**清空另一侧」，所以这条不算规格违背，但和「切换不串值」的验收表述不一致，按 P2 记录待裁。

### Q6（P2）分支卫生：误提交的 `.attachments` 截图仍在树里

- 实测：

```bash
$ git show --name-status --format='%h %s' 9fcef214
9fcef214 feat: update workspace
A  .attachments/file_fug2obj9g1kyul-d143a4c5/file_fug2obj9g1kyul_143a6f96-3053-4756-91da-39c889e122f9.png
$ git ls-tree -r --name-only HEAD | grep -c '^\.attachments/'
1
$ grep -c attachments .gitignore
0
```

- 结论：仍在 `HEAD` 树里（33KB 截图），`main` 里没有（仅本分支引入），`.gitignore` 也没兜住 —— 在 `main` 合入前需要从提交历史里拿掉（改写该提交或后续提交删除 + ignore），不要带进 `main`。

## 门禁实测（本机）

| 门禁 | 命令 | 结果 |
|---|---|---|
| ruff format | `UV_FROZEN=1 uv run ruff format --diff src tests` | `165 files already formatted`，exit 0 |
| ruff check | `UV_FROZEN=1 uv run ruff check src tests` | `All checks passed!`，exit 0 |
| mypy | `UV_FROZEN=1 uv run mypy --strict src` | `Success: no issues found in 61 source files`，exit 0 |
| pytest + 覆盖率 | `coverage erase/run/combine/report --fail-under=94` | **1526 passed, 29 skipped, 1 failed**，`TOTAL 94.06%`（地板 94，exit 0）。唯一失败 `test_write_deny.py::test_seatbelt_profile_lists_exactly_the_writable_roots`（Linux 没有 macOS `sandbox-exec`），与本次改动无关 |
| shell typecheck | `cd shell && npm run typecheck` | exit 0 |
| vitest | `cd shell && npx vitest run` | **553/554**；唯一红 `tests/core/kernel-diff.test.ts` 因它 `execFileSync("uv", ...)` 触发依赖重解析（`aiohttp>=3.14.5` 解析失败）；`UV_FROZEN=1` 单跑 **1 passed** → 环境问题，非代码回归 |
| openspec | `npx -y @fission-ai/openspec@latest validate --all --strict` | **FAIL：7 passed / 27 failed**（0 个 ERROR，全部 warning）；`main` 同基线同样 7/27。门禁缺口，见 [openspec-branch.log](shell-session-start-uat-r2-evidence/openspec-branch.log) / [openspec-main.log](shell-session-start-uat-r2-evidence/openspec-main.log) |
| Playwright 开发自带套件 | `npx playwright test -c playwright.start.config.ts` | **未跑**（本机无 playwright 下载的 chromium）；用独立探针对同一真实 host/web 覆盖同等路径，见 `evidence/probes/` |

规格流程另记一条（P2 级观察，不影响功能判定）：`dc8db1b` 直接把新规格写进 `openspec/specs/host-api`、`openspec/specs/web-shell`，仓库里**没有对应的 `openspec/changes/<id>` 目录**（`openspec/changes/` 下只有 `archive/`），所以归档、`check-change.sh` 与 `validate <id>` 都无对象可校——这也是 `validate --all --strict` 里本分支只多出 3 条 warning（web-shell +1、host-api +2）却无从按 change 复核的原因。

## 观察项（未判 P 级）

- 720 应用态仍有 1px 横向溢出：`scrollWidth=721 / clientWidth=720`（首轮证据记的是 706/705，同一类取整差异）；弹窗态 `720/720` 无溢出。
- 「拉取模型列表」会让宿主改状态：`_provider_models` 在「当前 model 不在返回列表」时把记录改成列表第一条并落盘。本次流程（`deepseek-reasoner` 在静态列表里）未触发，但这是 GET 类动作的静默写，后续评估是否该显式化。
- 本分支叠加了未合入 `main` 的 `change/shell-ui-visual-alignment`（`49f0dcaf` 及更早 4 个提交），`git diff main...HEAD` 是 106 个文件；合并/PR 范围要按两个 change 拆分，别整支当作一个变更审。

## 复现方式

```bash
cd docs/verification/shell-session-start-uat-r2-evidence/probes
node probe1.cjs   # 首屏遮罩/骨架/无 provider 点 + 的技术错误
node probe2.cjs   # 视觉规格 + 无令牌首开跨相位保活 + 预设回落
node probe3.cjs   # 设置编辑态/留空沿用/两模式互斥/自定义远端模型列表
node probe4.cjs   # 保存失败原因与预设下拉非法项
node probe5.cjs   # 留空 token 不动旧 token / 不改默认模型
node probe6.cjs   # 单入口 / 弹窗无会话 id / 无 default_provider_id 时点 +
node probe7.cjs   # 有 default_provider_id 时单入口建会话
```

探针里写死了 `/workspace/mini-harness-q71e3tep/shell/node_modules/playwright`、`/opt/google/chrome/chrome`、`http://127.0.0.1:19445` 与三个服务的令牌；原始测量在 `probeN-facts.json`，截图 `R2-*.png`。
