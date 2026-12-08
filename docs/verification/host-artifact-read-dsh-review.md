# host-artifact-read — 契约与对齐复核（apply 前）

**日期**：2026-12-08。**复核者**：独立子代理，与撰写者不共享上下文。**对象**：`openspec/changes/host-artifact-read` 的 proposal / design / spec delta / tasks / verification-contract / UAT 骨架。**总判定：GAPS**。

## 证据等级

- DSH 一侧**只有二手证据**：`docs/dsh-reference/DSH逆向分析报告.md:457-464` 与 `DSH运行时架构剖析.html:1793/2164` 只列出 `workspaceFiles` / `workspaceController` 等**服务名**，没有请求形状、MIME 策略、越界语义或一手赋值点；该汇编无上游 URL + commit。
- 一手不可达：仓库规定的 `S:\Develop\agent_harness\re\verified\dsh\` / `re\shell\` 在本机（macOS）不可挂载，上游 `deepseek-ai/deepseek-harness` 未 vendored。**因此凡只有二手证据的 DSH 条目一律记 `deferred`**；本文件不声称任何 DSH 项 `aligned`。
- 本地用项目环境的 aiohttp **3.14.5** 做了最小探针（未启动 mini、未改仓库），仅用于判断契约是否落在真实框架行为上；探针结果见第四节。

## 一、第一道六项结论

| 项 | 结论 | 依据 |
|---|---|---|
| ① 可追溯 | GAP | 「任意工作区文件可读」（`proposal.md:49`、`design.md:40`）与「其余扩展名 415」（`spec.md:44`）不是一回事；`.env` / 无扩展名与 415 策略未对应。`spec.md:40` 声称支持「已结束或子会话」「空工作区」，但 `tasks.md:15-18`、`verification-contract.md:27`、`uat.md:96-109` 只验了 `run` 的已结束会话，子会话与空工作区无判据。读工件不得暴露原始 JSONL（`openspec/specs/host-api/spec.md:442-450`）在目标与判据里都没有出现。 |
| ② 可证伪 | GAP | HEAD「wire 无 body」用裸 socket（`spec.md:93-96`、`tasks.md:32-33`）可证伪，`FileResponse` 实测也支持；但「已结束会话取索引 workspace」（`spec.md:40`）的判据被「new host 的 `--workspace` 与 ended session 的 workspace 相同」掩盖（`uat.md:97-104`），用 host 默认 workspace 的实现也能通过。`..` 作 session id 的 UAT 命令没有 `--path-as-is`（`uat.md:52`），curl 会把它规范化，根本到不了 400 分支。NUL（`spec.md:42`）无任何判据。 |
| ③ 坏法覆盖 | GAP | `design.md:78-87` 的 8 个坏法覆盖了「不做围栏 / 越界 404 / 先 is_file / html 真类型 / octet-stream / 405 / 只认活会话 / host cwd」，但没有覆盖：工作区根本身是符号链接（macOS `/tmp`、`/var`）、NUL、索引 workspace 与 host 默认 workspace 不同、`/artifacts/` 的默认非 JSON 404、符号链接环/权限失败的降级。 |
| ④ 范围 | PASS（附注） | 非目标明确排除了壳、多用户、上传/目录列表（`proposal.md:36-42`、`design.md:118-123`）。附注：「任意工作区文件」的措辞其实只覆盖白名单类型；`html` / `svg` 不在 PRD F10 的 v1 支持列表（`docs/prd-web-shell.md:476`），是本次人裁扩展，应写清代价。 |
| ⑤ 可读 | GAP（minor） | 主体可读；但 `design.md:9-10` 说活会话 workspace「启动时已 resolve」，代码实际是 `Path(os.path.abspath(...))`（`src/mini_harness/session/assembly.py:193-195`），与 `design.md:19-20` 的 `is_relative_to(workspace)` 组合会误拒；`design.md:41` 说 `/artifacts/` 落到「404/401 的默认路径」，这与 `spec.md:7` 的 JSON 信封例外不一致。 |
| ⑥ 对齐 | GAP | `design.md:101-116` 全部 `deferred` 是正确方向，但十项中只有「形状」一项写了触发条件；按 `docs/reference/dsh-alignment-checklist.md` 与 `docs/process/devops-loop.md:46`，每个 `deferred` 都必须写触发条件。二手服务名不能支撑任何 `aligned` / `simplified`。 |

### 补充风险核对（无 gap 的项）

- **路由冲突**：无。实测 `/sessions/{session_id}/artifacts/{path:.+}` 与现有 `/sessions/{session_id}`、`/events`、`/projections/{name}` 是不同 literal / 段数，互不遮蔽；`{path:.+}` 吞多段，符合工件路径需要。
- **鉴权与 400/404 的先后**：中间件先做来源栅栏、限流、鉴权，再做 `_SESSION_PATH` 的 32 位 id 校验（`src/mini_harness/cli/host.py:326-361`）；因此未鉴权的任意 id / 任意工件路径都是 401，不泄漏会话存在性。带 token 才出现 400/404。规格的 Scenario 需补「带 token」措辞（见 gap #10）。
- **静态 405 与工件 405 共用分支**：只要工件判定与路由同形，静态资源既有 `POST /assets/app.js → 405 + Allow + 空正文` 的断言不变；宽泛的 `/sessions/` 前缀会误改其它子路径（见 gap #16）。
- **FileResponse 的 HEAD / 自定义 Content-Type / CSP**：不是假设。aiohttp 3.14.5 源码与探针确认显式 `Content-Type` 保留、HEAD 正文由 `must_be_empty_body` 抑制、`Content-Length` 为文件长度；CSP 头原样保留。残余边缘（预压缩兄弟文件、304、权限 403、符号链接环）见 gap #13。
- **任务与 seam**：`tasks.md:13-43` 全部落在 seam ⑥，红→绿单切片结构基本成立；`tasks.md:45-51` 的真实端点、UAT、变异、Learning Gate 四项齐全；UAT 也声明不需要人专场。UAT 的可执行性问题见 gap #4/#8/#12。

## 二、必须修的 gap（按 severity）

| # | 严重度 | 位置 | 问题 | 建议 |
|---|---|---|---|---|
| 1 | blocker | `proposal.md:49-50`、`design.md:40-41`、`spec.md:40-42`；对照 `openspec/specs/host-api/spec.md:442-450`、`openspec/specs/event-log/spec.md:30`、`src/mini_harness/cli/host.py:95-96` | 「任意工作区文件都可读」会暴露会话原始 JSONL：`--session-dir` 默认是 `<cwd>/sessions`，可从 workspace 内部取到；现有主规格明确 **MUST NOT** 暴露按路径读取原始 JSONL 的接口。这是与已归档规格的直接冲突，不是同一 change 可静默放宽的 | 在 artifact handler 中拒绝 resolve 后位于 session-dir 下的路径（400/404 明写一个），或另立人裁修改既有要求并写 ADR；补一条「读 `sessions/<id>.jsonl` 被拒」判据 |
| 2 | blocker | `design.md:9-10`、`design.md:19-20`、`spec.md:42`；对照 `src/mini_harness/session/assembly.py:193-195`、`src/mini_harness/session/host.py:292`、`src/mini_harness/loop/turn_loop.py:1087-1090` | 活会话的 `settings.workspace` 是 `abspath`（不 resolve 符号链接），索引 workspace 是 `resolve()` 后的字符串。若按 design 用 `(workspace / rel).resolve()` 与未 resolve 的根比较，`/tmp/ws`、`/var/.../ws` 这类根会误判越界；UAT 的 `mktemp -d` 就在 `/var` 下（实测 `Path('/tmp/ws/a.md').resolve().is_relative_to(Path('/tmp/ws')) == False`） | 请求内先 `workspace = workspace.resolve()`，再 `(workspace / rel).resolve()` 与它比较；活跃/索引两条分支统一 normalize；补一条 workspace 根为符号链接的判据，并修正 design D1 的「已 resolve」表述 |
| 3 | major | `design.md:41`、`spec.md:7`、`spec.md:36-46`；对照 `src/mini_harness/cli/host.py:270-291` | 带 token 请求 `/sessions/{id}/artifacts` 或 `/sessions/{id}/artifacts/` 不匹配 `{path:.+}`，aiohttp 返回默认 `404: Not Found`（`text/plain`）；修改后的错误信封只豁免静态 404/405 与工件 405，因此这两个形状违反「错误是 JSON 信封」 | 为这两个形状显式返回 JSON 404（如 `INVALID_ARGUMENT`/`ARTIFACT_NOT_FOUND` 择一）并补判据；或把人裁的例外写进规格 |
| 4 | major | `uat.md:52-54` | `GET /sessions/../artifacts/docs/a.md` 在 curl 8.7.1 下被规范化为 `/artifacts/docs/a.md`（已实测），不进入 `_SESSION_PATH`，无 token 是 401、带 token 是默认 404，均不是期望的 400 | 命令加 `--path-as-is` 与显式 token；或改用 `%2e%2e` 作为 session id 并说明它会被中间件校验 |
| 5 | major | `uat.md:96-109`、`tasks.md:15-18`、`verification-contract.md:27` | 已结束会话的 `run --workspace "$work/ws2"` 与新 host 的 `--workspace "$work/ws2"` 相同；实现若用 host 默认 workspace 而完全不查索引也能通过，索引分支未被证伪 | 新 host 用**不同**的 `--workspace`（如 `$work/other`，空目录）启动，再读 ended session 的 `out.md`；这样才能区分「索引 workspace」与「host 默认 workspace」 |
| 6 | major | `spec.md:42`、`spec.md:68-71`、`verification-contract.md:28`、`uat.md:74-79`、`tasks.md:23-25` | 规格要求拒绝 NUL，但所有 Scenario/判据/UAT 都没有 NUL；aiohttp 实测 `%00` 会解码为 `a\x00b.md`，未预检时 `Path` 抛 `ValueError`，可能变成 500 而非 400 | 补 `GET .../a%00b.md` → 400 `INVALID_ARGUMENT`；在拼接前显式检查 NUL，映射到 400 |
| 7 | major | `proposal.md:49-50`、`design.md:24-28`、`spec.md:44` | 「任意工作区文件可读（含 `.env`）」与「其余扩展名 415」矛盾：`Path('.env').suffix == ''`，按后缀白名单会 415；`Makefile`、`LICENSE` 同样 415。人裁的「含 `.env`」实际没有对应实现/判据 | 明写 `.env`、无扩展名、点文件各自的状态（推荐 `.env` 特判为 text/plain，其余 415），并补 `.env` 判据；或把「任意」收窄为「白名单类型」 |
| 8 | major | `uat.md:120-130`、`verification-contract.md:32`、`tasks.md:41` | 观察表的「回归：静态资源与 `GET /sessions` 行为不变」没有 `--static-dir`、没有静态夹具、也没有静态请求；`static-manifest.json`（`uat.md:13`）未被使用，这一行无法填写 | 在 UAT 夹具加最小静态目录（含 `index.html`）并加一条静态请求；或删掉静态回归行、明确由 seam ⑥ 测试承担 |
| 9 | major | `design.md:101-116`、`proposal.md:9-10` | 十项全 `deferred` 是正确的，但只有「形状」给了触发条件；其余 9 项无触发条件，不满足 checklist 对 `deferred` 的要求 | 十项逐条补「拿到上游 `workspaceFiles` 源码 / URL+commit / `re\verified` 挂载后重评」之类的触发条件（本文件第三节已给出一版） |
| 10 | major | `spec.md:68-71`、`spec.md:89-91`、`verification-contract.md:14` | 「越界是 400」「坏 id 400」的 Scenario 没写「带 token」；中间件在 session id 校验之前鉴权，未鉴权时这些请求是 401。读者可能把无 token 的 401 当失败 | Scenario 与契约显式写「带 token」；另保留无 token 的 401 边界用例 |
| 11 | minor | `spec.md:40` | 「子会话」「空工作区」只在要求里出现，Scenario / UAT 没有覆盖；虽然不是新的代码路径（都走 `HostState.index`），但验收表没有证据 | 补子会话或空 workspace 的判据；或把要求收窄到已验的「已结束会话」 |
| 12 | minor | `uat.md:21,30,107` | `--port <p>` 与 `<ended_id>` 是占位符，独立代理不能直接执行；`run` 其实会在 stdout 打印 session id（`src/mini_harness/cli/main.py:438`），UAT 没写怎么取 | 用 `port=$(...)` / `ended_id=$(...)` 固定取法，或写明从 `GET /sessions` 解析 |
| 13 | minor | `design.md:53`、`design.md:118-123` | 只写了 Range/304 允许但不验；未写 `FileResponse` 还会：发送同名 `.gz`/`.br` 兄弟文件、处理条件请求、权限失败转 403、符号链接环 `resolve()` 抛错（可能 500）。其中 403/500 不是 JSON 信封 | 把预压缩/304 明确列入「允许但不验」，把 `ValueError`/`OSError` 映射成 400/404；或关闭预压缩行为 |
| 14 | minor | `tasks.md:10-11` | 0.4 的探针被勾成完成，但没有“跑过”的产物或 aiohttp 版本记录；`design.md:56` 只沿用 A① 的结论 | 在 tasks/design 记录本轮探针的 aiohttp 版本与结果，或取消勾选 |
| 15 | minor | `proposal.md:33-34` | Impact 说要更新 `docs/prd-web-shell.md` 的 OQ4 与 `docs/CURRENT.md`，但 tasks 5 没有对应项 | 加一条文档任务，或删掉 Impact 里的承诺 |
| 16 | minor | `design.md:30-31`、`spec.md:46` | 「静态或工件路径共用」405 分支没有定义精确判定；若实现用宽泛的 `path.startswith("/sessions/")`，会把其它 session 子路径的 405 也改成空正文 | 定义 `_is_artifact_path` 与路由同形（32 位 id + `/artifacts/` + 非空 `{path}`），静态分支保持不变 |
| 17 | minor | `proposal.md:46-51`、`spec.md:44` vs `docs/prd-web-shell.md:476` | PRD F10 的 v1 支持列表是 Markdown/纯文本/图片；本 change 增加 `html`/`svg` 为 text/plain。它不矛盾，但属于 PRD 未点名的扩展，且 UAT 未覆盖「未知类型 → 终端打开」的客户端降级路径 | 在 proposal 的人裁里写明这是故意扩展；或把 html/svg 从白名单移出，改为 415 并让壳走降级 |
| 18 | minor | `spec.md:46`、`design.md:30-31`；对照 `src/mini_harness/cli/host.py:337-338` | 中间件对**任何** `OPTIONS` 直接回 204，不检查 `Access-Control-Request-Method`，也不鉴权；因此工件路径的 `OPTIONS` 不是规格写的「非 GET/HEAD 405」。这是既有行为，但新要求沿用了同一句，测试若按字面写会红 | 规格把 `OPTIONS` 从 405 句子里排除，或把中间件改成只对「带 `Access-Control-Request-Method` 的合法预检」回 204；静态与工件共用同一规则 |

## 三、DSH 十项（结论只用 aligned / simplified / deferred）

**证据等级**：只有 `docs/dsh-reference` 的服务名汇编，没有一手请求/源码；以下全部 `deferred`，不声称对齐。

| # | 项 | DSH（二手） | mini | 结论 | 触发条件 |
|---|---|---|---|---|---|
| 1 | 形状 | 只有 `workspaceFiles` / `workspaceController` 服务名，无请求/返回形状 | HTTP `GET|HEAD /sessions/{id}/artifacts/{path:.+}` + `FileResponse` | **deferred** | 拿到上游 `workspaceFiles` 的请求/返回类型或 `re\verified` 对应源码 |
| 2 | 机制 | 桌面 IPC 服务（二手推断），无触发点 | aiohttp 路由 + 中间件鉴权 + handler 读文件 | **deferred** | 拿到上游 handler / IPC 注册点 |
| 3 | 语义 | 无一手越界、MIME、缺失语义 | 越界 400 / 缺失 404 / 类型 415 是 mini 自定 | **deferred** | 拿到上游错误词与边界实现 |
| 4 | 不变量 | 读文件是否落日志无证据 | 不写日志、不改 `seq`、不进变更类限流 | **deferred** | 拿到上游读取路径确认是否旁路会话状态 |
| 5 | 面 | 桌面壳的 workspace 服务面 | 宿主 HTTP 面；壳右栏是客户端 | **deferred** | 拿到上游 `workspace` 命名空间与 UI 调用的协议文档 |
| 6 | 失败与降级 | 无一手证据 | 400/404/415 + 默认 404 的边界为 mini 自定 | **deferred** | 拿到上游失败分支与降级语义 |
| 7 | 组合与扩展 | workspace 绑定无一手证据 | 会话 workspace + 磁盘索引；无插件扩展点 | **deferred** | 拿到上游 workspace 与会话生命周期绑定源码 |
| 8 | 资源与约束 | 无 DSH 上限数据 | 无单文件上限、流式、Range/304 允许但不验 | **deferred** | 拿到上游大小/并发/流式实现 |
| 9 | 信任与授权 | 桌面信任域，非 HTTP Bearer | Bearer + 来源栅栏 + 工作区路径围栏 | **deferred** | 拿到上游信任边界与鉴权实现 |
| 10 | 回放与确定性 | 读文件是否进日志无证据 | 与日志无关；不影响 replay / 列表 | **deferred** | 拿到上游读取是否产生事件或缓存 |

## 四、框架行为探针（aiohttp 3.14.5，仅作证据）

| 请求 / 行为 | 结果 |
|---|---|
| `GET /sessions/<32>/artifacts/..%2f..%2fsecret.txt` | 路由命中，`request.path` 已解码为 `/artifacts/../../secret.txt`，`match_info["path"] == "../../secret.txt"`；围栏必须在 handler 内做 |
| `GET /sessions/<32>/artifacts//x` | 路由命中，`match_info["path"] == "/x"`（前导斜杠） |
| `GET /sessions/<32>/artifacts/a.md/` | 路由命中，`match_info["path"] == "a.md/"`（空段） |
| `GET /sessions/<32>/artifacts` / `/artifacts/` | 不匹配 `{path:.+}`，`HTTPNotFound`；默认正文 `404: Not Found`（text/plain，非 JSON） |
| `GET /sessions/../artifacts/a.md`（raw path） | 路由命中，`session_id == ".."`；中间件在带 token 时应返回 400 |
| 同一 URL 经 curl（无 `--path-as-is`） | curl 8.7.1 规范化为 `/artifacts/a.md`，请求不再含 `/sessions/..` |
| `GET .../a%00b.md` | `match_info["path"] == "a\x00b.md"`（NUL 到达 handler） |
| `POST /sessions/<32>/artifacts/a.md` | 路由返回 `HTTPMethodNotAllowed`，`allowed_methods == {GET, HEAD}`；中间件可捕获并转 405 |
| `FileResponse(..., headers={"Content-Type": ...})` | 显式 `Content-Type` 被保留；HEAD 由 `must_be_empty_body` 抑制正文，`Content-Length` 设为文件长度 |
| `Path('/tmp/ws/a.md').resolve().is_relative_to(Path('/tmp/ws'))` | `False`（`/tmp` 是符号链接）；`/var/...` 同理 |

## 五、结论

本 change 的核心形状（只读、鉴权、工作区围栏、文本降级）可继续，但 **#1、#2 是 blocker，必须先改契约**；#3–#10 是 major，其中 #5、#6、#8 直接导致验收空洞。#2 与 #5 都与「workspace 的取法与判据」有关，建议在同一轮修完后再审。DSH 侧只能保持 `deferred`，不得在 spec / ADR / 汇报里写成已对齐。

## 五、第二轮复核（apply 前）

**日期**：2026-12-08。**复核者**：第二轮独立子代理，未参与撰写。**对象**：`openspec/changes/host-artifact-read` 的 proposal / design / spec delta / tasks / verification-contract / UAT 骨架，以及 `openspec/specs/host-api/spec.md`。**总判定：GAPS**（无 blocker；2 条新 major，都在 UAT 脚本的可执行性上；上一轮 18 条中 14 条关闭、4 条仅余 minor）。

**本轮证据**：用项目环境 aiohttp **3.14.5** 做了最小路由探针（未改仓库）：raw `/sessions/../artifacts/docs/a.md` 命中 `{path:.+}` 且 `session_id == ".."`；`a%00b.md` 到达 handler 为 `a\x00b.md`；显式注册的 `/artifacts` 与 `/artifacts/` 都返回自定义 JSON 404、无重定向；`//x` 得 `/x`，`a.md/` 得 `a.md/`。DSH 仍只有二手服务名，无新增一手证据，十项保持 `deferred`。

### 1. 上一轮 18 条逐条核验

| # | 上轮 | 结论 | 依据 |
|---|---|---|---|
| 1 | blocker | **CLOSED** | proposal:19-20,41；design:14-15,27,48；spec:42（明写 MUST NOT 放宽）+88-91；tasks:24-31；contract:15-16,31,47；UAT:12-13,33,87；主规格 `openspec/specs/host-api/spec.md:442-449` 未被修改。 |
| 2 | blocker | **CLOSED** | design:12-13 请求内先 resolve 根；spec:40 同；tasks:15-19；D6:89-90；活会话（abspath）与索引（已 resolve，`loop/turn_loop.py:1089`）两条路径都走请求内 resolve。**余 minor**：design:25 仍写 `is_relative_to(workspace)`，应写成已 resolve 的 `root`，否则文字上可被读成拿未 resolve 的根比较。 |
| 3 | major | **CLOSED** | design:18-19；spec:42,75-76；tasks:35-41；contract:32；UAT:94-95；envelope:7 的例外只含静态 404/405 与工件 405，空路径 404 是 JSON，自洽；探针确认显式空路由返回 JSON 404。 |
| 4 | major | **CLOSED** | UAT:54 已加 `--path-as-is`；探针确认 raw path 到中间件时 `session_id == ".."`，带 token 走 spec:110 的 400；无 token 仍是 401（与 spec:46 不冲突）。 |
| 5 | major | **CLOSED** | UAT:113-125 的 host 2 用 `--workspace "$work/other"`，而结束会话的索引 workspace 是 `$work/ws2`；按 host 默认 workspace 解析的实现会 404，证伪成立；tasks:17、contract:30 已同步。**余 minor**：D6:75-76 的 seam 用例未重复「不同 workspace」，测试按 design 写会弱化。 |
| 6 | major | **CLOSED** | spec:42,70；design:24,46,D6:92；tasks:25；contract:31；UAT:84；探针确认 `%00` 能到 handler，设计在拼 `Path` 前检查并映射 400。 |
| 7 | major | **CLOSED** | design:30,36；spec:44,83-86；tasks:35；contract:32；UAT:21-22,68-69；`.env` 与 `Makefile` 都有 200 `text/plain` 判据。**余 minor**：proposal:53「任意工作区文件都可读」仍宽于 415 白名单（`raw.bin` 被拒），建议改为「白名单内的工作区文件」。 |
| 8 | major | **CLOSED** | UAT:12-13 建静态夹具、34 起 host 带 `--static-dir`、150-152 `GET /`；tasks:47；contract:35；观察表第 7 行现在可填。 |
| 9 | major | **CLOSED** | design:124-140 十项逐条都有「触发：…」。 |
| 10 | major | **CLOSED** | spec:68,73,78,108 均写「带 token」；UAT 用 `$AUTH`。**余 minor**：contract:30-32 与 tasks:15 的若干条仍未写「带 token」，建议补一句「除 401 用例外均带 token」。 |
| 11 | minor | **OPEN（minor）** | spec:40 仍写「子会话」，但 spec/tasks/contract/UAT 都没有子会话判据；空 workspace 已补（spec:98-101、tasks:18、D6:93）。代码上 `register_child_session`（`session/host.py:122-140`）确实把结束的子会话登记进索引，行为可成立，但验收表没有证据。 |
| 12 | minor | **CLOSED（mostly）** | UAT:25,39,42,119 用 `PORT`/`SID`/`ENDED`，`<p>` / `<ended_id>` 已消失。**余 minor**：`AUTH` 只在 UAT:62 的散文里定义、未进可执行块；场 3 命令还漏了 `-H "$AUTH"`（见 M2）；`...` 简写仍在。 |
| 13 | minor | **OPEN（minor）** | design:146-147 与 proposal:43-44 明确「权限不足 / 符号链接环允许 500、不在本 change 定义」，但 spec:7 说除列出的静态 404/405、工件 405 外错误 SHALL 是 JSON 信封；`resolve()` 的 `OSError` 可能给出非 JSON 500，文字仍冲突。 |
| 14 | minor | **OPEN（minor）** | tasks:10-11 的 0.4 已勾完成，但没有记录 aiohttp 版本与探针结果；本轮补测的是 3.14.5（见上）。建议把版本与三行结果写进 tasks/design，或取消勾选。 |
| 15 | minor | **CLOSED** | tasks:58-59（5.5）已把 PRD OQ4/F10 与 `docs/CURRENT.md` 列为文档收尾。 |
| 16 | minor | **CLOSED** | design:39 的 `^/sessions/[^/]+/artifacts(?:/.*)?$` 与路由同形，不匹配 `/sessions/{id}/events`、`/projections/...`；中间件在 handler 前已校验 32 位 id（`src/mini_harness/cli/host.py:348-350`），故 `[^/]+` 不会放宽坏 id。 |
| 17 | minor | **CLOSED（mostly）** | proposal:21-23,50-52 写清 html/svg 降级为 `text/plain` 及 XSS 代价；tasks:58-59 记录 PRD F10 落地结论。**余 minor**：proposal 未明说「PRD F10 的 v1 列表本不含 html/svg，这是故意扩展」。 |
| 18 | minor | **OPEN（minor）** | design:37 与 spec:46 仍写「CORS 预检 OPTIONS 除外」，而现有中间件对**任何** OPTIONS 都回 204（`src/mini_harness/cli/host.py:337-338`）；按字面写「非预检 OPTIONS → 405」的判据会红。改成「OPTIONS 除外（现状对任何 OPTIONS 一律 204）」即可。 |

### 2. 本轮重点 10 项

| 项 | 结论 | 依据 |
|---|---|---|
| 1. session-dir 拒绝全覆盖 + 不放宽原始日志下载 | **CLOSED** | proposal:19-20,41；design:14-15,27,48；spec:42,88-91；tasks:24-31；contract:15-16,31,47；UAT:12-13,33,87；主规格 442-449 未改；spec:42 明写「MUST NOT 被放宽」。 |
| 2. 请求内 resolve、活/索引一致、符号链接根可执行 | **CLOSED**（UAT 受 M1 影响） | design:12-13；spec:40；tasks:15-19；D6:89-90；UAT:127-142 的判据正确，但 host 3 缺 provider/fixture（M1），当前不可执行；design:25 应写 resolve 后的 `root`。 |
| 3. `/artifacts` 与 `/artifacts/` 是 JSON 404，信封自洽 | **CLOSED** | design:18-19；spec:42,75-76；envelope:7；tasks:35-41；contract:32；UAT:94-95；探针确认显式空路由返回 JSON 404。 |
| 4. UAT 坏 id 加 `--path-as-is`；已结束会话用不同 workspace | **CLOSED** | UAT:54 已加；UAT:113-125 用 `$work/other`，能真正区分「索引 workspace」与「host 默认 workspace」；tasks:17、contract:30 同步。 |
| 5. NUL 400 与 `.env` / 无扩展名都有判据 | **CLOSED** | spec:42,70（NUL）、44,83-86（`.env`/`Makefile`）；design:24,46,D6:92；tasks:25,35；contract:31-32；UAT:68-69,84。 |
| 6. UAT 补 `--static-dir` 回归 | **CLOSED** | UAT:12-13,34,150-152；tasks:47；contract:35。 |
| 7. design §10 十项都有触发条件 | **CLOSED** | design:124-140。 |
| 8. 越界 / 缺失 / 415 / 坏 id 明确「带 token」 | **CLOSED** | spec:68,73,78,108 都写「带 token」；contract:30-32 与 tasks:15 仍有省略（minor，见 #10）。 |
| 9. 405 收窄；OPTIONS 例外写清 | **CLOSED**（OPTIONS 措辞 minor） | design:39 的正则与路由同形，未误伤其它子路径；OPTIONS 仍写成「CORS 预检」，与现状「任何 OPTIONS 都 204」不完全一致（#18，minor）。 |
| 10. tasks red→green / seam ⑥ / 收尾含文档；UAT 无占位符 | **CLOSED**（UAT 受 M1/M2 影响） | tasks:15-49 每节 1.1→1.2→1.3 式红绿，均标 seam ⑥；5.1-5.5 含真实端点、UAT、变异、Learning Gate、文档；UAT 已用 `PORT`/`SID`/`ENDED`。场 3 漏 `-H "$AUTH"`（M2）、场 6 缺 provider/fixture（M1）；`AUTH` 仅散文定义（minor）。 |

### 3. 仅列 blocker / major

| # | 严重度 | 位置 | 问题 | 一句改法 |
|---|---|---|---|---|
| M1 | major | `docs/verification/host-artifact-read-uat.md:134-135` | 场 6 的 host 3 只给 `--workspace`/`--session-dir`，没给 `--provider mock --fixture`；`POST /sessions` 在装配期因 mock 缺 fixture 直接 400（`src/mini_harness/session/assembly.py:408-414`），`LINK_SID` 解析失败，符号链接根的 UAT 无法执行——而它正是 blocker #2 的唯一端到端证伪。 | 给 host 3 补 `--provider mock --fixture "$work/fixture.json"`。 |
| M2 | major | `docs/verification/host-artifact-read-uat.md:78-87` | 场 3 八条命令都没有 `-H "$AUTH"`（`AUTH` 也只在 62 行散文里定义）；按 fenced 块逐条复制会全部落 401，而期望是五条 400、两条 404、一条 403，观察表无法填。 | 在 场 0 可执行块加 `AUTH="Authorization: Bearer $MINIHNS_HOST_TOKEN"`，给 场 3 每条加 `-H "$AUTH"`。 |

### 4. 剩余风险（<200 字）

`spec:7` 的「错误一律 JSON 信封」与 design:146-147 的「允许 500」仍未收口；子会话只有要求没有判据；proposal:53 的「任意文件」仍宽于 415 白名单；`AUTH`/`...` 简写与 design:25 的 `is_relative_to(workspace)` 表述仍可能绊住实现者。DSH 仍全部 `deferred`，不得写成 aligned。以上均非本轮 blocker/major，但建议 apply 前顺手改掉。
