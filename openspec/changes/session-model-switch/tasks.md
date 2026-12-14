# session-model-switch：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。

## 1. `model/request` 携带选择（seam ① 回合循环 + ④ 日志）

- [x] 1.1 普通步的 `model/request` 追加 `provider` / `model` / `base_url` / `api_key_env` / `window` / `reserve`（mock 带 `fixture`），值取自该步的 `env` 而不是 `session/start`；先红 → 转绿
- [x] 1.2 `purpose: compaction` 与请求级压缩后的重试步同样带全这组字段；mock 的 `model` / `base_url` / `api_key_env` 是 `null`；先红 → 转绿
- [x] 1.3 旧日志（`model/request` 无这些字段）`fold` / `replay` / 预算结果不变；新字段不进折叠、不进模型消息；先红 → 转绿

判据：三处请求字段逐项断言；密钥值不出现在日志；同一会话两次请求的 `provider/model` 可不同。

## 2. 宿主端点（seam ⑥ CLI 黑盒，真实 host 子进程）

- [x] 2.1 `POST /sessions/{id}/model` 成功路径：返回 `{selection, applies:"next_turn", cursor}`，`selection` 是解析后的生效值（`api_key_env` 只回显变量名、不含密钥值）；`window/reserve` 缺省保持会话当前值；同路径 `GET` 是 405；先红 → 转绿
- [x] 2.2 失败路径：已结束/不存在会话 `404 SESSION_NOT_FOUND`；未知 provider、非 mock 缺 model、`api_key_env` 未设置或为空、mock 缺 fixture → `400 MODEL_UNAVAILABLE`；未知键、`proxy`、坏 `window`（0 / 负数 / `window <= reserve`）、非 mock 带 `fixture` → `400 INVALID_ARGUMENT`；**失败后会话的 `env` 与 `pending` 都不变**（下一条消息仍用旧模型）；先红 → 转绿
- [x] 2.3 生效边界：切换后下一条消息的第一条 `model/request` 用新选择；运行中切换不打断当前轮（该轮全部 `model/request` 仍是旧选择，`turn/end` 正常）；连续两次切换后者胜；**切换本身不写任何 durable 记录**；先红 → 转绿
- [x] 2.4 mock 切换：会话先用 fixture A，切到 fixture B 后下一条消息的回答来自 B（provider 真的被重建，不是只改了选择字段）；先红 → 转绿
- [x] 2.5 resume 恢复：会话切到 B 并跑完一轮 → 宿主重启 → `POST /sessions/{id}/resume` → 下一条消息的 `model/request` 仍是 B（取最后一条带选择字段的请求，而不是 `session/start`）；mock 会话切到 fixture B 后重启，resume 仍用 B；先红 → 转绿
- [x] 2.6 冻结面判据：seam ⑥ 的独立硬编码端点清单补上 `POST /sessions/{id}/model`，并断言同路径 `GET` 是 405、清单外路径仍是 route-missing 404；先红 → 转绿

## 3. 窗口随选择（seam ① + ⑥）

- [x] 3.1 切到更小的 `window` 后，下一条消息的 `model/request.window` 是新值，压缩触发线与压力预算按新值算（日志里 `error/context` 的三个数并排反映新预算）；先红 → 转绿
- [x] 3.2 小窗口装不下时：先按新触发线尝试一次压缩，压不动或压缩后仍超 → `CONTEXT_WINDOW_EXCEEDED`（`error/context` + `step/end`），该步没有 `model/request`、没有 `model/response`；先红 → 转绿

## 4. 壳 core：当前选择派生（node 环境）

- [x] 4.1 `currentSelection(records)`：取最后一条带 `provider` 的 `model/request` 那组字段；没有则回落 `session/start.payload` 的 endpoint + `window`/`reserve`；两者都没有返回 `null`；空记录、分页截头、旧日志各一条；先红 → 转绿

## 5. 模型配置与设置面板

- [x] 5.1 `Profile` 增 `window?` / `reserve?`：读取时坏值（非正整数、`window <= reserve`）按缺省丢弃、不影响其它字段；写入后刷新保留；先红 → 转绿
- [x] 5.2 `planSessionBody` 的 `window` / `reserve` 解析扩成三级：工作区 `defaults` → 选中 profile → 全局 `settings.defaults`；空值不出现；先红 → 转绿
- [x] 5.3 设置面板「模型组合档案」增两个数字输入（`profile-window` / `profile-reserve`），MUST NOT 出现密钥值控件；先红 → 转绿

## 6. composer 模型控件与会话头（组件测试）

- [ ] 6.1 `model-select` 显示当前选择（来自 §4 的派生规则，刷新后不变）；下拉列出 `profiles` 且当前项高亮；没有 profiles 时只显示当前模型 + 「到设置里添加模型配置」提示；已结束会话禁用并给 `title` 原因；控件是**图标按钮 + 浮层下拉**（不做内联展开、不用纯文字按钮），颜色只取既有 CSS 变量；先红 → 转绿
- [ ] 6.2 选中 profile → `POST /api/sessions/{id}/model`（请求体带 `provider/model/base_url/api_key_env/window/reserve`，不带 `proxy` 与空值）；成功后显示 `model-pending`「待生效」，直到出现带新 `provider+model` 的 `model/request` 才消失；失败（`MODEL_UNAVAILABLE` / `INVALID_ARGUMENT`）显示人话、保留原选择、不重试；先红 → 转绿
- [x] 6.3 会话头的「模型组合」改取同一派生规则：切换后头与 composer 一致，不读 `session/start` 的旧值；缺失仍渲染 `—`；先红 → 转绿

## 7. E2E（真实 host + web，mock 两个 fixture）

- [ ] 7.1 切换生效：会话用 fixture A 跑一轮 → 切到 B（控件显示待生效）→ 再发一条消息 → 画布出现 B 的回答，`model-pending` 消失，日志里两条 `model/request` 的 `model`（或 `fixture`）不同
- [ ] 7.2 运行中切换：A 的慢 fixture 轮在跑时切到 B → 当前轮回答仍来自 A，下一轮来自 B
- [ ] 7.3 失败不回落：切到缺密钥的 profile → 显示人话错误、控件仍是原模型、网络里只有一次 `POST .../model`、没有 `POST /api/sessions`

## 8. 门禁

- [ ] 8.1 `uv run ruff format --diff src tests`、`uv run ruff check src tests`、`uv run mypy --strict src` 退出码 0
- [ ] 8.2 `uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine && uv run coverage report --fail-under=94 --show-missing` 全绿
- [ ] 8.3 `cd shell && npm run test && npm run typecheck` 全绿
- [ ] 8.4 `SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 全绿
- [ ] 8.5 `npx --yes openspec validate session-model-switch --strict` 全绿；`GET /health` 的 `protocol` 仍为 `1`；`git diff` 里没有新增 durable 事件类型

## 9. 收尾（change 末尾固定）

- [ ] 9.1 ADR：`0065`（选择以 `model/request` 为每调用真相，不新增 durable 事件类型）与 `0066`（`window` 随模型选择、由客户端携带，无服务端 catalog）
- [ ] 9.2 真实端点：`deepseek` 与 `openrouter` 各跑一场，会话内切换后用下一条消息验证模型真的变了；核对 `model/request` 字段与真实端点一致；记 `docs/verification/session-model-switch-real-endpoint.md`
- [ ] 9.3 UAT：独立代理跑并独立判决（`docs/verification/session-model-switch-uat.md`；propose 时已立骨架）
- [ ] 9.4 变异一轮：每个变异改变可观察行为、被至少一条测试杀死；存活即补判据；记 `docs/verification/session-model-switch-mutation.md`
- [ ] 9.5 Learning Gate：教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱；无可晋升写 `NO-PROMOTION`
