# credentials-provider：design

## 1. 插入点（基于 `edba530` 实际代码）

| 位置 | 现状 | 本 change 的改法 |
| --- | --- | --- |
| `src/mini_harness/session/assembly.py:165-231` `build_provider` | 第 200 行只做 `environ.get(api_key_env)` | 改为 `credentials.resolve(api_key_env)`；多收一个 `api_key_file` 入参 |
| `src/mini_harness/session/assembly.py:451-460` | 装配期调用 `build_provider` | 传 `request.api_key_file` |
| `src/mini_harness/session/host.py:559-569` | `select_model` 调 `build_provider` | 传宿主启动期的 `api_key_file` |
| `src/mini_harness/session/host.py:849-858` | `_title_provider` 调 `build_provider` | 同上 |
| `src/mini_harness/cli/host.py:1224-1264` `_bind_provider` | `api_key_env=MINIHNS_PROVIDER_TOKEN`，并把 token 注入 environ 副本 | v2 记录改为 `api_key_env=记录自己的键名`，不再注入；v1 未迁移时保留旧注入口径 |
| `src/mini_harness/cli/provider_store.py:116-168` | `providers.json` 内联 `token`；tmp + `os.replace`，无锁 | `version: 2` 去掉 token；密钥写凭据文件；加跨进程锁 |
| `shell/src/components/ProviderForm.tsx:54, 101-126` | token 在 state，成功后未清 | 成功后清空 token 与 hostToken |
| `src/mini_harness/cli/main.py:179-184` | 只有 `--api-key-env` | 四个入口加 `--api-key-file` |

## 2. 形状

新增模块 `src/mini_harness/credentials.py`，对外三个事实：

- `CREDENTIALS_FILENAME = ".credentials.yaml"`、`DEFAULT_ENV_FILENAME = ".env"`。
- `Credentials`：`resolve(name) -> str | None`、`has(name) -> bool`、`put(name, secret) -> None|Failure`、`delete(name) -> None|Failure`。构造入参是 `environ`、`home: Path`、`api_key_file: str | None`。
- `CredentialFailure`：`code` ∈ `CREDENTIALS_UNAVAILABLE` / `CREDENTIALS_WRITE_FAILED`，`detail` 只含名字、路径与错误码。

键名合法性：`^[A-Za-z_][A-Za-z0-9_]*$`；不合法是 `CREDENTIALS_UNAVAILABLE`（读）或 `CREDENTIALS_WRITE_FAILED`（写）。空串不是合法值：受管文件里读到空值就是加载错误（`CREDENTIALS_UNAVAILABLE`），写入时直接拒绝。

文件形状（对齐 DSH，去掉 `records`）：

```yaml
version: 1
refs:
  DEEPSEEK_API_KEY: "sk-…"
```

- 顶层只认 `version` 与 `refs`；其它顶层键连同它们的缩进内容保留在磁盘上、解析时忽略（DSH 同口径）。`version` 下或文件开头的缩进仍是坏文档。
- `refs` 的值必须是字符串；空串是加载错误，纯空白值写入被拒（`CREDENTIALS_WRITE_FAILED`）。
- 写文件时值用 JSON 转义后加双引号；读文件接受双引号、单引号与裸标量，支持 `#` 注释与空行：裸标量剥行进尾的 ` #` 注释，引号里的 `#` 是值的一部分。
- 解析器只覆盖这些形状；不引入 PyYAML（F6）。解析失败只报 `CREDENTIALS_UNAVAILABLE: <path> at line/column`，不引用行内容——这一行就是密钥。

## 3. 解析顺序与空值

固定顺序，第一个非空胜出：

1. `environ[api_key_env]`（只读，最高）。
2. 受管文件 `refs[api_key_env]`（可写；keychain 可用时它是同一层的后端）。
3. 密钥文件：`api_key_file` 显式路径，否则 `$MINIHNS_HOME/.env`（只读，最低）。

这个顺序与 dsh 一手证据一致（2026-12-20 纠正此前「与 DSH 相反」的误读），所以第 1 层命中时第 2、3 层都不参与。

- 继承 env 的值为空串：视为「没有」，继续查第 2 层。目的是让 `export KEY=` 能主动让位给磁盘，而不是把空串发给端点。
- 受管文件存在但读不出、不是合法文档、POSIX 上 group/other 可读：`CREDENTIALS_UNAVAILABLE`。若第 1 层已经命中，不读文件，也不因文件坏了而失败（env 是最高层）。
- 显式 `--api-key-file` 不存在/不可读/坏格式：`CREDENTIALS_UNAVAILABLE`，**无条件**——即使继承 env 已经命中同名密钥也失败（人裁 2026-12-21：显式参数是启动期校验，不是第 3 层的按需读取）。默认 `$MINIHNS_HOME/.env` 不存在：正常，继续报「没有密钥」。
- 三层都没有：沿用既有 `INVALID_ARGUMENT` 缺密钥结果，detail 点名变量名与三层来源。
- 每次 `build_provider` 重新解析；受管文件按 `mtime_ns + size + ino` 判断是否重读，避免每条请求重解析，写成功后显式失效本进程缓存。`ino` 是原子写（临时文件 + `os.replace`）的换代数：同长度紧邻重写只改 `mtime_ns` 粒度不够（N1）。
- 已建 provider 实例**每次请求**重新解析密钥（F4，人裁 2026-12-21）：解析结果不在实例里缓存；解析不到时该请求不带 `Authorization`，端点回 401，而不是拿旧值冒充新值。

## 4. 并发与原子替换

- **锁**：同目录 `$MINIHNS_HOME/.credentials.lock`，`os.open(..., O_CREAT | O_EXCL | O_WRONLY, 0o600)` 独占创建。拿不到就指数退避重试，默认 5 秒超时；超时是 `CREDENTIALS_WRITE_FAILED`。**绝不移除已存在的锁**——锁龄无法区分「持有者崩了」与「持有者被暂停但还活着」（DSH `dsh-atomic-write` 同一条）。遗留锁由人确认后手工删。
- **原子写**：同目录临时文件（`O_CREAT | O_EXCL`，随机后缀，0600）→ 写完 `os.replace` → 失败清理临时文件。读方不加锁；`os.replace` 保证只看到旧整份或新整份，不会读到半份。
- **读-改-写**在锁内完成；锁只保护写方。同一 ref 的并发写是后写胜出（无修订号，DSH 同限制）。
- 不做 fsync；崩溃可能丢最后一次 rename（与 DSH 的 atomic-write 一致）。凭据在下次启动重读。

## 5. 跨平台

- POSIX：目录 0700、文件 0600 从创建时就带上（不是先写再 chmod）；加载已有文件先 `stat`，`mode & 0o077 != 0` 直接拒绝并提示 `chmod 600`。`os.replace` 在同一文件系统上原子。
- Windows：`chmod` 只影响只读位，**不做 mode 检查**（不伪造）；文件保护依赖 `%MINIHNS_HOME%` 位于用户 profile 下的继承 ACL。`os.replace` 在同卷原子，但目标被其它进程打开时可能 `PermissionError`——按锁超时同样的退避重试，最终失败是 `CREDENTIALS_WRITE_FAILED`。`O_EXCL` 锁在 Windows 可用，语义同 POSIX。
- 不做 `icacls` 加固：跨语言/跨版本输出不可靠，宁可如实说明「Windows 靠 profile ACL」，也不做一半的承诺。

## 6. 宿主 provider 存储迁移

`providers.json` v2：

```
{version: 2, default_id, providers: [{id, mode, preset, provider, base_url, model, proxy, api_key_env}]}
```

- `api_key_env`：预设记录取 `PROVIDER_PRESETS[preset].api_key_env`；自定义记录取 `MINIHNS_PROVIDER_<ID>_API_KEY`（id 非字母数字转 `_`、转大写）。记录里存这个键名，保证跨重启稳定。
- `has_token`：`credentials.has(api_key_env)` 或（未迁移的）旧 `token` 非空。只回答存在性，不读值。
- 保存：带 token 时在同一把锁下 `put`；不带 token 且同 id 已有记录时沿用旧值；预设首次保存仍要求有 token。
- 删除：删记录；仅当没有其它记录引用同一 `api_key_env` 时才 `delete` 凭据（两个 deepseek 记录共享 `DEEPSEEK_API_KEY` 时不能连带删掉）。
- 迁移：宿主启动时（`bind` 之前）读到 `version: 1`，对每条非空 `token` 先 `put` 并读回确认，再把 v1 原样复制成同目录 `providers.json.bak`（`0600`），最后原子写 v2。`.bak` **永久保留**（人裁 2026-12-21，覆盖原 F1 推荐值）：它是唯一的回滚窗口，代价是多一份明文 token 在磁盘上，随「重新录入 key」一起消失。同一 `api_key_env` 出现两个不同 token 时不猜、不迁移。任一步失败则**不碰** v1，本次启动继续用旧 token（`_bind_provider` 的旧注入口径保留），只往 stderr 打一条不含值的告警，下次启动重试。
- `_bind_provider`：v2 记录设 `api_key_env=记录.api_key_env`，不再注入 `MINIHNS_PROVIDER_TOKEN`；v1 未迁移记录维持现状。这样 v2 下继承 env 里不再有宿主注入的副本，受管文件才有机会生效。

## 7. 热更新边界

`build_provider` 的调用点就是热更新点：

| 触发 | 效果 |
| --- | --- |
| 新建会话 / `run` / `chat` / `serve` 装配 | 用当前三层解析结果建实例 |
| `POST /sessions/{id}/model`（含同模型再提交） | `select_model` 重新 `build_provider`，下一条消息用新 key |
| `POST /sessions/{id}/resume` | `_reassemble_session` 重新 `build_provider` |
| 首条消息的标题 provider | `_title_provider` 重新 `build_provider` |

不触发：同一轮内的多次 `generate` 不再重读环境或重建实例，但**密钥每次请求重新解析**（F4）：`OpenAICompatProvider` 拿的是解析函数而不是快照，宿主进程里改受管文件后旧会话的下一条请求就用新值，不需要切模型或重启。解析不到时该请求不带 `Authorization`（端点回 401），区别于「继续用旧 key」。

## 8. 安全

- 值只出现在 `Authorization` 头与内存；不写日志、不进 `session/start` payload、不进 argv、不进 HTTP 响应、不进 URL。
- 错误 detail 只含：变量名、文件路径、错误码、行/列。解析器自己的异常文本可能带源码行，必须丢弃。
- `GET /providers` 仍只有 `has_token`；壳的输入不回读、提交即清、不落 localStorage。
- POSIX 拒绝 group/other 可读的已有文件；写新文件从 0600 开始，避免 chmod 竞态。
- 明确边界：bash 工具与宿主同 UID，能直接读该文件；本 change 不声称对 agent 隔离机密。

## 9. 失败模式

| 情形 | CLI | 宿主 |
| --- | --- | --- |
| 受管文件不存在 | 正常，查下一层 | 正常 |
| 默认 `.env` 不存在 | 正常，报缺密钥（若有需要） | 正常 |
| 显式 `--api-key-file` 不存在/不可读 | 退出 2 `CREDENTIALS_UNAVAILABLE`，不建日志 | 启动前退出 2 |
| 受管文件损坏/不可读/权限过宽 | 退出 2 `CREDENTIALS_UNAVAILABLE`，不建日志、不发请求 | 500 `CREDENTIALS_UNAVAILABLE` |
| 写锁 5 秒超时 / 原子替换失败 | 无写路径 | 500 `CREDENTIALS_WRITE_FAILED`，不留半份 |
| 三层都没有 | 退出 2 `INVALID_ARGUMENT` + 变量名 | 400 `INVALID_ARGUMENT`（创建会话）/ `MODEL_UNAVAILABLE`（切换） |
| 已建会话的 key 被改 | 下一次请求用新值 | 下一次请求用新值（F4） |
| 已建会话的 key 被删 | 该请求不带 `Authorization`（端点 401） | 同左 |
| 自定义 provider 无 token（本地端点） | 占位值 `local`，与加这个能力之前一致 | 同左 |
| keychain 不可用/失败 | 回落文件 | 回落文件 |

## 10. 向后兼容、迁移与回滚

- **没有受管文件时**：三层里第 2 层为空，行为与今天「env → 缺密钥」逐点相同；没有 `.env` 时也不变。
- **旧 `providers.json`**：v1 继续可读；迁移成功才写 v2。迁移前先写凭据并读回确认存在，再原子替换 `providers.json`；替换前把 v1 复制为同目录 `providers.json.bak`（0600）。
- **回滚**：在 `providers.json.bak` 还在时，停宿主、用备份覆盖 `providers.json` 即可回到旧二进制可读的状态；`.credentials.yaml` 留着不影响旧二进制。备份在 v2 首次成功启动后删除；删除后再回滚只能重新录入 key（F1）。
- **旧二进制读新库**：旧二进制不认识凭据文件，只看到没有 token 的 v2 记录，会报缺密钥。这是单向迁移的代价，写进 ADR。

## 11. 测试策略

- **seam ⑤（Provider 接口）**：三层优先级、空串下探、文件 mtime 变化后重读、缺密钥 detail 点名三层、`CREDENTIALS_UNAVAILABLE` 不建日志、密钥值不出现在 `str(exc)` 与日志；用临时 `MINIHNS_HOME`，不碰真实 home。
- **seam ⑥（CLI 黑盒）**：`--api-key-file` 成功/显式缺失/坏格式；默认 `.env`；env 胜出；两个 host 子进程并发保存不丢条目；持锁时第二次写超时；受管文件 0600、目录 0700；POSIX 权限过宽被拒；v1→v2 迁移与失败保留 v1；`GET /providers` 仍九键。
- **壳**：组件测试断言提交成功后密码框为空，错误文案与模型步骤的 detail 里不回显本次输入的值，localStorage / sessionStorage / 正文无值。
- **实现分歧的判据**（评审 §4 的五条）：非 UTF-8 文件走 `CREDENTIALS_UNAVAILABLE`；未知顶层块的缩进内容原样保留；裸标量剥行尾 `#`；`put` 拒绝纯空白；显式 `--api-key-file` 缺失时即使 env 命中仍失败。N1 的缓存换代（同长度紧邻重写、跨进程写）继续由既有三条判据钉住。
- **变异种子**：删 env 分支、删文件分支、删 dotenv 分支、改优先级顺序、删空串下探、删锁、删 0600、删「解析错误不带源码行」、删共享键保护、删 keychain 回落、删「每次请求解析」、删迁移读回确认、删 `.bak`、删冲突检测、删占位兜底、删 resume 的 `api_key_file`；每个变异都要有一条测试变红。

## 12. 分叉（人裁结论，2026-12-21）

- **F1 迁移与回滚**：**已定**——`.bak` 永久保留（多一份明文 token，换一个真实回滚窗口）。
- **F2 自定义 provider 的键名**：推荐宿主派生 `MINIHNS_PROVIDER_<ID>_API_KEY`，壳不暴露；另一选项是在表单里让人填 `api_key_env`（多一个字段）。
- **F3 `.env` 位置**：推荐只读 `$MINIHNS_HOME/.env`；DSH 还读启动目录 `.env`，要不要跟？
- **F4 热更新边界**：**已定**——已建会话也热换 key：每次请求重新解析、不缓存；解析不到就不带 `Authorization`。代价是每条请求多一次 stat + 命中缓存时的取字典。
- **F5 keychain**：**已定**——Linux 走真实 `secret-tool`（值只经 stdin），探测要求 `secret-tool` 在 PATH 且 D-Bus 会话总线可用；读/写失败透明回落受管文件。macOS `security` 无 stdin 通道（写值只能进 argv，违背 §8），保持 `deferred`；Windows 不可用。
- **F6 YAML**：推荐扁平子集、零依赖；另一选项是新增 PyYAML（新运行时依赖，按团队规则要 L3）。
