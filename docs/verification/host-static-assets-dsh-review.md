# host-static-assets — 契约与对齐复核（apply 前）

**日期**：2026-12-08。**复核者**：独立子代理，与撰写者不共享上下文。**对象**：`openspec/changes/host-static-assets` 的 proposal / design / spec delta / tasks / verification-contract / UAT 骨架。

**总判定**：GAPS。

## 证据等级

- DSH 一侧**只有二手证据**：`docs/dsh-reference/DSH逆向分析报告.md` 是静态逆向汇编（自称未执行、shipped-artifact），其行号是还原产物 `main.js` 的内部偏移，无上游 URL 与 commit。
- 一手不可达：本机是 macOS，仓库规定的 `S:\Develop\agent_harness\re\verified\dsh\` / `re\shell\` 不可挂载；上游 `deepseek-ai/deepseek-harness` 未 vendored。
- 因此**凡只有二手证据的 DSH 条目一律记 `deferred`**，并写触发条件。design §10 把「机制 / 语义 / 信任」记成 `aligned` / `simplified` 不成立，见第三部分。
- 本地对 aiohttp 3.14.1 做了最小探针（不启动 mini、不改仓库），结论只用于判断契约是否落在真实框架行为上。

## 一、第一道六项结论

| 项 | 结论 | 主要依据 |
|---|---|---|
| ① 可追溯 | GAP | `/manifest.webmanifest` 目标 200 与白名单 404 直接冲突（design:32-37 vs design:21-25、tasks:23-25、UAT:39-41）；嵌套 `/assets/langs/*` 无判据（design:23、spec:64）；`/nope`、`GET /assets/` 的期望 401/404 自相矛盾（spec:64、design:27） |
| ② 可证伪 | GAP | `HEAD`「无正文」在任何 HTTP 客户端都必真（spec:80-83）；`ports 未监听`、`无新日志` 在进程退出后必真（spec:103、contract:28）；`..`/`%2e%2e` 走不到 handler，不能证明围栏（spec:87） |
| ③ 坏法覆盖 | GAP | 覆了鉴权外溢、前缀豁免、来源栅栏、启动降级；漏「嵌套资源不匹配路由」「编码斜杠穿越 `..%2f` 才是真正到达 handler 的形态」「token 下 POST 静态路径返回 405 非 JSON」「坏目录发生在 bind 之后」 |
| ④ 范围 | PASS | 只做 A① 静态只读路由，非目标明确；未见超出 roadmap / PRD 的新能力。附注：FileResponse 自带的 ETag / 304 / 预压缩兄弟文件需显式列为「允许但不验」，否则与 non-goal 冲突 |
| ⑤ 可读 | GAP（minor） | 非实现者可读懂；但 design:10-11「校验发生在 bind 之前之后均可」自相矛盾，design:27「默认 404」与现状（未鉴权是 401）不符 |
| ⑥ 对齐 | GAP | 同名机制（路径表、穿越围栏、miss 不回退、custom protocol 分流）只有二手偏移；design:119-130 用了 `aligned` / `simplified`，按引用纪律应 `deferred` 并写触发条件；缺上游 URL + commit |

## 二、必须修的 gap（按 severity）

| # | 严重度 | 位置 | 问题 | 建议 |
|---|---|---|---|---|
| 1 | blocker | design:32-37、spec:66；对照 design:21-25、tasks:23-25、UAT:39-41 | 白名单没有 `webmanifest`，但路由表、D6 用例、tasks、UAT 都要求 `GET /manifest.webmanifest` 200。按现有规格实现必然是 404 | 白名单加 `webmanifest → application/manifest+json`（或该精确路由免白名单），同步 spec / contract / UAT |
| 2 | blocker | design:23、spec:64、tasks:32-35 | aiohttp `{path}` 默认只匹配单段；实测 `GET /assets/langs/x.js → 404`。DSH 的 dist 本身就有 `assets/langs/...`（二手报告 807 行），合法 UI 资源会 404 | 路由写 `{path:.+}`（或显式 `{path:.+}` 资源），补一条嵌套资源 200 判据；豁免判定与路由同形 |
| 3 | major | design:78-89（#4）、spec:85-88、tasks:32-35、UAT:48-49 | `/assets/../secret.txt`、`/assets/%2e%2e/secret.txt` 都是多段路径，aiohttp 根本匹配不到 handler（实测 404），删掉 `is_relative_to` 这两条也不会红；真正到达 handler 的是编码斜杠 `..%2f..%2f`（实测 match_info=`../../secret.txt`）与符号链接 | 保留符号链接用例，另加 raw `GET /assets/..%2f..%2fsecret.txt` 断 404 且无 `TOPSECRET`；并断「无 is_relative_to 的变异会被它杀死」 |
| 4 | major | spec:64、design:27、proposal:19、contract:26、UAT:66 | 「未命中 / 不在表里的路径 404」与现状冲突：中间件在路由前鉴权，未带 token 的未知路径是 401；`GET /assets/` 同样 401。contract 用「401/404」含混过去 | 改成「不在静态路由的请求不进入静态 handler；未鉴权时仍是 401」；删掉「未命中 404」 |
| 5 | major | spec:41、design:29、tasks:21-28 | 静态路由只注册 GET/HEAD；带 token 的 `POST /assets/app.js` 实测是 405，正文 `405: Method Not Allowed`，不满足「除静态 404 外错误都是 JSON 信封」 | 静态路径的 405 要么回空正文并写进 spec 的例外，要么让错误信封覆盖 405；补判据 |
| 6 | major | design:10-11、spec:62、tasks:18-19 | design 说校验「发生在 bind 之前之后均可（不占端口）」，与 spec 的 `MUST NOT bind` 和 task 1.3 的坏法「校验晚于 bind」直接冲突 | 改为「与其它启动校验一起在 `host_main` 内、bind 之前完成」 |
| 7 | major | spec:103、contract:28、UAT:70/84 | 「端口未监听、无新日志」在进程退出后必然为真，无法证明未 bind；host 启动本来也不建会话日志，这条断言近乎同义反复 | 端口先被占用 + 坏目录启动，断言 stderr 是静态目录的 `INVALID_ARGUMENT` 而非绑定失败；日志断言改为「sessions 目录不存在或为空」 |
| 8 | major | spec:80-83、design:30、tasks:35 | `HEAD` 无正文不可证伪：HTTP 客户端按协议不会读 HEAD 的 body，即使服务端写了也测不出来 | seam ⑥ 用裸 socket 断 wire 上 `Content-Length` 与「无 body 字节」，或断 `_prepare_open_file` 行为 |
| 9 | major | UAT:10-18、23-24、37、50-51 | UAT 不能按原文执行：没给 `--session-dir`（默认 `cwd/sessions`，会写进仓库，与「不写仓库」相反）；`curl -i -X HEAD` 会等 body 挂住；`x.bin` 夹具未创建；符号链接只有文字没有命令 | 启动命令补 `--session-dir "$work/sessions"`；HEAD 用 `curl -I`；夹具加 `x.bin`；`ln -s "$work/secret.txt" "$work/static/assets/leak.txt"` |
| 10 | major | design:119-130、proposal:10-12/56-58 | 二手证据却被记成 aligned / simplified；「DSH 服务时围栏、miss 不回退」没有一手赋值点 | 十项表改 `deferred` + 触发条件（拿到上游源码/commit 或 `re\verified` 挂载）；在此之前 spec/ADR 不得声称对齐 |
| 11 | minor | design:30、36-37、50-51、135-136；spec:73 | 实测 `FileResponse` 不会给 `text/html` 加 `charset`，spec 钉的 `text/html; charset=utf-8` 必须显式设头；它还会加 ETag / Last-Modified / Accept-Ranges、可回 304/206、并自动发送同名 `.gz/.br` 兄弟文件 | design 写明「显式设 Content-Type；接受 FileResponse 的 validator 头与 304/206、忽略预压缩」，或关掉对应行为；把 304/206 列入「允许但不验」 |
| 12 | minor | proposal:58-59、tasks:3-10 | proposal 要求 apply 前调研 FileResponse 的 HEAD / Range / 条件请求，但 tasks 0 只做了 DSH 对照，没有这项 | 加任务 0.4（记录 aiohttp 版本与实际行为） |
| 13 | minor | design:13-15、spec:62 | `index.html` 若是指向根外的符号链接，启动校验（is_file）通过，但运行时 resolve 后被围栏拒绝，UI 永远 404，且没有启动错误 | 启动期对 `index.html` 也做 `resolve + is_relative_to(root)`，或明写接受此行为 |
| 14 | minor | design:42-44、spec:68 | 豁免按 `/assets/` 前缀，路由按动态段；两者不同源时 `/assets/`、`//assets/x`、`/assets/app.js/` 的状态未钉死 | 豁免从「已解析的静态路由」派生，并在 spec 钉这些形状的状态（建议 404/401 明写一条） |
| 15 | minor | contract:24、UAT:78-84 | contract 行为 2 列了 manifest，判据表没给它的判据；「不泄漏」只有符号链接用例可真正判定（见 #3） | 补齐 manifest 与编码斜杠的判据 |
| 16 | minor | tasks 3.x / seam ⑥ | 符号链接用例在 Windows CI 需权限，可能建不出来，门禁会飘 | `skipif(sys.platform == "win32")` 或改用 junction，并写明理由 |

## 三、DSH 十项（结论只用 aligned / simplified / deferred）

| # | DSH（二手） | mini | 结论 | 触发条件 |
|---|---|---|---|---|
| 1 形状 | `dsh-app://app` 精确路径表（`/`、`/index.html`、`/assets/*`、`/favicon.svg`、`/manifest.webmanifest`）映射到 `dsh-web-frontend/dist` | `--static-dir` + 同一路径表 | **deferred** | 拿到上游 `main.js` / `dsh-web-frontend` 包或 commit；二手只有行号偏移 |
| 2 机制 | 自定义协议 handler 内先判静态、其余反代宿主 | aiohttp 路由 + 中间件豁免，无 Electron / 反代 | **deferred** | 同上；二手报告 §3.3 |
| 3 语义 | 服务时做目录穿越围栏（`startsWith(directory + sep)`）、miss 不回退、`index.html` 服务时注入 boot-ready | `resolve()` + `is_relative_to(root)`、不回退、**不注入**、扩展名白名单 | **deferred** | 围栏与注入均只有二手证据；白名单是 mini 自有，不是对齐项 |
| 4 不变量 | 静态请求是否写会话日志无一手证据 | 明确不写日志、不改 `seq` / 会话（A/F） | **deferred** | 需一手代码确认 DSH 是否旁路会话状态 |
| 5 面 | DSH 桌面壳自定义协议 + host cookie（二手 §3.4） | HTTP 同源 + Bearer，静态 GET/HEAD 免 Bearer | **deferred** | 免 Bearer 已由人裁（design:110），不依赖 DSH 证据 |
| 6 失败与降级 | 缺文件 404（二手） | 缺文件 / 越界 / 白名单外 404，坏目录启动期退出 2 | **deferred** | 需一手确认 DSH 的 404 与 miss 语义 |
| 7 组合与扩展 | 静态根来自包内 `dist` 路径 | 部署者显式给 `--static-dir`，无默认（OQ1 未定） | **deferred** | OQ1 壳仓库位置定案后重评 |
| 8 资源与约束 | 二手未记录单文件上限、并发模型 | 不设文件上限、流式，不占 SSE、不进变更类限流 | **deferred** | 无 DSH 数据；mini 上限是自有设计 |
| 9 信任与授权 | 静态在壳信任域内，API 走 host cookie（二手） | 静态免 Bearer，但仍过 Host / Origin / `Sec-Fetch-Site` | **deferred** | 需一手确认 DSH 的协议信任边界；mini 的豁免由人裁 |
| 10 回放与确定性 | 静态资源是否进日志无一手证据 | 不写事件、不影响 replay / 会话列表 | **deferred** | 需一手确认 DSH 的静态服务不落事件 |

**结论使用说明**：本 change 的 mini 侧设计可以继续（静态免 Bearer、显式目录、白名单、无 SPA catch-all 都是人裁或工程取舍），但**不得**在 spec / ADR / 汇报里把 DSH 侧写成已对齐；design §10 需按上表改写。

## 四、框架行为探针（aiohttp 3.14.1，仅作证据）

| 请求（raw） | 结果 |
|---|---|
| `GET /assets/langs/x.js`（路由 `add_get("/assets/{path}")`） | 404，未进 handler → 动态段只吃一段 |
| `GET /assets/../sessions/events` | 404，未进 handler（多段，路由不匹配） |
| `GET /assets/%2e%2e/sessions` | 404，`request.path` 已解码为 `/assets/../sessions`，仍未进 handler |
| `GET /assets/..%2f..%2fsecret.txt` | **200，进 handler，`match_info["path"] == "../../secret.txt"`** |
| `POST /assets/app.js` | 405，正文 `405: Method Not Allowed`（非 JSON 信封） |
| `GET /assets/` | 404（中间件在真实 host 里会先返回 401） |

这些是 #2 / #3 / #4 / #5 的直接依据；实现期应以项目锁定的 aiohttp 版本复核一次。

## 五、第二轮复核（apply 前）

**日期**：2026-12-08。**复核者**：第二位独立子代理（不共享上一轮上下文）。**总判定**：GAPS。

**证据刷新**：上一轮探针用 `{path}` 单段（aiohttp 3.14.1）；本轮用项目当前锁定版本 aiohttp **3.14.5**、路由改为 `{path:.+}` 重跑，结论用于复核设计里的因果说明。

### 5.1 上一轮 16 条 gap

| # | 结论 | 依据（file:line） |
|---|---|---|
| 1 | CLOSED | 白名单含 `webmanifest`（design:35、spec:66），类型 `application/manifest+json`（design:37、spec:66、contract:27、UAT:49） |
| 2 | CLOSED | 路由统一 `{path:.+}`（design:23、spec:64、tasks:31），嵌套 `/assets/langs/zh.js` 有 200 判据（spec:77、contract:27、UAT:43） |
| 3 | CLOSED（因果说明有误，见 5.2-A） | 编码斜杠 `..%2f..%2f` 已进 spec:87、contract:29、tasks:37、UAT:55，且断不泄漏 |
| 4 | CLOSED | 未鉴权 401 / 带 token 默认 404 分写（design:62-63、spec:64、contract:29、UAT:60-64）；3.14.5 实测中间件先于路由，`/nope` 无 token 确为 401 |
| 5 | CLOSED（措辞冲突，见 5.2-C） | 404/405 进信封例外（spec:41），405 空正文 + `Allow` 有判据（spec:66、100-103、contract:30、tasks:30、UAT:71-76） |
| 6 | CLOSED | 校验明确在 `host_main` 内、bind 前（design:10-11、spec:62、tasks:20） |
| 7 | CLOSED | 端口占用 + 坏目录断 stderr 指向静态目录（design:104-107、spec:105-108、contract:31/40、tasks:18、UAT:84） |
| 8 | CLOSED | HEAD 改裸 socket（design:91、spec:80-83、contract:27、tasks:40-41） |
| 9 | CLOSED | UAT 补 `--session-dir`（UAT:24）、`curl -I`（41）、`x.bin`（18）、符号链接命令（20）、嵌套（43）、405（71-76）、端口占用（84） |
| 10 | CLOSED（触发条件不均，minor） | design §10 十项全 `deferred`（design:137-154），不声称对齐；仅形状/组合写了个体触发条件 |
| 11 | CLOSED | 显式 Content-Type，FileResponse 的 304/206/预压缩列为允许但不验（design:36-40、159、contract:49） |
| 12 | CLOSED | 新增 0.4 框架探针并记 aiohttp 版本与行为（tasks:11-12） |
| 13 | CLOSED | `index.html` 启动期 `resolve + is_relative_to`（design:14、66、spec:62、tasks:17、UAT:81） |
| 14 | OPEN（major） | 见 5.2-B：`/assets//x`、`/assets/app.js/` 的「不会被误豁免」与 `{path:.+}` 实测不符，spec 也未钉这两种形状 |
| 15 | CLOSED | manifest 与编码斜杠判据齐全（contract:27、29） |
| 16 | CLOSED | 符号链接用例按 win32 跳过（design:109） |

### 5.2 本轮 blocker / major

- **A（major，新引入）** `design.md:97-98`：D6 #5 说 `/assets/../secret.txt`「由路由不匹配兜住」。路由改成 `{path:.+}` 后不再成立——3.14.5 实测该请求进入 handler，`match_info["path"] == "../secret.txt"`（裸路由下直接 200）。它最终 404 只是因为 `<root>/secret.txt` 不存在、`../` 只上溯到静态根内一层，并非路由不匹配。**改法**：改为「`{path:.+}` 会匹配多段，`../` 只上溯到 `<root>/secret.txt`（不存在），故 404 且不证明 `is_relative_to`；围栏只能由 `..%2f..%2f` 证伪」，保留现有 `..%2f` 判据。
- **B（major）** `design.md:45-48`：声称匹配器与路由「同源」，且 `/assets//x`、`/assets/app.js/`「不会被误豁免」。3.14.5 实测 `{path:.+}` 会匹配二者（`/assets//x` → `match_info="/x"`，`/assets/app.js/` → `"app.js/"`）。若匹配器真与路由同源，这两个形状**会**被豁免（随后由 `is_file`/围栏回 404）；若匹配器更严，则它并非同源。`spec:64` 只钉了 `/assets`、`/assets/`。**改法**：二选一写进 spec——(a) 匹配器严格等于路由，`/assets//x`、`/assets/app.js/` 免 token 且 404（补一条判据）；或 (b) 匹配器要求非空首段，删掉「同源」措辞并写明与路由的差异。
- **C（major，措辞冲突）** `spec.md:66`：「静态路径上的非 GET/HEAD 方法 SHALL 返回 405」未加限定，与同文件 `spec:100-103`（无 token 的 `POST /assets/app.js` 返回 **401**）及 MODIFIED 鉴权（`spec:7`，仅静态 `GET|HEAD` 免 Bearer）冲突；`design.md:61` 有同样的无条件表述。**改法**：改为「通过来源栅栏与鉴权后的静态路径非 GET/HEAD 方法 SHALL 返回 405」，design 同步。

### 5.3 minor（可选）

- `design.md:137-154`：十项里仅「形状」「组合」给了个体触发条件，其余靠顶部统一说明。建议在表前加一句统一触发条件（拿到上游源码/commit 或 `re/verified` 挂载后重评），或逐项补齐。
- `spec.md:77`：判据要求 `GET /assets/logo.png` 200，但 scene 夹具（`spec:72`）与 UAT 夹具（`uat.md:12-20`）都没有 png；补进夹具与 contract，或删掉该断言。
- `design.md:94`「带 token 的 `/nope` 是默认 404」：aiohttp 默认 404 正文不是 JSON 信封，而 MODIFIED 信封只豁免静态 404/405（`spec:41`）。属既有行为，不在本 change 修；建议在 spec 注明「非静态未知路由的 404 信封化」为既有缺口，别让本 change 默认它与信封一致。

### 5.4 结论

16 条中 15 条实质关闭（#3 判据正确但因果说明须改）；#14 未完全关闭。新引入 1 条 major（A）、1 条 major（B）、1 条措辞冲突（C）。修完 A/B/C 可再审；三处只改文字与一条判据，不触及人裁与 A–F 不变量。
