# host-single-user-remote — 契约与对齐复核

**日期**：2026-12-07。**复核者**：独立子代理（两轮，均不共享撰写上下文）。**对象**：`openspec/changes/host-single-user-remote` 的 proposal / design / tasks / specs / UAT 骨架。

**结论**：两轮均为 GAPS；第二轮列出的 blocker/major 已在修订提交 `4189117` 中全部处理，等待人审。遗留风险见文末。

## 第一轮（六项）

| 项 | 结论 | 主要缺口 |
|---|---|---|
| 可追溯 | GAP | DSH 对照无 URL/赋值点；m15b 依赖不可见 |
| 可证伪 | GAP | SSE 429 无 error.code；1.9 依赖未立 |
| 坏法覆盖 | PASS | 通配/半套 TLS/坏证书/错 Origin/null/cross-site/413/429/慢读者 |
| 范围 | GAP | `0.0.0.0` 拒绝与 H1 冲突未裁决；静态资源/工件/durable chunks 未列账 |
| 可读 | PASS | — |
| 对齐 | GAP | 三处事实错标；缺一手锚点 |

## 第二轮（问题闭合）

| # | 问题 | 处置 |
|---|---|---|
| 1 | `stream/end(reason: slow_consumer)` 与主规格封闭集合冲突 | MODIFIED「Host 主动终止发 stream/end」，reason 并集加 `slow_consumer`，`code` 对 error 必填、其余可省略 |
| 2 | m15b 依赖未写清 | proposal「依赖」+ tasks 1.9 前置；只消费 `--os-write-deny` 与启动探针 |
| 3 | 拒绝 `0.0.0.0` 与 H1 冲突 | 待裁决 #5（A/B/C），推荐 A 并在起草状态标注 |
| 4 | SSE 429 缺 code | 错误表新增 `TOO_MANY_STREAMS`；场景与 tasks 钉值 |
| 5 | DSH 事实错标 | 改为 DSH 300 MiB、非 loopback 明文只警告、拒绝 `Origin: null`；mini 的收紧标 added/simplified |
| 6 | 缺一手锚点 | 十项表补 public-deployments、connection README、token README、webserver 源码/`api-request-trust.ts` |
| 7 | UAT 缺 hostile Host/缺 Host、`/health` 栅栏、预检 | S4 扩为 8 个子请求 |
| 8 | MODIFIED 丢了 health 体与同源预检 | health 钉 `{protocol:1,sessions}`；补 OPTIONS 场景 |
| 9 | localhost / IPv4-mapped / 绑定字面量端口 | 规格写明；客户端预检与规范化条目录入 |
| 10 | 范围账 | proposal 明列静态资源、工件、路径校验、durable chunks 不在本件 |

## 第二轮新发现（已修）

| 严重度 | 问题 | 处置 |
|---|---|---|
| blocker | 全局 SSE 16 不可达（4 会话 × 4 已 16，第 17 条先撞 `TOO_MANY_SESSIONS`） | 全局上限改为 **8**（3 会话各 3 条即可触发），spec/design/tasks/UAT 同步 |
| blocker | OPTIONS 预检不带 Authorization，与「除 health 外都要 token」冲突 | 鉴权豁免合法预检（`OPTIONS` + `Access-Control-Request-Method`），仍走 Host/Origin 栅栏 |
| major | `stream/end` 的 `code` 语义不清 | `error` 必填，`session_ended` / `slow_consumer` 省略；统一「ephemeral、不落日志」措辞 |
| major | UAT 121 条变更请求会先撞 SESSION_BUSY / TOO_MANY_SESSIONS | 改用 `POST /sessions/{id}/cancel` |
| major | design 启动顺序漏「非 loopback 无 TLS → 退出 2」 | 补第 4 步 |
| minor | trusted-host 归一化弱于 DSH | 要求解析后再序列化一致；拒 zero-padded 端口/percent-encoding/未加括号 IPv6 |
| minor | tasks 1.3 缺绑定字面量/localhost/mapped/缺 Host 400 | 全部补入判据 |
| minor | health 未钉 protocol | 钉 `protocol: 1` |

## DSH 十项（第二轮后）

| # | 结论 |
|---|---|
| 1 | simplified（无 `--public-url`/cookie） |
| 2 | aligned |
| 3 | simplified（loopback 放行 `Origin: null`；缺 Host 400 vs DSH 403） |
| 4 | aligned |
| 5 | simplified（token 在 localStorage） |
| 6 | aligned + added（413/429/慢读者） |
| 7 | simplified（全 flag，无配置行） |
| 8 | simplified + added（1 MiB vs 300 MiB；速率/连接上限无 DSH 对照） |
| 9 | simplified + added（强制 TLS 与 OS 写拒绝无 DSH 对照） |
| 10 | simplified（无逐行赋值点） |

## 第三轮（2026-12-08，全新独立代理）

**总判定**：GAPS。新发现与处置：

| 严重度 | 问题 | 处置 |
|---|---|---|
| blocker | 主规格 `host-stream-sync` 仍写 `reason: error \| session_ended`，归档后与 `host-api` 冲突 | 新增 `specs/host-stream-sync/spec.md` 的 MODIFIED，reason 并集加 `slow_consumer`、`code` 可选 |
| blocker | `--allow-danger-full-access` 可绕过远程门槛（该档位绕过 OS 写拒绝） | 远程可达时拒绝该 flag，退出 2；新增场景与 UAT S8c |
| blocker | 反代形态（loopback + trusted-host）远程可达，却不触发 TLS/写拒绝门槛 | 门槛改为「非 loopback 或 trusted-host 非空」；TLS 仍只对非 loopback 强制 |
| major | 漏了 DSH `remote-connection` 的二维码 ticket / Remote cookie 主机制 | proposal/design 十项表补一手对照与代价（手工分发、不可按设备撤销、无 HttpOnly） |
| major | 「DSH 没有公开速率限制」不准确（配对路由有 1000ms/32 次节流） | 改为「有配对节流，无通用 API 限流」 |
| minor | trusted-host 归一化要求「回原字符串一致」会误拒大写 | 改为「大小写除外」 |
| minor | `/health` 未写 `features` | 钉 `{protocol:1, sessions, features:["delta"]}` |
| minor | UAT 缺鉴权失败 10/min、全局 SSE 8、`::`/mapped 通配、非法 trusted-host、loopback null 正例、双 token 相等、danger 远程绕过 | 全部补入 S2/S4/S5/S7/S8 |

**结论**：第三轮 blocker/major 已修；仍待第四轮或人审确认。

## 第四轮（2026-12-08，全新独立代理）

**总判定**：GAPS。新发现与处置：

| 严重度 | 问题 | 处置 |
|---|---|---|
| blocker | `cli` 的「trusted-host 可重复」场景不给 `--os-write-deny`，与远程门槛冲突 | 场景补 `--os-write-deny`；另加「只给 trusted-host 是启动错误」场景 |
| major | TLS 场景不带写拒绝，退出原因无法归因 | 场景补 `--os-write-deny`；design 启动顺序改为 TLS 检查先于写拒绝门槛 |
| major | design 的 `urlsplit` 归一化兑现不了 spec 的严格拒绝 | 明确拒绝 `%`、zero-padded 端口、未加括号 IPv6、`0x`/八进制；IP 用 `ipaddress` 复核；补 localhost/mapped loopback |
| major | `Origin: null` 例外与 `Sec-Fetch-Site: cross-site` 组合自相矛盾 | 取消 loopback 例外，null 一律 403（待裁决 #6，推荐 A）；UAT 同步 |
| major | 远程 `POST /sessions.workspace` 客户端可控，可把 OS 可写根改成 `/` | 新增「远程会话工作区由启动期 `--workspace` 固定」要求、cli flag、task 1.12、UAT S10 |
| major | `serve` 与 `host` 共享 host 词表会破坏 `serve --host 0.0.0.0` 主规格 | 明确两者各自校验器，`serve` 不变；task 1.1 加判据 |
| minor | DSH 的 pairing 审批与 `maxRequests=32` 措辞不准 | 改为「新设备经 pairing 审批」「请求池上限 32」 |

**结论**：第四轮 blocker/major 已修；第五轮未跑，留给人审或按需再确认。

## 遗留风险（提请人审）

- **反代同机约束**：非 loopback 强制 TLS + loopback 反代 + trusted-host 的组合，要求代理与 host 同机；跨机代理会被「非 loopback 需 TLS」挡住。若人裁接受跨机反代，选待裁决 #2-B。
- **token 在 localStorage**：H1 已定；本件不解决 XSS 可读 token。
- **限流按 peer IP**：不信任 `X-Forwarded-For`，同机反代下等于全局限流；若误伤再单立 change。
- **协议未冻结**：壳消费端仍可能要求协议漂移，本件不冻结。
