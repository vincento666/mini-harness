# shell-v5-permission-and-layout：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。

## 1. `turn/start` 携带当轮权限（seam ① 回合循环 + ④ 日志）

- [x] 1.1 `turn/start` payload 追加 `sandbox` / `approval`，值取自该轮实际的 `env.settings`；先红 → 转绿
- [x] 1.2 旧日志（`turn/start` 无这两字段）`fold` / `replay` / 壳投影结果不变；先红 → 转绿

判据：同一会话切换后两轮 `turn/start` 的两字段不同；旧记录缺字段不报错、不补默认。

## 2. 宿主端点（seam ⑥ CLI 黑盒，真实 host 子进程）

- [x] 2.1 `POST /sessions/{id}/permission` 成功路径：返回 `{permission:{sandbox,approval}, applies:"next_turn", cursor}`；同路径 `GET` 是 405；先红 → 转绿
- [x] 2.2 失败路径：不存在/已结束 → 404 `SESSION_NOT_FOUND`；缺键、词表外取值、多余键、非对象 → 400 `INVALID_ARGUMENT`；`danger-full-access` 无开关、`auto` 无开关 → 400 `PERMISSION_UNAVAILABLE`；失败后下一条消息仍用旧权限、`last_seq` 不变；先红 → 转绿
- [x] 2.3 生效边界：切换后下一条消息的轮用新权限；运行中切换不打断当前轮；两次切换后者胜；切换本身不写 durable 记录；先红 → 转绿
- [x] 2.4 围栏真的变了：`read-only` 下 `write` 是 `DENIED_BY_FENCE` / `error/fence`；`auto` 下 `write` 直接 `OK` 且没有 `approval/request`；先红 → 转绿
- [x] 2.5 resume 恢复：切到新权限并跑完一轮 → 宿主重启 → resume → 下一轮 `turn/start` 仍是新权限（取最后一条带 `approval` 的 `turn/start`）；先红 → 转绿
- [x] 2.6 冻结面判据：seam ⑥ 的硬编码端点清单补上 `POST /sessions/{id}/permission`；先红 → 转绿

## 3. 壳 core：当前权限派生（node 环境）

- [x] 3.1 `currentPermission(records)`：取最后一条带 `approval` 的 `turn/start`，否则回落 `session/start.payload`；两者都没有返回 `null`；先红 → 转绿
- [x] 3.2 `modeOf(sandbox, approval)`：三种标准组合 → `readonly` / `standard` / `full`；其它组合 → `custom` 并给两轴文案；先红 → 转绿

## 4. composer 权限控件（组件测试）

- [x] 4.1 `permission-select` 显示当前模式（来自 §3 派生规则）；下拉三项、当前项 `data-active`、点当前项只关闭不请求；已结束会话禁用并给 `title`；先红 → 转绿
- [x] 4.2 选 `readonly` / `standard` → `POST /api/sessions/{id}/permission`，体是两条轴；成功后 `permission-pending`「待生效」，直到出现 `seq > cursor` 的 `turn/start`；失败显示人话、保留原值、不重试；先红 → 转绿
- [x] 4.3 选 `full` → 先弹风险确认：勾选前确认按钮禁用，取消不请求，「我已了解这些风险，并愿意继续」后发 `{sandbox:"danger-full-access",approval:"auto"}`；宿主能力未双开时该项禁用并给原因；先红 → 转绿
- [x] 4.4 模型控件与权限控件共用同一 chip 形态（28px、无边框、16px 图标、容器查询 ≤460px 只留图标）：现有模型控件对齐后行为不变，两个控件的尺寸与 padding 相同；先红 → 转绿

## 5. 壳侧栏结构与浮层（组件测试）

- [x] 5.1 `icons.tsx` 补 `gear` / `edit` / `folder-plus` 与权限 glyph（只读 / 工作区可写 / 完全访问），全部 16px、只吃 `currentColor`；先红 → 转绿
- [x] 5.2 标题行四个图标按钮（`new-session-open` / `new-session-custom` / `new-workspace-open` / `settings-open`），全部有 `aria-label` 与 `title`；底部动作区移除；先红 → 转绿
- [x] 5.3 「工作区」界面文案统一改为「分组」（组头 `aria-label`、菜单项、空态、回落与不可用提示）；存储键、请求体键、`Workspace` 类型名与「工作区可写」档位名不动；先红 → 转绿
- [x] 5.4 分组菜单与会话菜单改成锚定浮层：`role="menu"`、`aria-expanded`、Esc/点击外部/侧栏滚动关闭；不再在文档流里展开；先红 → 转绿
- [x] 5.5 设置、新建会话自定义、新建分组三个面进居中浮窗（`role="dialog"` + `aria-modal`）：Esc/遮罩/关闭按钮关闭，打开时焦点进卡片、关闭后还给触发器；先红 → 转绿
- [x] 5.6 既有测试的定位器迁移：原来按「底部文字按钮 / 行内面板」定位的断言改成按 testid + dialog/menu 作用域，判据值不变；先红 → 转绿

## 6. 视觉 token 与几何（组件测试 + E2E）

- [x] 6.1 触碰的文件改用语义角色类（`surface` / `surface-raised` / `surface-hover` / `line` / `line-strong` / `fg` / `fg-secondary` / `fg-muted`），无一次性色值；先红 → 转绿
- [x] 6.2 E2E 量几何：组头与会话行 28px、行内菜单按钮 ≥24×24、浮层不改变侧栏高度与滚动范围、浮窗居中且不撑开侧栏；先红 → 转绿

## 7. E2E（真实 host + web，mock fixture）

- [x] 7.1 权限生效：会话以 `workspace-write+ask` 跑一轮 → 切到「只读」→ 下一条消息里的 `write` 被拒（画布出现围栏卡）→ 切回「工作区可写」→ 同一条消息可写成功；会话头的沙箱文案与红色「完全访问」徽标随切换同步
- [x] 7.2 审批模式生效：切到「完全访问」（宿主双开时）→ 下一条消息的 `write` 直接成功、没有审批条；切回「工作区可写」后同一条消息重新出现审批条；未双开时该项禁用且无法发出请求
- [x] 7.3 侧栏与浮窗：点标题行 `+` 新建会话、点设置打开浮窗（侧栏高度不变）、打开分组菜单后 Esc 关闭；标题行四个按钮都可访问
- [x] 7.4 resume 降档失败：切到 `danger-full-access` 跑完一轮 → 用未开 `--allow-danger-full-access` 的宿主重启 → resume 是 fail-loud 的 `INVALID_ARGUMENT`，不静默降档（落在 seam ⑥ 黑盒 `test_cli_host_permission.py`，宿主重启在 E2E 配置里不可行）

## 8. 门禁

- [ ] 8.1 `uv run ruff format --diff src tests`、`uv run ruff check src tests`、`uv run mypy --strict src` 退出码 0
- [ ] 8.2 `uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine && uv run coverage report --fail-under=94 --show-missing` 全绿
- [ ] 8.3 `cd shell && npm run test && npm run typecheck` 全绿
- [ ] 8.4 `SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 全绿（新增变更密集 E2E 进独立配置）
- [ ] 8.5 `npx --yes openspec validate shell-v5-permission-and-layout --strict` 全绿；`GET /health` 的 `protocol` 仍为 `1`；没有新增 durable 事件类型

## 9. 收尾（change 末尾固定）

- [ ] 9.1 ADR `0067`：权限切换以 `turn/start` 为每轮真相、双轴显式、不新增 durable 事件类型
- [ ] 9.2 PRD 同步：`docs/prd-web-shell.md` 的 §3.3 / §4.2 / §4.4 / §5 F5 与 R1 里「审批徽标只读展示」「不做 composer 内切审批」「底部设置入口」的口径改成当前裁决
- [ ] 9.3 真实端点：用真实 provider 跑一场「只读 → 工作区可写 → 完全访问」的切换，核对下一条消息真的按新围栏执行；记 `docs/verification/shell-v5-permission-and-layout-real-endpoint.md`
- [ ] 9.4 UAT：独立代理跑并独立判决（`docs/verification/shell-v5-permission-and-layout-uat.md`；propose 时已立骨架）
- [ ] 9.5 变异一轮：每个变异改变可观察行为、被至少一条测试杀死；存活即补判据；记 `docs/verification/shell-v5-permission-and-layout-mutation.md`
- [ ] 9.6 Learning Gate：教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱；无可晋升写 `NO-PROMOTION`
