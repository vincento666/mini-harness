# credentials-provider-d：design

## 1. 形状

- `CredentialBackend`（`Protocol`）：`read(name: str) -> str | None`。只表达「这一层有没有值」；没有错误通道，失败即「没有」。
- `KeychainBackend(executable: str)`：`read` 恒返回 `None`。保留可执行文件名供 F5 接真实读取，本 change 不执行它。
- `detect_keychain(*, platform=None, which=shutil.which)`：`darwin → security`、`linux → secret-tool`，其它平台返回 `None`。
- `Credentials(..., keychain: CredentialBackend | None = None)`：`None` 表示自动探测；传入实例表示注入（测试与后续 F5 用）。

受管文件仍是第二层的默认可写后端；seam 只给同一层加一个可选的「先答」来源。

## 2. 机制

| 时点 | 谁 | 做什么 |
| --- | --- | --- |
| 构造 `Credentials` | `Credentials.__init__` | 未注入时调用 `detect_keychain()`；探测抛错按「没有后端」处理 |
| 解析 | `Credentials.resolve` | 继承 env 命中即返回；否则 `_from_keychain(name)`；再没有才读受管文件与 `.env` |
| 读兄弟后端 | `Credentials._from_keychain` | 调用 `backend.read`；抛错或空串一律当作没有，不产生错误码 |
| 写 / 删 | 既有 `put` / `delete` | 不变，只写受管文件；本 change 不给 seam 写通道 |
| 宿主启动 / 新建会话 / 切模型 | `build_provider` 等既有调用点 | 各自新建 `Credentials`，探测与文件读取都重新发生（热更新边界不变） |

## 3. 语义与边界

- 层内顺序：兄弟后端先答，受管文件兜底；兄弟后端的空值与异常都不算「层失败」，继续读文件。
- 层间顺序不变：继承 env 最高（不再探测文件或后端）；受管层之后才是 `.env` / `--api-key-file`。
- 文件坏（权限过宽、YAML 不合法）仍是 `CREDENTIALS_UNAVAILABLE`：除非兄弟后端已经给出非空值，否则照旧失败。
- 诊断：后端异常不进入 `CredentialFailure.detail`，不写 stderr，不产生日志；值也不出现在任何返回值之外。
- `sanitized_environ` 不变：值本来就不进继承 env，keychain 名字不需要额外剔除。
- Windows：`detect_keychain` 恒为 `None`，行为与加本能力之前逐点相同。

## 4. 测试缝

- seam ⑤（`tests/test_credentials.py`）：`detect_keychain` 的平台范围与三种失败（无此平台 / 命令缺失 / 探测抛错）；`KeychainBackend.read` 在 F5 前恒为 `None`；注入后端有值、空值、抛错三种回落；文件默认与三层顺序；`build_provider` 在 keychain 可用时仍每次重新解析。
- 不新增 seam ⑥：本 change 不碰 CLI 参数与宿主 HTTP，黑盒层没有新行为。

## 5. 已知代价

- 探测成功但没有读取实现，热路径多一次 `shutil.which`；收益要等 F5。
- 异常被吞掉，排障只能看平台与 `PATH`；不提供诊断日志或错误码。
- 后续 F5 接真实读取时，需要重新审视「每次 `resolve` 都调用后端」的成本，并补拒绝/解锁/超时的判据。
