# subagent-live-registration 真实端点验收

**日期**：2026-12-18。分支 `change/subagent-live-registration`（基线 `exp/agent-team-0.1.5@4b7f77c`）。

## 判决：**BLOCKED（缺密钥）**

本沙箱环境没有可用的模型端点凭据，真实端点场次无法执行。命令与原文：

```bash
$ env | grep -iE 'DEEPSEEK|OPENAI|ANTHROPIC|API_KEY' | sed 's/=.*/=<set>/'
# 无输出：一个 provider 密钥都没设置

$ cd /tmp/real-ep-check && minihns run --provider deepseek -p "只回一句话：ok" --yes
INVALID_ARGUMENT: 环境变量 DEEPSEEK_API_KEY 未设置或为空：--provider deepseek 需要密钥
```

按 `docs/process/devops-loop.md` 的口径，**真实那一半不能用 mock 代替**：本文件不写「通过」，只记录阻塞事实，留给有凭据的场次补跑。

## 待补跑的场次（接上真实端点后）

1. 用 `--provider deepseek`（或部署实际使用的 provider）启动 `minihns host --http`，工作区与 session-dir 都指到临时目录。
2. 发一条会让父会话调用 `subagent` 的真实消息（任务要求子会话做一件耗时数秒的事，例如读一个大文件并总结）。
3. 在父轮结束前轮询 `GET /sessions`：应看到 `status == "running"`、`parent_session_id` 是父、`depth == 1`、`title` 是委派任务正文。
4. 父轮结束后同一 `session_id` 应只剩一条 `ended`，`GET /sessions/{id}` 与列表逐项相同。
5. 记录：父/子 `session_id`、子 `last_seq` 两次采样、结束前后列表条数、`/health` 的 `protocol` / `features` / `capabilities`。

## mock 侧已有的证据（不替代本场次）

- `tests/test_cli_subagent.py`（seam ⑥）：运行中可列出/可打开、收尾收敛、父取消无残留、根配额不变、冻结面不变。
- `tests/test_subagent.py`（seam ⑦）：回调成对（正常 / 子失败 / 父取消三路）。
- 全量门禁：1551 passed / 29 skipped，覆盖率 `TOTAL 94.10%`（见 `docs/verification/subagent-live-registration-uat.md` 与提交记录）。
