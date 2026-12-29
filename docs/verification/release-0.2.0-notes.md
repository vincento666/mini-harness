# sunday（mini-harness）0.2.0 发布说明

- 版本：`0.2.0`（不是 `2.0.0`）
- 代码基线：`exp/agent-team-0.1.5` @ `42f3db25`（含三支回填：credentials `72d5185e`、TTFT/TPOT `2650e8b1`、失败子会话兜底 `42f3db25`）；`main` @ `dd45448`（`main` 是 exp 祖先，可 fast-forward）
- 发布分支：`release/0.2.0`（从 `42f3db25` 切出，仅追加版本落点提交 `d55c22ce`：pyproject / `__init__` / desktop 与 shell 的 package.json / 两个 package-lock 根版本 / uv.lock editable 包版本）
- 日期：2026-12-30
- 状态：**仅准备，未合并、未打 tag、未发布 release**；独立验收、UAT、变异一轮、Learning Gate 见下方 Verification 与 Known Issues

## Added

- **Agent Team 多成员协作**
  - 子会话活登记与会话读面合并：派发成功即登记活条目，`/sessions` 与 `/sessions/{id}` 同时覆盖活根、活子与磁盘索引；运行中子会话支持只读 durable 直播（`/sessions/{id}/events`），收尾即 `stream/end` 并回落 404，`turns` 现算、`created_at` 同源。
  - 子会话控制与回执：`POST /sessions/{id}/cancel` 认活子会话；子会话 `tool/result` 带八键结构化回执（`receipt=1` / `child_session_id` / `status` / `stop_reason` / `turns` / `steps` / `duration_ms` / `failure_code`），父会话侧对失败子会话保留回执与失败态（失败子会话兜底回填 `42f3db25`）。
  - Team 工具与生命周期：`team_spawn(name, task, preset?)` / `team_stop(name)` 只在 Team 会话出现，preset 复用 `[subagent]` 白名单；成员名唯一（`TEAM_NAME_TAKEN`）、成员上限与额度、成员三态与 roster 只读投影、跨重启恢复为根会话、取消根轮级联停成员、成员空闲上限 `[team] idle_timeout_seconds`（默认 `0` 关闭）。
  - 成员模型档位：`[team.presets.<name>].model` 预设表即白名单，`TeamPresetCatalog` 支持热重载目录，派生期按绑定模型克隆 provider。
  - 成员会话收件箱与消息面：运行中成员收人话、轮边界注入、轮末给 Lead 回执；队列满错误码 `TEAM_QUEUE_FULL`；队友消息仲裁与工具面，Team 面为 opt-in。
  - 三维熔断：步末按 token / 墙钟 / 步数熔断，超限以 `TEAM_BUDGET_EXCEEDED` 收尾且不续轮；`[team.budget]` 三键；host 与 CLI 显式失败收尾，壳侧显示失败态。
  - 写作用域租约（并行写保护）：根会话与子会话共享同一张租约表，写工具执行期互斥、冲突返回 `approval`、过期租约可被排队者接管；成员收尾口径统一（收尾表与通知同表同值）。
  - 日程融合后端工具：6 个 `schedule_*` 工具经宿主同源代理访问 loopback 日程服务（`MINIHNS_SCHEDULE_URL`，默认 `http://127.0.0.1:3210`，仅 loopback，带进程启动 token，失败结构化返回）。
- **Web 壳（`shell/`）**
  - 首次启动 provider 连接引导（预设 / 自定义互斥、宿主侧存 token、单入口新建会话、设置只保留长期配置）。
  - 交互总标题折叠与步骤级折叠（交互 → 轮 → 步骤 → 动作行）。
  - 联网权限轴 `network_access`（默认开）与壳侧胶囊开关；关闭时工具无法联网并由 `NETWORK_DISABLED` / `NETWORK_ERROR` 停轮。
  - 日程融合壳：左栏「日程」入口、固定 `schedule` 右栏 tab、五视图（日历月/周/时间线、甘特、看板）、收件箱审批、检查器写入 / 计时 / 撤销（补偿写）与 SSE store。
  - 壳层 v10.3 对齐切片：左侧栏壳层（S1）、日程面板 UI 补齐（S8a）、日程助手对话壳与输入栏（S9a，当前为本地回显演示）。
- **TTFT / TPOT 观测（回填 `7c2698e3`..`2650e8b1`）**
  - 状态栏把 TPOT 与 TTFT 合成一组：单图标 + 同行 `TPOT <值> · TTFT <值>`，请求已发出而首块未到时显示 `…`（流式态可达，`UsageBar.tsx`）。
  - `run --stream` 在 `model/response.payload` 写入 `first_token_ms`；壳侧 TTFT 取已完成回合均值，与既有指标同组同口径。
  - `index.css` 补回 `--duration-fast: 100ms`（此前只在原型 tokens.css 里，壳里 38 处 transition 计算值失效成 0s）；e2e 钉 computed transition-duration 0.1s。
- **凭据与 provider（回填 `72d5185e`）**
  - 新增 `credentials-provider` 规格（cli / config-layering / host-api / web-shell 四轴 delta）：跨端点隔离 `api_key_env`，换 `base_url` 即换端点，新端点不借用旧端点记录的密钥名；同端点内沿用已存 token、换端点到预设/自定义端点走目标端点自己的密钥环境变量。
  - 用例补齐：`test_switching_to_another_base_url_does_not_borrow_the_stored_token`、`test_switching_to_a_preset_provider_uses_the_saved_token`、`test_cross_provider_switch_sends_the_target_record_token`；chat 桩记录 `(Authorization, model)` 二元组。
- **桌面端与分发**
  - 便携运行时打包与 `start` / `stop` 脚本（Linux/macOS/Windows），便携包 workflow。
  - Electron 桌面壳（`desktop/`）：三端未签名打包（Windows NSIS / portable、Linux AppImage / deb、macOS dmg / zip）、安装/卸载冒烟、更新 feed 生成与 `serve-feed`；49 项 desktop 测试在本次 release 复跑（见 Verification）。
  - 应用内自动更新：更新源改为 GitHub 正式 release（`provider: github`、`channel: latest`、`releaseType: release`），macOS 走手动 dmg 降级通道，更新 E2E 覆盖旧版本 → 下一补丁版本真机更新。
  - 会话目录统一到 `~/.mini-harness`；版本脚本 `scripts/version.mjs` 覆盖四个版本落点与两个 package-lock 根版本。
- **工程与协作**
  - 真实端点验证 workflow（`real-endpoint.yml`）、三端门禁矩阵并入壳层 `tsc` / `vitest`、自动 draft PR workflow（`auto-pr.yml`）。
  - 反馈闭环骨架（`scripts/feedback/`、issue 模板与 `harness-feedback-loop` 规格）。
  - 角色寻址契约（`agent-team-role-label` / `agent-team-role-delivery`）与 ACP 外部成员支撑轨路线文档。

## Changed

- **交互与提示**
  - Shell 按 DSH 视觉与布局对齐（蓝灰 token、会话头/设置浮窗/门户过渡/发送箭头、两轮 polish、整页不滚与三栏拖拽、原生目录选择器、切换视图菜单）。
  - 流式合批增加 100ms 墙钟上界；新消息钉顶、交互头统计并入标题、回合速率与会话均值、助手消息动作行显示本回合 token 消耗、收起态不再露出回合操作统计。
  - 三处「正在运行命令」按分层收口；`429` 提示按错误码区分 `TEAM_QUEUE_FULL`（成员收件箱满）与 `SESSION_BUSY`（会话忙）。
- **计划模式（BL-06）**
  - `plan` 模式硬拦集合收窄为 `subagent` / `team_spawn` / `team_stop`；写类工具交 approval、read-only 档位、工作区边界、写前必读 CAS 与写作用域租约执法；计划提示段由 `policy: "v1"` 从日志前缀推导。
- **CLI / 进程与平台**
  - 启动窗口 Ctrl-C 优雅退出 `130`（`#214`）；会话收尾之后到达的取消一律 no-op；Windows Ctrl-C 改控制台广播投递、子进程环境叠加、web 先装停止处理器。
  - `process_containment` 的 win32 mypy 9 条既有错误修复；路径键折叠（`path_key`）改为仅在 `samefile` 命中时生效。
- **构建与门禁**
  - `uv` 默认 index 固定为官方 PyPI（`uv.toml`）；脚本与 pre-commit 统一 `UV_FROZEN=1 uv run --frozen`；`gates.sh` 自建 `basetemp` 父目录；壳门禁显式输出内核 `fold` ↔ 壳 reducer 差分判据。
  - `gates.yml` 收窄 push 触发面（`main`、`integration/**`）、草稿 PR 跳过、三端失败摘要与 annotation、`macos-latest` 纳入矩阵。
  - `desktop-package.yml` 三端产物字节数 / sha256 注解、prerelease 发布、`integration/**` 触发、更新 E2E 目标版本按「当前补丁 + 1」现算。
- **规格与 ADR**
  - 新增/更新 ADR 0068–0081（桌面分发、自动更新源、网络权限、子会话回执、成员收件箱、写作用域租约、plan 硬拦、openspec 门禁、启动窗口 Ctrl-C 等）与对应 OpenSpec change / 主规格。
  - 回填的三支 change（`credentials-provider` / TTFT-TPOT 相关 delta / 失败子会话兜底）随本次 release 一并进主规格。

## Fixed

- `bb952d1` 执行中界面卡死（issue #9）与 UAT-0.1.5 两处对齐（C9/C10/C11）
- `bc926a6` 流式合批加 100ms 墙钟上界，rAF 停摆不再攒到结束才落（C13）
- `d43a83f` 启动窗口 Ctrl-C 优雅退出 130（#214）
- `b9a8c8a` 会话收尾之后到达的取消一律 no-op
- `7b8e753` 收尾先换 Python 层处理器，再关控制台，消除真取消窗口
- `6528a2a` 路径键折叠只在「折过去还是同一个文件」时生效（修复大小写不敏感文件系统下读 A 可覆盖 B 与租约串用）
- `62d018e` plan 模式按名整只拦编排工具，不再看 `per_call_mutates`
- `fda5acb` 壳 429 提示按错误码区分收件箱满与会话忙
- `877d501` 宿主成员收件箱满错误码改为 `TEAM_QUEUE_FULL`
- `142ef00` 子会话收尾登记沿用 spawn 入参定下的标题
- `22f2c0d` 子会话 `created_at` 单一来源（子日志首条记录 `ts`）
- `e51724b` 冻结面按归属判，不按子串判
- `a133c51` 队友消息开启的轮不继承上一段的 `goal_round`
- `20f0da1` Team 面改成 opt-in（D2）
- `da875c6` 成员空闲超时拦截 `nan` / `inf`
- `327e7a6` 租约冲突返回补 `approval`，execute 观测钩子纳入 `try`
- `ea2ff42` 写租约等待按短分片轮询，过期租约可被排队者立即接管
- `2ea18cc` / `f9e598a` `session/start` 记录接线后的 Team 工具面
- `c76926b` Windows 子进程环境叠加、Ctrl-C 控制台投递、web 先装停止处理器
- `88c6e08` 修复 `process_containment` 的 win32 mypy 9 条既有错误
- `c00bc30` 固定项目默认 index 为官方 PyPI
- `43deb9a` / `353ad33` bootstrap 与 pre-commit hook 改用 `UV_FROZEN=1 uv run --frozen`
- `0c5bbc4` `gates.sh` 先建 `basetemp` 父目录
- `12c38a0` 壳门禁显式输出 kernel-diff 判据
- `71c08c9` seatbelt profile 判据跨平台
- `fd14190` Windows 更新 E2E 用 temp marker 交接
- `ad97877` `afterPack` 只对 Windows 写 zip 通道标记
- `5cebd8f` 便携冒烟改读结果文件，绕开 NSIS 启动器不透传 stdout
- `72d5185e` 跨端点隔离 `api_key_env`：换 `base_url` 不借用旧端点记录里的密钥名（同端点仍沿用已存 token）
- `7af3ae09` 壳 TTFT 流式态可达（`…`）并补回 `--duration-fast: 100ms`；`2650e8b1` 状态栏 TPOT/TTFT 合为同行一组
- `42f3db25` 失败子会话兜底：子日志读不出或为空时按 `ended` 登记，标题 / 创建时间 / 轮数 / 父子字段用派发时活条目兜底，`last_seq` 取日志内存游标；失败子会话回执保留在父会话历史

## Security

- **跨端点凭据隔离**（`72d5185e`）：模型选择时若 `base_url` 换到别的端点，不再复用旧端点记录里的 `api_key_env`；新端点只解析自己的密钥环境变量（或显式 `--api-key-env`），同端点内继续沿用已存 token。
- **写作用域租约**：根会话、子会话与 Team 成员共享同一张租约表，写工具按路径区间互斥，冲突返回 `approval`；过期租约可被排队者接管，防止并发写互相覆盖。
- **路径键大小写折叠修复**（`6528a2a`）：`casefold` / `normcase` 折叠前用 `os.path.samefile` 复核，不是同一文件就保留请求写法；`OSError` 一律不折叠，避免读一份文件却能覆盖另一份、CAS 与租约串用。
- **计划模式收窄**：`plan` 模式保留对编排/终止执行体的硬拦，写类操作改由 approval、read-only 档位、工作区边界、写前必读 CAS 与写租约共同执法。
- **联网权限轴**：`network_access` 默认开，可在工作区或设置关闭；关闭后工具无法联网并触发 `NETWORK_DISABLED` / `NETWORK_ERROR` 停轮。
- **日程服务边界**：`schedule_*` 工具只访问 loopback 日程服务（`trust_env=False`），使用进程启动生成的本机 token；跨源请求由宿主同源代理处理。

## Verification

本轮在 `release/0.2.0` @ `d55c22ce` 上实测，全部命令与读数如下（本机 macOS，`uv` 走 `$HOME/.local/bin`，`OPENROUTER_API_KEY` 已设置）：

- **ruff / mypy**：`uv run ruff format --diff src tests`、`uv run ruff check src tests`、`uv run mypy --strict src` 三道退出码 0。
- **Python 全量 + 覆盖率**：`uv run coverage run -m pytest -q` → **1 failed, 2185 passed, 13 skipped in 493.05s**；`coverage combine` → `coverage report --fail-under=94`：**TOTAL 12049 stmts / 598 miss / 95.04%**（地板 94%，较 0.1.5 的 94.72% 上升）。唯一失败 `tests/test_cli_web.py::test_unreachable_upstream_is_502_envelope` 为既有基线失败，原因见 Known Issues 第 3 条；清除代理环境变量后单独复跑 `1 passed in 0.81s`。
  - 注：首轮跑测因 `.tmp/verify` 留在仓库内被测试发现器误认为测试目录而混入失败，已把 `.tmp` 测试产物清理后重跑上表；`.tmp` 现仍被 `.git/info/exclude` 忽略，不入库。
- **Shell 门禁**：`npx tsc --noEmit` 退出码 0；`npx vitest run --reporter=basic` → **87 files / 723 tests 全过**；`npm run build` 成功（`dist/index.html` + `assets/*.js|css`）。
- **Desktop**：`npm ci` + `node --test test/*.test.mjs` → **49 tests 全过**。
- **E2E（Playwright 默认套件）**：`cd shell && npx playwright test --reporter=line` → **5 failed, 64 passed, 2 skipped (3.0m)**；`shell-gates.sh` 第一步边界扫描 FAIL 为人裁已知项，E2E 改为手工直跑留读数。五条失败与复跑读数：
  - `portal-session.spec.ts:36`：`/history/events` 里 `user/message` 断言 1 实际 2 —— exp 新增的仓库级 `.minihns/skills/harness-feedback/SKILL.md` 被项目 skill 发现器向上扫到并注入一条 skill 用户消息（main 无此目录）；非代码回归。
  - `session-stream.spec.ts:99`（baseline-message 期望 2 收到 3→0）与 `:206`（事件时间线过滤 `user/message` 期望 1 收到 2）——同一项目 skill 注入多出一条 `user/message`。
  - `v10-align.spec.ts:83`：arrow `chevronTransform` 断言在收起态读到过渡中间帧 `matrix(-0.963577, 0.26743, -0.26743, -0.963577, 0, 0)`（`7af3ae09` 只把展开后的读取改成 `expect.poll`，收起态未等落定）；单独复跑仍失败，为 exp 新增 E2E 的确定性竞态。
  - `s4-history.spec.ts:113`：composer-card 焦点环在首轮读到与 idle 相同阴影；单独复跑 **1 passed (9.0s)**，为 flaky。
  - 复跑明细：`npx playwright test e2e/s4-history.spec.ts:113 e2e/v10-align.spec.ts:83 --reporter=line` → `1 failed, 1 passed (9.0s)`。
- **真实端点（OpenRouter `qwen/qwen4-35b-a3b`，2026-12-30）**：
  - `scripts/real-endpoint-verify.py` 打到本机 `minihns host --http --port 19512`：`rc=0`、`source=remote`、`provider=openrouter`、`model_count=460`、`session_id=d6d6d1868bf94be4b4ac5f0db26798fe`、`response=可用`（证据 `/tmp/release-0.2.0-uat/real-endpoint-evidence.json`）。
  - `minihns run --provider openrouter --stream`：会话 `6b9b69362a294bffa38b38435b3afc1c`，两轮 `streamed=true`，`first_token_ms=3133` / `1793`，`stop_reason=MODEL_COMPLETED`（回填的流式首 token 字段在真实端点落盘可读）。
  - `minihns run` 非流式（早一轮）：会话 `a8ce3e1d676e4c9db82ffd03f5520c39`，`stop_reason=stop`。
- **openspec**：`openspec validate --all --strict` → **54 passed, 2 failed**（`agent-team-dsh-parity`、`main-gate-fix` 缺 `specs/` delta，均为 exp 基线既有流程 change，与本次 release 代码无关）；`main@dd45448` 基线 34/34 全绿，同两项在 main 上不存在。人裁：保留并记入 Known Issues。
- **回填三支的既有单测与其证据**：credentials `tests/test_cli_host_providers.py`（含跨端点隔离三条新用例，`test_switching_to_another_base_url_does_not_borrow_the_stored_token` 等）；失败子会话兜底 `tests/test_cli_subagent.py::test_a_failed_child_with_a_broken_log_is_still_queryable_as_ended`、`tests/test_turn_loop.py` 两条；TTFT/TPOT `shell/tests/components/UsageBar.test.tsx` 13 条与 `tests/test_usage.py`。上述测试均在 2185 passed 内；发布级 UAT 场次 R5/R6 单独复跑亦全过（3 passed、51 passed、13 passed，见 `release-0.2.0-uat.md`）。
- **UAT 场次（R1–R6）**：`docs/verification/release-0.2.0-uat.md` 观察表已由执行者实测填读数（6 场读数齐备）；**判决列与判决者列仍为「待判 / 待判」** —— 本会话子代理环境因 `custom-model-proxy` 初始化失败无法拉起独立判决代理（`Agent` 全部返回该错误），独立判决未完成。
- **变异测试一轮**：`docs/verification/release-0.2.0-mutation.md`，3 个变异（跨端点隔离、失败子会话兜底、TTFT 流式态）全部被测试杀死（1 failed / 2 failed+90 passed / 2 failed），无存活变异，已还原并确认回到基线。
- **Learning Gate**：`docs/lessons.md` 收件箱新增 L-204 一条（判断类，判断/非可执行，未达晋升阈值），`scripts/check-lessons.py` 校验通过（收件箱 13 条 / 上限 15，规则表 18 行 / 上限 20）；其余三条被本次流程自证的旧条目（常量消费者、验收场次期望对齐、真实端点先探针）已复核保留。
- **独立验收 / 独立 UAT 判决**：见上「UAT 场次」——判决未完成，属实。

## Known Issues

- **Windows / macOS 跨品牌迁移未实测**（unverified）：当前 `release/0.2.0` 基线 `42f3db25` 不含尚未合并的品牌改名 PR（#264 / #265）；若发布前纳入，Linux 已实测旧 `mini-harness 0.1.1` → `sunday 0.1.2`，Windows NSIS 与 macOS dmg 的 appId / 安装目录 / userData 迁移仍未验证。
- **真实 GitHub `latest` 通道跨品牌更新未验证**（unverified）：现有跨品牌更新实测使用本地静态 feed 覆盖 `MINIHNS_UPDATE_URL`；合并并发布正式 release 后需用旧版走真实 `latest` feed 复验。
- **壳层本地状态不随 userData 迁移**（inferred）：跨品牌后 userData 目录变化，原目录下 localStorage / Cookies / 缓存不自动带过去；会话与 workspace 数据在 `~/.mini-harness` 未改。
- **最新壳层切片的真实观感与占位入口**：`shell-ui-v10.3` 的 S1 / S8a / S9a 尚未完成独立 UAT；S9a 日程助手对话为本地回显演示，S9b 尚未接真实发送/后端；S8a `⋯` 菜单部分入口为占位，待接入宿主端点；S2 / S3 / S4（#257 / #258 / #259）仍是未合并的 draft PR，不在本分支。
- **日程融合 E2E 依赖外部 `schedule-workbench` 检出**：本地无同级检出时未运行 `playwright.schedule.config.ts`；`shell-gates.sh` 也不包含该配置。
- **真实端点边界**：团队额度 / 预算熔断 / 根收尾等组合边界在既有真实端点记录中仍有未覆盖项；本次发布级真实端点只覆盖了 provider 列表、非流式与流式首 token 读数。
- **三端桌面产物与冒烟未针对 0.2.0 重跑**：本轮按「不打 tag」不触发 `desktop-package`（该 workflow 会创建 `nightly-YYYYMMDD-<sha>` tag 与 prerelease）；0.2.0 的安装包、smoke 与真机更新 E2E 留待正式发布流程。
- **已知门禁 FAIL ①（人裁保留）**：`openspec validate --all --strict` 为 **54 passed / 2 failed**，失败项 `agent-team-dsh-parity`、`main-gate-fix` 缺 `specs/` delta（ERROR 级），为 exp 基线既有的流程 change；本次 release 只改版本与发布元数据，不修这两处。
- **已知门禁 FAIL ②（人裁保留）**：`scripts/shell-gates.sh` 第一步边界扫描 FAIL（`SessionCanvas.tsx` 两处 `setTimeout`、`stores/app.ts` 一处 `setTimeout`），脚本 exit 1 导致其后的 Playwright 不自动跑；CI `gates.yml` 不跑边界扫描，跑 `tsc` + `vitest`（本次全绿）。本次 release 不修扫描规则与代码，E2E 手工直跑留读数。
- **已知门禁 FAIL ③（基线既有）**：`tests/test_cli_web.py::test_unreachable_upstream_is_502_envelope` 在本机确定性失败——环境代理把 `http://` 请求挂到 `AsyncHTTPProxy`，上游连接被代理拦截后返回 502 空体（`JSONDecodeError`）；清除代理环境变量（`NO_PROXY=127.0.0.1,localhost,::1` 且去掉 `HTTP(S)_PROXY`）后 `1 passed`。`main@dd45448` 同代码同失败，根因是环境代理，与 release 代码无关，按人裁「无代理跑通即通过」不修 `web.py`。
- **发布验收尚未完成**：UAT 场次读数已由执行者实测填写，但**独立判决（另一独立上下文）未完成**——本会话子代理环境 `custom-model-proxy` 初始化失败，`Agent` 无法拉起独立判决代理；变异一轮与 Learning Gate 已完成（见 Verification）。本说明不自判 PASS；明细见 PR 正文「待独立验收项」与各 `release-0.2.0-*.md`。

## Artifacts

- **GitHub Release 资产：无**。本轮仅准备 `release/0.2.0` 分支，未合并、未打 tag、未创建或更新 release。
- 本地构建验证产物（未发布、不入库）：
  - Python：`uv build --no-sources` 产物验证后已清理，不提交。
  - Shell：`shell/dist/index.html`、`assets/*.css`、`assets/*.js`，由 `npm run build` 构建（`dist/` 已被忽略）。
  - 真实端点证据（本地临时，未入库）：`.tmp/verify/release-0.2.0/real-endpoint-evidence.json` 与三个 session JSONL；`docs/verification/credentials-provider-uat.md` 作为回填 UAT 记录已入库。
- 正式发布后的预期资产命名（尚未生成）：`mini-harness-0.2.0-{win-x64-setup,win-x64-portable,mac-arm64,linux-x86_64}.<ext>`、`latest*.yml` 与 `*.blockmap`，由 `desktop-package.yml` 在正式通道构建；本分支不提前生成 tag 或产物。
