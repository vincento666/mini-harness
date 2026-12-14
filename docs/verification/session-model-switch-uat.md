# session-model-switch：UAT 场次

执行者与判决者都不是实现者；本表由独立代理跑并独立判决。只有「切换是否真的换了模型」的体感、真实端点计费页这类确实需要人的场次才升级（先问人「继续代跑还是人来跑」）。

**执行**：独立 UAT 代理（非实现者），2026-12-14，分支 `change/session-model-switch`（HEAD `b9cb95b`）。
**U9 复跑**：同日，针对工作区里**未提交**的 U9 修复（`shell/src/core/model-menu.ts` 去掉内置候选、`Composer.tsx` 加 `model-current` 一行）重建 `shell/dist` 后复跑 U9，另加一场「有档案时只列档案」。首轮结论保留在下方「U9 首轮记录」，最终判决用复跑结果。
**判决**：同一代理独立给出，见「总判决」。

## 环境（实测）

**档案替换（与骨架不同，必须记清）**：本机没有 `DEEPSEEK_API_KEY`，骨架里的 D（deepseek，128000）/ O（openrouter，32000）换成**两个 OpenRouter 模型**，其余口径（D 大窗口、O 小窗口、缺密钥档）不变：

| 档案 | provider | model | window / reserve | api_key_env |
|---|---|---|---|---|
| **D**（骨架：deepseek／128000） | openrouter | `qwen/qwen4-35b-a3b` | 128000 / 8192 | `OPENROUTER_API_KEY` |
| **O**（骨架：openrouter／32000） | openrouter | `qwen/qwen3.8-27b` | 32000 / 2048 | `OPENROUTER_API_KEY` |
| **缺密钥** | openrouter | `qwen/qwen3.8-27b` | 无（沿用会话当前值） | `UAT_UNSET_KEY`（宿主进程里未设置） |

**令牌**：`minihns host` 要求 `MINIHNS_HOST_TOKEN` ≥ 32 字符（`MIN_TOKEN_LENGTH = 32`），任务书给的 `uat-host-token-0123456789abcdef`（31）与 `uat-web-token-0123456789abcdef`（30）会被拒绝。实测各补 1～2 个字符：`uat-host-token-0123456789abcdef0`（32）、`uat-web-token-0123456789abcdef00`（32）。

**启动（仓库根，端口 19480/19490）**：

```bash
cd shell && npm run build                     # 退出码 0（tsc --noEmit && vite build，596ms）
MINIHNS_HOST_TOKEN=uat-host-token-0123456789abcdef0 \
  uv run minihns host --http --port 19480 --provider openrouter --model qwen/qwen4-35b-a3b \
  --proxy http://127.0.0.1:7897 --allow-auto-approval --workspace /tmp/uat-ws --session-dir /tmp/uat-sessions
MINIHNS_WEB_TOKEN=uat-web-token-0123456789abcdef00 MINIHNS_HOST_TOKEN=uat-host-token-0123456789abcdef0 \
  uv run minihns web --port 19490 --upstream http://127.0.0.1:19480 --static-dir shell/dist
```

- `GET /health`（host，无 `/api` 前缀）与 `GET /api/health`（web）都返回 `{"protocol":1,...,"allow_auto_approval":true,"max_sessions":4}`；`GET /` 返回 200。
- 浏览器：Playwright Chromium（`shell/node_modules`，脚本在 `/tmp/uat/`，`node_modules` 软链到 `shell/node_modules`），localStorage 预置 `minihns.web.token` 与 `shell:settings:1`（上面三条档案）。
- 出口：`--proxy http://127.0.0.1:7897`；代理连通性预检 `curl -x http://127.0.0.1:7897 https://openrouter.ai/api/v1/models` → 200。
- 宿主上限：`max_sessions=4`；侧栏每页 5 条（翻页按钮 `group-show-more-*`）。两者都实际影响过驱动脚本，记在「未覆盖 / 风险」。

## 场次

| 场次 | 步骤（只做用户动作） | 观察 | 原始证据（命令 + 退出码 + 产物路径） | 判决 |
|---|---|---|---|---|
| U1 当前模型可追溯 | 打开历史会话（已有 1 轮 D 的问答），看 composer 模型控件与会话头；刷新再看 | 两处都显示 `openrouter/qwen/qwen4-35b-a3b`，与日志最后一条带选择的 `model/request`（seq5）一致；刷新后不变，`last_seq` 仍 43 | `/tmp/uat/u1.mjs`（退出码 0）；`/tmp/uat-shots/u1-before-reload.png`、`u1-after-reload.png`；日志 `/tmp/uat-sessions/7a19aa58….jsonl` | **PASS** |
| U2 切换后下一轮生效 | 选档案 O，看「待生效」，再发一条消息 | 控件先显示 `openrouter/qwen/qwen3.8-27b · 待生效`；发送后该轮回答到达、徽标变为新模型且「待生效」消失；日志 seq5=D（128000/8192）、seq48=O（32000/2048）；全程 1 次 `POST …/model`、0 次 `POST /api/sessions` | `/tmp/uat/u1.mjs`（0）；`u2-pending.png`、`u2-after-turn.png`；日志同上 | **PASS** |
| U3 运行中切换 | 发一条必须先 `bash sleep 10` 的任务，出现审批条 → 点「批准」，在 bash 跑着时切到 O，再发一条 | 运行中控件可点（未禁用）、切换被受理并显示「待生效」，当前轮不中断：同一轮两次 `model/request`（seq5、seq35）都是 D；轮结束 `MODEL_COMPLETED`、画布行数 1→2 未重置；下一轮 seq55 用 O | `/tmp/uat/u3.mjs`（0）；`u3-approval-bar.png`、`u3-running-before-switch.png`、`u3-switched-while-running.png`、`u3-first-turn-done.png`、`u3-second-turn-done.png`；日志 `f6ac3b03….jsonl` | **PASS** |
| U4 窗口随模型 | 从 D 切到 O；发 20000 字符长消息；再发 150000 字符消息；另在同一小窗口会话连做两次大输出工具调用 | 切换后 `model/request.window=32000`、`reserve=2048`（seq28/48/50/126/192/196…全部 32000）；20000 字符（≈5000 token）在预算内正常完成、不压缩（正确）；150000 字符（≈37500 token > 压力预算 29952）先尝试压缩、无可遮蔽内容 → `error/context CONTEXT_WINDOW_EXCEEDED` + 界面人话横幅「上下文超出窗口预算 / …预算读数 42759 已超过压力预算 29952（触发线 0）」，无裸错误、该轮不发 `model/request`；有可遮蔽内容时确实先压缩：`model/request purpose=compaction`（seq192，window=32000）+ `compaction/summary`（seq194，8579→4523 token）+ 界面 1 条 `compaction-row` | `/tmp/uat/u4.mjs`、`u4b.mjs`、`u4c.mjs`、`u4d.mjs`（均退出码 0）；`u4-after-switch-small-window.png`、`u4-after-long-message.png`、`u4-after-overflow.png`、`u4b-compaction-under-32k.png`、`u4c-compaction-after-switch.png`、`u4d-compaction-after-two-tools.png`；日志 `1c3351b4….jsonl`、`d1f3f35a….jsonl`、`99285feb….jsonl` | **PASS** |
| U5 失败不回落 | 选「缺密钥」档案，再发一条消息 | 显示人话错误（含变量名不含值）`MODEL_UNAVAILABLE: 环境变量 UAT_UNSET_KEY 未设置或为空：--provider openrouter 需要密钥`；控件仍是 `openrouter/qwen/qwen4-35b-a3b`、无「待生效」；只发 1 次 `POST …/model`、0 次 `POST /api/sessions`；下一条消息 seq5 仍用 D 并正常回答 | `/tmp/uat/u5.mjs`（0）；`u5-missing-key.png`、`u5-next-turn-original-model.png`；日志 `3bb4f120….jsonl` | **PASS**（附注：错误文案带 `MODEL_UNAVAILABLE:` 码前缀，见「风险」） |
| U6 已结束会话 | 结束一个会话后从侧栏打开它，点模型控件 | 条目 `data-status="ended"`；控件 `disabled`、`title="会话已结束：恢复后才能切换模型"`；composer 显示「会话已结束（只读）｜继续此会话」；用 DOM click 硬点后菜单不弹、0 次 `POST …/model`、`last_seq` 不变 | `/tmp/uat/u6.mjs`（0）；`u6-ended-session.png`、`u6-ended-after-click.png`；日志 `e2d928a1….jsonl` | **PASS** |
| U7 切了没发消息 | 切到 D 但不发送，刷新页面 | 切完显示 `…qwen/qwen4-35b-a3b · 待生效`；刷新后控件回到「最后一次实际请求」的 O、无「待生效」；日志 `last_seq` 前 64 / 后 64 未变 | `/tmp/uat/u1.mjs`（0）；`u7-pending-no-send.png`、`u7-after-reload.png`；日志 `7a19aa58….jsonl` | **PASS**（design §8 第 5 条已接受的代价） |
| U8 跨重启保持 | 切到 O 跑一轮 → 优雅重启宿主（SIGTERM）→ 打开该会话点「继续此会话」→ 再发一条 | 重启前 `session/end`（seq43）落盘、索引里状态 `ended`、控件显示 O 且禁用；点「继续此会话」后转 `idle`、控件启用、仍是 O；新消息 seq49 `model/request.model=qwen/qwen3.8-27b`、`window=32000`（不是创建时的 D/128000） | `/tmp/uat/u8a.mjs`、`u8b.mjs`（均 0）；`u8-before-restart.png`、`u8-after-restart-ended.png`、`u8-after-resume.png`、`u8-after-restart-turn.png`；日志 `b796bdcc….jsonl` | **PASS** |
| U9 无档案降级 | `Settings.profiles=[]` 的 localStorage 下打开会话，展开下拉；再用 D/O（+缺密钥）三档案重开一次看菜单 | **复跑 PASS**：无档案时下拉里 `model-option` 计数 **0**（mock/openai/deepseek/openrouter 全不在），有一行 `data-testid="model-current"` 文本 `openrouter/qwen/qwen4-35b-a3b`（与控件徽标逐字相同）+「到设置里添加模型配置」；打开与展开菜单期间 0 次 `POST …/model`、0 次 `POST /api/sessions`，`last_seq` 27 未变。有档案时菜单只有 3 项 `profile:D` / `profile:O` / `profile:缺密钥`（无内置项、无提示行、无 current 行），选 O 仍生效（「待生效」+1 次 `POST …/model`、0 次创建） | `/tmp/uat/u9rev.mjs`（退出码 0，两段 `pageerror` 均为空）；`/tmp/uat-shots/u9-revoked-empty-profiles.png`、`u9-revoked-with-profiles.png`、`u9-revoked-with-profiles-after-pick.png`；日志 `/tmp/uat-sessions/91b130d1….jsonl`；命令：`cd shell && npm run build`（0）后按「环境」两条命令重启 19480/19490 | **PASS**（首轮 FAIL 的窄口已由实现者修复；首轮证据见下「U9 首轮记录」） |

## 逐场原始证据（日志片段）

日志都在 `/tmp/uat-sessions/<id>.jsonl`，只摘 `model/request` / `error/context` / `compaction/summary` / `turn/end`：

```
# U1/U2/U7  7a19aa5885fe45a2afad8db98f4e0745
seq0  session/start  provider=openrouter window=128000 reserve=8192
seq5  model/request  provider=openrouter model=qwen/qwen4-35b-a3b window=128000 reserve=8192
seq41 model/response content='基线'
seq43 turn/end       stop=MODEL_COMPLETED steps=1
seq48 model/request  provider=openrouter model=qwen/qwen3.8-27b window=32000 reserve=2048
seq62 model/response content='\n\n切换后'
seq64 turn/end       stop=MODEL_COMPLETED steps=1     # U7 刷新前后 last_seq 都是 64

# U3  f6ac3b03e9d84d96b8179efea67c3902（运行中切换）
seq5  model/request  D 128000/8192   seq35 model/request D 128000/8192   # 同一轮两步都还是 D
seq48 model/response content='慢任务完成。'
seq50 turn/end       stop=MODEL_COMPLETED steps=2
seq55 model/request  provider=openrouter model=qwen/qwen3.8-27b window=32000 reserve=2048

# U4  1c3351b49a4d4386a115e2a9289c126b（窗口随模型 / 溢出人话）
seq28/seq50 model/request  O window=32000 reserve=2048
seq71 error/context  code=CONTEXT_WINDOW_EXCEEDED
     detail=无可遮蔽的内容，预算读数 42759 已超过压力预算 29952（触发线 0）
seq73 turn/end       stop=CONTEXT_WINDOW_EXCEEDED steps=1

# U4d 99285febf2444edaa95cb04b94f4d00c（小窗口下先压缩）
seq126 model/request  O window=32000 reserve=2048
seq192 model/request  O window=32000 reserve=2048 purpose=compaction
seq194 compaction/summary tokens_before=8579 tokens_after=4523
seq196 model/request  O window=32000 reserve=2048

# U5  3bb4f120c14c4cdfb217022655944a77（缺密钥失败后下一条仍用 D）
seq5  model/request  provider=openrouter model=qwen/qwen4-35b-a3b window=128000 reserve=8192
seq134 model/response content='好'    seq136 turn/end stop=MODEL_COMPLETED

# U8  b796bdcc85b547b6894e22d5222094f5（跨重启）
seq5  model/request  O window=32000 reserve=2048     # 创建时是 D/128000，切换后首个请求即 O
seq43 session/end                                   # 优雅重启（SIGTERM）写出
seq49 model/request  O window=32000 reserve=2048     # 「继续此会话」后仍是 O

# U9 复跑  91b130d11e6f4e8d942112bb3d09aacb（无档案 / 有档案两段，日志只有一轮请求）
seq5  model/request  provider=openrouter model=qwen/qwen4-35b-a3b window=128000 reserve=8192
      last_seq 27（两段菜单操作前后都是 27：切换未落事件，也没有新请求）
```

U9 复跑的驱动输出（`/tmp/uat/u9rev.mjs`）：

```
U9A（profiles=[]）
  label=openrouter/qwen/qwen4-35b-a3b
  menu.text="openrouter/qwen/qwen4-35b-a3b |  | 到设置里添加模型配置"
  optionCount=0  optionKeys=[]  currentCount=1  currentText=openrouter/qwen/qwen4-35b-a3b
  hintCount=1  modelPosts=0  createPosts=0（等待 1.5s 后仍 0）
U9B（D / O / 缺密钥）
  menu.optionCount=3  optionKeys=["profile:D","profile:O","profile:缺密钥"]
  optionLabels=["D openrouter/qwen/qwen4-35b-a3b","O openrouter/qwen/qwen3.8-27b","缺密钥 openrouter/qwen/qwen3.8-27b"]
  currentCount=0  hintCount=0  modelPostsBeforeSelect=0
  选 O 后：label=openrouter/qwen/qwen3.8-27b、pending=待生效、modelPosts=1、createPosts=0、modelError=null
```

### U9 首轮记录（修复前，保留作对照）

首轮（同一会话 + `profiles=[]`）菜单原文为 `到设置里添加模型配置 \| mock 内置 \| openai 内置 · 需要 model \| deepseek 内置 \| openrouter 内置`，`model-option` 计数 4、无「当前模型」行、无 `POST`（`/tmp/uat/u5.mjs`，截图 `u9-empty-profiles.png`），据此判 **FAIL**：违反 `specs/web-shell`「没有任何档案时，下拉 SHALL 只显示当前模型并给出提示，MUST NOT 伪造候选」。该窄口已修复并复跑通过。

驱动脚本（都在 `/tmp/uat/`，`node <file>` 退出码全为 0，页面 `pageerror` 全部为空数组）：`lib.mjs`（localStorage 种子、host API、轮次等待、网络计数）、`u1.mjs`（U1/U2/U7）、`u3.mjs`、`u4.mjs`、`u4b.mjs`、`u4c.mjs`、`u4d.mjs`、`u5.mjs`（U5+U9 首轮）、`u6.mjs`、`u8a.mjs`/`u8b.mjs`、`u9rev.mjs`（U9 复跑）、`u6debug*.mjs`（侧栏分页排查）。

## 观测口径

- 「真的换了模型」以两件事互证：日志里 `model/request` 的选择字段，以及回答的可辨特征（不同模型/不同 fixture 的固定回复）；只信 UI 文案不算。
- 窗口相关的「先压缩后报错」要同时看日志（`compaction/summary`、`error/context`）与界面呈现，二者不得互相矛盾。
- 真实端点计费/额度页是否需要人看，按执行当天的判断决定是否升级。

本轮的补充口径（因两个模型同厂商、文字体感不可分辨）：模型身份**只**以 `model/request` 的 `provider/model/window/reserve` 为证；U2 两条回答（`基线` / `切换后`）只证「轮次各自完成」，不充当模型指纹。U4 的「先压缩」在真端点下要凑出可遮蔽内容（估算 4 字符/token、工具输出上限约 16KB），故用两次大输出工具调用凑过保留线。

## 总判决

**PASS**：9 场中 **9 PASS / 0 FAIL / 0 PWF**。

- U9 复判 **PASS**：修复后无档案下拉 `model-option` 为 0、只有 `model-current`（文本与控件徽标逐字相同）+「到设置里添加模型配置」，且 0 次 `POST …/model` / `POST /api/sessions`；有档案时下拉只列 3 条档案、无内置项，选 O 仍生效。首轮判 FAIL 的窄口（内置 provider 被当候选）已消除。
- 其余 8 场沿用首轮结论（U1–U8 均 PASS，日志 + 界面互证）：切换后下一轮生效、运行中切换不打断当前轮、窗口随选择（32000/2048，先压缩或人话超限）、失败不回落、已结束会话只读、切了没发消息回落最后请求、跨重启仍用 O。
- 本轮没有触发需要人上屏的场次（无 tty/观感判据），未升级。
- 复跑只针对 U9；若之后 `src/` 或壳侧还有改动，U9 与 U2 这两场（菜单与切换）需要再跑一遍。

## 未覆盖 / 风险

- **U9 复跑的基线是工作区里未提交的修复**（`shell/src/core/model-menu.ts`、`Composer.tsx`）重建后的 `shell/dist`；这些源码改动必须与 UAT 结论一起入库，否则归档后的 `main` 仍会在 U9 上失败。
- **切换后未发消息即重启**，恢复的是上一次实际请求的选择——这是设计接受的代价（design §8 第 5 条），U7 只是把它显式化，不是缺陷；U8 走的是「先跑一轮再重启」的正路。
- **服务端不校验窗口值是否等于模型的真实最大上下文**（design §8 第 3 条）；U4 只验「按配置值工作」，不能验「配置值正确」。
- **自动批准**：`--allow-auto-approval` 只是宿主能力位，`bash` 仍会弹审批；U3/U4c/U4d 都点了「批准」。审批行为本身不在本 change 判据内，但说明脚本必须处理审批条（第一版 U3 就是卡在这里）。
- **环境上限带来的脚本偏差**：宿主 `max_sessions=4`（跑完一场就 `DELETE` 腾名额）、侧栏每页 5 条（目标会话要翻「显示更多」才对得上）。这两点不是被测行为，但会让人误判成「控件找不到」。
- **U5 文案**：错误串以 `MODEL_UNAVAILABLE:` 码前缀开头（`showCodes` 关闭时仍带码）。判据「人话错误」按其正文成立；若后续统一错误呈现，此处可能需要再去码。
