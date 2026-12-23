---
status: superseded by ADR-0068
---

# `bash` 子进程继承全部环境变量，暂不照 DSH 做凭据名清理

`bash` 启动的子进程继承宿主的全部环境变量，不照 DSH 的 `scrubbedParentEnv` 清理凭据名。DSH 的实现是丢弃匹配 `KEY|PASSWORD|SECRET|TOKEN` 的名字与 `DSH_*` 前缀（`packages/subprocess/subprocess/src/index.ts:44-66`），显式 `env` 在清理之后合并；mini 的 `asyncio.create_subprocess_shell` 不传 `env`，所以 `OPENROUTER_API_KEY` 这类变量对模型能跑的命令直接可见。

Considered options：现在加过滤——否，它改变「命令看到什么环境」这一语义，还要定敏感名清单与显式覆盖规则，属独立 change，塞进 M15a 会让进程收容的验收失焦；永不清理——否，触发条件写在下面。

**人裁（2026-11-29）**：本轮不做清理，记账后单开 change。

Consequences：模型跑一条 `env` 就能读到密钥，输出还可能进日志与工具结果；触发条件：引入不可信 skills / MCP、跑无人值守，或出现多人共用同一宿主时，先补环境清理再谈放行。
