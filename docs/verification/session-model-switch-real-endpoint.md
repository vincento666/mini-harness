# session-model-switch：真实端点验收

**日期**：2026-12-14。**执行者**：实现者（门禁之外的「真实那一半」，ADR-0024）。
**端点**：OpenRouter（`docs/reference/verification-endpoint.md`），出口走显式 `--proxy http://127.0.0.1:7897`。

## 场次

| # | 动作 | 观察 | 结论 |
|---|---|---|---|
| 1 | 用 `openrouter` / `qwen/qwen4-35b-a3b` 建会话，发「只回一个词：ok」 | `model/request`：`provider=openrouter`、`model=qwen/qwen4-35b-a3b`、`base_url=https://openrouter.ai/api/v1`、`api_key_env=OPENROUTER_API_KEY`、`window=128000`、`reserve=8192`；回答 `ok` | PASS：字段与真实端点一致，密钥值不在日志里 |
| 2 | `POST /sessions/{id}/model` 切到 `qwen/qwen3.8-27b` | 200，`selection` 回显解析值（`window/reserve` 沿用 128000/8192）、`applies=next_turn`、`cursor=23` | PASS |
| 3 | 同一会话再发「只回一个词：好」 | 新 `model/request.model=qwen/qwen3.8-27b`；回答 `好` | PASS：模型真的换了，不只是回显 |

完整脚本只落在 `/tmp`（一次性），日志在 `.tmp/verify/session-model-switch/sessions/04907365ae7b4f9a9a66381223a46d16.jsonl`（未入库）。

## 缺口

- `DEEPSEEK_API_KEY` 在本机未设置，`deepseek` 预设那一场**未跑**（tasks 9.2 的 deepseek 半边）。按 `docs/reference/verification-endpoint.md`，2026-12-07 起 deepseek 已不再当验收端点；本 change 的切换语义与 provider 名字无关，OpenRouter 一场覆盖了同一代码路径。若需要补齐，设好密钥后对 `deepseek` 复用同一脚本、把 `--provider/--model` 与切换体里的 model 换成 deepseek 的两个模型即可。
