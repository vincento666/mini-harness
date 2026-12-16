# shell-resume-on-open：真实端点验收

- 时间：2026-12-15（GMT+8 22:20 前后）
- 栈：真实 `minihns host`（`--provider openrouter --model qwen/qwen3.8-27b`，经 `$HTTPS_PROXY` 出口）+ `minihns web` + 重建后的 `shell/dist`（`npm run build`）
- 端点：host `127.0.0.1:19571`、web `127.0.0.1:19581`；工作区 `/tmp/v6-real2/ws`、会话目录 `/tmp/v6-real2/sessions`
- 脚本：临时 Node/Playwright 脚本（U1/U3/U5，已清理）；证据 JSON 存 `/tmp/real-verify-*.json`（运行期快照）
- 注：子会话场景复用此前真实 OpenRouter 子代理跑出来的日志（`34005dd8` 父 + `5c581a6b`/`ca9c4242`/`e7545844` 子）复制进本 host 的 session-dir；父日志补一条 `session/end`（与 `DELETE` 关闭同形）以便被磁盘索引列出。子会话内容与 `parent_session_id`/`depth` 均为真实产物。

## U1 打开已结束顶层会话（同进程关闭）自动恢复并续聊

1. `POST /api/sessions`（workspace `/tmp/v6-real2/ws-real-c`）→ 201，发「请只回复一个字：好」→ 202，等 `status=idle && turns>=1`（真实模型回复落地：`model/response@39` 文本含「好」）。
2. `DELETE /api/sessions/{id}` 关闭（200）。
3. 浏览器打开 `session-item-{id}`：记录该会话请求序列为
   `POST /resume` ×1 → `GET /events?snapshot=1` → `GET /events`（无游标）→（用户发送后）`POST /messages`。
   `/history/events` 调用数 **0**；`readonly-badge` / `composer-ended` / `composer-resume` 均 0；`composer-input` 自动恢复后可用；历史消息行 2 行。
4. 壳内发送「请只回复：收到」→ 真实模型第二轮回复 `model/response@63`「收到」；`turns` 2；画布消息行 2 → 4，新用户消息「请只回复：收到」可见。

**判决：PASS**（自动恢复恰一次、成功路径不走 `/history/events`、续聊真实可达）

## U3 自动恢复失败（真实 `WORKSPACE_MISSING`）→ 重试成功

1. 新建会话（workspace `/tmp/v6-real2/ws-real-missing`）后 `DELETE` 关闭；删除其工作区目录；**重启 host**（模拟跨重启磁盘索引会话 + 目录被删）。
2. 浏览器点击该会话：真实宿主返回 `409 WORKSPACE_MISSING`，`resume-error` 显示
   「WORKSPACE_MISSING: 恢复的工作区不存在：/private/tmp/v6-real2/ws-real-missing（目录被删时不静默重建，请显式给 --workspace）」；
   `composer-input` 禁用、placeholder「会话已结束」；无 `readonly-badge` / `composer-ended` / `composer-resume`；回退 `GET /history/events?from=0` 正常返回。
3. 重建工作区目录后点 `resume-retry`：第二次 `POST /resume` → 成功（随后 `GET /events?snapshot=1` + 无游标 `/events`），`composer-input` 可用、`resume-error` 消失。

**判决：PASS**（按 `code` 分类显示真实错误、失败可回退历史、重试转活）

## U5 子代理子会话只读查看

1. 真实父会话 `34005dd8…`（真实子代理跑过 2 轮、子会话 `5c581a6b…` 等 3 个 `depth=1` 已收尾）。
2. 点开父会话 → 会话头「子代理（3）」目录 → 点子会话 `5c581a6b…`：
   - 请求只有 `GET /api/sessions/{child}/history/events?from=0`，**无 `/resume`、无 `/events` 活流**；
   - `composer-input` 禁用、placeholder「子代理会话（只读查看）」；
   - 历史消息行可见（真实子代理问题/回答）；
   - 无 `readonly-badge` / `composer-ended` / `composer-resume`。

**判决：PASS**（子会话按 `depth` 只读查看、不自动恢复）

## 环境限制说明

- 真实模型出口必须显式 `--proxy "$HTTPS_PROXY"`（host 不读 `HTTP_PROXY` 环境变量）。
- 旧 UAT 宿主（19551/19561）会话创建已因 WorkBuddy 外层沙箱的 broker 连接过期报 `INTERNAL`，本轮改用新起的 host/web（19571/19581）复验；行为判据不变。
