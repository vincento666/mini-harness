# web-control-plane-skeleton 第一道：契约与对齐复核（DSH review）

**复核对象**：分支 `change/web-control-plane-skeleton`，尖端 `d36ac62b90b8c4f6aea897aab48b1568a78d89fb`（`d36ac62`）。
**复核日期**：2026-12-10。
**复核性质**：独立子代理，与提案撰写者不共享上下文；只读工作树文件与一手资料，未改任何 tracked 文件。
**流程依据**：`docs/process/devops-loop.md` §0.3（验证契约五要素 + 范围纪律）、§0.4 第一道（六项检查 + DSH 十项）；清单 `docs/reference/dsh-alignment-checklist.md`。

## Verdict：**GAPS**

- blocker：0
- major：2（M1 首帧判据上界未钉死；M2 对齐锚点不足，浏览器面职责被整片记「无对照」）
- minor：5（见末尾「仍 open 的 minor 清单」）

按 §0.4，GAPS 先改契约、不进 apply；simplified/deferred 均为建议，由人裁决，本报告不替人定案。

---

## 一、六项检查

### ① 可追溯（目标 → 可观察行为 → 判据）

**结论：通过（带 minor m1）。**

| 契约行为 | 判据行（verification-contract.md） | seam | 规格落点（specs/web-control-plane/spec.md） | 结论 |
|---|---|---|---|---|
| 1 入口与启动校验 | 判据 1（退出码 2 + stderr + 端口未监听 + 无日志；好启动可达） | ⑥ | Requirement「控制面入口与启动校验」（L7–24） | 可追溯 |
| 2 浏览器面判定 | 判据 2（403/401/413/429，且上游计数不增） | ⑥ | Requirement「浏览器面职责在控制面终结」（L26–50） | 可追溯 |
| 3 上游只见服务端语义 | 判据 3（头集合 + 用户令牌不外泄；标「跑到，安全所依赖」） | ⑥ | Requirement「上游请求改写」（L73–92） | 可追溯 |
| 4 行为逐点一致 | 判据 4（表驱动 `(status, body, 选定头)`；SSE 逐字节/心跳/断连/无缓冲） | ⑥ | Requirement「响应透传」（L94–111）、「SSE 流式反代」（L113–132） | 可追溯 |
| 5 边界与零改动 | 判据 5（用户令牌打 host 401；重启不丢会话；`protocol==1`、capabilities 键集合不变） | ⑥ | Requirement「控制面无状态且 host 协议零改动」（L148–167） | 可追溯 |
| 收尾 | 真实端点 / UAT / 变异一轮（判据「收尾」） | 真实应用复现 | tasks 2.1–2.4 | 可追溯 |

**gap：**
- **m1（minor）**：启动校验判据未逐条覆盖规格列出的全部非法形状。规格 L9 列出：`--port` 非 `1..65535`、`--host` 通配/非字面量、`--upstream` 缺失/非 http(s)/无 host/带路径查询片段、`MINIHNS_WEB_TOKEN` 未设或 <32、`MINIHNS_WEB_TOKEN_PREVIOUS` <32 或与当前相同、`MINIHNS_HOST_TOKEN` 未设或 <32、TLS 未成对、非 loopback 无 TLS、TLS 材料加载失败、`--trusted-host` 非法、`--static-dir` 缺 `index.html` 或符号链接逃逸、绑定失败。tasks 1.1 只枚举六组坏启动（缺 WEB_TOKEN、缺/坏 upstream、通配 host、非 loopback 无 TLS、坏 static-dir、坏 trusted-host），**port 越界、previous==current、服务令牌缺失/短、TLS 未成对、TLS 材料加载失败、bind 失败**未在判据里显式出现。位置：`tasks.md` 1.1；`spec.md` L9。

### ② 可证伪（每条判据存在能失败的方式，禁同义反复）

**结论：基本通过，一处 major（M1）。**

- 判据 1/2/3/5 的断言都是可观察状态（退出码、状态码、头集合、计数、`protocol` 值），各有明确失败路径，非同义反复。
- 判据 4 的表驱动比对与「上游错误不被覆盖」有失败路径；变异种子 5、6 钉住错误信封被改/被覆盖。
- **M1（major）**：首帧延迟判据的阈值口径未钉死，存在假绿风险。见特别核对点 ④。

**gap：**
- **M1（major）**：`spec.md` L122「控制面额外开销 SHALL 小于直连首帧延迟的同一数量级」；`design.md` L64「不晚于直连首帧 + 一个宽松上界」；`tasks.md` 1.17「首帧延迟不晚于直连 + 宽松上界（缓冲实现下必须红）」。「同一数量级」「宽松上界」均未给数值因子或绝对上界；若上界留得过宽，缓冲实现（攒到阈值再发）仍可能满足判据而假绿，design 自己要求的「缓冲实现下必须变红」在判据层无法验证。位置：`spec.md` L119–122；`design.md` §5 L64；`tasks.md` 1.17。

### ③ 坏法覆盖（≥3 个「做完但不对」）

**结论：通过。**

契约坏法清单共 12 条（`verification-contract.md` L28–41）：①反代缓冲 SSE；②原样转发浏览器 Host/Origin（含反向坏法：放宽 host 栅栏）；③透传用户令牌；④断连后上游继续；⑤上游不可达返回 200 空流/裸 500；⑥把上游 429/404 改写成 502；⑦鉴权豁免面反了；⑧路径穿越透传；⑨给上游加 XFF 并按它限流；⑩体量上限小于 1 MiB；⑪对 SSE 设读超时；⑫控制面持有会话状态。覆盖缓冲、栅栏、令牌、连接泄漏、错误归属、豁免面、穿越、转发头、体量、超时、状态泄漏，方向齐全，每条都指明对应必须变红的判据。

**gap：**
- **m5（minor）**：坏法清单未单列「控制面给 SSE 响应加 `Content-Length`」。规格 L115 明写「MUST NOT 添加 `Content-Length`」，tasks 1.17 已列该断言，但坏法清单缺对称种子；建议补一条以保持变异种子与判据一一对应。位置：`verification-contract.md` L28–41；`spec.md` L115。

### ④ 范围（「不验什么」明确；无实现细节混入；无超出 roadmap/proposal/一手资料的内容）

**结论：通过。**

- 「不验什么」7 类（`verification-contract.md` L43–51）：多租户/IdP/隔离/配额审计、PG/Redis/粘性路由/多副本/编排、100 并发压测、沙箱强化/通知审批、host 代码删减、公网加固、壳前端实现——与 proposal「明确不做」（L20–26）、roadmap C2–C6 行（`roadmap.md` L316–320）一致。
- 范围对照 roadmap C1 行（`roadmap.md` L315）：静态 UI 托管、用户 Bearer 终结、来源栅栏/CORS/per-client 限流、`/api/*` 服务令牌流式反代到单个 host、host 不传 `--static-dir` 只绑 loopback、host 零改动——规格 delta 未越出该切片。
- 实现细节：spec 只保留启动参数表与行为契约；FastAPI/uvicorn 是已裁运行时依赖（ADR-0061；契约待裁决 1 标「已裁」），模块名 `cli/web.py` 仅出现在 design/tasks，未混入规格 Requirement。
- 未发现 roadmap、proposal、一手资料都没有的新增 Requirement。

**gap：** 无 major/minor 越界项。两处记账提醒见 m2、m3（措辞层面，不属范围越界）。

### ⑤ 可读（目标一句非实现者能懂）

**结论：通过。**

契约目标（`verification-contract.md` L7）：「让浏览器只连一个新的控制面进程，由它管登录与网页，再把请求转给原来的 host；host 一行代码不改，用户看到的每个行为与直连时一样。」非实现者可读懂，未夹带实现术语。规格 Requirement 标题与 Scenario 的 WHEN/THEN 也面向行为而非内部结构。

**gap：** 无。

### ⑥ 对齐（每个与 DSH 同名机制指到一手赋值点；指不到明写「无对照」）

**结论：不通过（major M2）。**

提案 §DSH 对齐（`proposal.md` L28–30）把「拓扑、双令牌与反代改写规则」整片记 deferred/无对照。复核发现：两进程反代拓扑本身确实无 DSH 对照（见特别核对点 ⑤），但**浏览器面职责（栅栏、鉴权先于路由、断连取消、无状态 Remote）在 DSH 有一手赋值点可锚**，提案未指到，整片「无对照」过度笼统。

**gap：**
- **M2（major）**：对齐记账未落到一手包/文件。可锚点：`packages/api/gateway`（Remote 调度、mux 流、Peer 取消、无 Peer 查表）；`packages/client/connection`（`/api` trust 栅栏 `src/api-request-trust.ts`、ConnectionAuthentication 令牌准入、响应信封）；`packages/host`（Web GUI host 服务、`dsh-host-webserver`）。提案 L30 仅引一条 note，未把上述职责分别对齐。位置：`proposal.md` L28–30；`design.md` §6 L72。
- 双令牌、头改写规则：DSH 无对照成立（见 ⑤），这两项 deferred 站得住。

---

## 二、DSH 十项对齐表

出处均为上游官方一手 `deepseek-ai/deepseek-harness`，master 提交 `da0d9842537f`（merge PR #9900，release `0.2.3-alpha.4`，commit 页已核实）；`docs/dsh-reference/` 仅作索引未当一手。结论只用 `aligned / simplified / deferred`；simplified/deferred 是建议，待人选裁。

| # | 项 | DSH 怎样（一手出处） | mini 怎样（本片规格/设计） | 结论 |
|---|---|---|---|---|
| 1 | 形状 Shape | Remote 调用走 Connection 的 `/api/<ns>/<method>` POST 与 `/api/remote.mux` WebSocket mux；信封为 RPC 信封 + multipart 附件；`@Remote`/`@RemoteScope` 描述符（`docs/api-gateway.md` Runtime invocation；`packages/api/gateway/README.md` Host service） | 新 `minihns web` FastAPI 进程，`/api/<rest>` HTTP 反代到 host，SSE 透传；头集合/错误信封按 host-api 形状；无 RPC 描述符层 | **deferred**：传输与接口形状不同（HTTP 反代 + SSE vs 类型化 RPC + WS mux）；mini 两进程代理模型在一手资料无同构对应 |
| 2 | 机制 Mechanism | 信任栅栏（Connection）→ 令牌准入（ConnectionAuthentication）→ Gateway 调度到 live Cordis Service；断连 abort handler signal；流在共享 Connection 上多路复用（`packages/client/connection/README.md`「browser authentication and request trust」；`packages/api/gateway/README.md` Host service） | 请求链：Host 存在性 → 来源栅栏 → 变更类限流 → OPTIONS → 鉴权 → 路由 → 头改写 → 上游 → 逐块回写 → 断连取消（`design.md` §2 L19–30）；栅栏/鉴权/断连取消职责与 DSH 同名 | **aligned**（栅栏、鉴权先于路由、断连取消职责）；**deferred**（两进程前置代理这一生命周期/所有权拓扑，DSH 把浏览器面折进 Host 环境的 Connection/Gateway，未单独立进程） |
| 3 | 语义 Semantics | 默认请求体 `maxRequestBodyBytes` 300 MiB；Token Cookie 30 天；WS ping 2 s；流 inbox 256 KiB / outbox 1 MiB（`packages/client/connection/README.md` Known Limitations；`packages/api/gateway/README.md` 流约束） | 体量 1 MiB、变更类 120/min、鉴权失败 10/min、SSE 8/4、无 SSE 读超时、心跳 15 s 原样透传；502 `UPSTREAM_UNAVAILABLE` 为本片新词（`spec.md` L30、L75、L117、L136） | **aligned**（沿用 host 既有上限与错误词，语义不变）；**deferred**（控制面自有缺省端口 19420、502 错误词、代理侧无独立流背压上限，DSH 无对应） |
| 4 | 不变量 Invariants | Gateway 不持 Peer 查表；审批 pending registry 存活于 mux 流之外；会话数据面在 `dsh-session`（`packages/api/gateway/README.md` Host service；note `2026-07-23-web-permission-and-approval.md`） | 控制面 MUST NOT 持会话表/队列/审批状态/子进程，MUST NOT 写会话日志、改 `seq`；协议 `1`、capabilities 键集合不变（`spec.md` L150–152） | **aligned**：无状态控制面 + 状态留数据面，与 DSH Remote 层/会话数据面分离同构；A–F 未被违反 |
| 5 | 面 Surfaces | 浏览器侧只见 Remote 结果与转发事件；审批审计对（`approval/asked`/`decided`）落 durable 日志；pending 帧是瞬态交互态（note `2026-07-23` Decision/Alternatives） | 控制面逐字节透传状态码/正文/选定响应头，MUST NOT 改写错误码、信封字段或帧内容，MUST NOT 自造帧（`spec.md` L96、L115） | **aligned**：控制面不制造模型/日志/宿主侧投影，只做透传镜像；与 DSH「Remote 层不持久化会话事实」一致 |
| 6 | 失败与降级 Failure | disposed Peer 拒 `gateway/peer-disposed`；无 lookup provider 失败在业务代码前；载体失败由 Connection 重试策略接管（`packages/api/gateway/README.md` Host service；`packages/client/connection/README.md` Connection generation） | 上游不可达 → 502 `UPSTREAM_UNAVAILABLE` 信封；断连取消上游；未知子路径由上游 404；非 `/api` 非静态由控制面 404；无 Peer 注册表/重试 carrier（`spec.md` L42、L136、L150） | **simplified**：mini 无 Peer 准入/载体重试/多 carrier；代价是代理单点、无重连抽象；触发条件：C2/C3 多租户与粘性路由落地时再补。未静默降级：上游失败有显式 502 信封 |
| 7 | 组合与扩展 Composition | Cordis 服务注册、`@Remote` 描述符挂载、插件组合；Remote 包由 Client 装配选择（`docs/api-gateway.md` Programming model/Client applications） | 本片为内置 CLI 子命令，无插件注册/分层/作用域扩展点；不拉起 host 子进程（`proposal.md` L12、L23） | **deferred**：mini MVP 内置实现，未采纳 DSH 注册/组合模型；扩展点留待后续切片 |
| 8 | 资源与约束 Bounds | 流 inbox/outbox 字节上限、WS ping 间隔、慢读者队列（DSH mux 自带 per-stream 背压）；请求体 300 MiB（`packages/api/gateway/README.md` 流约束；connection README Known Limitations） | 复用 host 1 MiB/120/10/8/4；SSE 不设读超时；控制面未设 per-stream 出站背压队列（`design.md` §3 L39–40；`spec.md` L117） | **simplified**：控制面未实现 DSH mux 的 per-stream inbox/outbox 背压；代价是高负载下代理出站无逐流闸；触发条件：C3 100 并发 SSE 压测切片再补 |
| 9 | 信任与授权 Trust | `src/api-request-trust.ts`：Host 须 loopback/绑定字面量/trustedHosts，Origin authority 同源，`cross-site` 拒；ConnectionAuthentication 令牌/Cookie 准入；非 owner Peer 经 remote-access `decide()`（`packages/client/connection/README.md` trust 节；`packages/api/gateway/README.md` Peer 段） | 双令牌：`MINIHNS_WEB_TOKEN`（浏览器→控制面）、`MINIHNS_HOST_TOKEN`（控制面→上游）；Host/Origin/Sec-Fetch-Site 栅栏、静态豁免、鉴权先于路由（`spec.md` L28–30、L54–56） | **aligned**（栅栏判定、鉴权先于路由、静态豁免职责）；**deferred**（双凭据拆分：DSH 单令牌/Cookie Peer 准入，无浏览器面/数据面两套凭据；remote-access 角色策略属多租户，本片不做） |
| 10 | 回放与确定性 Replay | durable 会话持久化在 `dsh-session`；转发事件；审批 durable 半落日志，pending 帧不落盘（note `2026-07-23`；`packages/session`） | 控制面不持回放事实；回放从 host durable 日志经 `Last-Event-ID`/`?from=` 取；游标头原样转发（`spec.md` L92、L150） | **aligned**：回放事实来自数据面日志，不经过控制面内存；与 DSH 会话数据面/Remote 层分离一致 |

**十项小结**（按行计，混合项拆分职责）：aligned 落点——2 栅栏/鉴权/断连取消、4 无状态、5 透传面、9 栅栏与鉴权先于路由、10 回放；simplified 2 行——6 失败降级、8 资源背压（代价与触发条件已记）；deferred 落点——1 形状、2 两进程拓扑、7 组合扩展、9 双令牌/角色策略。无「把 deferred 当成已对齐」的记账。

---

## 三、五个特别核对点取证结论

### ① 「host 零代码改动」与 `host-protocol` 冻结面是否自洽

**结论：自洽。逐条对冻结面全文，未发现被新机制扩大外延的既有「每次/一律/无条件」条款。**

冻结面三处 Requirement（`openspec/specs/host-protocol/spec.md` L6–73）与被引用的 `host-api` 条款逐条核对：

| 冻结条款 | 出处 | 新机制是否改写/扩大外延 |
|---|---|---|
| 端点与方法清单；GET 路由同时接受 HEAD | host-protocol L10 | 否。host 路由未动；控制面只做反代，不新增 host 端点 |
| OPTIONS 204 不进路由、不要 Bearer；route-missing 404 非 JSON；405；静态/工件 404/405 例外；鉴权先于路由（无 Bearer 非 OPTIONS/非 `/health`/非静态 → 401） | host-protocol L11；host-api L256 | 否。host 判定顺序与豁免面原样保留（纵深防御）；控制面自身另立一套同构判定，不改 host 条款 |
| SSE 帧：durable/snapshot/projection/live-only delta/`stream/end` reason/注释心跳 | host-protocol L12；host-api L235、L600、L767 | 否。控制面逐字节透传，MUST NOT 自造帧、MUST NOT 改 reason/code；未新增 durable 事件类型 |
| 状态码与错误码固定对应；`SESSION_BUSY` 双映射 | host-protocol L13；host-api L328 | 否。host 词表未动；唯一新词 `UPSTREAM_UNAVAILABLE` 只属 `web-control-plane`，不进 host-api 词表（`spec.md` L136；ADR-0061 Consequences） |
| `protocol: 1`、`features`、capabilities 五键、sessions 计数 | host-protocol L14；host-api L525 | 否。规格 L152 钉死 `/health.protocol` 仍 `1`、capabilities 键集合不变 |

重点核查的「一律/无条件」条款：
- host-api L256「除 `/health`、合法 OPTIONS、静态 GET|HEAD 外，所有端点 SHALL 要求 Bearer」：host 仍按此判；控制面的 Bearer 校验是新增独立层，未放宽 host 豁免面。
- host-api L275「`Origin: null` SHALL 一律拒绝」「`cross-site` SHALL 被拒且优先于 Origin 例外」「CORS MUST NOT 回显通配」：host 栅栏原样保留；控制面在浏览器侧终结同一套判定，未改 host 阈值。
- host-api L357「未给 `--static-dir` 时 MUST NOT 注册任何静态路由，所有路径行为与改动前逐点相同」：推荐部署 host 不传该 flag（`proposal.md` L18；roadmap L311），host 不挂静态路由；静态 UI 由控制面本地托管，不碰 host 注册面。
- host-api L363「静态请求 MUST NOT 进变更类限流、MUST NOT 消耗鉴权失败配额」：host 静态豁免不变；控制面静态同样豁免（`spec.md` L56）。
- host-api L662「上限 MUST NOT 依赖 XFF 或其它转发头；按连接 peer 计」：host 代码仍只读 TCP peer（见 ②③），条款未被违反；反代后 peer 呈现为控制面是部署后果，已在 design §4 与契约待裁决 7 记账。
- host-api L709「非 loopback **或**给了 trusted-host 时 SHALL 要求 `--os-write-deny`」：推荐部署 host loopback 且无 trusted-host，触发条件不成立；控制面非 loopback TLS 是自己的 flag，不改变 host 触发条件。

**记账与边界**：规格 L152 把「MUST NOT 修改 `src/mini_harness/cli/host.py`、`src/mini_harness/session/host.py` 或 host-api/host-protocol 规格」写进本 change 不变量，与 ADR-0060 冻结流程一致。未发现需要 `protocol` 加一的破坏性面。

### ② 头改写规则是否真能让 host 既有栅栏放行（逐头代码取证）

**结论：能。按 `src/mini_harness/cli/host_trust.py` 与 `host.py` 实际判定逻辑，改写后的上游请求逐头过栅栏；证据行号如下。**

host 栅栏入口 `HostServer._source_allowed`（`host.py:410–422`）：

1. **`Host` 头** —— `host_header_allowed(request.headers.get("Host"), bind_host=self.host, trusted=self._trusted)`（`host.py:412–415`）。
   - 实现 `host_trust.py:116–138`：先 `normalize_authority`（`host_trust.py:64–98`）归一化；`host_only` 经 `is_loopback_host`（`host_trust.py:37–43`）判定，loopback 直接放行（`host_trust.py:127–128`）；否则比绑定地址字面量（`host_trust.py:129–131`，不限端口）；再比 trusted-host 条目（`host_trust.py:132–137`，带端口精确匹配、无端口任意端口）。
   - 改写后 `Host: 127.0.0.1:19410`（上游 authority）：`127.0.0.1` 命中 loopback → **放行**。若上游为非 loopback 具体接口 IP，命中绑定字面量分支；默认部署 loopback 必过。
2. **`Sec-Fetch-Site`** —— `host.py:416–417`：`request.headers.get("Sec-Fetch-Site", "").lower() == "cross-site"` 才拒。剥离后取值 `""`，不等于 `"cross-site"` → **放行**。
3. **`Origin`** —— `host.py:418–421`：`origin = request.headers.get("Origin")`；`origin is None` 即返回 `True`（`host.py:420` 的 `origin is None or (...)` 短路）；非空时才判 `origin != "null" and origin_matches_host(...)`。剥离后 `origin is None` → **放行**。
   - 对照 `origin_matches_host`（`host_trust.py:141–166`）：scheme 须 http/https、hostname 相同、端口按 scheme 归一化后相同；若控制面漏剥 Origin，异 authority 会在此 403。规格 L75 明令剥离，判据 3 钉住。
4. **`X-Forwarded-For` / `X-Forwarded-Proto` / `X-Forwarded-Host`** —— host 代码**从不读取**转发头：全仓 grep `X-Forward|Forwarded|peername` 仅命中 `host.py:317` 的 `_peer` 文档字符串「不采信 `X-Forwarded-For`」；`_peer` 取 `request.remote`（`host.py:316–318`），即 TCP 连接对端，不解析任何转发头。剥离这些头对栅栏判定**无影响**；host 无论是否剥离都不采信它们 → **放行**（且满足 host-api L662「MUST NOT 依赖转发头」）。

**逐头结论**：

| 被改写/剥离的头 | host 读取点 | 改写后能否过栅栏 | 代码证据 |
|---|---|---|---|
| `Host` → 上游 authority | `host_header_allowed` | 能（loopback 命中） | `host_trust.py:116–138`，`127–128` |
| `Sec-Fetch-Site` 剥离 | `host.py:416–417` | 能（缺失非 cross-site） | `host.py:416–417` |
| `Origin` 剥离 | `host.py:418–421` | 能（None 短路放行） | `host.py:420` |
| `X-Forwarded-*` 剥离 | 无读取点（仅 `request.remote`） | 能（host 本就不读） | `host.py:316–318`；grep 全仓无转发头读取 |

**残余风险（不改变上述结论）**：若上游是 `localhost` 以外的非 loopback 地址且未进 `--trusted-host`，改写后的 Host 需命中绑定字面量分支；规格 L7 的 `--trusted-host` 与上游地址校验应在 apply 时对齐。另：浏览器原始 Host/Origin 在控制面自己的栅栏先判（`design.md` §2 第 2 步），与上游判定互不串扰。

### ③ per-peer 限流反代后退化为全局的记账，是否与 `host-api` 速率上限 Requirement 原文一致

**结论：方向一致，一处措辞需收紧（minor m2）。未发现语义违反。**

**host-api 原句**（`openspec/specs/host-api/spec.md` L662）：
> 「同一客户端 IP 的变更类请求超过 `120` 次/分 SHALL 返回 `429 RATE_LIMITED` 与 `Retry-After`，鉴权失败超过 `10` 次/分 SHALL 同样返回 `429`。上限 MUST NOT 依赖 `X-Forwarded-For` 或其它转发头；它们按连接的 peer 地址计。」

**design 记账**（`design.md` §4 L53）：
> 「反代后 host 看到的 peer 恒为控制面地址，于是 host 的 120/min 与 10/min 退化为全局配额。单用户下可接受（只有一个 owner），但必须写进部署文档；控制面承担 per-client 计量。」

逐条比对：

| 比对点 | 原句 | design 记账 | 判定 |
|---|---|---|---|
| 计量对象 | 按连接的 peer 地址计 | 反代后 peer 恒为控制面地址 | 一致：host 计量对象未变，仍是连接 peer；代码 `_peer = request.remote`（`host.py:316–318`），不读转发头 |
| 转发头禁令 | MUST NOT 依赖 XFF/其它转发头 | 未依赖；控制面自己按真实客户端 peer 计量 | 一致：规格 L30 复制同一条款到控制面，控制面 peer 是真实浏览器客户端 |
| 退化效果 | 原句未承诺跨代理的 per-remote-client 隔离 | host 侧配额被所有真实客户端共享，退化为「全局」 | 语义一致：这是拓扑部署后果，不是 host 规格改动 |
| 鉴权失败配额 | 10/min 按 peer 计 | 用户令牌错误在控制面即拒，host 的 10/min 今后只在服务令牌配错时触发（`design.md` L54） | 一致：属收益记账，未违反冻结面 |

**措辞偏差（m2）**：「退化为全局配额」易被读成 host 实现改成了全局桶；实际 host 代码未动，计量键仍是反代 peer，只是该 peer 代表全部浏览器。建议部署文档（tasks 1.22）写清「host 侧 120/10 按反代 peer 共享，不等于 host 改为全局计数；per-client 计量责任在控制面」。

**另一处提醒（m3）**：规格 L30 把 host-api「按连接 peer 计」复制到控制面时，两侧 peer 含义不同——host 侧 peer = 控制面地址，控制面侧 peer = 真实浏览器客户端；apply 时勿抄混计量键。

### ④ 首帧延迟判据是否可证伪

**结论：存在失败路径，但阈值口径未钉死，判据有假绿空间（major M1）。**

**规格/设计原文**：
- `spec.md` L119–122 Scenario「首帧不被缓冲」：「两条路径的首帧到达延迟同量级（控制面额外开销 SHALL 小于直连首帧延迟的同一数量级），且帧序列逐字节相同。」
- `design.md` §5 L64：「同进程内测两条路径的首帧到达时间，断言控制面额外开销在同一数量级内；MUST NOT 用固定毫秒阈值当唯一判据（机器抖动会假红/假绿），改为『控制面首帧不晚于直连首帧 + 一个宽松上界』且必须能在缓冲实现下变红（变异种子）。」
- `tasks.md` 1.17：「首帧延迟不晚于直连 + 宽松上界（缓冲实现下必须红）。」

**可证伪性分析**：
- **能失败的方式存在**：缓冲实现（等整段响应、或攒到阈值再发）会使控制面首帧显著晚于直连；变异种子 #1（`verification-contract.md` L30）钉住「反代缓冲 SSE → 首帧延迟判据与心跳判据必须红」。
- **未钉死的口径**：
  1. 「同一数量级」未给因子（如 ≤直连 ×2 或 ×10）；「宽松上界」未给数值或绝对毫秒。上界若过宽，缓冲实现可能仍满足判据而假绿，design 自设的「缓冲下必须红」在判据层无法被验证。
  2. 测量口径：design 写「同进程内、同一会话并发一条消息」，但两条路径订阅的扇出顺序、首帧时间戳取点（连接建立 vs 首字节）未在规格钉死；抖动基线（直连首帧本身波动）也未记。
- **反向风险**：若判据写成「不晚于直连」且无上界，直连抖动可致假红；若写成「同量级」无因子，可能假绿。两种写法都需在 apply 前收敛。

**处置建议（待人选裁）**：apply 前把上界写成可计算值（数量级因子或绝对上界，配合同进程同负载测量），并在 tasks 1.17 固定取点口径与抖动基线；判据须能在「攒阈值再发」变异下确定变红。若复核两轮仍保留「宽松/同量级」字样，再升 blocker。

### ⑤ DSH 侧「无对照」声明是否诚实

**结论：部分诚实——两进程反代拓扑确无一手对照；但浏览器面职责被整片记「无对照」不诚实/不充分，DSH 有可锚的控制面相邻层（major M2）。**

**一手取证（master `da0d9842537f`，commit 页与包 README 已核实）**：

| DSH 组件 | 一手出处 | 职责（与本片对照） |
|---|---|---|
| `@deepseek-ai/dsh-api-gateway`（`packages/api/gateway`） | README Host service；`docs/api-gateway.md` Runtime invocation | Host 侧调度器：声称 Remote 端点、校验参数/Codec、解析 lookup、调用 live Cordis Service；`/api/remote.mux` WS mux；Peer 取消；Gateway 不持 Peer 查表 |
| `@deepseek-ai/dsh-client-connection`（`packages/client/connection`） | README「browser authentication and request trust」 | `/api` trust 栅栏（`src/api-request-trust.ts`）：Host 须 loopback/绑定字面量/trustedHosts、Origin authority 同源、`cross-site` 拒；ConnectionAuthentication 令牌/Cookie 准入；响应信封与断连 abort |
| `packages/host`（含 `dsh-host-webserver`） | packages/README 组图；connection README 相对路径 `../../host/webserver/README.md` | Web GUI host 服务、静态/路由准入、产品遥测 |
| note `2026-07-23-web-permission-and-approval.md` | `.agents/notes/archived/feature/` @ `da0d9842537f` | `createApiProxy` 持有审批 pending registry；帧广播到每条打开的 mux 流；重连回放仍 pending 帧；session.* RPC |

**逐项判定**：

1. **独立控制面/反代层作为两进程拓扑**：一手资料中，DSH 的 Gateway/Connection 运行在 Host 环境内，经共享 Connection 调度；未找到「前置独立进程把 HTTP 反代到另一个 host 守护进程」的赋值点。→ 提案「未找到独立控制面/反代层」在**这一拓扑意义上成立**，无对照、deferred 站得住。
2. **浏览器面职责（栅栏、鉴权先于路由、静态豁免、断连取消、无状态 Remote）**：DSH 的 Connection/Gateway 正是控制面相邻层，上述职责均有一手包/文件可锚。提案 L30 把这些与拓扑一并记「无对照」，未指到赋值点 → **记账不充分**（M2）。
3. **双令牌**：DSH 为单令牌/Cookie Peer 准入（`/connect?token=...` 签发 API Cookie），无浏览器面凭据与数据面凭据两套拆分 → 无对照成立，deferred。
4. **头改写规则（重写 Host、剥 Origin/Sec-Fetch-Site/XFF）**：DSH 栅栏不向独立上游转发，不存在改写 Host/Origin 的赋值点 → 无对照成立，deferred。
5. **版本 skew 核实**：npm registry 上 `dsh-api-gateway`、`dsh-session-persistence` 可见 `0.1.x-rc`、`0.2.x-alpha` 多 prerelease 通道，master 包已 `0.2.3-alpha.4`；dist-tag 滞后于 master。本次复核以 master 提交 `da0d9842537f` 为准，**未采用旧 npm 包文档描述 DSH 现状**。未在一手资料中发现可纠锚的独立反代实现；若后续在 master `packages/` 或 `apps/` 找到新的代理/控制面包，应回头纠锚本条。

---

## 四、需人裁清单

1. **M1 首帧上界口径**：数量级因子/绝对上界、取点口径与抖动基线，apply 前钉死（见 ④）。
2. **M2 对齐记账方式**：是否把 Connection/Gateway 承担的栅栏/鉴权/断连取消/无状态 Remote 记 `aligned`，仅两进程拓扑、双令牌、头改写记 `deferred`（现提案整片 deferred）。
3. **契约待裁决项**（`verification-contract.md` L53–64；按建议默认写入，人审可逐条推翻）：CLI 名 `minihns web`、端口缺省 `19420`、令牌变量名（`MINIHNS_WEB_TOKEN` + 复用 `MINIHNS_HOST_TOKEN`）、`/api/*` 剥前缀反代、host 栅栏保留不删代码、限流归属（控制面 per-client、host 退化全局并写部署文档）、上游不可达 502 `UPSTREAM_UNAVAILABLE`（读超时与连接失败共用该词，不新增 504）。依赖 FastAPI/uvicorn 已裁（待裁决 1）。
4. **限流退化全局的部署承诺**：host 侧 120/10 按反代 peer 共享、per-client 计量在控制面；是否写进 `docs/host-remote-deployment.md`（tasks 1.22）并在 UAT 场 6 对读。
5. **simplified 两项的代价确认**（6 失败降级、8 资源背压）：本片不补 Peer 注册表/重试 carrier 与 per-stream 出站背压，触发条件分别记 C2/C3、C3 压测切片；人确认接受该欠账。

## 五、仍 open 的 minor 清单

- **m1** 启动校验判据未逐条覆盖 spec 全部非法形状（port 越界、previous==current、服务令牌缺失/短、TLS 未成对、TLS 材料加载失败、bind 失败）。位置：`tasks.md` 1.1；`spec.md` L9。
- **m2** 限流退化记账措辞：「全局配额」易被误读为 host 改全局桶；实际计量键仍是反代 peer。位置：`design.md` §4 L53；`host-api` L662。
- **m3** 规格复制「按连接 peer 计」时两侧 peer 含义不同（host 侧=控制面地址，控制面侧=浏览器客户端），apply 时勿抄混。位置：`spec.md` L30。
- **m4** 版本 skew 记录：npm 通道滞后 master，复核锚定 `da0d9842537f`；旧 npm 包文档不得当 DSH 现状。
- **m5** 坏法清单缺「SSE 响应被加 `Content-Length`」对称种子。位置：`verification-contract.md` L28–41；`spec.md` L115。

## 六、引用列表

**mini 仓库（本 change 与基线）**
- 变更 `web-control-plane-skeleton`，分支 `change/web-control-plane-skeleton`，尖端 `d36ac62b90b8c4f6aea897aab48b1568a78d89fb`（`d36ac62`）。
- `openspec/changes/web-control-plane-skeleton/{proposal.md,design.md,verification-contract.md,tasks.md,specs/web-control-plane/spec.md}`
- `openspec/specs/host-api/spec.md`（L256 鉴权、L273 来源与绑定、L355 静态只读路由、L415 工件只读端点、L641 远程绑定 TLS、L660 请求体/SSE/速率上限）
- `openspec/specs/host-protocol/spec.md`（L6 冻结面、L42 版本策略、L61 变更流程）
- `docs/adr/0059-multiuser-control-plane-data-plane.md`、`docs/adr/0060-freeze-host-protocol-v1.md`、`docs/adr/0061-single-user-control-plane-fastapi.md`
- `docs/roadmap.md` L294–322（多用户形态 · 落地切片 C1–C6）；`docs/prd-web-shell.md` §2.4 L84–90、OQ19 L652
- 实现取证：`src/mini_harness/cli/host.py`（L67–79 常量、L316–318 `_peer`、L363–366 窗口/流计数、L410–422 `_source_allowed`、L432–473 `_guard`、L485–503 `_static_response`、L760–774 流上限）；`src/mini_harness/cli/host_trust.py`（L37–43 loopback、L64–98 归一化、L116–138 Host 判定、L141–166 Origin 匹配、L169–200 滑动窗口）；`src/mini_harness/session/host.py`（MAX_SESSIONS/QUEUE_DEPTH/HostState）

**DSH 一手（上游 `deepseek-ai/deepseek-harness`，master `da0d9842537f`）**
- 仓库 README：https://github.com/deepseek-ai/deepseek-harness （`npx @deepseek-ai/dsh web`，Web UI 默认 `127.0.0.1:3080`）
- 提交页：https://github.com/deepseek-ai/deepseek-harness/commit/da0d9842537f （merge PR #9900，release `0.2.3-alpha.4`）
- API Gateway 包：https://github.com/deepseek-ai/deepseek-harness/tree/master/packages/api/gateway
- Connection 包：https://github.com/deepseek-ai/deepseek-harness/tree/master/packages/client/connection
- API Gateway 参考：https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/api-gateway.md
- 架构 note：https://github.com/deepseek-ai/deepseek-harness/blob/master/.agents/notes/archived/feature/2026-07-23-web-permission-and-approval.md
- 包组图：https://github.com/deepseek-ai/deepseek-harness/tree/master/packages （`api/` Remote BFF + Typert RPC gateway；`host/` Web GUI host 服务；`client/` 浏览器半）
- npm 通道（prerelease，滞后 master，仅作 skew 取证）：`@deepseek-ai/dsh-api-gateway`、`@deepseek-ai/dsh-session-persistence` registry；未以其文档作为 DSH 现状依据。
