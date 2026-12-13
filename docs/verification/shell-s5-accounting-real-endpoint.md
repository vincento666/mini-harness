# shell-s5-accounting：真实端点验收

日期 2026-12-13。真实上游：`openrouter` / `deepseek/deepseek-chat`（`OPENROUTER_API_KEY` 来自环境变量），不经代理。
host：`minihns host --http --port 19431 --provider openrouter --model deepseek/deepseek-chat --api-key-env OPENROUTER_API_KEY --workspace /tmp/s5-real/ws --session-dir /tmp/s5-real/sessions --static-dir shell/dist`；
web：`minihns web --port 19441 --upstream http://127.0.0.1:19431 --static-dir shell/dist`。
浏览器驱动：Playwright Chromium，只做用户动作（点「新会话」→ 输入并回车 → 开账单），不注入请求。

## 判据与实测

| 判据 | 实测 |
|---|---|
| 真实模型往返 | 用户「请只回复四个字：管账测试通过」→ 一轮一步，`output=5`，会话 `6a19dae51da74e42a7647e525c3113dd` |
| composer 速率 | 流式中 `…`，定稿后 `53 tok/s`（`data-state=settled`）；该模型不回报 `reasoning_tokens`，故按设计不出现「思考」分列 |
| 账单总量 | 面板显示 `输入 4829 / 缓存读 0 / 缓存写 0 / 输出 5`，1 轮 1 步 |
| 与 CLI 零误差 | `minihns usage 6a19dae51da74e42a7647e525c3113dd --session-dir /tmp/s5-real/sessions` 返回 `total {input_uncached:4829,cache_read:0,cache_write:0,output:5}`，step `t1` 一致 |
| 占用条 | 无 `session/start.window`（真实 host 默认未写 window）时不渲染占用条；不猜测分母 |
| 原始事件日志 | E2E 已覆盖全量历史端点与失败分支；真实会话未重复导出 |

会话日志：`/tmp/s5-real/sessions/6a19dae51da74e42a7647e525c3113dd.jsonl`。
截图：[shell-s5-accounting-real-endpoint.png](shell-s5-accounting-real-endpoint.png)。
