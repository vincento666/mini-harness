# subagent-live-registration 真实端点验收（PASS）

**日期**：2026-12-21（C-09 补跑；**本分支基线 `exp/agent-team-0.1.5@6ad2b75`**）。**状态：PASS**——远端模型列表、宿主回圈与「父派子 → 运行中可查 → 收尾收敛」在真实端点（DeepSeek `https://api.deepseek.com`，模型 `deepseek-flash`）跑通。**重建说明**：原记录 `17ab62b` 已丢失；2026-12-20 从 `edba530` 重建时判 **BLOCKED（缺 provider 密钥）**（探针原文保留在文末）；2026-12-21 先在 C-09 线补跑，再在 `exp@6ad2b75` 上重跑一遍，本文件记的是 **exp 这棵树上的实测**。

## 环境与出口

| 项 | 实际 |
| --- | --- |
| 密钥 | `DEEPSEEK_API_KEY` 已设置（不打印、不落盘；`OPENROUTER_API_KEY` 也在，未使用） |
| 宿主 token | `MINIHNS_HOST_TOKEN`，本轮用 `secrets.token_hex(24)` 生成（48 字符） |
| 出口 | **必须显式 `--proxy`**：本 sandbox 的 `HTTP(S)_PROXY` 指向 `http://127.0.0.1:18080`；harness 按 ADR-0006 只认 flag（`trust_env=False`），直连会 120 s 后 `PROVIDER_TIMEOUT`（见下「失败形态」） |
| 工作区 / 会话目录 | `/tmp/mh-c09-ws`、`/tmp/mh-c09-sessions` |
| 围栏 | `--sandbox read-only --yes` |

启动命令（token 打码；`--proxy` 用环境变量占位，不写真实地址）：

```bash
MINIHNS_HOST_TOKEN=*** uv run --frozen minihns host \
  --workspace /tmp/mh-c09-ws --session-dir /tmp/mh-c09-sessions \
  --provider deepseek --base-url https://api.deepseek.com --model deepseek-flash \
  --api-key-env DEEPSEEK_API_KEY --proxy "$HTTPS_PROXY" \
  --http --port 19411 --host 127.0.0.1 --sandbox read-only --yes
```

`GET /health` 实测：

```json
{"protocol": 1, "sessions": 0, "features": ["delta", "chunks"], "capabilities": {"allow_danger_full_access": false, "allow_auto_approval": false, "max_sessions": 4, "queue_depth": 1, "approval_timeout_seconds": 300}}
```

## 探针 1：`scripts/real-endpoint-verify.py`

```bash
export MINIHNS_HOST_TOKEN=***
python3 scripts/real-endpoint-verify.py \
  --host-url http://127.0.0.1:19411 --provider deepseek \
  --base-url https://api.deepseek.com --token-env DEEPSEEK_API_KEY \
  --model deepseek-flash --evidence-out /tmp/mh-c09-evidence/script-evidence.json
```

退出码 **0**，stdout 原文：

```text
真实端点验证通过：source=remote provider=deepseek model=deepseek-flash models=2 session=220fdecc response='可用'
```

证据 JSON 原文：

```json
{
  "source": "remote",
  "provider": "deepseek",
  "base_url": "https://api.deepseek.com",
  "key_env": "DEEPSEEK_API_KEY",
  "model": "deepseek-flash",
  "model_count": 2,
  "models_sample": ["deepseek-flash", "deepseek-v4-pro"],
  "session_id": "220fdecc52db4fa6a064f517176136df",
  "response": "可用"
}
```

## 探针 2：R1–R3 场次

同一宿主上另起父会话，提示词要求模型调用 `subagent` 派一个子代理（`task` =「只回复两个字：可用」），全程轮询 `GET /sessions` 并按需 `GET /sessions/{id}`；父会话 `GET /events?from=0` 在后台收帧。探针脚本 `/tmp/mh-c09-r1r3.py`（只在 `/tmp`，不入库；副本见共享盘 `evidence/r1r3-probe.py`），证据 `/tmp/mh-c09-evidence/r1r3-evidence.json`。

| 场次 | 要验的值 | 实测 |
| --- | --- | --- |
| R1 | 父派子成功，运行中就能在 `GET /sessions` 查到 | 父 `8675b4e70cc44d2c81861d6d27a96648`，子 `f74e295175ac469294ac6829b543ad94`；运行中条目：`status="running"`、`parent_session_id`=父、`depth=1`、`title="只回复两个字：可用"`、`last_seq=4`、`turns=1` |
| R2 | 列表与详情同形、`last_seq` 随子日志增长、查询不写记录 | 详情与列表逐项相同；**条目形状 = 1.1 的九键 + `parent_tool_call_id`**（第十键由 `subagent-live-entry-shape` 加入，见下）；`last_seq` 4 → 8；**收尾后**两次 `GET`（间隔 1.5 s）子日志字节 `7057 == 7057` 且详情逐项相等 |
| R3 | 收尾后同一 id 收敛为 `ended` 且只出现一次；父 SSE 不混子帧 | 列表里该子会话恰好 1 条、`status="ended"`、`last_seq=8`；父 SSE 共 115 个 durable 帧，**0 帧**的 `session_id` 等于子 id；父日志 0 条记录的 `session_id` 等于子 id |

**条目形状的口径变化（重要）**：1.1 冻结的是九键、且明写「`GET /sessions` 与 `GET /sessions/{id}` MUST NOT 返回 `parent_tool_call_id`」；本分支已含 `subagent-live-entry-shape`，该字段被**加法**加入，运行中与收尾后都是十键。所以本记录把判据写成「九键，或九键 + `parent_tool_call_id`」，两种都算通过；**不把十键当成 1.1 的判据**，也不据此改写 1.1 的结论。

`turns` 说明：本基线（含 1.2 的 `62aa933`）运行中 `turns` 是现算值，实测 `1` 与该子日志的 1 条 `turn/start` 相等；1.1 当时冻结的 `turns == 0` 只对那一版实现成立（见 `subagent-live-registration-dsh-review.md` 的「按 `cc714f1` 重核」与「按 exp 重核」）。

判据清单（脚本逐项打印，15/15 PASS）：

```text
PASS R1_child_created          PASS R1_running_status      PASS R1_parent_id
PASS R1_depth_one              PASS R1_title_from_task     PASS R2_detail_matches_list
PASS R2_entry_shape            PASS R2_turns_matches_turn_start
PASS R2_last_seq_grows         PASS R2_ended_query_does_not_write
PASS R2_ended_query_stable     PASS R3_converges_ended_once
PASS R3_same_id                PASS R3_parent_stream_clean
PASS R3_parent_log_no_child_records
```

**父日志里出现子 id 不算泄漏**：父会话的 `tool/result` 与随后 `context/assembled` 的 payload 里出现子 `session_id`（工具结果正文「子会话 <id> 结束…」），这是父自己的记录；判据钉的是「父日志 / 父 SSE 里没有 `session_id == 子` 的记录」。

## 失败形态（本轮实测，留档）

1. **不带 `--proxy`**（宿主按 `trust_env=False` 直连）：父会话在 `t+120 s` 写 `error/model` `PROVIDER_TIMEOUT`，`step/end.stop_reason = NETWORK_ERROR`，原文 `无法联网：https://api.deepseek.com 超时`。这与 `AGENTS.md`「出口只走显式 `--proxy`」一致，不是 provider 故障。
2. **`MINIHNS_HOST_TOKEN` 短于 32 字符**：宿主启动即退出，`INVALID_ARGUMENT: MINIHNS_HOST_TOKEN 未设置或短于 32 字符`（用 `c09-token` 复现过）。

## 历史：2026-12-20 BLOCKED 探针（原文要点）

当时 `DEEPSEEK_API_KEY` / `MINIHNS_HOST_TOKEN` 均未设置，脚本走到参数 / 环境检查即退出：

```text
CONFIG_ERROR: 环境变量 DEEPSEEK_API_KEY 为空
```

退出码 **2**，无 stdout，未发任何请求、未写证据；R1–R3 一场未跑。该判断在当时成立，现已被本文件上半部分取代。

## 结论

**PASS**：真实端点那一半（R1–R3）在 DeepSeek 真实端点上跑通，命令、退出码与关键输出均在上文；不把脚本退出码 0 或 mock 结果冒充 R1–R3 的通过证据——两者是分开跑、分开记的。
