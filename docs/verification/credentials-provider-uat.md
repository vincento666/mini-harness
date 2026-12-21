# credentials-provider UAT 观察表（独立执行）

执行者与判决者都**不是**实现者；执行后逐行填「实测」「判决」。判决只有 PASS / FAIL / BLOCKED。
本表未填完，`credentials-provider` 不得归档、不得合入 `main`。

**被测提交**：`change/credentials-provider-v3` → `1f09fa8fb6e5a4f1e803653194b107a42e8e2e34`
（基座 `002f7311bb91c96b0b3e22b2a2afd0bbda51ac60`，区间 7 个提交，28 文件 +1161/−122）
**执行环境**：Linux x86_64 · Python 3.13.5（`uv sync --frozen`）· 默认无 D-Bus 会话总线 · 出口须显式
`--proxy http://127.0.0.1:18080`（环境里的 `HTTP_PROXY`/`HTTPS_PROXY` 按设计对 harness 无效）·
真实浏览器 Chromium（Playwright，`minihns web` + `host` 同源 `/api`）
**执行方式**：黑盒。CLI 跑真实命令、`minihns host` 跑真实 HTTP、假端点只用于逐字记 `Authorization`
头（不是 mock 桩，是录制型第三方端点）、真实 DeepSeek / OpenRouter 各跑过一轮、真实浏览器点过表单。
**未改产品代码**；临时测例与驱动脚本跑完即删或放在证据目录，`git status` 收尾为空。

**证据目录**：`docs/verification/credentials-provider-uat-evidence/`（原始输出 + 驱动脚本 + 截图）

---

## 一、结论（三态）

| 态 | 内容 |
|---|---|
| **PASS** | U1–U7 全部通过；扩展场次 S1–S7 全部通过（解析三规则、bash env 清洗、迁移与 `.bak`、壳侧只写不读、keychain 真实读写与回落、F4 热换 key、四条回归） |
| **ISSUES** | 无（未发现缺陷，未开问题单） |
| **BLOCKED / 未验证** | ① macOS 钥匙串（`security` 后端）：本机无 darwin，按任务约定**记为未验证**；② 本节末尾三条**预先存在**的行为观察，均不在本次 diff 里，仅上报，不判 FAIL |

**总裁决：PASS**（含两项声明未验证：macOS keychain；以及实现者未覆盖的 4 处场景由本轮补齐）

无法验证项与残余风险见 §五；门禁旁证见 §六。

---

## 二、骨架场次（U1–U7，逐行填）

| # | 场次 | 实测（命令 / 输出摘要） | 判决 | 证据 |
|---|---|---|---|---|
| U1 | `run --provider deepseek --api-key-file` 一轮 | 真实 DeepSeek 端点，env 里 `DEEPSEEK_API_KEY` 已 unset、只给文件：退出码 0；`session/start` = `{"provider":"deepseek","base_url":"https://api.deepseek.com","model":"deepseek-chat","api_key_env":"DEEPSEEK_API_KEY","api_key_file":"/tmp/uat-u1-…/deepseek.env"}`；`turn/end`=`MODEL_COMPLETED`，正文 `pong`；stdout/stderr 中密钥值命中 **0** 次 | PASS | `08-real-deepseek-keyfile.jsonl` |
| U2 | `run --api-key-file /nonexistent` 且 env 里有 `DEEPSEEK_API_KEY` | 退出码 2；stderr `CREDENTIALS_UNAVAILABLE: 密钥文件 /nonexistent-uat-keys 不存在`；`$MINIHNS_HOME` 下**没有** `sessions` 目录（没有新建会话日志） | PASS | `07-regressions.txt` [R4] |
| U3 | 空 token 本地 provider 建会话并发一条 | `POST /providers`（custom、无 token）→ 201 `has_token:false`；`POST /sessions` → 201；实际请求头 `authorization: Bearer local` | PASS | `07-regressions.txt` [R1] |
| U4 | 建会话后改写 `.credentials.yaml` 该键，不切模型再发一条 | 同一 `session_id`：第 1 条 → `Bearer sk-uat-KEY1-aaaaaaaa`；原地同长度改写（81→81 字节）后第 2 条 → `Bearer sk-uat-KEY2-bbbbbbbb`；删掉该键后第 3 条 → `authorization: null` | PASS | `06-f4-hot-swap.txt` |
| U5 | 含 token 的 v1 `providers.json` 放进配置目录后启动 `host` | 启动后 `providers.json` 变 `version:2` 且记录里无 `token`；`providers.json.bak` 存在、`0o600`、含原 token；`.credentials.yaml` 存在、`0o600`；`GET /providers` `has_token:true`；会话请求仍带原 token | PASS | `04-migration.txt` [M1] |
| U6 | `--api-key-file` 建会话 → 关 host → 不带 flag 重启 → resume | resume 200 `{"status":"idle","turns":1}`；resume 后消息头 `Bearer sk-file-KEY-123456`（与首轮一致，来自文件而非回落 `.env`） | PASS | `07-regressions.txt` [R3] |
| U7 | 壳里给 provider 填 token 并保存 | **真实浏览器**（`host` + `web` + 打包后的壳）：保存成功后 `provider-token` 输入框消失（页面上任何 input 都不含该值）；`localStorage` 仅 `minihns.web.token` / `shell:settings:1`，全文 273 字节、**不含**密钥；DOM 全文不含密钥；服务端落 `.credentials.yaml`（`0600`）。失败面（预置凭据文件 `0644`）：错误行为 `受管凭据文件 … 的权限是 644：请运行 chmod 600 …`、**不含**输入值；输入框保留原值 | PASS | 截图 `12-browser-success-*.png`、`13-browser-failure-after.png`；组件级另有独立测例 3/3 |

> U7 说明：壳的成功路径在本环境会停在“模型列表拉取失败：ConnectTimeout → 已列出常用模型”，那是一次
> 直连 `api.deepseek.com` 的 `/models`（harness 按设计忽略环境代理），与凭据写入无关；失败原因行的遮蔽
> 另由合成 detail 在独立测例里验证（`***` 替换、不含原值）。

---

## 三、扩展场次（本轮追加，覆盖任务点 1–7）

### S1 解析三条规则与未知键保留 —— PASS

| 观察点 | 实测 |
|---|---|
| 未知顶层块 + 缩进内容保留，且 `refs` 仍可解析 | `refs` 后有 `keychain:` + 两行缩进；`resolve("DEEPSEEK_API_KEY")` → `'sk-live'`；`put` 回写后磁盘上 `keychain:`/`backend: secret-tool`/`priority: 1` **逐字保留**（`refs` 被规范化为带引号） |
| 裸标量剥行尾 `#` | `DEEPSEEK_API_KEY: sk-live # rotated` → `'sk-live'`；`"ab#cd"` → `'ab#cd'`；`ab#cd`（无空白分隔）→ `'ab#cd'`；`'x # y'` → `'x # y'` |
| 纯空白拒绝 | `put(NAME, "   ")` → `CREDENTIALS_WRITE_FAILED: 凭据 WHITESPACE_KEY 的值不能为空`；已有文件**未改写**（内容逐字相同）；空目录下**文件未创建**、目录无残留临时文件 |
| 新文件权限 | 文件 `0o600`、目录 `0o700` |

### S2 bash 子进程环境清洗 —— PASS

两层证据：

1. **seam 直测**（真实 `PosixCommandRunner.run("env")`，宿主 env 里同时有预设名、受管文件键、自定义名、对照名）：
   `secret_env_names` 命中 `['DEEPSEEK_API_KEY','MANAGED_ONLY_KEY','OPENROUTER_API_KEY']`；
   子进程 env 里这些名字**一行都不剩**，`CONTROL_VISIBLE=control-ok` 原样传下去。
2. **真实端点端到端**（OpenRouter，`--api-key-env CUSTOM_UAT_KEY`，模型自己调用 `bash`）：
   `tool/result` = `退出码 0\n0` —— 即 `env | grep -c -E 'CUSTOM_UAT_KEY|OPENROUTER_API_KEY'` 计数为 0；
   `session/start.api_key_env` 是 `CUSTOM_UAT_KEY`（变量名，不是值）。

覆盖三种名字来源：预设默认名（`DEEPSEEK_API_KEY`/`OPENROUTER_API_KEY`）、受管文件键（`MANAGED_ONLY_KEY`，
宿主 env 里也有同名变量，证明剔除由受管键名单驱动而非只比对预设）、本次 `--api-key-env`（`CUSTOM_RUN_KEY` /
`CUSTOM_UAT_KEY`）。**不是**整体换环境：对照变量与 `PATH` 等照常传递。

### S3 迁移与 `.bak` —— PASS

| 面 | 实测 |
|---|---|
| 正常迁移（M1） | v1 单条 custom 记录、token `sk-v1-legacy-token` → 启动后 `providers.json` 为 `version:2` 且无 `token`；`.bak` `0o600`（内容为 v1 原文）；`.credentials.yaml` `0o600` 且含该键；`has_token:true`；会话请求带 `Bearer sk-v1-legacy-token`（**读回确认**的间接证据：`has_token` 与请求均来自受管文件） |
| 同键不同 token 不迁移（M2） | 两条 preset 记录共用 `DEEPSEEK_API_KEY` 但 token 不同 → stderr `CREDENTIALS_WRITE_FAILED: 凭据迁移未完成，本次启动继续用旧记录（旧记录共用 DEEPSEEK_API_KEY 但 token 不同：不自动迁移）`；`providers.json` **逐字未变**；无 `.bak`；无 `.credentials.yaml`；会话仍走旧内联 token（`Bearer sk-token-A`） |
| 失败不碰 v1（M3） | 预置 `.credentials.yaml` `0644` → stderr `CREDENTIALS_UNAVAILABLE: … 的权限是 644：请运行 chmod 600 …`；`providers.json` 逐字未变；无 `.bak`；凭据文件仍 `0644` 且内容未变；会话仍可用（`Bearer sk-v1-untouched-token`） |

### S4 壳侧只写不读 / 失败保留 / 无回显 —— PASS

| 面 | 实测 |
|---|---|
| 只写不读 | `ProviderForm` 无任何读取 token 的接口；已存 token（`has_token:true`）时输入框初始为空；保存成功后 `setToken("")`/`setHostToken("")` 且进入模型步骤后输入框已不存在 |
| 存储面 | `localStorage` 只有 `minihns.web.token` 与 `shell:settings:1`（273 字节），`JSON.stringify(localStorage)` 不含密钥、`sessionStorage` 不含 |
| 失败保留 | 保存失败时输入框保留原值（真实浏览器：`value: "sk-uat-browser-secret-4242"`） |
| 无回显 | 真实后端失败文案只含路径与错误码；合成“宿主回显了值”的 detail 被渲染为 `***`（独立测例：`provider-error` 含 `***`、不含原值；模型列表 detail 同样遮蔽） |
| 独立测例 | 自写 3 条（只写不读 / 成功清空且不重放 token / 失败保留且不回显）3/3 通过；实现者自带 `StartDialog.test.tsx` 16/16 通过（仅作基线参考，不作判据） |

### S5 keychain（Linux 真实读写 / 回落 / macOS 未验证） —— PASS（macOS 除外）

| 面 | 实测 |
|---|---|
| 真实读写 | `dbus-run-session` + `gnome-keyring-daemon --unlock` 起真实 Secret Service：`detect_keychain()` → `SecretToolKeychain`；`put` 后 `secret-tool lookup` 真实读到 `sk-real-via-put`；`delete` 后 `lookup` 退出码 1、stdout 空 |
| 优先级 | 文件与钥匙串值不同（`sk-from-file-not-keychain` vs `sk-real-via-put`）→ `resolve` 返回**钥匙串**的值 |
| 值不进 argv | 三次真实调用 argv 只有 `secret-tool store --label minihns service minihns name <NAME>` / `lookup …` / `clear …`，任一 argv 含值 = False（值走 stdin） |
| 无 D-Bus 回落 | 默认环境（`DBUS_SESSION_BUS_ADDRESS` 未设、`$XDG_RUNTIME_DIR/bus` 不存在）：`_session_bus_available()` False、`detect_keychain()` **None** → 解析/写入全走受管文件；直接调 `secret-tool lookup` 会挂到超时（rc=124），说明这道预检确实挡住了“每条请求等两秒” |
| rc=127 回落 | 注入 `runner → (127,"","")`：`resolve` 回落文件值；该实例内后端被关掉（`_keychain is None`）；`put` 仍成功写文件，装配不失败 |
| 非零但非 127 | `runner → (1,"","not found")`：`resolve` 回落文件，后端**保留**（未关闭） |
| macOS | 无 darwin 主机，`sys.platform` 分支与本机无关 → **未验证**（代码层面 `security` 后端按 design §8/§12 标 `deferred`） |

### S6 F4 换 key 后下一条请求即生效 —— PASS

同一会话、不重启、不切模型：

```
第 1 条 → {"authorization": "Bearer sk-uat-KEY1-aaaaaaaa", "model": "uat-model", "stream": true}
改写（同键、同长度 81→81、原地写）后
第 2 条 → {"authorization": "Bearer sk-uat-KEY2-bbbbbbbb", …}
删掉该键后
第 3 条 → {"authorization": null, …}
```

“旧会话不缓存旧 key”成立（第 2 条即新值）；解析不到时不带 `Authorization`（不拿旧值冒充新值）。
host 的 stdout/stderr 里两个密钥值均未出现。

### S7 四条回归 —— PASS

| 面 | 实测 |
|---|---|
| 空 token `Bearer local` | 见 U3 |
| 预设缺密钥 → 400 | 预置 preset 记录且三层都没有 `DEEPSEEK_API_KEY` → `POST /sessions` **400** `{"code":"INVALID_ARGUMENT","detail":"环境变量 DEEPSEEK_API_KEY 未设置或为空：--provider deepseek 需要密钥（已查继承环境、受管凭据文件 …/.credentials.yaml、密钥文件 …/.env）"}`；**没有**建 `sessions` 目录；不拿占位值换 401 |
| resume 恢复 `--api-key-file` | 见 U6（`session/start` 记录 `api_key_file` 路径而不是值；重启不带 flag 仍用文件里的 key） |
| 显式文件缺失无条件失败 | `run`：exit 2 + `CREDENTIALS_UNAVAILABLE` + 无会话日志；`host`：exit 2、同一错误码、**端口未监听**、home 下零文件（失败在 bind 之前） |

---

## 四、原始输出（摘录，完整见证据目录）

S1 解析与未知键保留：

```text
[P1] 未知顶层块 + refs 可用密钥 → 'sk-live'
[P1] 其它 refs → {'QUOTED_HASH': 'ab#cd', 'BARE_HASH': 'ab#cd', 'SINGLE_QUOTED': 'x # y'}
[P1] put 返回 → None
[P1] put 后磁盘全文 ↓
version: 1
refs:
  BARE_HASH: "ab#cd"
  DEEPSEEK_API_KEY: "sk-live"
  OPENROUTER_API_KEY: "sk-or-new"
  QUOTED_HASH: "ab#cd"
  SINGLE_QUOTED: "x # y"
keychain:
  backend: secret-tool
  priority: 1
[P1] 权限 → 0o600 目录 0o700
[P3] put('   ') → CredentialFailure(code='CREDENTIALS_WRITE_FAILED', detail='凭据 WHITESPACE_KEY 的值不能为空')
[P3] 文件未改写 → True
[P3] 空目录 put('   ') → CredentialFailure(...) | 文件存在: False
[P3] 目录里残留 → []
```

S2 seam 直测：

```text
[S2b] 宿主 env 里存在： {'DEEPSEEK_API_KEY': True, 'OPENROUTER_API_KEY': True, 'CUSTOM_RUN_KEY': True, 'MANAGED_ONLY_KEY': True, 'CONTROL_VISIBLE': True}
[S2b] secret_env_names 命中的名字： ['DEEPSEEK_API_KEY', 'MANAGED_ONLY_KEY', 'OPENROUTER_API_KEY']
[S2b] 子进程 env 同名行： ['CONTROL_VISIBLE=control-ok']
```

S2 真实端点（OpenRouter，`--api-key-env CUSTOM_UAT_KEY`）：

```text
session/start → {'provider': 'openrouter', 'base_url': 'https://openrouter.ai/api/v1', 'model': 'qwen/qwen4-35b-a3b', 'api_key_env': 'CUSTOM_UAT_KEY', 'api_key_file': None}
tool/call   → {"name": "bash", "arguments": {"command": "env | grep -c -E 'CUSTOM_UAT_KEY|OPENROUTER_API_KEY' || true"}}
tool/result → {"outcome": "OK", "content": "退出码 0\n0\n"}
turn/end    → {"stop_reason": "MODEL_COMPLETED", "steps": 2, "tool_calls": 1}
```

S3 迁移：

```text
[M1] GET /providers → 200 {"providers": [{"id": "legacy001", …, "has_token": true, "default": true}], "default_provider_id": "legacy001"}
[M1] 消息（迁移后是否仍用旧 token）→ 202 {"path": "/v1/chat/completions", "authorization": "Bearer sk-v1-legacy-token", "model": "uat-model", "stream": true}
[M1][后] providers.json.bak 存在 → True | 权限 → 0o600
[M1][后] .credentials.yaml 存在 → True | 权限 → 0o600
[M2] host stderr 里与迁移相关的行 → ['CREDENTIALS_WRITE_FAILED: 凭据迁移未完成，本次启动继续用旧记录（旧记录共用 DEEPSEEK_API_KEY 但 token 不同：不自动迁移）']
[M2] providers.json 未被改写 → True
[M3] host stderr 里与迁移相关的行 → ['CREDENTIALS_UNAVAILABLE: 凭据迁移未完成，本次启动继续用旧记录（受管凭据文件 …/.credentials.yaml 的权限是 644：请运行 chmod 600 …）']
[M3] providers.json 未被改写 → True | .bak 存在 → False | .credentials.yaml 权限仍 → 0o644，内容未变
```

S5 keychain：

```text
[S5] DBUS_SESSION_BUS_ADDRESS → unix:path=/tmp/dbus-otaBWNxAUZ,guid=…
[S5] detect_keychain() → SecretToolKeychain(name='keychain/secret-tool', service='minihns', runner=<function _run_command …>)
[S5] put → None
[S5] secret-tool 里真实读回 → sk-real-via-put
[S5] 文件与钥匙串值不同时 resolve → sk-real-via-put
[S5] 删除后 secret-tool lookup rc → 1 | stdout → ''
[S5] 实际调用过的 argv（值不应出现）→ ('secret-tool', 'store', '--label', 'minihns', 'service', 'minihns', 'name', 'UAT_REAL_KEY') …
[S5] 任一 argv 含密钥值 → False
[S5] rc=127 时 resolve → sk-from-managed-file | 后端被关掉 → True
[S5] 未找到（rc=1）时 resolve → sk-from-managed-file | 后端仍可用 → True
```

S6 F4 与 S7 回归：

```text
[S6] .credentials.yaml ↓
version: 1
refs:
  MINIHNS_PROVIDER_5A414AD16F86_API_KEY: "sk-uat-KEY1-aaaaaaaa"
[S6] 第 1 条消息 → 202 {"authorization": "Bearer sk-uat-KEY1-aaaaaaaa", …}
[S6] 改写前/后长度一致 → True 81 81
[S6] 第 2 条消息（同一会话，改 key 后）→ 202 {"authorization": "Bearer sk-uat-KEY2-bbbbbbbb", …}
[S6] 第 3 条消息（删掉 key）→ 202 {"authorization": null, …}
[S6] 密钥值是否出现在 host stdout/stderr： False

[R1] 建 provider（无 token）→ 201 …"has_token": false…
[R1] 消息 → 202 {"authorization": "Bearer local", …}
[R2] 建会话 → 400 {"error": {"code": "INVALID_ARGUMENT", "detail": "环境变量 DEEPSEEK_API_KEY 未设置或为空：…"}}
[R2] 是否建了会话日志 → 无 sessions 目录
[R3] 第 1 条消息 → 202 {"authorization": "Bearer sk-file-KEY-123456", …}
[R3] resume → 200 {"status": "idle", "turns": 1, …}
[R3] resume 后消息 → 202 {"authorization": "Bearer sk-file-KEY-123456", …}
[R4] run exit → 2 | stderr → CREDENTIALS_UNAVAILABLE: 密钥文件 /nonexistent-uat-keys 不存在 | 无 sessions 目录
[R4b] host exit → 2 | stderr → CREDENTIALS_UNAVAILABLE: … | 端口未监听 | home 下无文件
```

S4 真实浏览器（`host`+`web`+打包壳，Playwright）：

```text
[B] 保存前 localStorage keys: []
[B] 保存后输入框: [{"testid":"composer-file-input","type":"file","value":""}]      # provider-token 已不存在
[B] localStorage keys: ["minihns.web.token","shell:settings:1"]
[B] localStorage 含密钥: false        | localStorage 全文长度: 273
[B] DOM 含密钥: false                 | 到模型步骤: true
[B] 模型 detail: "模型列表拉取失败：ConnectTimeout"
服务端：-rw------- .credentials.yaml  refs: DEEPSEEK_API_KEY: "sk-uat-browser-secret-4242"

失败面（预置 .credentials.yaml 0644）：
[B] 错误行: "受管凭据文件 /tmp/uat-br4-FTLJ/.credentials.yaml 的权限是 644：请运行 chmod 600 …"
[B] 输入框: [{"testid":"provider-token","type":"password","value":"sk-uat-browser-secret-4242"}]   # 失败保留
[B] localStorage 含密钥: false
```

---

## 五、未验证与残余风险

1. **macOS 钥匙串**：本机无 darwin，`security` CLI 的读写与 `detect_keychain()` 的 darwin 分支**未验证**
   （实现按其自身注释与 design §8 标 `deferred`）。若发布门禁要求 macOS 真实读写，需要补一台 darwin 机器。
2. **D-Bus 存在但 Secret Service 未实现**：本轮只覆盖“有真实 gnome-keyring（成功）”与“无总线（不探测）”
   两端，未覆盖“有总线但服务不响应”——该路径按代码会走 2 秒超时 → rc=127 → 回落，逻辑上等价于 rc=127
   用例，但**未在真实环境观测**。
3. **同长度改写 + 保留原 mtime 的极端场景**：本轮改写保持同 inode、同长度、`mtime_ns` 变化（真实编辑器行为），
   观察到新值生效；若有人用 `os.utime` 把 `mtime_ns` 精确改回、且长度不变，缓存键会撞上（`_MANAGED_CACHE`
   用 `mtime_ns+size+ino`），理论上会读到旧值。不属规格场景，**仅记录**。
4. **壳的模型列表拉取不走 `--proxy`**：本沙箱下必然 `ConnectTimeout` 并回落静态列表；凭据写入与保存不受影响，
   但真实网络环境下 UI 的“模型列表”体验依赖直连。属已声明策略（出口只走显式 `--proxy`）的后果，非本次缺陷。

---

## 六、门禁与规格旁证（参考，不替代 UAT）

| 项 | 结果 |
|---|---|
| `openspec validate credentials-provider --type change --strict` | `Change 'credentials-provider' is valid` |
| `openspec validate --all --strict`（仓库级） | 分支 9 passed / 31 failed；`main@dd45448` 基线 7 passed / 27 failed —— 失败项集合是既有欠账（`app-auto-update`、`assistant-tools` 等），**非本 change 引入** |
| 分支谱系 | `origin/main`(dd45448) 是 HEAD 的祖先（未偏离、无冲突）；但 `002f731..HEAD` 只有 7 个提交，`main..HEAD` 有 176 个 —— 基座 `002f731` 本身在 main 之后 169 个提交，合入 main 会一并带上。**合并范围需人工确认** |
| `mypy --strict` / `ruff` / `pytest` + 覆盖率地板 | 四道全绿（退出码 0）：`ruff format --diff` 0、`ruff check` 0（All checks passed）、`mypy --strict src` 0（62 files）、`coverage run -m pytest` → `coverage report --fail-under=94` 链式 0，`TOTAL 94.27%`（528 statements 未覆盖）。mock 那一半成立，但不作为本 UAT 的判据 |

---

## 七、结论复用说明

- 判据一律钉“值”：请求头里的实际 `Authorization`、磁盘上的实际权限位与文件内容、子进程实际 env、HTTP 状态码与
  错误码、浏览器里实际 DOM 与 `localStorage`。
- 本轮所有 PASS 都有**原始输出**可复核；证据目录含驱动脚本（`scripts/`），在同样环境下可重跑。
- 若允许归档，建议把 §五 的 1、2 两条作为 Known Issues 写进 release 说明，3、4 留在本表即可。
