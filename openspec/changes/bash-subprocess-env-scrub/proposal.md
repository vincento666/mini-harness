# bash-subprocess-env-scrub：proposal

> 补账 + 严格档：S1（`49204503`）已把 `bash` 子进程的敏感名过滤落地，但独立验收问题单 F1–F4 指出**判据缺口**（`HOME`/`LANG` 无保留判据、`PATH` 断言可被 `LD_LIBRARY_PATH` 满足）与**匹配口径不足**（子串匹配既漏 `CREDENTIALS`/`AUTH`/`PAT`/`KUBECONFIG`/`CERTIFICATE`，又误伤 `MONKEY`/`KEYSTONE`/`TOKENIZERS_PARALLELISM`）。本 change 把口径升到词边界并补齐判据，同时补上 S1 缺的流程账：change 目录、取代 ADR-0046 的新 ADR、`docs/CURRENT.md` 的状态。

## Why

- **一条 `env` 就能读到密钥**：ADR-0046 记的是「继承全部环境」，触发条件（不可信 skills / 无人值守 / 多人共用宿主）已经到；ADR-0068 取代它，清理成为默认。
- **子串匹配两个方向都错**：漏网方向——`GOOGLE_APPLICATION_CREDENTIALS`、`DOCKER_AUTH_CONFIG`、`GITHUB_PAT`、`KUBECONFIG`、`SSH_AUTH_SOCK`、`AZURE_CLIENT_CERTIFICATE` 全部照旧外传；误伤方向——`MONKEY`、`KEYSTONE`、`TOKENIZERS_PARALLELISM`（还有 `PATH`）会被连坐丢掉，`bash` 静默坏掉。
- **判据本身可被绕过**：`"PATH=" in output` 能被 `LD_LIBRARY_PATH=` 满足；`HOME`/`LANG` 没有任何保留判据，改坏实现不会红。
- **流程账缺失**：S1 没有 change 目录、没有新 ADR、`docs/CURRENT.md` 仍写着「子进程环境未清理」，下一个人读文档会以为缺口还在。

## What Changes

- **匹配口径（严格档）**：`_SENSITIVE_ENV_NAME` 从子串改为**词边界**——词根两侧必须是串首尾或非字母数字分隔符；词根表 `KEY|PASSWORD|SECRET|TOKEN|CREDENTIALS?|AUTH|CERTIFICATES?|PAT|KUBECONFIG`。`\b` 不够用（下划线在正则里是单词字符，`OPENROUTER_API_KEY` 断不出来），所以用显式的分隔符类。
- **`SSH_AUTH_SOCK` 单独交代**：它由 `AUTH` 词根命中，不靠副作用；ADR-0068 写明「SSH agent 套接字也是凭据句柄」这一判断，以及 `bash` 里靠 agent 的 `git push` 会失败的代价。
- **判据**（`tests/test_command_runner.py`，钉值不钉形状）：
  - F1 `HOME` / `LANG` 与它们的值仍在子进程环境里；
  - F2 `PATH` 改为逐行 `\nPATH=`，`LD_LIBRARY_PATH=` 满足不了；
  - F3 六类漏网名各一条判据，单元层（`subprocess_env` 字典）与子进程层（`bash -c env` 真实输出）各断言一次；
  - F4 三个被误伤名 `MONKEY` / `KEYSTONE` / `TOKENIZERS_PARALLELISM` 必须保留（连值一起钉）。
- **两条起进程路径同口径**：shell 与受限 `exec` 共用同一份 `subprocess_env()`（S1 已实现，本 change 只补判据）。
- **文档账**：新增 ADR-0068（取代 ADR-0046，0046 标 `superseded`）；`docs/CURRENT.md` 把「子进程环境未清理」改成已关闭并同步 C 账条数；变异记录落 `docs/verification/bash-subprocess-env-scrub-mutation.md`。

## 明确不做

- **不改 `scripts/eval` 轨的 `verifier.py`**（问题单 F6）：评测轨另立项，不混进本 change。
- **不做白名单**（只放行 `PATH`/`HOME`/`LANG`/…）：工具链变量太多，漏一个就让 `bash` 静默坏掉；黑名单的坏法方向是「少漏一个」。
- **不扫描值、不做模式匹配**：只按名字判定；值里塞密钥的自定义变量照样外传（ADR-0068 已记代价）。
- **不提供调用方覆盖入口**：`run` 不接受 `env` 入参（S1 的形状，本 change 不放开）。
- **不做网络隔离 / 环境隔离的其它轴**：不在本 change 的判据内。

## DSH 对齐（一手，与 ADR-0046 同源引用）

来源：`packages/subprocess/subprocess/src/index.ts:44-66` 的 `scrubbedParentEnv`。**本沙箱没有 DSH 源码副本**（`docs/dsh-reference/` 只有索引与图集，`re/` 不存在），行号沿用 ADR-0046 的引用，未二次复核——这是本 proposal 的证据等级弱点，按 `inferred` 标注。

- **aligned**：按名字剔除凭据类变量、`DSH_*` 式私有前缀同口径（mini 是 `MINIHNS_`）、显式 `env` 在清理之后合并、两条起进程路径同口径。
- **simplified**：DSH 用子串匹配 `KEY|PASSWORD|SECRET|TOKEN`；mini 用**词边界**并扩了词根（`CREDENTIALS?|AUTH|CERTIFICATES?|PAT|KUBECONFIG`）。理由是严格档的误伤要求：子串会把 `MONKEY`/`PATH` 丢掉。代价记 ADR-0068。
- **deferred**：值级扫描（值像密钥也拦）、按调用方指定额外剔除项、`verifier.py` 侧的同口径改造（F6）。
