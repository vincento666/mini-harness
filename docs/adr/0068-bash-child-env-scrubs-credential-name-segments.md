---
status: accepted
---

# `bash` 子进程按「名字片段 + 词边界」剔除凭据变量（取代 ADR-0046）

`bash` 子进程不再继承宿主的全部环境变量：名字里出现 `KEY|PASSWORD|SECRET|TOKEN|CREDENTIALS?|AUTH|CERTIFICATES?|PAT|KUBECONFIG` 这些**独立片段**的变量，以及 `MINIHNS_*`，一律不进子进程；`SSH_AUTH_SOCK` 由 `AUTH` 词根命中（SSH agent 套接字本身也是凭据句柄）。DSH 的 `scrubbedParentEnv`（`packages/subprocess/subprocess/src/index.ts:44-66`，与 ADR-0046 同源引用；本沙箱无 DSH 源码副本，行号未二次复核）丢的是子串匹配的 `KEY|PASSWORD|SECRET|TOKEN` 加 `DSH_*`，mini 取词边界而不是子串：子串会把 `MONKEY`、`PATH`、`KEYSTONE`、`TOKENIZERS_PARALLELISM` 连坐丢掉，而 `\b` 在下划线分隔的名字（`OPENROUTER_API_KEY`）上断不出来。代价：只按名字判定（值里塞密钥的自定义变量照样外传）、词根表是黑名单不是白名单、且丢掉 `SSH_AUTH_SOCK` 之后 `bash` 里靠 ssh-agent 的 `git push` 会失败——那是有意的，套接字本身就是可被模型拿去用的凭据。

Considered options：继续继承全部环境——否，模型跑一条 `env` 就能读到密钥；改成白名单（只放行 `PATH` / `HOME` / `LANG` / …）——否，工具链变量太多，漏一个就让 `bash` 静默坏掉，黑名单的坏法方向是「少漏一个」而不是「命令跑不动」；照 DSH 用子串匹配——否，理由见上（词边界判据在 `tests/test_command_runner.py` 的 `_KEPT_ENV_VALUES`）。

Consequences：判据钉「子进程实际拿到的名字与值」，不钉实现形状；词根表要加词时改 `_SENSITIVE_ENV_NAME` 并补一条「该丢」与一条「不许误伤」的判据；`verifier.py`（评测轨）另立项，不在本裁决范围。
