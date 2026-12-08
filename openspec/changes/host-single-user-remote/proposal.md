# host-single-user-remote：单用户远程的最小安全基线

## Why

2026-12-07 人裁把壳 v1 定为**单用户远程**（一个 owner、多设备/标签页），多用户无限期后置。`docs/roadmap.md` 的 P1 欠债表把 `host-single-user-remote` 列为「非 loopback 暴露前」的必须件；`docs/CURRENT.md` 的 C 账与 PRD D1 记着现状：单 token 无轮换、无 TLS 终止约定、Origin/CORS 只够 loopback、没有请求体/连接/速率上限、非 loopback 明文可被直接启动。

本 change 只补**宿主服务的传输与信任边界**；它不引入账号、会话归属或每用户隔离，也不改内核、日志与工具。

## What Changes

- **绑定收紧**：`--host` 只接受 loopback 或**具体的本机接口地址字面量**；通配地址（`0.0.0.0`、`::`）SHALL 在启动期拒绝。非 loopback 绑定 MUST 同时给出 TLS 证书与私钥，否则退出 2、不建日志；没有「明文 + 警告」的回退。
- **TLS 在监听器上终止**：`--tls-cert` / `--tls-key`（必须成对）在 bind 之前读一次；文件缺失、空、PEM 非法或不配对 SHALL 让启动失败，**绝不回退到 HTTP**。反代部署允许监听器保持 loopback 明文，由代理终止 TLS。
- **Host / Origin 信任栅栏**：新增可重复的 `--trusted-host <authority>`（`host` 或 `host:port`，无端口接受任意端口）。每个请求：`Host` 必须是 loopback、监听器绑定地址字面量或某个 trusted-host；带 `Origin` 时其 authority MUST 与 `Host` 相同（按 Origin 的 scheme 归一化默认端口）；`Sec-Fetch-Site: cross-site` 拒绝。`Origin: null` 只在纯 loopback（无 trusted-host）时放行。CORS 只回显同一个允许来源，MUST NOT 使用通配。
- **token 轮换**：保留 `MINIHNS_HOST_TOKEN` 为当前 token，新增可选 `MINIHNS_HOST_TOKEN_PREVIOUS`；两者都至少 32 字符，启动期同时接受，相等则配置错误。轮换流程是「新 current + 旧 previous 重启 → 客户端换 token → 去掉 previous 再重启」。token 仍只走 `Authorization`，不进 URL、日志、错误 detail 或 `session/start`。
- **资源上限**：请求体上限（默认 1 MiB，`413`）、SSE 连接上限（全局 8 / 每会话 4，`429 TOO_MANY_STREAMS`）、慢读者队列上限（1024 条，超过断开并写 ephemeral `stream/end(reason: slow_consumer)`，不反压日志追加）、按客户端 IP 的速率限制（变更类 120 次/分、鉴权失败 10 次/分，`429` + `Retry-After`）。
- **远程门槛**：非 loopback 绑定**或给出 `--trusted-host`**（反代可达）SHALL 要求 `--os-write-deny` 生效且写拒绝后端探针可用（`m15b-write-deny` 提供）；否则启动退出 2。同一条件下 `--allow-danger-full-access` 也被拒绝，因为该档位会绕过 OS 写拒绝。这是 PRD C 账的硬门槛。
- **远程工作区固定**：远程可达时用 `--workspace`（默认启动目录）固定唯一工作区根，`POST /sessions` 的 `workspace` 必须与它相同，否则 400；避免客户端把 OS 可写根改成 `/`。loopback-only 保持 H1 的每会话 workspace 行为。
- **可观测**：启动行打印 `http(s)://host:port`，不打印 token；`/health` 只报协议与能力，不含密钥。

**明确不做**：浏览器 session cookie 交换（H1 已定 header + `fetch` 流）、一次性 ticket、`EventSource` query token、mTLS、IP 白名单、`--public-url` 与挂载前缀、账号/会话归属/每用户隔离/配额、WebSocket mux、`serve` 的远程化。**也不在本件**：静态资源、工件只读端点、路径校验（壳 A 账/PRD C 账的其他条目）与 durable chunks（P3）；它们各自另立 change。

**DSH 对照**（一手资料，commit `841f76d3c51966375ebed9b25512ebce4ac02079`）：DSH 在监听器上支持 `--tls-cert` / `--tls-key`（读一次、失败不回退 HTTP），用 `--trusted-host` 维护 authority 栅栏（loopback、绑定地址、trustedHosts），要求 `Origin` 同 authority 并拒绝 `sec-fetch-site: cross-site`，且**不采信转发头与 Origin 建立身份**；认证有两层：启动 token 换签名 cookie，以及 `packages/client/remote-connection` 的二维码一次性 ticket（默认 120s、新设备经 pairing 审批）与 HttpOnly/SameSite=Strict 的 Remote cookie。DSH 对非 loopback 明文只警告、不拒绝；mini 收紧为拒绝（added）。DSH 的请求体上限是 `maxRequestBodyBytes`，默认 300 MiB；mini 因为还没有上传面，收紧到 1 MiB（simplified）。DSH 的配对路由有 `requestIntervalMs=1000ms` 与 `maxRequests=32` 的请求池，但没有通用 API 限流；mini 的 120/10 每分钟是 added。DSH 不接受 `Origin: null`；mini 也一律拒绝（H1 的 loopback 例外取消，simplified）。

mini 保留「监听器 TLS + trusted-host + Origin 同 authority + 不信任转发头」这条骨架，但认证坚持 H1 的 **header-only Bearer**（不做 cookie 交换、不做 ticket），因此 CSRF 不靠 cookie 的 SameSite 兜底，而靠「浏览器不能自动附带 Authorization」这一结构事实；Origin 检查的职责收窄为 DNS rebinding 与受 XSS 指使的请求。代价是多设备只能手工分发 token、不能按设备撤销，也没有 HttpOnly 保护（ADR 记录）。

**依赖**：本 change **必须在 `m15b-write-deny` 合入之后 apply**——非 loopback 门槛复用后者的 `--os-write-deny` 与启动探针。两者是两个独立 change；本件只消费该 flag 契约，不改写拒绝实现。

## Impact

- 代码：`cli/host.py`（args 校验、TLS context、信任栅栏、限额、轮换 token、远程工作区）、`cli/main.py`（flag 表）、`session/host.py`（订阅队列上限与断开）；`serve` 保留自己的 host 校验，不改词表。
- 规格：`host-api` MODIFIED（鉴权、来源与绑定、资源上限、错误信封）+ ADDED（TLS、trusted-host、轮换、慢读者）；`cli` ADDED（host 的新 flag）。
- 测试：seam ⑥（CLI 黑盒起真实 host）；TLS 握手走真实端点/UAT，CI 只测证书材料校验与 HTTP 面。
- 文档：`docs/adr/` 新增 ADR（TLS/反代与 header-only 的取舍）；`docs/CURRENT.md`、`docs/roadmap.md` 的 P1 账在归档时更新。

## Non-goals

不改内核、日志、工具与围栏；不做多用户；不做 cookie/ticket；不做请求内容检查；不做 `X-Forwarded-For` 信任；不做 `serve`；不冻结协议。

## 待裁决

1. **token 轮换形状**（推荐 B）：
   - **A**：只支持「重启换 `MINIHNS_HOST_TOKEN`」，无重叠窗口。代价：换 token 时所有客户端同时失效。
   - **B**：`MINIHNS_HOST_TOKEN` + `MINIHNS_HOST_TOKEN_PREVIOUS` 双 token，重启生效；轮换完再去掉 previous。代价：多一个环境变量与启动校验。
   - **C**：`--token-file` + SIGHUP 热重载。代价：文件监听/信号/重载语义，且与「密钥只走环境变量」的既有纪律冲突。
2. **非 loopback 的 TLS 要求**（推荐 A）：
   - **A**：非 loopback 必须内置 TLS；反代部署保持 loopback 明文 + `--trusted-host`。代价：反代必须与 host 同机（或经 loopback 隧道）。
   - **B**：允许 `--allow-plaintext-remote` 显式豁免，把 TLS 完全交给反代。代价：多一个可误开的危险开关。
3. **速率限制默认值**（推荐 A）：A = 变更 120/min、失败鉴权 10/min、SSE 16/4、体量 1 MiB；B = 更宽松（600/60、64/8、8 MiB）。代价：A 可能误伤多标签页高频操作，B 的安全边际更小。
4. **慢读者处置**（推荐 A）：A = 队列超 1024 断开并写 `stream/end(reason: slow_consumer)`；B = 无限队列（现状风险）。代价：A 会让慢客户端丢连接，但保护服务端内存。
5. **通配地址 `0.0.0.0` 的处置**（推荐 A）：
   - **A**：启动期拒绝通配地址，只接受具体接口字面量（DSH 同构）。代价：H1 的「`0.0.0.0` 仍要 token」被收紧，现有用它做局域网的脚本要改成具体 IP。
   - **B**：保留 `0.0.0.0`，仍要求 token + TLS。代价：安全边界更难解释（通配会把服务暴露到所有接口），且与 DSH 不一致。
   - **C**：保留 `0.0.0.0` 但要求额外危险开关。代价：多一个可误开的开关。
6. **`Origin: null` 的处置**（推荐 A）：
   - **A**：一律 403，取消 H1 的 loopback 例外（与 DSH 一致；`file://` 桌面壳将来必须带真实 Origin）。代价：H1 的 Electron 例外失效，桌面壳要多做一步。
   - **B**：保留 loopback 例外，并要求此时忽略 `Sec-Fetch-Site: cross-site`。代价：DNS rebinding 防线出现一个本机例外。

**起草状态**：specs / design / tasks 按推荐项（B、A、A、A、A、A）起草；人裁改选时整份 delta 重写。依赖 `m15b-write-deny` 先合入；UAT 是安全面，按 ADR-0050 先问人「代跑还是人跑」。
