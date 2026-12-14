# session-model-switch：真实端点验收

**日期**：2026-12-14。**执行者**：实现者（门禁之外的「真实那一半」，ADR-0024）。
**端点**：OpenRouter（`docs/reference/verification-endpoint.md`），出口走显式 `--proxy http://127.0.0.1:7897`；deepseek 直连（人裁：deepseek / openrouter qwen4 任一端点通过即可）。

## 场次（OpenRouter）

| # | 动作 | 观察 | 结论 |
|---|---|---|---|
| 1 | 用 `openrouter` / `qwen/qwen4-35b-a3b` 建会话，发「只回一个词：ok」 | `model/request`：`provider=openrouter`、`model=qwen/qwen4-35b-a3b`、`base_url=https://openrouter.ai/api/v1`、`api_key_env=OPENROUTER_API_KEY`、`window=128000`、`reserve=8192`；回答 `ok` | PASS：字段与真实端点一致，密钥值不在日志里 |
| 2 | `POST /sessions/{id}/model` 切到 `qwen/qwen3.8-27b` | 200，`selection` 回显解析值（`window/reserve` 沿用 128000/8192）、`applies=next_turn`、`cursor=23` | PASS |
| 3 | 同一会话再发「只回一个词：好」 | 新 `model/request.model=qwen/qwen3.8-27b`；回答 `好` | PASS：模型真的换了，不只是回显 |

完整脚本只落在 `/tmp`（一次性），日志在 `.tmp/verify/session-model-switch/sessions/04907365ae7b4f9a9a66381223a46d16.jsonl`（未入库）。

## 场次（deepseek，2026-12-14 补跑）

用户授权后从 DSH 本地凭据取用 `DEEPSEEK_API_KEY`（只在进程内读取，仅注入 host 子进程环境与请求头，未写进仓库/文档）。

| # | 动作 | 观察 | 结论 |
|---|---|---|---|
| 1 | 用 `deepseek` / `deepseek-flash`（`https://api.deepseek.com`，直连 200）建会话，发「只回一个词：ok」 | `model/request`：`provider=deepseek`、`model=deepseek-flash`、`api_key_env=DEEPSEEK_API_KEY`、`window=128000`、`reserve=8192`；回答 `ok` | PASS |
| 2 | 切到 `deepseek-v4-pro`，同时带 `window=64000 / reserve=2048` | 200，`selection` 回显 `deepseek-v4-pro` + `64000/2048`、`applies=next_turn`、`cursor=11` | PASS：窗口随选择一起生效 |
| 3 | 再发「只回一个词：好」 | 新 `model/request`：`model=deepseek-v4-pro`、`window=64000`、`reserve=2048`；回答 `好` | PASS |

## 缺口

无。人裁口径为「deepseek / openrouter qwen4 任一端点通过」，两场现已都通过。
