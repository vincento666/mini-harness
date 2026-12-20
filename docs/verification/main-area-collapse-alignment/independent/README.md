# 独立 UAT 证据包（2026-12-19）

本目录只放证据，不是产品测试：`review-uat.spec.ts.txt` 与 `playwright.review.config.ts.txt` 是独立验收脚本的文本副本，未加入仓库门禁。

## 栈

```bash
# 依赖：Python 3.12 + uv.lock 冻结，避免镜像缺 aiohttp 3.14.5
UV_PYTHON=3.12 uv sync --frozen --default-index https://pypi.org/simple

# 壳构建
cd shell && npm ci && npm run build

# 验收 host / web（会话目录里放本目录 fixtures/*.jsonl）
MINIHNS_HOST_TOKEN='uat-host-token-0123456789abcdef0123' \
  uv run --project .. minihns host --http --port 19451 \
  --allow-auto-approval --workspace /tmp/uat-collapse/ws \
  --session-dir /tmp/uat-collapse/sessions

MINIHNS_HOST_TOKEN='uat-host-token-0123456789abcdef0123' \
  MINIHNS_WEB_TOKEN='uat-web-token-0123456789abcdef0123' \
  uv run --project .. minihns web --port 19461 \
  --upstream http://127.0.0.1:19451 --static-dir dist

# 独立用例（把 .txt 还原成 e2e/_review-uat.spec.ts 与 playwright.review.config.ts 后）
npx playwright test -c playwright.review.config.ts
```

## 夹具

- `fixtures/ababababababababababababababab01.jsonl`：`ABORTED` 收口，轮内本有思考 + 工具行，用于验证「已停止」静态行不渲染子行。
- `fixtures/d00d0000000000000000000000000002.jsonl`：`read` 基线 + `write`（`+4 −1`）+ 长 URL / 320 字符无空格串，用于工具计数、长串断行、完成标题。
- `fixtures/c0c0c0c0c0c0c0c0c0c0c0c0c0c00003.jsonl`：含 `compaction/summary` 与 `error/context`，用于压缩行与事件页签。
- `fixtures/10a910a910a910a910a910a910a91004.jsonl`：压缩摘要内含长 URL / 长串，用于展开体断行。

夹具由 `make_fixtures.py` 生成；会话 id 必须是 32 位小写十六进制（否则 host 返回 `INVALID_ARGUMENT`）。

## 截图

- `stopped-row.png`：「已停止」行，实测 `box-shadow: none`，看不到底部发丝线。
- `done-collapsed.png` / `done-expanded.png`：完成轮折叠 / 展开，同样看不到标题底部发丝线；统计单行。

## 原始数值

`results.json` 的 `T1`–`T5` 对应：已停止、工具计数/长串/hover/focus、压缩与事件、长摘要、助手消息头。


## 2026-12-19 round 2（修复后复验）

- 复验 head：`change/collapse-core` `38d63c8`、`change/collapse-e2e` `d2edbea`（证据分支 merge 后 `f30af01`）。
- 独立脚本新增断言：完成行与「已停止」行 `box-shadow` 含 `inset/-1px`；事件行 `background=rgba(0,0,0,0)`、四边 `0px`、圆角 `0px`、箭头到标题 `6px`、hover 无底色无下划线。
- 结果：独立用例 **5/5 passed**；`collapse-rows.spec.ts` **4/4 passed**；全量 Playwright **87 passed / 5 skipped**；vitest **737 passed**。
- 原始结果与截图：`results.json`、`round2/`（`gates.txt`、四张截图、四个日志）。
