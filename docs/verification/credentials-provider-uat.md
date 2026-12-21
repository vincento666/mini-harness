# credentials-provider UAT 场次（骨架）

执行者与判决者都**不是**实现者；执行后逐行填「实测」「判决」。判决只有 PASS / FAIL / BLOCKED。
本表未填完，`credentials-provider` 不得归档、不得合入 `main`。

**被测提交**：`change/credentials-provider-v3`（基座 `002f731`），填执行时的 `git rev-parse HEAD`。
**环境**：真实 DeepSeek 端点（key 走 `--api-key-file`）、真实 `minihns host`、真实壳。

## 场次

| # | 场次 | 期望（可观察） |
|---|---|---|
| U1 | `run --provider deepseek --api-key-file <file>` 一轮 | 退出码 0；`session/start` 的 `api_key_env` 是 `DEEPSEEK_API_KEY`；日志、stdout、stderr 都不含密钥值 |
| U2 | `run --api-key-file /nonexistent`，同时 `DEEPSEEK_API_KEY` 在继承环境里 | 退出码 2；stderr 含 `CREDENTIALS_UNAVAILABLE` 与路径；没有新建会话日志 |
| U3 | 空 token 本地 provider（ollama 或本地假端点）建会话并发一条 | 建会话 201；请求头 `Authorization: Bearer local`；会话不报缺密钥 |
| U4 | 会话建好后改写 `$MINIHNS_HOME/.credentials.yaml` 里该键，不切模型直接再发一条 | 第二条请求带新值（端点回 401 也算过：观察点是头里的值变了） |
| U5 | 把含 token 的 `providers.json` v1 放进配置目录，启动 `host` | 记录变 v2 且无 token；`providers.json.bak` 存在、`0600`、含原 token；会话可用 |
| U6 | 带 `--api-key-file` 建会话 → 关闭 → 重启 host（不带该 flag）→ resume | resume 200，消息请求仍带文件里的 key |
| U7 | 壳里给 provider 填 token 并保存 | 成功后密码框为空；localStorage 无该值；错误文案不回显输入 |

## 观察表

| # | 实测（命令 / 输出摘要） | 判决 | 证据路径 |
|---|---|---|---|
| U1 |  |  |  |
| U2 |  |  |  |
| U3 |  |  |  |
| U4 |  |  |  |
| U5 |  |  |  |
| U6 |  |  |  |
| U7 |  |  |  |
