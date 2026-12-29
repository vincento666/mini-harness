# credentials-provider：proposal

> 基线 `exp/agent-team-0.1.5@edba530`（`edba530b5b6b0c3eacb03fe1c286aec8949b8ded`）。propose 当轮本 change 只落 OpenSpec 文档，不动 `src/`、`tests/`、`shell/`。**实现落点（2026-12-21）**：代码与测试在 `change/credentials-provider-v3`（基座 `change/credentials-provider-impl-v2@002f731`）。**人裁（2026-12-20）已定方向**：照 DSH 的 credentials provider 做受管凭据文件；keychain 只作可选兄弟；解析顺序为继承 env（只读，最高）> 受管文件 > `.env`；`build_provider` 每次调用重新解析。该顺序与 dsh 一手证据一致（2026-12-20 按一手证据纠正此前「与 DSH 相反」的误读）；同名 env 存在时受管文件里的键不生效，代价见 §已知代价。

## 术语

- **受管凭据文件**：`$MINIHNS_HOME/.credentials.yaml`（`MINIHNS_HOME` 未设时 `~/.mini-harness`），宿主唯一可写的密钥存储。
- **继承 env**：进程启动时已有的环境变量，只读，最高优先级。
- **密钥文件**：dotenv 格式的只读回退；`--api-key-file` 显式给出时用它，否则 `$MINIHNS_HOME/.env`。
- **解析**：按 `api_key_env` 名依次查三层，第一个非空值胜出。
- **热更新**：下一次 `build_provider` 调用重新解析；已建实例在每条模型请求时重新解析密钥（F4，人裁 2026-12-21），但不重建实例。

## Why

- **密钥只有一条路，且与壳不是同一套**：`build_provider` 只读 `environ.get(api_key_env)`（`src/mini_harness/session/assembly.py:200`），壳保存的 token 却落在 `~/.config/minihns/providers.json`（`src/mini_harness/cli/provider_store.py:144-168`），再由 `_bind_provider` 临时注入 `MINIHNS_PROVIDER_TOKEN`（`src/mini_harness/cli/host.py:1224-1264`）。两者没有共同的键，也没有受管文件。
- **`.env` 其实没被读**：全仓库只有 `src/mini_harness/cli/host.py:191` 把 `.env` 当工件文本类型；Python 侧没有任何 dotenv 加载器。headless 用户只能靠 shell 预先 source。
- **并发与权限没有保证**：`ProviderStore.write` 是 `tmp + os.replace`，但没有跨进程锁；两个 `minihns host` 同时保存会丢条目。文件权限是 0600，但没有校验已有文件是否被放宽。
- **壳的输入已接近目标但差最后一步**：token 不落 localStorage、`type="password"`、切换时清空（`shell/src/components/ProviderForm.tsx:54, 270-290`），但提交成功后 state 未清，且没有「只写不读」的规格。
- **规格先改口径**：`host-api` 现写死「token 落 `providers.json`」，`cli` 现写死「密钥只从环境变量读」；不改规格就动实现，两轴不一致。

## What Changes

1. **新增 credentials 层**（`src/mini_harness/credentials.py`）：按名解析、写入、删除；三层来源与失败结果都只在这里判。
2. **受管文件形状**：`version: 1` + `refs` 映射，键为 `api_key_env` 名、值为非空字符串；对齐 DSH，另有 `records` 留作后续。用扁平 YAML 子集（双引号标量由 JSON 转义），不新增运行时依赖。
3. **解析顺序**：继承 env > 受管文件 > `.env`/`--api-key-file`；空串等于「没有」，继续向下。文件不存在正常；存在但不可读、损坏或权限过宽是 `CREDENTIALS_UNAVAILABLE`。
4. **`build_provider` 接入**：多一个密钥文件路径入参，每次调用解析；触发点是新建会话、`POST /sessions/{id}/model`、resume 重组、标题 provider，以及已建实例的每条请求。
5. **宿主 provider 存储迁移**：`providers.json` 升 `version: 2`，每条记录带 `api_key_env`、不再带 token；token 写进受管文件。启动时把 v1 的 token 迁过去，失败则保留 v1 并继续用旧 token 服务。
6. **壳**：key 输入提交成功后立即清空（含宿主访问令牌），不落 localStorage、不回显；失败保留输入以便重试。
7. **keychain**：可选兄弟后端（auto）；Linux 接真实 `secret-tool`（值只经 stdin），探测不到或调用失败时透明回落受管文件，不影响任何请求。macOS `security` 无 stdin 通道，保持 deferred（F5）。
8. **CLI/headless**：`run`/`chat`/`serve`/`host` 新增 `--api-key-file <path>`；显式文件不存在或坏格式当场失败，默认 `.env` 不存在是正常。
9. **测试缝**：⑤ Provider 接口判解析与热更新边界；⑥ CLI 黑盒判 flag、迁移、并发与失败；⑤/⑥ 都不碰回合循环。

## 明确不做

- 不做密钥加密、系统密钥环强制、OAuth/grant/refresh；不做 `describe` 的掩码预览（mini 只有 `has_token`）。
- 不做文件 watcher：热更新靠每次请求的 stat + 按需重读，已建会话改 key 后下一条请求即生效。
- 不做项目根 `.env`（只做 `$MINIHNS_HOME/.env` 与 `--api-key-file`），也不做变量展开。
- 不做新的 HTTP 端点、不改 `protocol` 1、不改 `GET /providers` 九键形状。
- 不做把密钥写进环境变量再交给 agent 的路径；不承诺对同 UID 的 bash 工具隔离。
- 不加 `providers.json` 之外的 provider 注册表，也不做密钥轮换/过期/审计视图。

## DSH 对齐（一手，2026-12-20 取）

来源：`@deepseek-ai/dsh-credentials-local@0.3.0-rc.4` 的 `README.zh.md` 与 `lib/index.js`（`npm pack` 取得），以及 `@deepseek-ai/dsh-atomic-write@latest` 的 `README.zh.md`。

- **aligned**：`$DSH_HOME/.credentials.yaml`；`version: 1` + `refs`（键就是环境变量名）；POSIX 0600 且拒绝 group/other 可读，Windows 跳过 mode 检查；同目录临时文件 + 原子替换；跨进程写锁；空值等于不存在（写入空串被拒）；诊断只带错误码与位置，绝不引用值；未知顶层键保留但不解析；同 UID 的工具进程能读该文件。
- **aligned**：优先级同 DSH 的一手实现——继承 env（只读）最高 > 受管文件 > `.env`（2026-12-20 按一手证据纠正此前误读，原稿曾写成「与 DSH 相反」）。代价在 mini 与 DSH 同形：在环境里 export 了同名变量时，壳里保存的新 key 不生效，必须 unset 或重启。记 ADR。
- **simplified**：不做 watcher/热重载，改为每次 `build_provider` 检查 mtime/size 后按需重读；不做注释保形的行级补丁（整份重渲染）；不做 `records`/`grant`/`describe`/掩码预览；只读 `$MINIHNS_HOME/.env`，不读项目根 `.env`；YAML 只支持本文件需要的扁平子集。
- **deferred**：macOS `security` 后端（无 stdin 通道，写值会进 argv）；`records` 与 OAuth grant。

## 已知代价与人裁记录

- **同名 env 压过受管文件（人裁 2026-12-20，同日按 dsh 一手证据纠正此前顺序误读）**：继承 env 最高，好处是 CI/容器注入的密钥始终压过磁盘；代价是壳保存后若环境同名变量仍在，用户会看到「保存了却不生效」。错误信息必须点名是 env 赢了。
- **迁移是单向的**：迁移完成后旧二进制读不到 token；回滚窗口与 `providers.json.bak` 的生命周期见 design §10 / F1。
- **文件不是 agent 边界**：bash 工具同 UID 可读；本 change 只保证不打印、不落日志、不回显。
- **已裁（2026-12-21）**：F1 `.bak` 永久保留；F4 运行中会话每次请求重解析；F5 Linux 真实 keychain。**待人裁**：F2 自定义 provider 的键名、F6 YAML 子集 vs 新增 PyYAML。
