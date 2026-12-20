# credentials-provider-d：proposal

> 独立切片 D，自 `change/credentials-provider-b2-split@30108b4` 切出（与 A/B/C 并列，不叠在其上）。落 umbrella `credentials-provider` 的 6.1：keychain 兄弟后端 seam + auto 探测；真实 keychain 存储仍属 F5，本 change 不实现。

## Why

- umbrella 已裁 keychain 只作**可选兄弟后端**：探测不到或调用失败时透明回落受管文件，不影响任何请求。
- seam 与探测先落，后续 F5 才有地方接真实读写；否则 F5 会同时改解析路径、宿主与测试，风险混在一起。
- 本 change 不改变既有三层解析：继承 env（最高）> 受管文件（第二层）> 密钥文件（最低）；keychain 只是第二层里多一个先答的来源。

## What Changes

1. `CredentialBackend` 协议：兄弟后端只实现 `read(name) -> str | None`，只回答「有值 / 没有」。
2. `KeychainBackend`：记录平台可执行文件名；本 change 的 `read` 恒为 `None`（F5 接真实读取）。
3. `detect_keychain()`：macOS 探 `security`、Linux 探 `secret-tool`、其它平台（含 Windows）没有；平台不认识、命令不在 PATH、探测本身抛错都只表示「没有后端」。
4. `Credentials` 增加可选 `keychain` 入参；缺省自动探测。解析时第二层先问兄弟后端，没有值或抛错就回落受管文件；继承 env 与 `build_provider` 每次重新解析的边界不变。
5. 判据（seam ⑤）：探测的平台范围、探测/读取抛错与空值回落、文件仍是默认、三层顺序不变、热更新仍生效。

## 明确不做

- 不实现真实 keychain 读取或写入（F5）；不新增运行时依赖（只用标准库 `shutil.which`）。
- 不改受管文件的形状、写路径、锁、迁移与 `.bak`；不改宿主 HTTP、CLI flag、`build_provider` 签名、`sanitized_environ`。
- 不碰 A/B/C 分支与 `main` / `exp`；不改 umbrella 的 spec delta。
- keychain 不可用、拒绝或超时都不产生错误码、不写日志、不阻塞请求。

## DSH 对齐（沿用 umbrella 的一手结论，2026-12-20 取）

来源：`@deepseek-ai/dsh-credentials-local@0.3.0-rc.4` 的 `README.zh.md` 与 `lib/index.js`（umbrella proposal 已记录）。

- **aligned**：seam 与后端分离（`ctx.credentials` 接缝 / `-local` 文件后端）；配置只存引用、值由后端持有；诊断只带名字与位置，不带值。
- **simplified**：mini 的 seam 只覆盖读路径（`read`），写仍走受管文件；探测只看平台与 `PATH`，不执行钥匙串命令。
- **deferred**：OS keychain 真实后端（DSH README 自己列为延后项）；等 F5 再接读取、写入与拒绝/解锁语义。

## 已知代价

- keychain 可用时本 change 仍然从受管文件取值（`KeychainBackend.read` 恒为 `None`），因此「探测成功」没有行为收益，只是 seam 就位。
- 每次构造 `Credentials` 都做一次 `shutil.which`（新建会话 / 切模型 / 宿主启动）；不缓存跨进程探测结果。
- 兄弟后端的异常被吞掉，排障只能靠平台事实（命令是否在 `PATH`），没有诊断日志——这是「不阻塞、不产生错误码」的直接代价。
