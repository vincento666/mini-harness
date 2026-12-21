## ADDED Requirements

### Requirement: 凭据的存放

provider 的 token SHALL 存放在受管凭据文件的 `refs` 下，键为该记录的 `api_key_env`；`providers.json` SHALL 只存非机密字段（`version: 2`），MUST NOT 含 token。预设记录的键 SHALL 是预设的默认环境变量名；自定义记录的键 SHALL 是宿主派生的 `MINIHNS_PROVIDER_<ID>_API_KEY`。保存带 token 的 provider SHALL 在同一把跨进程锁下写凭据文件；响应 SHALL 只有 `has_token`。删除记录 SHALL 同时删除其凭据，但同一键仍被其它记录引用时 MUST NOT 删除。
#### Scenario: 保存写进受管文件
- **WHEN** `POST /providers` 发 `{"mode":"preset","preset":"deepseek","token":"sk-x"}`
- **THEN** 返回 201 且 `has_token` 为 `true`；`$MINIHNS_HOME/.credentials.yaml` 的 `refs.DEEPSEEK_API_KEY` 是 `sk-x`，`providers.json` 里没有 token，响应里也没有 token
#### Scenario: 删除不误删共享键
- **WHEN** 两条记录都用 `DEEPSEEK_API_KEY`，删除其中一条
- **THEN** 记录消失，但受管文件里的 `DEEPSEEK_API_KEY` 仍在；删除最后一条引用者时才删除该键
#### Scenario: 自定义记录的键名稳定
- **WHEN** 保存一条自定义 provider，重启宿主后再创建会话
- **THEN** 记录的 `api_key_env` 不变，凭据仍能被解析到

### Requirement: v1 → v2 迁移

启动时读到 `version: 1` 的 `providers.json` SHALL 先写凭据并读回确认，再把它复制为同目录 `providers.json.bak`（`0600`，永久保留）并改写为 `version: 2`；同一 `api_key_env` 出现两个不同 token 时 MUST NOT 自动迁移。迁移失败 MUST NOT 改写原文件，并 SHALL 继续用旧 token 服务本次启动。
#### Scenario: 迁移留下 0600 的 .bak
- **WHEN** 启动时 `providers.json` 是含 token 的 `version: 1`
- **THEN** 凭据文件出现对应键，`providers.json` 变成不含 token 的 `version: 2`，同目录 `providers.json.bak` 仍是 v1、权限 `0600`、含原 token
#### Scenario: 同键不同 token 不迁移
- **WHEN** v1 里两条记录共用同一个 `api_key_env` 但 token 不同
- **THEN** 不写凭据、不生成 `.bak`、`providers.json` 保持 v1，stderr 只有一条不含值的告警
#### Scenario: 迁移失败保留旧路径
- **WHEN** 写凭据文件失败（锁超时或磁盘错误）
- **THEN** `providers.json` 仍是原 v1，本次启动仍能用旧 token 创建会话，stderr 只有一条不含值的告警

### Requirement: 凭据读写失败的结果

凭据文件不可读、损坏或权限过宽 SHALL 是 `500 CREDENTIALS_UNAVAILABLE`；写入等锁超时或原子替换失败 SHALL 是 `500 CREDENTIALS_WRITE_FAILED`。两种 `detail` MUST NOT 含密钥值，也 MUST NOT 含文件内容的任何片段。失败 MUST NOT 改变已有 provider 记录；未迁移的旧 token 记录在失败后仍按旧路径可用。
#### Scenario: 损坏的凭据文件
- **WHEN** `$MINIHNS_HOME/.credentials.yaml` 不是合法文档，且一条会话引用了需要它的 provider
- **THEN** 创建会话返回 500 `CREDENTIALS_UNAVAILABLE`，body 只有错误信封，没有密钥或文件内容
#### Scenario: 写锁被占用
- **WHEN** 另一个进程持有凭据锁超过 5 秒，`POST /providers` 带 token 保存
- **THEN** 返回 500 `CREDENTIALS_WRITE_FAILED`，`providers.json` 与原凭据文件都不变
#### Scenario: 响应不回显
- **WHEN** 依次调用 `GET /providers`、`POST /providers`、`POST /providers/{id}/models`
- **THEN** 三个响应里都只有 `has_token`，没有任何 token 或可逆派生值

## MODIFIED Requirements

### Requirement: 模型服务与 token 由宿主持有

宿主 SHALL 提供 `GET /providers`、`POST /providers`、`DELETE /providers/{id}`、`POST /providers/{id}/models`、`POST /providers/{id}/default`，全部与 `protocol` 1 的既有端点同源同鉴权，是追加能力。`GET /providers` SHALL 返回 `{providers, default_provider_id}`，每条只含 `id` / `mode` / `preset` / `provider` / `base_url` / `model` / `proxy` / `has_token` / `default`，MUST NOT 出现 token 或派生物。`POST /providers` SHALL 接受 `preset` / `custom`：预设只认 `deepseek` / `openai` / `openrouter` 且 `base_url` 写死；自定义要求非空 `base_url` 与 `model`；未知键或非法值 SHALL 是 `400 INVALID_ARGUMENT`；`id` 省略是新增、给了就同 id 覆盖（未给 token 时沿用同 id 旧值）。`DELETE` SHALL 删记录与凭据，删默认时默认清空，未知 id 是 `404 PROVIDER_NOT_FOUND`。`/models` 失败 SHALL 仍是 `200` + 静态列表；`/default` SHALL 设默认并可改模型。创建会话时 `provider_id` SHALL 由宿主解析成记录端点与凭据，请求体与日志 MUST NOT 出现原始 token。
#### Scenario: 预设保存 token 只在宿主
- **WHEN** `POST /providers` 发 `{"mode":"preset","preset":"deepseek","token":"sk-x"}`
- **THEN** 返回 201，`provider.has_token` 为 `true` 且响应里没有 token；受管凭据文件权限 0600 且含该 token
#### Scenario: 模型列表用宿主 token
- **WHEN** 对一条自定义 provider 调 `POST /providers/{id}/models`
- **THEN** 宿主带该记录的凭据请求 `{base_url}/models`，响应 `source` 为 `remote`
#### Scenario: 拉不到列表回落静态
- **WHEN** 端点的 `/models` 超时或回非 200
- **THEN** 仍是 200，`source` 为 `static`、`models` 非空、`detail` 说明原因；记录本身不变
#### Scenario: 删除清掉凭据
- **WHEN** `DELETE /providers/{id}` 删一条有凭据且无其它引用的记录
- **THEN** 返回 200，受管文件里不再有该键；再 `GET /providers` 看不到它
#### Scenario: 会话引用 provider 不带原始 token
- **WHEN** `POST /sessions` 的请求体是 `{"provider_id": "<id>", ...}`
- **THEN** 返回 201，日志与响应里都没有该记录的 token；请求体同时给 `provider` / `base_url` 等字段时是 400
#### Scenario: 未知 provider 是 404
- **WHEN** 对不存在的 id 调 `DELETE`、`/models` 或 `/default`，或创建会话时引用它
- **THEN** 分别是 `404 PROVIDER_NOT_FOUND`；创建会话是 400 `INVALID_ARGUMENT` 且不建日志
#### Scenario: 自定义记录没有 token 时用占位值
- **WHEN** 一条 `mode: custom` 的记录从未保存过 token（本地端点），用它创建会话
- **THEN** 会话创建成功，模型请求的 `Authorization` 是占位值 `local`；预设记录缺密钥仍是 400 `INVALID_ARGUMENT`
