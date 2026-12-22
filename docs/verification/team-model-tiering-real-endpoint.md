# team-model-tiering（D4）真实端点验收（2026-12-22）

**端点**：DeepSeek（`--provider deepseek`，环境里的 `DEEPSEEK_API_KEY`）。
**出口**：本仓库按 ADR-0006 **不读环境代理**，因此显式传 `--proxy "$HTTPS_PROXY"`（值为
`http://127.0.0.1:18080`，与本机既有代理一致）。
**入口**：`minihns host --http`（`team_spawn` 只在宿主装配 `with_team` 时存在）。
**基线**：`change/team-model-tiering-v2@56f164fa`（父基线 `9fc16b5`）；tip 与本文件同日核对。
**会话日志**：`/tmp/tiering/<场景>/sessions/*.jsonl`（sandbox 内，未入库；本文件留字段原文与命令）。
**执行者与判决者**：独立验收会话（非实现者），2026-12-22。

**标注口径**：`measured` = 本文件里的命令/日志原文可复核；`inferred` = 由 measured 推得，
端点侧看不到的部分显式标出。

## 0. 前置：端点上到底有哪些模型（measured）

```bash
curl -sS -x "$HTTPS_PROXY" https://api.deepseek.com/v1/models -H "Authorization: Bearer $DEEPSEEK_API_KEY"
# 200，data[].id = ["deepseek-flash", "deepseek-v4-pro"]
```

绑定用的两个名字不是 `/v1/models` 直接列的，而是别名：各做一次 `max_tokens=1` 的最小调用，

```
deepseek-chat      -> HTTP 200，响应 model 字段回 "deepseek-flash"
deepseek-reasoner  -> HTTP 200，响应 model 字段回 "deepseek-flash"（带 reasoning_content）
deepseek-chat-canary-nope -> HTTP 400
  {"error":{"message":"The supported API model names are deepseek-flash, deepseek-v4-pro,
   but you passed deepseek-chat-canary-nope. (request_id: …)","type":"invalid_request_error"}}
```

**这条 400 是本轮判别手段的基础**：端点会把它收到的 `model` 名字原样回报，因此「成员请求体里
到底是哪个模型」可以在**端点侧**被证伪，不必相信日志。两条别名都可用，所以 4.1 要求的
「同一 provider 的两个模型各绑一个成员」成立，不需要走「端点只给一个模型」的 BLOCKED 分支。

## 1. R1 · 金丝雀：成员请求真的带着绑定模型上了线路（measured）

配置（`/tmp/tiering/canary/mini.config.toml`）：

```toml
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = "deepseek-chat-canary-nope"   # 金丝雀：端点不存在的名字
```

启动：`minihns host --http --provider deepseek --model deepseek-reasoner --proxy "$HTTPS_PROXY"`
（父会话 = `deepseek-reasoner`）。给 Lead 的消息是「依次 `team_spawn(name="scout",
preset="explorer", task="只回复数字 2")` → `wait_agent` → 只回复『父结束』」。

父日志（`44c9f8dc…`，measured）：三条 `model/request` 全是 `deepseek-reasoner`，
`turn/end {"stop_reason": "MODEL_COMPLETED", "steps": 3, "tool_calls": 2}`；两条 `tool/result` 是
`成员已创建：e3341244…` 与 `scout 已经收尾`。**说明父这一侧的端点、凭据、代理都正常**。

成员日志（`e3341244…`，seq 0/4/5 原文）：

```
0 session/start {"entry":"subagent","depth":1,"parent_session_id":"44c9f8dc…","preset":"explorer",
                 "model":"deepseek-chat-canary-nope","provider":"deepseek",
                 "base_url":"https://api.deepseek.com","api_key_env":"DEEPSEEK_API_KEY"}
4 model/request {"step_id":"t1","tools":["read"],"provider":"deepseek",
                 "model":"deepseek-chat-canary-nope","base_url":"https://api.deepseek.com",
                 "api_key_env":"DEEPSEEK_API_KEY","window":128000,"reserve":8192}
5 error/model   {"step_id":"t1","code":"PROVIDER_HTTP_STATUS",
                 "detail":"HTTP 400：The supported API model names are deepseek-flash,
                 deepseek-v4-pro, but you passed deepseek-chat-canary-nope. (request_id: 1947215f…)"}
turn/end {"stop_reason":"PROVIDER_ERROR","steps":1,"tool_calls":0}
```

**判决**：端点自己点名 `you passed deepseek-chat-canary-nope` —— 成员的 HTTP 请求体里带的就是
绑定值，不是父的 `deepseek-reasoner`（若请求体是父模型，端点会 200）。这是**端点侧**判别，
不是日志自证。**PASS**。

## 2. R2 · 绑定生效与未绑定即继承（measured）

配置（`/tmp/tiering/bound/mini.config.toml`）：

```toml
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = "deepseek-chat"

[team.presets.reviewer]
tools = ["read"]
# 不写 model
```

同一个 Lead（`--model deepseek-reasoner`）先后 `team_spawn` 了 `explorer`（scout）与 `reviewer`
（critic），第三次消息跑了一次普通 `subagent`（零回归那一行在 UAT U7，含一份完全不写 `model`
的配置另行实跑）。

| 会话 | preset | `session/start.model` | `model/request.model` | `turn/end` | 端点 usage |
| --- | --- | --- | --- | --- | --- |
| Lead `8facfec4…` | — | `deepseek-reasoner` | 8 条全是 `deepseek-reasoner` | 3 轮全 `MODEL_COMPLETED` | 8 条都有 |
| 成员 `55e6e62a…` | `explorer` | `deepseek-chat` | 1 条 `deepseek-chat` | `MODEL_COMPLETED` | `{"input_tokens":159,"cache_read_tokens":768,"output_tokens":2}` |
| 成员 `6ea16608…` | `reviewer` | `deepseek-reasoner` | 1 条 `deepseek-reasoner` | `MODEL_COMPLETED` | `{"input_tokens":159,"cache_read_tokens":768,"output_tokens":2}` |

三者的 `provider` / `base_url` / `api_key_env` 三个字段逐字相同（`deepseek` /
`https://api.deepseek.com` / `DEEPSEEK_API_KEY`）。成员 `model/response` 的 `content` 是 `"2"`
（`explorer`）与 `"3"`（`reviewer`），`usage` 非空 —— 是端点真实回包，不是桩。

**判决**：绑定档用绑定模型、未绑定档逐字继承父模型，且两边端点三事实一致。**PASS**。

## 3. R3 · 代理、超时与 `Authorization` 的继承（measured + inferred）

**代理在真实线路上生效（measured）**：同一份配置把出口换成死端口
`--proxy http://127.0.0.1:1`，父会话第一步即失败：

```
model/request {"step_id":"t1","provider":"deepseek","model":"deepseek-reasoner",…}
error/model   {"step_id":"t1","code":"PROVIDER_TRANSPORT","detail":"无法联网：All connection attempts failed"}
turn/end      {"stop_reason":"NETWORK_ERROR","steps":1,"tool_calls":0}
```

直连本机是通的（同机 `curl` 不加 `-x` 也是 200），所以这条红只可能来自「`--proxy` 被真的用上
且不回退直连」。

**换模型时其余事实随父（measured，属性级）**：`rebind_model(parent, "deepseek-chat")` 的活对象核对

```json
{"child_is_new_instance": true, "model_parent": "deepseek-reasoner", "model_child": "deepseek-chat",
 "base_url_same": true, "api_key_same": true, "proxy_same": true,
 "timeout_s": [42.5, 42.5], "transport_same": true, "reasoning_effort_same": true,
 "mock_passthrough": "FixtureProvider"}
```

`timeout_s` 与 `proxy` 是逐值相同的**同一个**事实（不是重读环境变量得到的第二个值）；
`transport` 是同一对象。

**`Authorization` 与父逐字相同（measured，服务端看到的头）**：
`tests/test_team_model_tiering.py::test_the_member_request_body_carries_the_bound_model`
用真适配器打到 loopback 假端点，断言服务端收到的头是 `{f"Bearer {PARENT_API_KEY}"}`
（返修轮在 tip `dfbf62e` 重跑该节点 `1 passed`，原始输出见
`team-model-tiering-uat.md` 附录 C）。**在真实端点这一侧只能给 inferred**：端点不回报请求头，
真实端点能证明的是「成员用同一个 `api_key_env`（`DEEPSEEK_API_KEY`）鉴权成功」，字面相同由
假端点那条判据钉。

## 4. misses / 未覆盖

1. **成员侧的代理继承只有属性级证据**（`proxy_same: true`），没有真实端点的行为级证据：
   行为级要求「父能通、成员不能通」，而成员派生必须先由父调用成功发起，这个组合造不出来。
2. **`deepseek-chat` / `deepseek-reasoner` 都是别名**，响应的 `model` 字段一律回 `deepseek-flash`。
   所以真实端点无法用回包字段区分「两个模型名」，只能用 §1 的金丝雀证伪「没带绑定名」。
3. **`session/end.stop_reason` 与 `turn/end.stop_reason` 在失败场景不一致**：死代理那次
   `turn/end=NETWORK_ERROR` 而 `session/end=MODEL_COMPLETED`。这是基线既有口径（本 change 未触碰
   收尾词），本轮只记录，不作为本 change 的判据。
4. **会话日志未入库**（在 `/tmp`，回收即丢）；本文件保留字段原文与命令。

## 状态

R1、R2、R3 的「代理在线上」「随父三事实」**已跑并 PASS**；`Authorization` 在真实端点侧为
inferred（由假端点判据与同一 `api_key_env` 鉴权成功支撑）。UAT 九行见
`docs/verification/team-model-tiering-uat.md`。
