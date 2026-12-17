# feedback-token：反馈弹窗与宿主代建 issue

> 基线：`change/uat-fixes-0.1.5` @ `bb952d1`。分支 `change/feedback-token`。改 `src/mini_harness/cli/`（新端点）与 `shell/`（弹窗）；不动事件 schema、A–F 不变量与内核运行语义。

## 为什么

当前「意见反馈」只是 `window.open` 一个 GitHub 新建 issue 的链接（`shell/src/components/SessionSidebar.tsx` 的 `FEEDBACK_URL`）：用户得离开应用、在浏览器里登录 GitHub，反馈内容与现场信息全靠手填，多数人直接放弃。要让反馈真正收得上来，得在应用内给一个弹窗，由宿主代建 issue；代建需要凭据，凭据必须是用户自己的 fine-grained PAT，且只能存在于本机。

## 做什么

- **宿主新增两个端点**（`minihns host --http`）：
  - `GET /api/feedback/config` → `{"configured": bool}`：只报「本机有没有已保存的 token」，MUST NOT 回显 token、MUST NOT 报长度/前缀。
  - `POST /api/feedback` → 建 issue，成功回 `{"issue_url", "issue_number", "recorded": true}`。
- **请求体**：`{"title"?: string, "body": string, "token"?: string, "remember"?: bool}`；`body` 必填（1..8000 字），`title` 省略时宿主用 `[UI] mini-harness 反馈`。
- **token 口径**（用户原话）：
  - 未配置时**必填**，没有 token 不能提交；已配置时界面显示「已配置，可替换」，输入框留空表示沿用本机已存的那份。
  - token 只随 `POST /api/feedback` 到宿主；宿主用它调 GitHub 建 issue（fine-grained PAT，仅 `issues: write`），成功后回 issue 链接。
  - 不落 localStorage、不进日志、不出现在任何响应里；输入框 `type=password`，提交后清空。
  - 可选「记住到本机」：勾选则宿主写 `~/.mini-harness/feedback-token`（0600）；不勾只用于本次请求，不改已存文件。
- **失败不假装成功**：没有 token / GitHub 拒绝 / 网络失败时，弹窗显示具体失败原因（宿主错误信封的 `detail`），台账记录照旧保留。
- **弹窗**：入口沿用左栏头像菜单的「意见反馈」；正文必填、token 按上条、帮助文案写清「fine-grained PAT，仅需 `issues: write`，只存在本机」。

## 不做什么

- 不改事件日志、不新增 durable 事件、不写 `user/message`：反馈不是会话内容，A 不变量（日志唯一真源、只追加）不参与本链路。
- 不做重试、不做后台队列、不做自动补发；失败就是失败，人看见原因自己再点一次。
- 不把反馈台账并进 `docs/feedback/ledger.jsonl`（那是研发过程台账、入库、给评测闭环用）；本 change 的台账是本机运行期事实。
- 不读环境变量里的代理（`HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` 对 harness 始终无效）；本链路也不加 `--proxy` 入口，直连 `https://api.github.com`。
- 不做 GitHub 登录/OAuth、不代管用户 GitHub 会话；只认 PAT。
- 不改 0.1.5 发布线版本号，不合 `main`。

## A–F 逐条影响

- **A 日志唯一真源，只追加不改写**：不新增事件类型、不写会话日志；token 与反馈正文都不进 `EventLog`。唯一新增的落盘是 `feedback-token` 与 `feedback-ledger.jsonl`，两者都在 `MINIHNS_HOME`（缺省 `~/.mini-harness`）下，与日志目录分离。
- **B 工具是能力契约，失败也是结果**：不新增工具。HTTP 失败按错误信封返回具体 `code` + `detail`，不吞异常、不回 2xx。
- **C 回合主循环显式**：不碰 `run_turn` / `HostSession`；反馈请求不建会话、不占会话槽位（`MAX_SESSIONS` 无关）。
- **D 窗口预算与 `CONTEXT_WINDOW_EXCEEDED`**：无关，不注入上下文、不动预算。
- **E 围栏两条轴 + 工作区边界 + 写前必读 CAS**：反馈链路的写盘只有两处——token 文件与台账文件，都在 `MINIHNS_HOME` 下、由宿主自己写，不经工具围栏；MUST NOT 写工作区，MUST NOT 让模型或工具读到这两个文件（工具面没有通向 `MINIHNS_HOME` 的读写路径，`write-deny` 不变）。token 不是工作区资源，不参与 CAS。
- **F 全程可观测**：反馈链路没有 durable 事件，观测点是宿主台账（一行一次尝试：时间、结果、错误码、issue 号；**不含 token**）与 HTTP 状态码；弹窗显示同一份结果。MUST NOT 为了可观测把 token 写进任何日志。

## token 生命周期（形状与边界）

1. 用户在弹窗输入 → 只存在 React 组件 state；不写 `localStorage`/`sessionStorage`/URL。
2. 提交 → 只在 `POST /api/feedback` 的 JSON 请求体里出现一次（宿主与壳同源、loopback 或用户自建 TLS）。
3. 宿主收到 → 只放进本次调用的局部变量；**不进 `HostState`、不进 `SessionSettings`、不进环境变量、不进日志、不进响应**。
4. 若 `remember == true`：写 `~/.mini-harness/feedback-token`（目录 0700、文件 0600、临时文件 + `os.replace` 原子替换）。否则不碰已存文件。
5. 请求结束：局部变量随作用域消失；壳侧提交后立即清空输入框（成功与失败都清）。
6. 下次启动：宿主只从 0600 文件读一次到内存（按需读，进程内不缓存到全局），`GET /api/feedback/config` 只报布尔。

## 落盘位置

| 文件 | 路径 | 权限 | 内容 |
| --- | --- | --- | --- |
| token | `$MINIHNS_HOME/feedback-token`（缺省 `~/.mini-harness/feedback-token`） | 0600（目录 0700） | 一行 PAT，无 JSON 包装 |
| 台账 | `$MINIHNS_HOME/feedback-ledger.jsonl` | 0600（目录 0700） | 每次尝试一行：`ts` / `title` / `status` / `code` / `issue_url` / `issue_number`；**无 token、无正文全文**（正文只记长度与 sha256 前 12 位，够对账不二次泄露） |

## 失败回退

- 台账**先写 `pending` 再调 GitHub**，调用回来再追加一条终结记录（`created` / `failed`）。进程在调用中崩掉时，台账里留下一条 `pending`，不会凭空消失。
- 没 token：400 `FEEDBACK_TOKEN_REQUIRED`，弹窗提示「请填写反馈 token：fine-grained PAT，仅需 issues: write」；台账 `failed`。
- GitHub 401/403：422 `FEEDBACK_TOKEN_INVALID`（**不用 401**，避免被壳的全局 401 处理当成宿主登录失效）。
- GitHub 422（如 body 过长）：502 `FEEDBACK_REJECTED`，`detail` 带 GitHub 的 `message`（不含 token）。
- 网络/超时（10s）：502 `FEEDBACK_UNREACHABLE`。
- 其它非 2xx：502 `FEEDBACK_FAILED`，`detail` 只带状态码与 GitHub 的 `message`。
- 所有失败路径都**不**删台账、**不**回 2xx、**不**把 token 写进 `detail`（`detail` 在路上只由固定文案 + GitHub 的 `message` 拼成）。

## 门禁（新增四条，随既有四道一起跑）

1. **token 不出现在日志/响应**：宿主单测用桩 GitHub，POST 带 token → 断言响应体、台账文件、`stderr`/stdout 都不含 token 原文；`GET /api/feedback/config` 只回 `{"configured": bool}`。
2. **password 输入**：壳单测断言反馈 token 输入 `type="password"`、无 `autocomplete` 泄露；E2E 同断言。
3. **未填 token 不能提交**：未配置且输入为空时提交按钮 `disabled`，强制提交也只显示错误、不发请求。
4. **失败提示**：桩 GitHub 返回 401 时弹窗显示具体原因（含 `FEEDBACK_TOKEN_INVALID` 的 detail），且台账仍有一行 `failed`；输入框已清空。
5. **截图 1440 / 720**：未配置态、已配置态、失败态三张，落 `docs/verification/feedback-token/`。

## DSH 对照

**无同名机制（无对照）**：DSH 的参考材料里没有「应用内反馈弹窗 + 宿主代建 issue + 本机 PAT」这一层；它属于分发/运营面，不是 agent 运行时语义。本 change 不宣称与 DSH 对齐，也不改 DSH 对应语义。是否要做成「反馈带会话日志片段」属于后续 L3 议题，本轮不做。

## 风险与代价

- **凭据面扩大**：宿主进程里第一次出现 GitHub 凭据。缓解：只认 `issues: write` fine-grained PAT；只在建单时读；不缓存、不回显；0600 落盘可选。
- **PAT 权限过大**：用户若给了 classic PAT 或过大 scope，宿主无法校验。缓解：帮助文案写清最小权限；失败时原样显示 GitHub 的拒绝原因。
- **明文经 loopback**：与 provider token 同一条路（同源、Bearer、无 TLS 时仅本机）。缓解：不写 URL、不进日志；远程部署由既有 host-trust 边界负责。
- **台账含用户正文的指纹**：不存全文是为了二次泄露最小，代价是台账不能离线还原反馈内容（原文在 GitHub issue 里）。
- **`MINIHNS_HOME` 变更会让已存 token「消失」**：换 home 等于换身份，属预期；不做迁移。
