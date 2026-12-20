# subagent-live-registration 真实端点验收（BLOCKED）

**日期**：2026-12-20（重建稿，按 B 修正）。**状态：BLOCKED（缺 provider 密钥，未跑任何真实会话）**。**重建说明**：原提交 `17ab62b` 在本 sandbox 已丢失；本文件从 `edba530` 重建，只记录本轮实际执行的脚本探针，不冒充原记录，也不推定通过。

## 入口与运行方式

主记录入口是仓库内的实际脚本：

- 路径：`scripts/real-endpoint-verify.py`
- mode：`100644`（不可执行）；必须用 `python scripts/real-endpoint-verify.py ...` 调用，不能写 `./scripts/real-endpoint-verify.py`
- 脚本只依赖标准库；判据是「远端 `<base-url>/models` 真返回非空列表 + 宿主会话回一圈 + 事件回放出现非空 `model/response`」

`minihns run` 是 CLI 侧另一个入口（`pyproject.toml:15-16` 的 console script），只作备注，不能替代本脚本记录。

## usage 与参数

实际 `--help`：

```text
usage: real-endpoint-verify.py [-h] --host-url HOST_URL
                               --provider {openai,deepseek,openrouter}
                               --base-url BASE_URL --token-env TOKEN_ENV
                               [--host-token-env HOST_TOKEN_ENV]
                               [--model MODEL] --evidence-out EVIDENCE_OUT

真实端点验证（远端模型列表 + 宿主会话）
```

| 参数 | 必填 | 实际语义 |
| --- | --- | --- |
| `--host-url` | 是 | 已启动的 mini-harness host 地址，例如 `http://127.0.0.1:19410` |
| `--provider` | 是 | `openai` / `deepseek` / `openrouter` |
| `--base-url` | 是 | OpenAI 兼容端点地址，例如 `https://api.deepseek.com` |
| `--token-env` | 是 | provider 密钥所在环境变量名，例如 `DEEPSEEK_API_KEY` |
| `--host-token-env` | 否 | host Bearer token 的环境变量名，默认 `MINIHNS_HOST_TOKEN` |
| `--model` | 否 | 不传时从远端 `/models` 列表里挑一个对话模型 |
| `--evidence-out` | 是 | 通过时写证据 JSON 的路径 |

## 退出码约定

| 退出码 | 含义 | 实际落点 |
| --- | --- | --- |
| `0` | 通过：远端模型列表、建会话、消息、`model/response` 全部满足，证据写出 | `main()` 末尾打印「真实端点验证通过：...」并 `return 0` |
| `1` | 断言失败：`REAL_ENDPOINT_FAILED: ...` | 捕获 `VerifyFailure`、证据形状不合法两处 |
| `2` | 参数 / 环境错误：`CONFIG_ERROR: ...`，或 argparse 缺必填参数 | `L247`：`--token-env` 指向的变量为空；`L251`：`--host-token-env` 指向的变量为空 |

## 环境检查

```bash
env | rg '^(DEEPSEEK_API_KEY|MINIHNS_API_KEY|OPENROUTER_API_KEY|MINIHNS_HOST_TOKEN)='
```

实际输出：无（相关变量均未设置）。未打印任何密钥值。

## 实际探针：缺 `DEEPSEEK_API_KEY`

实际命令（cwd `/tmp/mh-1.1-reconstruct`）：

```bash
env -u DEEPSEEK_API_KEY -u MINIHNS_HOST_TOKEN -u MINIHNS_API_KEY -u OPENROUTER_API_KEY \
  python scripts/real-endpoint-verify.py \
    --host-url http://127.0.0.1:19410 \
    --provider deepseek \
    --base-url https://api.deepseek.com \
    --token-env DEEPSEEK_API_KEY \
    --evidence-out /tmp/mh-1.1-real-blocked/script-evidence.json
```

实际结果：

- 退出码：**2**
- stdout：空
- stderr 原文：

```text
CONFIG_ERROR: 环境变量 DEEPSEEK_API_KEY 为空
```

- `/tmp/mh-1.1-real-blocked/script-evidence.json`：不存在（脚本在参数 / 环境检查处退出，未发请求、未写证据）

该结果与 `L247` 的约定一致；没有把它当作真实端点通过，也没有继续构造 R1–R3 的结果。

## R1–R3 场次（未跑，留骨架）

| 场次 | 要验的值 | 实际 |
| --- | --- | --- |
| R1 | 真实端点下远端 `/models` 非空，父会话派发一个子会话并完成 | **未跑（缺 key）** |
| R2 | 子会话运行中 `GET /sessions` 与 `GET /sessions/{id}` 能查到 `status == "running"`、`parent_session_id`、`depth == 1` | **未跑（缺 key）** |
| R3 | 子会话收尾后同一 `session_id` 收敛为 `ended` 且只出现一次；父 SSE 不混入子帧 | **未跑（缺 key）** |

未跑场次不填「期望 = 实际」，不把退出码 2 或任何 mock 结果当成 R1–R3 的通过证据。

## 结论

**BLOCKED**：本机没有 provider 密钥，实际脚本只能走到 `CONFIG_ERROR` / 退出码 2；R1–R3 一场未跑，1.1 的真实端点那一半未完成，归档条件不满足。解除阻塞需要：启动 host、提供对应 provider 的密钥与 `MINIHNS_HOST_TOKEN`，再按上表 R1–R3 用脚本重跑并保存 `--evidence-out` 证据。
