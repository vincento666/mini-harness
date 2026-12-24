# agent-team-cancel-propagation：真实端点验收

**日期**：2026-12-22。**端点**：DeepSeek `deepseek-chat`（`https://api.deepseek.com`），密钥只走环境变量 `DEEPSEEK_API_KEY`；本机出网必须显式代理，脚本用 `--proxy` 传入 `http://127.0.0.1:18080`（harness 按设计忽略环境变量代理）。

**跑法**：

```bash
BL05_PROXY=http://127.0.0.1:18080 PYTHONPATH=$PWD/tests \
  uv run --frozen python /tmp/real_endpoint_cancel.py --evidence-out /tmp/bl05-real.json
```

脚本（一次性，不入库，随产物导出）做的是：真实模型建 Lead + 一个成员 → 两者都被要求各跑一条 30 秒的 `bash` → 等两边都进到工具执行 → `POST /sessions/{root}/cancel` → 读成员子日志、活登记表、`GET /sessions` 与根的 `turn/end`。

## 结果：**PASS**

| 判据 | 实测值 |
|---|---|
| `team_spawn` | `OK`（成员 `e7ef1c72…` 建出来，`running`） |
| Lead 取消前状态 | `running`（轮停在 `bash` 的工具执行上） |
| `POST /sessions/{root}/cancel` | `202`，正文 `{"cancelled": true}` |
| 成员子日志末条 | `session/end`，`stop_reason == "ABORTED"`，`steps == 1` |
| 活登记表该根名下条数 | `0` |
| `GET /sessions` 成员条目 | `status == "ended"` |
| 根的 `turn/end` 序列 | `["ABORTED"]` |
| 取消后立即读的 Lead 状态 | `running`（见下「读法」） |

证据文件：`evidence/bl05-real.json`。

## 读法（两处不冒充）

1. **「取消后 Lead 仍是 `running`」不是缺陷**：成员收尾会写一条完成通知进 Lead 的 Inbox（C-07 既有行为），`_run_turn` 收尾时按「团队消息优先」开下一轮真实模型轮。取消只结束**那一轮**、不结束会话（`host-api`「取消只结束当前轮」），所以紧接着读到 `running` 是通知轮。mock 判据 C1 等它回到 `idle` 后才断言，真实端点这一场只读了一瞬间，因此如实记 `running`，不写 `idle`。
2. **真实端点这一场不替代门禁**：四道门禁与本 change 的六条判据由 mock 判据负责；这一场只证明「级联在真实 provider 上照样发生」。

## 与 mock 判据的差异

- mock 判据里成员与根共用 fixture 的 `bash` 慢命令；真实端点里两者都是模型自己选的 `bash`（提示词里把命令写死），所以「谁先跑到工具执行」不由测试决定，脚本用轮询等两边都到齐再取消。
- 真实端点的成员收尾要等它自己的 `bash` 进程收掉（取消一条**已在跑**的命令是既有语义），所以脚本给成员收尾留了 120 s 上限；实测远小于它。

## 复跑注意

- 端点不可用（无密钥 / 代理不通）时如实记 BLOCKED，不冒充 PASS；本机 2026-12-22 实测可用。
- 脚本用 `tempfile.TemporaryDirectory()` 每次都建新的工作区与会话目录，不写仓库、不碰既有日志。
