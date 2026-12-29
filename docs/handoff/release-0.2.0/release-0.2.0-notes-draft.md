# mini-harness 0.2.0 发布说明

- 版本：`0.2.0`（不是 `2.0.0`）
- 基线：`exp/agent-team-0.1.5` @ `1d6c1b81`；`main` @ `dd45448`（`main` 是 exp 祖先，可 fast-forward）
- 发布分支：`release/0.2.0`（从 `1d6c1b81` 切出，仅追加版本与发布元数据提交）
- 日期：2026-12-29
- 状态：**仅准备，未合并、未打 tag、未发布 release**

## Added

- **Agent Team 多成员协作**
  - 子会话活登记与会话读面合并：派发成功即登记活条目，`/sessions` 与 `/sessions/{id}` 同时覆盖活根、活子与磁盘索引；运行中子会话支持只读 durable 直播（`/sessions/{id}/events`），收尾即 `stream/end` 并回落 404，`turns` 现算、`created_at` 同源。
  - 子会话控制与回执：`POST /sessions/{id}/cancel` 认活子会话；子会话 `tool/result` 带八键结构化回执（`receipt=1` / `child_session_id` / `status` / `stop_reason` / `turns` / `steps` / `duration_ms` / `failure_code`）。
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
- **桌面端与分发**
  - 便携运行时打包与 `start` / `stop` 脚本（Linux/macOS/Windows），便携包 workflow。
  - Electron 桌面壳（`desktop/`）：三端未签名打包（Windows NSIS / portable、Linux AppImage / deb、macOS dmg / zip）、安装/卸载冒烟、更新 feed 生成与 `serve-feed`。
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
- `5cebd8f` portable 冒烟改读结果文件，绕开 NSIS 启动器不透传 stdout

## Security

- **写作用域租约**：根会话、子会话与 Team 成员共享同一张租约表，写工具按路径区间互斥，冲突返回 `approval`；过期租约可被排队者接管，防止并发写互相覆盖。
- **路径键大小写折叠修复**（`6528a2a`）：`casefold` / `normcase` 折叠前用 `os.path.samefile` 复核，不是同一文件就保留请求写法；`OSError` 一律不折叠，避免读一份文件却能覆盖另一份、CAS 与租约串用。
- **计划模式收窄**：`plan` 模式保留对编排/终止执行体的硬拦，写类操作改由 approval、read-only 档位、工作区边界、写前必读 CAS 与写租约共同执法。
- **联网权限轴**：`network_access` 默认开，可在工作区或设置关闭；关闭后工具无法联网并触发 `NETWORK_DISABLED` / `NETWORK_ERROR` 停轮。
- **日程服务边界**：`schedule_*` 工具只访问 loopback 日程服务（`trust_env=False`），使用进程启动生成的本机 token；跨源请求由宿主同源代理处理。

## Verification

<<PENDING_VERIFICATION>>

## Known Issues

- **Windows / macOS 跨品牌迁移未实测**（unverified）：当前 `release/0.2.0` 基线 `1d6c1b81` 不含尚未合并的品牌改名 PR（#264 / #265）；若发布前纳入，Linux 已实测旧 `mini-harness 0.1.1` → `sunday 0.1.2`，Windows NSIS 与 macOS dmg 的 appId / 安装目录 / userData 迁移仍未验证。
- **真实 GitHub `latest` 通道跨品牌更新未验证**（unverified）：现有跨品牌更新实测使用本地静态 feed 覆盖 `MINIHNS_UPDATE_URL`；合并并发布正式 release 后需用旧版走真实 `latest` feed 复验。
- **壳层本地状态不随 userData 迁移**（inferred）：跨品牌后 userData 目录变化，原目录下 localStorage / Cookies / 缓存不自动带过去；会话与 workspace 数据在 `~/.mini-harness` 未改。
- **最新壳层切片的真实观感与占位入口**：`shell-ui-v10.3` 的 S1 / S8a / S9a 尚未完成独立 UAT；S9a 日程助手对话为本地回显演示，S9b 尚未接真实发送/后端；S8a `⋯` 菜单部分入口为占位，待接入宿主端点；S2 / S3 / S4（#257 / #258 / #259）仍是未合并的 draft PR，不在本分支。
- **日程融合 E2E 依赖外部 `schedule-workbench` 检出**：本地无同级检出时未运行 `playwright.schedule.config.ts`；`shell-gates.sh` 也不包含该配置。
- **真实端点边界**：团队额度 / 预算熔断 / 根收尾等组合边界在既有真实端点记录中仍有未覆盖项；发布级真实端点验证尚未执行。
- **三端桌面产物与冒烟未针对 0.2.0 重跑**：本轮按「不打 tag」不触发 `desktop-package`（该 workflow 会创建 `nightly-YYYYMMDD-<sha>` tag 与 prerelease）；0.2.0 的安装包、smoke 与真机更新 E2E 留待正式发布流程。
- **`openspec validate --all --strict` 基线非全绿**：本分支 `25 passed / 30 failed (55 items)`，失败项全部为既有的 WARNING 级（`overview` Purpose 占位、Requirement 文本 >500 字符）；`main@dd45448` 基线为 `7 passed / 27 failed (34 items)`。本分支只改版本与发布元数据，未改 openspec 内容。
- **发布验收尚未完成**：独立验收、发布级 UAT、真实端点、变异一轮、Learning Gate 均未在本 release 分支上完成，本说明不自判 PASS（明细见 PR 正文「待独立验收项」）。

## Artifacts

- **GitHub Release 资产：无**。本轮仅准备 `release/0.2.0` 分支，未合并、未打 tag、未创建或更新 release。
- 本地构建验证产物（未发布）：
  - Python：`mini_harness-0.2.0-py3-none-any.whl`（337 KB）、`mini_harness-0.2.0.tar.gz`（29 MB），由 `uv build --no-sources` 构建（验证后已清理，不提交）。
  - Shell：`shell/dist/index.html`、`assets/index-BmaMTnj6.css`（81.43 kB / gzip 15.16 kB）、`assets/index-N_5RXAb4.js`（428.80 kB / gzip 132.00 kB），由 `npm run build` 构建。
- 正式发布后的预期资产命名（尚未生成）：`mini-harness-0.2.0-{win-x64-setup,win-x64-portable,mac-arm64,linux-x86_64}.<ext>`、`latest*.yml` 与 `*.blockmap`，由 `desktop-package.yml` 在正式通道构建；本分支不提前生成 tag 或产物。
