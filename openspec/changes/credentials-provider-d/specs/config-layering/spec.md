## ADDED Requirements

### Requirement: 可选的 keychain 兄弟后端

系统 SHALL 把受管凭据文件当作第二层的默认可写后端，并 SHALL 在该层内自动探测一个可选的 OS keychain 兄弟后端：macOS 探 `security`、Linux 探 `secret-tool`、其它平台（含 Windows）MUST NOT 探测。探测不到、探测本身抛错、兄弟后端读取抛错或返回空值，MUST NOT 产生错误码、MUST NOT 写日志、MUST NOT 阻塞解析，SHALL 透明回落到受管文件。本 change 只落 seam 与探测：兄弟后端在 F5 之前 SHALL 恒为「没有值」，因此密钥值仍全部来自受管文件。兄弟后端 MUST NOT 改变既有层间顺序（继承 env > 受管文件 > 密钥文件），MUST NOT 把值带进诊断、`session/start` 或 bash 子进程环境。

#### Scenario: 探测存在时的回落
- **WHEN** 平台是 macOS 或 Linux 且 `PATH` 里有对应的 keychain 命令
- **THEN** 解析先询问兄弟后端；它没有值时使用受管文件的值，请求与响应与没有该后端时相同

#### Scenario: 探测不到或探测抛错
- **WHEN** 平台是 Windows、命令不在 `PATH`、或探测调用抛错
- **THEN** 只使用受管文件与密钥文件；不报错、不阻塞，解析结果与加本能力之前相同

#### Scenario: 兄弟后端读取抛错
- **WHEN** 注入的兄弟后端在读取时抛错
- **THEN** 解析返回受管文件的值；错误文本与密钥值都不进入 `detail`、stderr 或日志

#### Scenario: 层间顺序不变
- **WHEN** 继承 env、受管文件与 `.env` 各有一个不同的值，且兄弟后端可用
- **THEN** 仍按「继承 env > 受管文件 > `.env`」取值；兄弟后端只在第二层内先答

#### Scenario: 热更新仍生效
- **WHEN** 兄弟后端可用，宿主改写受管文件后新建会话或切换模型
- **THEN** 下一次 `build_provider` 解析到新值；已建 provider 实例仍不中途换 key
