# 独立验收：change/shell-session-start@9a3d677

- 验收对象：`change/shell-session-start` @ `9a3d677`（基线 `49f0dca`）
- 验收方式：只读复跑 + 真实端点 + 独立浏览器操作（computer-use）+ 与 DSH 证据对照
- 验收人：测试工程师（独立于实现上下文）
- 结论：**ISSUES**（5 项功能核验全部 PASS；存在 P1 流程缺件，补件后方可按仓库门禁合入 `main`）

## 一、结论摘要

| # | 核验项 | 结论 | 关键证据 |
|---|---|---|---|
| 1 | 启动引导字段与触发条件 | PASS（含 1 条 P2 契约偏差） | 引导只出现一次；字段为预设 / model / base_url / api_key_env / proxy；无 session id、无密钥值输入；`emptyUnconfigured=1`、`emptyConfigured=0`、`hasSessionNoProvider=0`；提交后写入 `settings.profiles[0]` 且设置可改 |
| 2 | 新建会话唯一入口 | PASS | 标题行恰 3 个按钮（`new-session-open` / `new-workspace-open` / `settings-open`），无 `new-session-custom`、无 `new-session-in-*`、无 `new-session-dialog`；一次点击直接建会话；`settings.defaults.workspace` 进入未分组请求；失败显示 `create-error` |
| 3 | 设置页只留长期配置 | PASS | 四组齐全（模型服务 / 新会话默认值 / 对话显示 / 通知）；`settings-host` 与 `host-*` 计数为 0；无密码输入 |
| 4 | S4 `session_id` 白名单 | PASS | 真实宿主 `POST /sessions {"session_id":...}` → `400 INVALID_ARGUMENT`，`detail` 含 `session_id`，会话目录无新日志，`GET /health.protocol == 1` |
| 5 | shell-gates 全绿 | PASS | `scripts/shell-gates.sh` 退出码 0；边界扫描、typecheck、vitest 550、主 E2E 47、P1.5 8、resume 4、start 5 全绿 |
| 6 | 截图证据可复核 | PASS（有 1 条证据完整性问题） | `docs/verification/shell-session-start.md` 与 `...-evidence/` 可复核；我的实测与其 01–04、06 一致；其 05 截图只覆盖设置页上半段，下半段由我独立补证 |

P0：无。P1：1 项（流程缺件，阻断合入）。P2：5 项（不阻断本 change 的功能验收）。

## 二、验收环境与复现

- 代码：`/tmp/mh-verify`（`git worktree` @ `9a3d677`，基线 `49f0dca`），工作区干净。
- 宿主：`minihns host --http --port 19435 --allow-auto-approval --workspace /tmp/sss-verify/ws --session-dir /tmp/sss-verify/sessions`（空会话目录，`DEEPSEEK_API_KEY=verify-dummy`）。
- 壳：`minihns web --port 19445 --upstream http://127.0.0.1:19435 --static-dir shell/dist`。
- 浏览器：桌面 Chrome（computer-use，`DISPLAY=:99`），地址 `http://127.0.0.1:19445/`；主题为 system→light，故与仓库里 DSH 暗色证据不可做像素级对照。
- 独立功能脚本：`/tmp/sss-verify/functional.mjs`、`onboarding.mjs`、`onboarding2.mjs`（仅读写浏览器 localStorage 与请求录制，不改产品代码）。

## 三、逐项核验

### 1. 启动引导

实测：

- 空会话 + 未配 provider：`start-dialog` 出现；预设 DeepSeek、model `deepseek-chat`；高级折叠。
- 高级区：`base_url=https://api.deepseek.com`、`api_key_env=DEEPSEEK_API_KEY`、`proxy` 为空；无 `type=password` 输入。
- 切 OpenRouter：model `qwen/qwen4-35b-a3b`、base_url `https://openrouter.ai/api/v1`、env `OPENROUTER_API_KEY` 同步重填；model 清空后提交回落预设并持久化。
- 自定义预设三项为空：不关闭、`start-error` 显示缺项、localStorage 无新增档案。
- 「稍后」：关闭且 `shell:settings:1` 仍为 `null`；刷新后引导再次出现（仅本次关闭）。
- 有会话 + provider 为空：不弹（`startDialog=0`，`sessionItems=1`）。
- 无会话 + provider 已配：不弹（`startDialog=0`）。
- 提交后：`settings.profiles[0]` = `{name:"默认",provider:"deepseek",model:"deepseek-chat",base_url:...,api_key_env:"DEEPSEEK_API_KEY",proxy:""}`；在设置里改 provider/model/base_url/api_key_env 后立即持久化。

结论：PASS。触发条件、字段范围、提交后默认、设置可改均符合。
偏差：高级区多出 `proxy`（见 P2-1；任务契约未列该字段，但 change 规格明确包含它）。

### 2. 新建会话唯一入口

实测：

- DOM 中标题行按钮恰 3 个；`new-session-custom`、`new-session-in-*`、`new-session-panel`、`new-session-dialog` 均为 0。
- 未分组点击 `new-session-open`：录制到的唯一 `POST /api/sessions` body 为
  `{"sandbox":"workspace-write","approval":"ask","provider":"deepseek","workspace":"/tmp/sss-verify/ws-default"}`，
  无表单、无 session id 输入、直接进入会话画布。
- `settings.defaults.workspace` 未配时：宿主日志 `session/start.workspace` 为宿主默认目录，说明请求体未带 `workspace`。
- 失败路径：provider 置为 `mock` 且宿主无 `--fixture` 时，左栏显示
  `宿主拒绝了这次创建请求：--provider mock 需要 --fixture 指向 JSON 数组`（见截图 07）。
- 选中工作区后新建会带 `workspace=workspace.path`（E2E 47 项内覆盖；代码 `planSessionBody` 分支一致）。

结论：PASS。唯一入口、零表单、默认目录、失败提示均成立。

### 3. 设置页

实测：

- 四组存在：`settings-profiles` / `settings-defaults` / `settings-display` / `settings-notifications`。
- `settings-host`、`host-protocol` 等宿主运行态计数为 0；无 `input[type=password]`。
- 模型服务首条档案可编辑并持久化；`api_key_env` 为普通文本且标签写明「只填变量名」。
- `workspace` 占位文案「空 = 宿主按会话自动生成」。

结论：PASS。与任务契约第 3 条一致。

### 4. S4：`session_id` 非白名单

真实端点（非 mock 测试）实测：

```bash
curl -s -i -X POST -H "Authorization: Bearer <host-token>" \
  -H "Content-Type: application/json" \
  -d '{"session_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}' \
  http://127.0.0.1:19435/sessions
```

结果：`HTTP/1.1 400 Bad Request`，body 为
`{"error":{"code":"INVALID_ARGUMENT","detail":"请求体里有不认识的设置：session_id"}}`；
请求前后 `sessions/` 目录均无新增 `*.jsonl`；随后 `GET /health` 仍返回 `"protocol": 1`。
对照：合法创建 `201` 才落一条日志；未知键 `foo` 同样 400。

代码侧白名单 `src/mini_harness/cli/host.py:222-238` 与规格列出的 13 个键一致，`session_id` 不在其中；`tests/test_cli_host_protocol_surface.py:136` 新增用例覆盖「不建日志 + protocol=1」。

结论：PASS。该行为在实现里已存在，本 change 补的是规格与测试，未改宿主代码。

### 5. shell-gates

`UV_FROZEN=1 SHELL_GATES_SKIP_INSTALL=1 scripts/shell-gates.sh` 退出码 0：

- 边界扫描通过
- typecheck 通过
- vitest：76 个文件 / 550 个用例全绿
- Playwright 主套件：47 passed
- P1.5：8 passed
- resume：4 passed
- start（首次启动引导）：5 passed

说明：首次复跑时 47 项 E2E 全部因本沙箱缺 Playwright 浏览器二进制而失败（`Executable doesn't exist at .../chrome-headless-shell`）；执行 `npx playwright install chromium` 后复跑全绿。这是环境准备问题，不是产品缺陷，也不是门禁放宽。

Python 侧：`ruff format --diff`（163 files already formatted）、`ruff check`、`mypy --strict`（60 files）全绿；`pytest tests/test_cli_host_protocol_surface.py -q` 27 passed。全量 `coverage run -m pytest -q` 在本沙箱推进极慢（约 15 分钟到 18%），未在合理时间内跑完，故本报告只对定向用例与三道静态门禁背书，不采信实现者「1515 passed / 94.20%」的自述数字。

## 四、与 DSH 对照

| 面 | DSH 一手证据 | 本 change | 判断 |
|---|---|---|---|
| 设置页 | DSH 设置含「模型组合档案 / 新建默认值（max_steps、window、reserve）/ 对话显示 / 通知 / 宿主状态」(`docs/verification/shell-ui-visual-alignment-evidence/dsh-round1/06-settings.png`) | 删除宿主状态与数值默认项，只留四组长期配置 | 与本 change 任务契约一致，属**有意偏离**，不算回归 |
| 新建会话 | DSH 左栏标题行单入口「+」，无自定义新建面板 | 同样收敛为单入口 | 对齐 |
| provider 配置 | DSH 走 `$DSH_HOME/profiles/<name>/cordis.patch.yml`（`docs/dsh-reference/DSH逆向分析报告.md:373`），仓库内 DSH 证据无首次启动弹窗 | mini 新增 Web 首次启动引导 | DSH 无一手对照面，只能按本 change 规格验收；不是「与 DSH 不一致」 |
| 视觉 | DSH 证据为暗色；本次实测为 light（system） | 本 change 未改 `index.css` / token | 不做像素对照；建议后续在暗色下补一张引导截图 |

## 五、问题清单

### P0

无。

### P1（阻断合入 main，不影响功能结论）

**P1-1 变更未走 OpenSpec change，缺四件套收尾证据。**
`9a3d677` 直接在 `openspec/specs/web-shell/spec.md`、`openspec/specs/host-api/spec.md` 上改主规格；仓库内不存在 `openspec/changes/shell-session-start/`（proposal / design / tasks / specs delta），也没有 `docs/verification/shell-session-start-uat.md`、`-mutation.md`、`-real-endpoint.md` 与 Learning Gate 记录。基线 `49f0dca` 也没有对应的 change 目录，说明这是该 UI 系列分支的系统性流程缺口，不是本提交独有。按 `AGENTS.md`「每个里程碑一个 change」「tasks.md 末尾固定四项」「UAT 表没填完不得归档、不得合入 main」，当前状态不满足归档条件。另：本环境无 `openspec` CLI，`openspec validate --all --strict` 未能执行。
建议：补 change 目录与 tasks 四项，或由人裁将本次视为例外并在 PR 说明；补 UAT / 变异 / 真实端点记录后再合入。

### P2（不阻断本次功能验收，建议跟进）

**P2-1 启动引导多出 `proxy` 字段，与任务契约「只收 base_url / model / api_key_env / 预设」不一致。**
截图 02 可见高级区含 `proxy（空则直连）`；change 规格也写了 proxy。规格与实现一致，但与本次验收契约冲突，需人裁：保留（provider 既有字段，非密钥）或从引导移除、只在设置里配置。

**P2-2 全宽 1px 横向溢出，验收截图底部始终有一条横向滚动条。**
实测：桌面 1214 视口 `scrollWidth 1200 / clientWidth 1199`；720 视口 `706/705`；headless 720 `721/720`。开发者 `facts.json` 也记录 720 的 706/705。属既有布局取整问题，本 change 未改全局布局；建议单独立项修，避免每个验收面都带滚动条。

**P2-3 旧版全局默认值变成隐性配置。**
设置页删除了 `max_steps` / `window` / `reserve` 输入，但 `planSessionBody` 仍读取 `settings.defaults.max_steps/window/reserve`（`shell/src/core/workspaces.ts:155-158`）。升级前存在的旧值会继续进入新会话请求，用户在设置里看不到也清不掉。
建议：迁移时清理这三个全局键，或保留只读展示/清除入口。

**P2-4 创建失败提示会残留，且「稍后」路径的错误偏技术化。**
`createError` 只在下次创建开始时清空（`shell/src/stores/app.ts:615`），切换会话不清空；截图 07 的错误会一直留在左栏。另：引导点「稍后」后直接点 `+`，宿主默认 provider 为 mock 且未带 `--fixture` 时，用户会看到 `--provider mock 需要 --fixture 指向 JSON 数组` 这种实现细节。
建议：切会话/进入新会话时清空 `createError`；对「provider 未配置」给产品化提示并引导回引导。

**P2-5 自定义预设错误文案与折叠交互。**
选 OpenAI 预设（model 为空）提交时，`start-error` 也显示「自定义预设需要同时填写 model、base_url 与 api_key_env」，且不会自动展开「高级」；对非自定义预设措辞不准确，用户需自行展开才知道要填哪。
建议：按当前预设生成文案，缺项时自动展开高级区并聚焦第一个空字段。

## 六、截图证据

均为本次独立实测（computer-use 操作桌面 Chrome + 系统截屏），不是实现者截图：

| 状态 | 文件 |
|---|---|
| 启动引导 | [01-start-onboarding-crop.png](shell-session-start-evidence/01-start-onboarding-crop.png) |
| 引导高级区 | [02-start-onboarding-advanced-crop.png](shell-session-start-evidence/02-start-onboarding-advanced-crop.png) |
| OpenRouter 预设重填 | [03-start-onboarding-openrouter-crop.png](shell-session-start-evidence/03-start-onboarding-openrouter-crop.png) |
| 单入口新建成功 | [04-single-entry-new-session-crop.png](shell-session-start-evidence/04-single-entry-new-session-crop.png) |
| 设置页上半（模型服务） | [05-settings-crop.png](shell-session-start-evidence/05-settings-crop.png) |
| 设置页下半（新会话默认值 / 对话显示 / 通知） | [05b-settings-lower-crop.png](shell-session-start-evidence/05b-settings-lower-crop.png) |
| 720 窄态 | [06b-narrow-720-crop.png](shell-session-start-evidence/06b-narrow-720-crop.png) |
| 创建失败提示 | [07b-create-error-crop.png](shell-session-start-evidence/07b-create-error-crop.png) |
| 原始全桌面截图 | `01-*.png` ~ `07-*.png`（同目录） |

实现者证据（已逐张复核，未直接采信）：`docs/verification/shell-session-start.md`、`docs/verification/shell-session-start-evidence/`。
其中其 `05-settings.png` 只截到设置页上半段，无法单独证明下半段四组与「无宿主状态」；本次已用 05b 独立补证。

原始测量与门禁日志：

- [facts-independent.json](shell-session-start-evidence/facts-independent.json)
- [shell-gates.log](shell-session-start-evidence/shell-gates.log)

## 七、放行建议

- 功能面：可放行。5 项核验全部通过，独立复跑 shell-gates 全绿，S4 真实端点行为正确。
- 合入面：**暂不放行**。先补 P1-1（OpenSpec change + UAT/变异/真实端点记录），并由人对 P2-1（proxy 是否属于引导字段）做裁决。
- P2-2 ~ P2-5 可另开 issue，不要求在本 change 内修；但 P2-4 的「技术性错误直接暴露给用户」建议在 UI 收尾时一并处理。
