# subagent-live-control UAT 证据（C-02）

**执行者/判决者**：测试工程师 Agent（独立会话、独立上下文，非实现者）。
**对象**：`change/subagent-live-control-impl@27e6054`（远端 head 核对一致：`git ls-remote` → `27e6054bfbd3277b314d779e1cb0f1499b46608d`）。
**时间**：2026-12-20 23:0x–23:2x（Asia/Shanghai）。
**结论**：**PASS**（U1–U6 全绿；真实端点 spot-check 全绿；真实 web 控制面 + Chromium 观察全绿）。判决与逐项实测见
[UAT 观察表](../subagent-live-control-uat.md)。

## 环境（measured）

| 项 | 值 |
| --- | --- |
| 宿主 | 真实 `uv run --frozen minihns host --http` 子进程（非 pytest 夹具、非进程内桩） |
| 控制面 | 真实 `minihns web --static-dir shell/dist`（`shell` 用 `npm ci && npm run build` 现构建） |
| 浏览器 | Playwright 驱动的真实 Chromium `159.0.8154.6`（headless） |
| 模型（mock 场） | `--provider mock` + 自写 fixture（父派一个/两个子会话，子跑 `bash sleep 30`/`sleep 12`） |
| 模型（真实端点场 4.1） | OpenRouter `qwen/qwen3.8-27b`，显式 `--proxy http://127.0.0.1:18080` |
| 基线对照 | git worktree `4212ba8`（父 exp 基线，独立 venv），同一次普通委派采集父 SSE |
| 驱动 | `scripts/uat_host.py`（U1–U6）、`scripts/uat_web_control.mjs`（web/Chromium）、`scripts/real_endpoint_spotcheck.py`（4.1）、`scripts/baseline_capture.py`（基线帧） |

## 证据清单

```
mock/run-a/  run-b/          两轮完整 U1–U6（每轮独立宿主进程）的判据 JSON
mock/run-a|run-b/<场景>/     该轮的宿主日志与父/子 durable 日志（*.jsonl）
mock/baseline/              4212ba8 上同场景的父 SSE 帧与 tool/result（U5 逐帧对照用）
web/                        web 控制面 + Chromium 观察：web-observation.json、三张截图、host/web 日志
real/                       4.1 真实端点 spot-check：real-endpoint.json、host 日志、父/子 durable 日志
scripts/                    四个驱动脚本（只读观测，不改产品代码）
```

复跑要点：`mock` 场用 `uv run --frozen python scripts/uat_host.py`（`UAT_WORK` 可指到临时目录）；
web 场先 `cd shell && npm run build`，再 `node ../docs/verification/subagent-live-control-uat-evidence/scripts/uat_web_control.mjs`；
4.1 场需要 `OPENROUTER_API_KEY` 与可达代理，`uv run --frozen python scripts/real_endpoint_spotcheck.py`。

## 判据之外的观察（不计入 U1–U6 判决）

1. **取消落在哪个边界不稳定，语义一致**：mock 场这次落在 `bash` 执行中（子日志有 `tool/cancelled`），真实端点落在派发之前（`tool/result.outcome = ABORTED_BEFORE_DISPATCH`）。UAT 判据没有钉具体边界，两条都合规。
2. **U5 的「父 SSE 帧序列与基线逐帧一致」按结构比对**：16 帧逐帧对齐 event 名与 `data` 键集合，值随会话 id / 时间 / 子 id 变化，未比字面值。基线侧是 `4212ba8` 独立 worktree 的同场景实跑，不是手写期望。
3. **U4 第二个请求这次走的是 202 分支**（仍命中活条目）；200 分支由 U3「已收尾子」同一路径覆盖，两者都合法。
4. **壳的工具卡默认折叠**：父 transcript 里只看到「已完成，用时 1 秒 / 已协调子代理」与「1 个工具 · 有正文」，`（ABORTED）` 摘要句需展开步骤才可见。这是壳既有的折叠行为，不是 C-02 的可观察面（U2 的判据在 durable `tool/result` 载荷上，已由 HTTP/日志侧钉住）。
5. **未触碰**：`src/**`、`tests/**`、`main`、任何合并动作；本目录与 `docs/verification/subagent-live-control-uat.md` 是唯一写入面。
