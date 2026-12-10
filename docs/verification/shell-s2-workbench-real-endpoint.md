# shell-s2-workbench — 真实端点验收

**状态**：完成。**日期**：2026-12-10。**端点**：OpenRouter `qwen/qwen4-35b-a3b`。**会话**：`99ebb8ba731e46aa93fc2b90ecd9abc0`（workspace `/private/tmp/s2-uat/ws`）。**判据**：UAT 场次手册 `shell-s2-workbench-uat.md`；本文记录真实会话的 durable 证据与壳内断言结果。**密钥**：只从 `~/.config/minihns/openrouter.env` 载入，未打印、未写入任何文件。

## 1. 环境起法

```bash
set -a; . "$HOME/.config/minihns/openrouter.env"; set +a
MINIHNS_HOST_TOKEN=<本地任意 ≥32 字符串> \
uv run minihns host --http --port 19511 --provider openrouter \
  --model qwen/qwen4-35b-a3b --allow-auto-approval \
  --session-dir /tmp/s2-uat/sessions --workspace /tmp/s2-uat/ws

MINIHNS_HOST_TOKEN=<同上> MINIHNS_WEB_TOKEN=<本地任意 ≥32 字符串> \
uv run minihns web --port 19521 --upstream http://127.0.0.1:19511 --static-dir shell/dist
```

真实会话经 HTTP API 创建并投递指令（`Authorization: Bearer <host token>`）：

```bash
POST /sessions            {"workspace":"/tmp/s2-uat/ws","approval":"auto"}
POST /sessions/<id>/messages  {"content":"..."}   # 多轮补齐场景
GET  /sessions            # 轮询到 status=="idle"
POST /sessions/<id>/resume    # 只读回放测试会先 DELETE，再跑前复原
```

壳内断言用临时配置 `shell/playwright.real.config.ts`（baseURL `http://127.0.0.1:19521`，不启 webServer）与 `shell/e2e-real/s2-real.spec.ts`，命令：

```bash
cd shell && npx playwright test --config playwright.real.config.ts --reporter=line
# 4 passed
```

临时配置与用例跑完已删除；断言只钉 `data-testid` 与可见文案。

## 2. 真实会话的 durable 证据

| 事实 | 证据（session `99ebb8ba…` JSONL） |
|---|---|
| Goal 建目标并自动续跑 | `goal/updated` seq 775（active, max_rounds=2, rounds_started=0）；`user/message.source={"kind":"goal","round":1,"revision":1}` seq 917；`rounds_started=1` seq 920 |
| 目标轮 2 与用尽 | `source.round=2` seq 992；`rounds_started=2` seq 995；seq 1108 `phase=blocked, blocked_reason={"code":"round-limit","message":"轮次已用尽（2/2）"}` |
| 目标完成态 | 另有目标 `g929c3db208bd` 在人类轮内被模型 `update_goal complete`（seq 413） |
| Todo 整表替换 | seq 256（2 待办/1 进行中）→ seq 417（3 完成）；seq 779/945/1052 为第二个目标的三轮整表；seq 1439 为最后一轮混合表（1 完成/1 进行中/1 待办） |
| write 无基线 | `write out/report.md` seq 257，4 行内容；后续 read 前无基线 |
| edit 基于 read 基线 | `read` 之后 `edit` seq 317（old=`第二行内容` → new=`第二行内容（已修改）`），壳侧行内 diff `+1 −1` |
| 围栏 | `tool/result` seq 1148 `DENIED_BY_FENCE`；`error/fence` seq 1149 `code=OUTSIDE_WORKSPACE`, `raw_path=../escape.txt` |
| 工件 | `present/artifact` seq 297（out/report.md, 报告）、1312（out/pic.png, 图片）、1314（out/blob.bin, 二进制） |
| 内链 | 助手正文 seq 1344：`报告见 [报告](out/report.md#L1)` |

## 3. 壳内断言结果

| 断言 | 结果 |
|---|---|
| 右栏默认折叠；展开后 goal-summary 显示 `多轮目标验证` / `2/2` / `已阻塞` | PASS |
| `turn-round-divider` 2 条，逐字 `[轮 1/2]`、`[轮 2/2]`；`goal-banner` 含「已用尽」 | PASS |
| 无 `<goal_round>` 用户气泡 | PASS |
| Todo 折叠头逐字 `1 完成 · 1 进行中 · 1 待办`；3 条；in_progress 指示器 `animate-spin`；completed 无 `line-through` | PASS |
| write 行 `+4 −0`；「查看变更」→ 代码变更页，`没有读取基线，无法比较`，删除行数为 0 | PASS |
| edit 行 `+1 −1`，行内 diff 含 `−第二行内容` 与 `+第二行内容（已修改）` | PASS |
| 围栏卡「只能读写会话工作区内的路径」+ `OUTSIDE_WORKSPACE`，同 `tool_call_id` 的 write 工具卡为 failed；无 `OUTSIDE_WORKSPACE` 全局 error-row | PASS |
| 3 张工件卡；文本卡 → 工件页源码；png → `file-image` 的 `src` 为 `blob:`；`out/blob.bin` → `不支持的类型，在终端打开` | PASS |
| 内链点击 → 文件页，`file-line[data-line=1]` 高亮 | PASS |
| `@` 弹说明、Escape 关闭、草稿 `@` 保留 | PASS |
| 右栏页签刷新后保持；第二个会话默认折叠；切回后恢复 | PASS |
| 关闭会话后重开：composer 只读、无保存/回滚按钮、工件/围栏/目标/轮次仍渲染、无 `GET /projections/todos` | PASS |

## 4. 观察与偏差

- 真实模型对「严格按顺序调用工具」的指令配合良好；目标轮与 `todo` 更新均由模型真实调用产生，未使用 mock 帧。
- 一次 UAT 尝试中出现过一个 `turn/end.stop_reason=ABORTED`（`error/abort` detail「取消被置位」，seq 1408 附近）：该轮由壳内 composer 发出后约 2 秒被取消，未能复现；同一会话随后 resume 后连续多轮正常（含 seq 1439 的混合 todo 轮）。该 `ABORTED` 会在画布留下一条 `error-row`，与围栏无关，故 U7 的断言按 `data-code=OUTSIDE_WORKSPACE` 判定「围栏不产生全局 error-row」。
- 测试用例按「会话已 resume 为 idle」的前提跑；最后一个用例会 `DELETE` 会话做只读回放，因此重跑前需 `POST /sessions/<id>/resume`。
- 截图未落盘；断言结果与 Playwright trace 在运行时校验后随临时文件删除。

## 5. 结论

真实端点下 S2 工作台的核心事实全部跑通：多轮 goal（2/2、轮次用尽横幅）、Todo 整表替换与进行中指示器、write/edit 的无基线/基线 diff、围栏五码中的 `OUTSIDE_WORKSPACE`、文本/图片/未知类型工件、内链定位、右栏持久化与只读回放。总判决见 UAT 场次手册：`PASS`。

## 6. durable 帧快照

另起一个真实会话 `6965a6ea0e844759bb07bd5fff09b638`（同一端点/模型），指令要求 `create_goal(max_rounds=2)` + todo + write/read/edit，并禁止 `update_goal complete`；实跑得到 2 轮目标后 `round-limit`。用 `shell/scripts/capture-fixture.mjs` 过滤成 25 条 durable 帧，落到 `shell/tests/fixtures/s2-goal-real.jsonl`，由 `shell/tests/core/fixture.test.ts` 断言 Todo、`[轮 1/2]`/`[轮 2/2]`、`blocked/round-limit`、`notes2.txt` 的变更与非法 payload 容错。
