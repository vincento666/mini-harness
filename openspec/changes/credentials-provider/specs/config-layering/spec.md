## ADDED Requirements

### Requirement: 密钥的来源与解析优先级

系统 SHALL 按 `api_key_env` 名解析密钥，优先级固定为：继承环境（只读，最高）> 受管凭据文件（可写）> 密钥文件（只读）。继承环境中的空串 SHALL 视为未设置并继续向下解析；受管文件中的空值 SHALL 是加载错误。受管凭据文件 SHALL 位于 `$MINIHNS_HOME/.credentials.yaml`（`MINIHNS_HOME` 未设时 `~/.mini-harness`）。密钥文件 SHALL 是 dotenv 格式：`--api-key-file` 显式给出时只读它，否则读 `$MINIHNS_HOME/.env`；未被显式给出且默认文件不存在 SHALL 是正常情况。每次 `build_provider` 与每次模型请求 SHALL 重新解析；已建 provider 实例 MUST NOT 被重建。
#### Scenario: 继承环境最高
- **WHEN** 继承环境里 `DEEPSEEK_API_KEY=env-value`，受管文件与 `.env` 里也各有一个不同的值
- **THEN** 请求使用 `env-value`，受管文件与 `.env` 都不参与
#### Scenario: 显式密钥文件缺失是无条件失败
- **WHEN** `--api-key-file` 指向不存在的路径，同时继承环境里已有同名非空密钥
- **THEN** 以 `CREDENTIALS_UNAVAILABLE` 失败，不把环境里的值当成可用密钥
#### Scenario: 已建会话改 key 后下一条请求生效
- **WHEN** 会话已建立，受管文件里该 `api_key_env` 的值被改写，随后同一会话再发一条消息（不切模型、不重启）
- **THEN** 新请求带上新值；解析不到时该请求不带 `Authorization`
#### Scenario: 空串让位给受管文件
- **WHEN** 继承环境里 `DEEPSEEK_API_KEY=`（空串），受管文件 `refs` 里有非空值
- **THEN** 请求使用受管文件的值，不把空串发给端点
#### Scenario: 受管文件补上环境缺的密钥
- **WHEN** 继承环境没有该变量，受管文件 `refs` 里有非空值
- **THEN** 装配成功，`session/start.api_key_env` 仍是变量名而不是值
#### Scenario: 密钥文件是最低回退
- **WHEN** 继承环境没有该变量、受管文件没有该键，`--api-key-file` 指向的文件里有 `NAME=VALUE`
- **THEN** 请求使用该文件的值
#### Scenario: 三层都没有
- **WHEN** 继承环境、受管文件、密钥文件都没有该变量
- **THEN** 以退出码 2 结束，stderr 含 `INVALID_ARGUMENT` 与变量名，且没有创建会话日志、没有发出请求
#### Scenario: 没有受管文件时行为不变
- **WHEN** `$MINIHNS_HOME/.credentials.yaml` 与 `.env` 都不存在，继承环境里有该变量
- **THEN** 装配结果与加这个能力之前逐点相同

### Requirement: 受管凭据文件的安全与写入

受管凭据文件 SHALL 是带 `version: 1` 的 YAML 文档，`refs` 映射的键 SHALL 是合法的 `api_key_env` 名、值 SHALL 是非空且非纯空白的字符串；其它顶层键连同它们的缩进内容 SHALL 保留在磁盘上并被忽略。文件 SHALL 由属主独占（POSIX 文件 `0600`、目录 `0700`），写入 SHALL 走同目录临时文件 + 原子替换，读-改-写 SHALL 在同一把跨进程锁下进行。POSIX 上已存在且 group/other 可读的文件 MUST 被拒绝；Windows MUST 跳过 mode 检查。文件不存在 SHALL 是正常；存在但不可读、不是合法文档或权限过宽 SHALL 以 `CREDENTIALS_UNAVAILABLE` 失败，且 MUST NOT 创建会话日志、MUST NOT 发出模型请求。写入等锁超时或原子替换失败 SHALL 以 `CREDENTIALS_WRITE_FAILED` 失败且 MUST NOT 留下半份文件。所有诊断 MUST NOT 含密钥值。
#### Scenario: 未知顶层块的缩进内容原样保留
- **WHEN** 受管文件在 `refs` 之后有 `keychain:` 及其两行缩进内容，`refs` 里有可用密钥
- **THEN** 解析成功并返回该密钥；随后一次 `put` 写回时那三行逐字保留
#### Scenario: 裸标量剥行尾注释
- **WHEN** `refs` 里写的是 `DEEPSEEK_API_KEY: sk-live # rotated`
- **THEN** 取到的值是 `sk-live`；引号里的 `#` 与没有空白分隔的 `#` 都保持原样
#### Scenario: 纯空白值写不进去
- **WHEN** 以三个空格作为密钥写入
- **THEN** 以 `CREDENTIALS_WRITE_FAILED` 失败，文件不被创建、不被改写
#### Scenario: 钥匙串失败透明回落
- **WHEN** 系统钥匙串（Linux `secret-tool`）不可用、超时或返回非零
- **THEN** 解析与写入照常走受管文件，装配不因钥匙串故障而失败；钥匙串可用时它优先于受管文件

### Requirement: 密钥不进 bash 子进程环境

shell 工具的每个子进程 SHALL 继承宿主环境减去已知密钥名；已知密钥名包括预设的默认环境变量名、受管凭据文件里的键，以及这一跑配置的 `api_key_env`（含 `--api-key-env` 自定义名与宿主记录派生的名字）。其余变量 SHALL 原样传下去。
#### Scenario: 继承环境里的密钥不进子进程
- **WHEN** `DEEPSEEK_API_KEY` 只在继承环境里，模型调用 `bash` 跑 `env`
- **THEN** 子进程输出里没有 `DEEPSEEK_API_KEY`，日志、stdout、stderr 也都不含它的值
#### Scenario: 自定义 --api-key-env 名同样剔除
- **WHEN** 用 `--api-key-env CUSTOM_KEY` 且该变量只在继承环境里，模型跑 `env`
- **THEN** 子进程输出里没有 `CUSTOM_KEY`
#### Scenario: 新文件权限
- **WHEN** 宿主首次保存一条凭据
- **THEN** 文件权限是 `0600`、所在目录是 `0700`，且文件里没有明文以外的编码层
#### Scenario: 已有文件被放宽权限
- **WHEN** 受管文件存在且权限是 `0644`
- **THEN** 需要读该文件时以 `CREDENTIALS_UNAVAILABLE` 失败，stderr 提示运行 `chmod 600`，且不建会话日志
#### Scenario: 损坏的文件
- **WHEN** 受管文件内容不是合法文档或 `refs` 的值是空串
- **THEN** 以 `CREDENTIALS_UNAVAILABLE` 失败，detail 只含路径与行列，不含该行内容
#### Scenario: 并发写不丢条目
- **WHEN** 两个宿主进程同时保存不同的 `api_key_env`
- **THEN** 两个条目都在最终文件里；同一键并发写以后写者胜出
#### Scenario: 写锁超时
- **WHEN** 另一个进程持有锁超过 5 秒
- **THEN** 保存以 `CREDENTIALS_WRITE_FAILED` 失败，原文件保持不变，没有临时文件残留
#### Scenario: Windows 不伪造权限检查
- **WHEN** 在 Windows 上加载受管文件
- **THEN** 不检查 POSIX mode，读写仍走 `O_EXCL` 锁与 `os.replace`；替换被占用时按超时重试后失败
#### Scenario: 诊断不引用值
- **WHEN** 任一凭据读写失败
- **THEN** stderr、日志与 HTTP `detail` 里都不出现密钥值，只出现变量名、路径与错误码
