# Design：bash-subprocess-env-scrub

## 1. 边界

清理是**起进程前的一次环境计算**，不新增工具、不改围栏、不改日志：

- 缝仍只有 ②（工具注册与管线）与 ⑥（CLI 黑盒）；本 change 的判据落在 ② 的既有测试文件。
- `subprocess_env()` 只回答「子进程该拿哪份环境」，不读日志、不看模型参数、不碰审批。
- 围栏（`judge_fence`）、超时、输出截断、退出码语义一律不变。

## 2. 形状

```
subprocess_env() -> dict[str, str]        # 唯一的计算点
_SENSITIVE_ENV_NAME: re.Pattern[str]      # 词根表：独立片段 + 不区分大小写
```

- 判定条件：`name.upper().startswith("MINIHNS_")` 或 `_SENSITIVE_ENV_NAME.search(name)`。
- 词根表：`KEY|PASSWORD|SECRET|TOKEN|CREDENTIALS?|AUTH|CERTIFICATES?|PAT|KUBECONFIG`。
- 片段边界用 `(?:^|[^A-Za-z0-9])` 与 `(?:[^A-Za-z0-9]|$)`，不用 `\b`：正则里的单词字符包含 `_`，`\bKEY\b` 在 `OPENROUTER_API_KEY` 上不成立。
- 输出是**普通 dict**（不是 `os._Environ`），两条起进程路径（`create_subprocess_shell` 与受限的 `create_subprocess_exec`）显式传同一份。
- 没有 `env` 入参、没有开关、没有配置项。

## 3. 机制

1. `_SubprocessRunner.run` 在选路径**之前**算一次 `child_env = subprocess_env()`，两条路径共用。
2. 子进程只能看到这份 dict；父进程的 `os.environ` 不被修改。
3. 名字判定只读 `name`，不读 `value`：值里像不像密钥不影响判定。

## 4. 备选与取舍

| 方案 | 不选的理由 |
|---|---|
| 子串匹配（DSH 的形状） | 误伤 `MONKEY` / `PATH` / `KEYSTONE` / `TOKENIZERS_PARALLELISM`，`bash` 静默坏掉 |
| `\b` 词边界 | 下划线在正则里是单词字符，`OPENROUTER_API_KEY` 断不出来；改不出来这条判据就会是绿的假象 |
| 白名单（只放行必需项） | 工具链变量太多，漏一个就让命令跑不动；黑名单的坏法是「少漏一个」 |
| 值级扫描（值像密钥也拦） | 要定熵阈值与误报口径，收益低；记为 deferred |

## 5. 测试策略（seam ②）

判据钉**值**不钉形状，每条先列坏法：

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 六类漏网名被剔除 | 词根表漏 `AUTH`/`CREDENTIALS`/`PAT`/`KUBECONFIG`/`CERTIFICATE`；只测 `OPENROUTER_API_KEY` 这类旧名 | 单元层：六个名字不在 `subprocess_env()`；子进程层：`\n<NAME>=` 不在 `env` 输出里，且哨兵值整份不出现 |
| 词边界不误伤 | 退回子串匹配；只断言名字存在不钉值 | `MONKEY` / `KEYSTONE` / `TOKENIZERS_PARALLELISM` 的值逐字出现 |
| 运行必需变量保留 | 顺手把 `HOME`/`LANG` 也剔除；`PATH` 断言写成 `"PATH=" in output` | `\nHOME=/tmp/minihns-home\n`、`\nLANG=C.UTF-8\n` 逐行命中；`\nPATH=` 逐行命中（`LD_LIBRARY_PATH=` 满足不了） |
| 两条路径同口径 | 只给 shell 那条传 `env` | 受限 `exec` 路径（假 provider）的 `env` 输出同样不含敏感名 |

变异验证记 `docs/verification/bash-subprocess-env-scrub-mutation.md`（M1 丢 `HOME`/`LANG`、M2 退回子串、M3 砍掉新增词根，三条都被杀死）。

## 6. 不验什么

- 不验 Windows 的真实子进程（`env` 是 POSIX 命令，测试跳过；平台分支不因本 change 改变）。
- 不验值级泄露（自定义变量名不含词根、值里带密钥）——ADR-0068 已记代价。
- 不验 `verifier.py`（F6，评测轨另立项）。
