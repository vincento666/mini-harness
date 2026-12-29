## ADDED Requirements

### Requirement: `--api-key-file` 密钥文件

`run`、`chat`、`serve`、`host` SHALL 接受 `--api-key-file <path>`：路径指向 dotenv 格式文件（`NAME=VALUE` 每行一条，`#` 注释，可选 `export ` 前缀，值可用单/双引号）。给出时它 SHALL 取代 `$MINIHNS_HOME/.env` 作为最低优先级来源；未给出时读 `$MINIHNS_HOME/.env`。显式路径不存在、不可读或格式不合法 SHALL 以退出码 2 结束、stderr 含 `CREDENTIALS_UNAVAILABLE`，且 MUST NOT 创建会话日志、MUST NOT 发出请求——即使继承环境里已有同名密钥。默认 `.env` 不存在 SHALL 是正常情况。文件里的值 MUST NOT 出现在日志、错误或 payload。
#### Scenario: 显式文件提供密钥
- **WHEN** 继承环境与受管文件都没有该变量，`--api-key-file` 指向 `KEY=sk-test` 的文件，执行一次真实 provider 的 `run`
- **THEN** 装配成功，请求带上该密钥，stdout、stderr 与该会话日志都不含它
#### Scenario: 显式文件不存在
- **WHEN** `--api-key-file` 指向一个不存在的路径
- **THEN** 退出码为 2，stderr 含 `CREDENTIALS_UNAVAILABLE`，且没有创建会话日志
#### Scenario: 显式文件缺失时环境命中也不放过
- **WHEN** `--api-key-file` 指向不存在的路径，同时继承环境里有同名非空密钥
- **THEN** 退出码仍为 2，stderr 含 `CREDENTIALS_UNAVAILABLE` 与该路径，且没有创建会话日志
#### Scenario: 显式文件格式坏
- **WHEN** `--api-key-file` 指向的文件有一行不是 `NAME=VALUE`
- **THEN** 退出码为 2，stderr 含 `CREDENTIALS_UNAVAILABLE`，且没有创建会话日志
#### Scenario: 默认 `.env` 缺失是正常
- **WHEN** 没有给 `--api-key-file`，`$MINIHNS_HOME/.env` 不存在，继承环境里有该变量
- **THEN** 装配成功，行为与没有这个能力时相同
#### Scenario: 环境压过文件
- **WHEN** 继承环境与 `--api-key-file` 都提供同一个变量
- **THEN** 请求使用继承环境的值

## MODIFIED Requirements

### Requirement: provider 选择与密钥是装配的必需项

系统 SHALL 接受 `mock`、`openai`、`deepseek`、`openrouter` 四个 provider，其它取值 SHALL 以退出码 2 结束、stderr 含 `UNKNOWN_PROVIDER`，且 MUST NOT 创建 session 日志。密钥 SHALL 按 `config-layering` 的「密钥的来源与解析优先级」解析；`api_key_env` 未显式给出时默认变量名随预设（`openai` 是 `MINIHNS_API_KEY`、`deepseek` 是 `DEEPSEEK_API_KEY`、`openrouter` 是 `OPENROUTER_API_KEY`）。解析不到非空密钥时 SHALL 以退出码 2 结束、stderr 含 `INVALID_ARGUMENT` 与该变量名，且 MUST NOT 创建日志、MUST NOT 发出请求。密钥 MUST NOT 出现在命令行参数、stdout、stderr、日志或 `session/start` payload。
#### Scenario: 未知 provider
- **WHEN** 执行 `minihns run -p "x" --provider claude`
- **THEN** 退出码为 2，stderr 含 `UNKNOWN_PROVIDER`，且没有 session 日志
#### Scenario: 密钥变量未设是参数错误
- **WHEN** `--api-key-env` 指向的变量在继承环境、受管文件与密钥文件里都没有，执行 `--provider openai` 的 run
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT` 与该变量名与三层来源，没有 session 日志，也没有发出请求
#### Scenario: 密钥只进请求头
- **WHEN** `--api-key-env` 指向的变量已设，一次 openai run 跑完
- **THEN** 请求带上了该密钥，而 stdout、stderr 与该 session 的日志里都不含它
#### Scenario: deepseek 预设走自己的默认变量
- **WHEN** `MINIHNS_API_KEY` 未设、`DEEPSEEK_API_KEY` 已设，执行 `minihns run -p "x" --provider deepseek`
- **THEN** 装配成功，`session/start` 的 payload 里 `provider` 为 `deepseek`，且请求打到 `https://api.deepseek.com`
#### Scenario: openrouter 只要一个 flag
- **WHEN** `OPENROUTER_API_KEY` 已设，执行 `minihns run -p "x" --provider openrouter`，不给 `--base-url`、`--model`、`--api-key-env`
- **THEN** 装配成功，`session/start` 的 payload 里 `provider` 为 `openrouter`、`model` 为 `qwen/qwen3.8-27b`、`base_url` 为 `https://openrouter.ai/api/v1`，请求打到 OpenRouter
#### Scenario: openrouter 的默认模型可被覆盖
- **WHEN** `--provider openrouter --model 别的模型`
- **THEN** 生效的 `model` 是显式给的那个；`base_url` 与 `api_key_env` 仍由预设补齐
