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

## 缺口（人裁后可接受）

- **验收判据是人裁的「deepseek / openrouter qwen4 任一端点通过」**（2026-12-14，用户口头裁决）：本场 OpenRouter `qwen/qwen4-35b-a3b → qwen/qwen3.8-27b` 已通过，deepseek 场**不需要**补跑。
- 仍未跑的原因留档：本机 `DEEPSEEK_API_KEY` 未设置；DSH 桌面端（`~/.dsh/.credentials.yaml` + `@deepseek-ai/dsh-desktop`）只存加密后的引用，进程环境里也没有明文密钥，故未从中取用。若以后要补，设好环境变量后复用同一脚本、把 `--provider/--model` 与切换体里的 model 换成 deepseek 的两个模型即可。
