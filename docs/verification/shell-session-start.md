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

## 差异表（改动前 → 改动后）

| 区域 | 改动前 | 改动后 | 证据 |
|---|---|---|---|
| 启动 | 无 provider 引导；首次启动直接进空壳 | 无会话且未配置 provider 时显示 `start-dialog`；提交后写 `settings.profiles[0]`，之后不再问；设置里可改 | 01–03；`StartDialog.test.tsx`；`start-onboarding.spec.ts` |
| 左栏标题行 | 4 个图标（含「自定义新建」） | 3 个图标：新建会话 / 新建分组 / 设置；删除自定义新建面板 | 04、05；`SidebarLayout.test.tsx`；`permission-switch.spec.ts` |
| 新建会话 | 自定义面板可覆盖全部请求体字段；顶部单入口未选中工作区时不带 `workspace`；工作区组头另有「＋」 | 只保留顶部 `new-session-open` 一个入口，组头「＋」与自定义面板均删除；`settings.defaults.workspace` 会规范化后进入创建请求；未配才不带 `workspace` | `workspaces.ts`；`workspaces.test.ts`；`sessions.spec.ts`；`v4-workspaces.spec.ts` |
| 创建失败 | 未分组 400 只写入不可见的 `workspaceErrors.ungrouped` | 未分组失败显示 `create-error`；工作区失败仍走组内错误 | `sessions.spec.ts`「顶部新建 400…」 |
| 设置 | 含宿主状态（protocol / features / max_sessions / queue_depth / approval timeout）与 `defaults` 数值项 | 只留长期配置：模型服务、新会话默认值、对话显示、通知；workspace 空 = 宿主自动生成；无密钥值输入 | 05；`Settings.test.tsx` |
| S4 host | 规格未点名 `session_id` | 规格明确 `session_id` 非白名单 → 400 `INVALID_ARGUMENT` 且不建日志；补测试；协议仍为 1 | `openspec/specs/host-api/spec.md`；`test_cli_host_protocol_surface.py` |

## 门禁

- `UV_FROZEN=1 SHELL_GATES_SKIP_INSTALL=1 scripts/shell-gates.sh`：边界扫描、typecheck、vitest 550、主 E2E 47、P1.5 8、resume 4、start 5 全绿。
  - 本沙箱在已有 `node_modules` 上跑 `npm ci` 会 `EAGAIN: rmdir`；`rm -rf node_modules && npm ci` 可正常装齐（246 packages），随后跳过重复安装跑其余门禁。这是沙箱文件系统行为，不是门禁放宽。
- `uv run ruff format --diff src tests`：163 files already formatted。
- `uv run ruff check src tests`：All checks passed。
- `uv run mypy --strict src`：Success, 60 files。
- `uv run pytest tests/test_cli_host_protocol_surface.py -q`：27 passed（含新增 `test_create_session_rejects_session_id_without_creating_log`）。
- Python 全量 `coverage run -m pytest -q`：**1515 passed, 29 skipped, 1 failed**，TOTAL 覆盖率 **94.20%**（地板 94）。唯一失败是 `tests/test_write_deny.py::test_seatbelt_profile_lists_exactly_the_writable_roots` 在 Linux 上找不到 macOS 的 `sandbox-exec`，与本次改动无关；新增 S4 测试全绿。

## 已知 / 未处理

- 720 窄态 `document.scrollWidth=706`、`clientWidth=705`，截图底部可见 1px 级横向滚动条；这是既有多栏布局的滚动条取整差异，本次未改 `index.css` 或全局布局。
- 未触碰 `shell/src/index.css` 与 token 分支已有样式/测试改动；`SettingsPanel` / `SessionSidebar` 的必要改动是在其现有 token 类名之上做结构与文案调整。
