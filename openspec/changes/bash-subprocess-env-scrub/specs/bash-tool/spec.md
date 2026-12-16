# Spec Delta: bash-tool

## ADDED Requirements

### Requirement: `bash` 子进程不继承凭据类环境变量

系统 SHALL 在启动 `bash` 子进程时显式传入一份经过清理的环境：名字里出现 `KEY`、`PASSWORD`、`SECRET`、`TOKEN`、`CREDENTIAL`/`CREDENTIALS`、`AUTH`、`CERTIFICATE`/`CERTIFICATES`、`PAT`、`KUBECONFIG` 任一**独立片段**（不区分大小写）的变量，以及以 `MINIHNS_` 开头的变量，MUST NOT 出现在子进程环境里。片段的边界 SHALL 是「串首尾或非字母数字字符」；系统 MUST NOT 用子串匹配判定名字。清理 MUST 只按名字判定、MUST NOT 读变量的值。MUST NOT 提供调用方（模型入参或客户端参数）覆盖这份环境的入口。两条起进程路径（`create_subprocess_shell` 与受限执行的 `create_subprocess_exec`）SHALL 共用同一份清理结果。

#### Scenario: 六类漏网名被剔除

- **WHEN** 宿主环境里有 `GOOGLE_APPLICATION_CREDENTIALS`、`DOCKER_AUTH_CONFIG`、`GITHUB_PAT`、`KUBECONFIG`、`SSH_AUTH_SOCK`、`AZURE_CLIENT_CERTIFICATE` 六个变量，`bash` 跑 `env`
- **THEN** 六条都以 `\n<名字>=` 的形式缺席，且它们共用的哨兵值不出现在输出里

#### Scenario: 词边界不误伤非凭据名

- **WHEN** 宿主环境里有 `MONKEY`、`KEYSTONE`、`TOKENIZERS_PARALLELISM` 三个名字里含词根但语义无关的变量
- **THEN** 子进程环境里三条都在，且值逐字相同（不被连坐丢掉）

#### Scenario: 运行必需变量原样保留

- **WHEN** `bash` 跑 `env`
- **THEN** 输出逐行含 `HOME=<宿主值>`、`LANG=<宿主值>` 与 `PATH=<宿主值>`；`PATH` 的判据是行首 `\nPATH=`，`LD_LIBRARY_PATH=` 满足不了它

#### Scenario: 受限执行路径同口径

- **WHEN** 开启 OS 写拒绝、经受限 `exec` 路径跑 `env`
- **THEN** 输出同样不含敏感名与 `MINIHNS_` 前缀变量，非敏感变量仍在
