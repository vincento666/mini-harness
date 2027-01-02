# web-client-trust-env 真实端点验收

- 变更：`src/mini_harness/cli/web.py` 的 lifespan 上游客户端加 `trust_env=False`（提交 `145d164b`，分支 `change/web-client-trust-env`）
- 2027-01-02 更新：该提交已 rebase 到 `origin/main@6917a46f`，实现提交的新 SHA 是 `fe4a37b1`（内容不变）；§9 是 rebase 后的独立复跑读数。
- 修前基线：`origin/main@17a81158`（同一文件 `httpx.AsyncClient(timeout=..., follow_redirects=False)`，无 `trust_env` 参数 ⇒ 默认 `True`）
- 验收日期：2027-01-02；主机：macOS 15.4.1 / arm64；Python 3.13.3（`.venv`）；httpx 0.2x（`.venv/lib/python3.13/site-packages/httpx`）
- 本记录由独立验收会话产出：**未改任何产品代码、未提交、未推 origin、未开 PR、未 merge**

## 1. 结论

**通过。** 修后（`trust_env=False`）在「不设代理」「设了不存在的代理」「本机默认的畸形 `NO_PROXY`」三种环境情形下都能直连真实上游并拿到真实响应；修前（`17a81158`）在前两种情形下分别退化为 `502 UPSTREAM_UNAVAILABLE` 与 **启动期崩溃**（`httpx.InvalidURL`）。

| # | 判据 | 结论 | 证据 |
|---|---|---|---|
| 1 | 真实上游 + 不设代理 → 成功 | ✅ 通过 | 见 §2 表 A（200，真实 openrouter 报文） |
| 2 | 真实上游 + 设不存在的代理 → 修后仍成功 | ✅ 通过 | 见 §2 表 B（200） |
| 3 | 修前 + 不存在的代理 → 失败并给出错误原文 | ✅ 通过 | 见 §2 表 B（502，错误原文在 §3） |
| 4 | 修前 + 本机畸形 `NO_PROXY` → 启动期崩溃 | ✅ 通过（提案里的说法被复现） | 见 §2 表 C 与 §3 |
| 5 | 修后 + 畸形 `NO_PROXY` → 不受影响 | ✅ 通过 | 见 §2 表 C（200） |
| 6 | 真实端点 + 真实凭据的端到端链路（web→host→openrouter） | ✅ 通过 | 见 §4，四组对照全部实跑 |
| 7 | 完整 `tests/test_cli_web.py` | ✅ 通过（**需带 `PYTHONPATH`，见 §6**） | 35 passed |
| 8 | ruff | ✅ 通过 | `All checks passed!` |
| 9 | mypy | ✅ 通过 | `Success: no issues found in 78 source files` |

## 2. 控制面 → 真实上游：交替 clean / poison 测试

被测对象是 `create_app()` 的 lifespan 客户端；上游是**真实公网端点** `https://openrouter.ai/api/v1`（真实 openrouter 服务器，真实响应体）。
测试客户端自身用 `trust_env=False` 直连控制面（只让被测的那一跳受环境代理影响）。

- clean 情形（不设代理）：进程里 `HTTP_PROXY/HTTPS_PROXY/http_proxy/https_proxy/ALL_PROXY/all_proxy/NO_PROXY/no_proxy` 全部清空。
- poison 情形 A（不存在的代理）：`HTTP_PROXY=HTTPS_PROXY=http://127.0.0.1:1`，`NO_PROXY=""`。
- poison 情形 B（本机默认的畸形 `NO_PROXY`）：`HTTP_PROXY=http://127.0.0.1:7897`，`NO_PROXY=localhost,127.0.0.1,::1,[::1]`（`~/.zshrc` 里 `ensure_no_proxy` 写入的形态）。

| 表 | 版本 | 情形 | 请求 | 状态 | 结果 |
|---|---|---|---|---|---|
| A | 修后 `145d164b` | clean | `GET /api/models` | **200** | ✅ 成功（真实 openrouter 模型清单） |
| B | 修后 `145d164b` | poison A | `GET /api/models` | **200** | ✅ 成功（真同上，字节一致） |
| C | 修后 `145d164b` | poison B | `GET /api/models` | **200** | ✅ 成功 |
| A′ | 修前 `17a81158` | clean | `GET /api/models` | **200** | ✅ 成功（与修后同） |
| B′ | 修前 `17a81158` | poison A | `GET /api/models` | **502** | ❌ 失败 |
| C′ | 修前 `17a81158` | poison B | — | **未启动** | ❌ 启动期崩溃（§3） |

200 的响应体是真实 openrouter 报文（节选）：

```
{"data": [{"id": "river/river-1-base", "canonical_slug": "river/river-1-base-20261231", ...
```

## 3. 失败时的错误原文

**B′（修前 + 不存在的代理）**，控制面返回：

```json
{"error": {"code": "UPSTREAM_UNAVAILABLE", "detail": "上游不可达：All connection attempts failed"}}
```

HTTP 状态 `502`；错误原文即 `上游不可达：All connection attempts failed`（httpx 的 `ConnectError` 文案）。

**C′（修前 + 畸形 `NO_PROXY`）**：控制面**根本没起来**，进程退出，stderr 原文：

```
  File "/tmp/acc/prefix_web.py", line 288, in lifespan
    app.state.client = httpx.AsyncClient(timeout=_UPSTREAM_TIMEOUT, follow_redirects=False)
...
  File ".../httpx/_urlparse.py", line 411, in normalize_port
    raise InvalidURL(f"Invalid port: {port!r}")
httpx.InvalidURL: Invalid port: ':1]'

ERROR:    Application startup failed. Exiting.
```

要点：这条异常**不是** `httpx.HTTPError` 的子类，`dispatch` 里对 `httpx.TransportError` 的捕获接不住 → 不是 502，而是启动失败。提案里「构造客户端时抛 `httpx.InvalidURL`」的描述在本机当前 httpx 上**被完整复现**。

## 4. 端到端链路：web → host → 真实模型（真实凭据）

真上游是真实运行的 `minihns host`（127.0.0.1），host 侧用**真实凭据** `OPENROUTER_API_KEY`（取自 `~/.config/minihns/openrouter.env`）打**真实端点** `https://openrouter.ai/api/v1`，模型 `qwen/qwen4-35b-a3b:tee`。请求全部经控制面 `/api/*` 进入。

| 代码 | 环境 | 第一个控制面调用 | 模型输出 | 结论 |
|---|---|---|---|---|
| 修后 `145d164b` | clean | `POST /api/sessions` → **201** | `"收到"`（真实模型回答） | ✅ |
| 修后 `145d164b` | poison A（死代理 `127.0.0.1:1`，`NO_PROXY=""`） | `POST /api/sessions` → **201** | `"收到"` | ✅ 修后不受环境代理影响 |
| 修前 `17a81158` | poison A | `POST /api/sessions` → **502** | — | ❌ 连自己的本地 host 都到不了 |
| 修前 `17a81158` | clean | `POST /api/sessions` → **201** | `"收到"` | ✅（证明差异只由代理环境触发） |

修前 + 死代理时的错误原文：

```json
{"error":{"code":"UPSTREAM_UNAVAILABLE","detail":"上游不可达：All connection attempts failed"}}
```

真实模型回答的事件流节选（修后 + 死代理这一组）：

```
{"type": "model/response", "payload": {"step_id": "t1", "content": "收到", ...}}
{"type": "turn/end", "payload": {"turn_id": "s1", "stop_reason": "MODEL_COMPLETED", "steps": 1, "tool_calls": 0}}
```

## 5. 现象归因：哪些是环境因素，哪些是 `trust_env=False`

| 观察到的现象 | 归因 | 说明 |
|---|---|---|
| 修前在有代理的机器上把请求交给代理 | **与 `trust_env=False` 直接相关** | httpx 默认 `trust_env=True` 会读 `HTTP_PROXY` 等；`trust_env=False` 关闭该行为 |
| 修前代理不可达时得到 `502 UPSTREAM_UNAVAILABLE`（诊断指向 `--upstream`，实际坏的是代理） | **与 `trust_env=False` 直接相关** | 修后直连，不再伪装成上游不可达 |
| 修前在畸形 `NO_PROXY` 下启动期 `httpx.InvalidURL: Invalid port: ':1]'` | **与 `trust_env=False` 直接相关**（触发条件是环境变量） | 根因是环境里的 `NO_PROXY` 写法；`trust_env=False` 后该值根本不被解析 |
| 本机 `NO_PROXY` 含 `[::1]` 这种写法 | **环境因素**（`~/.zshrc` 的 `ensure_no_proxy`） | 与 IPv6 无关，是 NO_PROXY 的**语法**问题 |
| `api.deepseek.com` / `openrouter.ai` 有 AAAA 记录，`maas-api.antdigital.com` 没有 | **环境因素**（DNS 事实） | 见下表 |
| 本机 IPv6 实际可用（`curl -6` 到 deepseek 返回 401、到 openrouter 返回 200） | **环境因素** | 本机有可用 IPv6，IPv6 **不是**本次失败的成因 |
| 三端在无代理时全部可达 | **环境因素** | 结论不受代理可达性影响 |
| 用 venv 直接 `pytest` 时新判据红 | **环境因素**（venv 的 editable 安装指向主目录） | 见 §6 |

### AAAA / IPv6 探测（`dig +short AAAA`）

| 主机 | AAAA | A | IPv6 直连实测（`curl -6`） |
|---|---|---|---|
| `api.deepseek.com` | `2409:8c54:1801:21:3c::1a`、`2409:8c54:10c0:2c:5e::1c` | `120.240.157.195`、`120.232.219.129` | `401`（到达真实服务器，无凭据） |
| `maas-api.antdigital.com` | 无 | `47.102.98.85`、`101.132.135.45` | 不适用（无 AAAA） |
| `openrouter.ai` | `2606:4700::6812:273`、`2606:4700::6812:373` | `104.18.3.115`、`104.18.2.115` | `200`（`/api/v1/models`） |

## 6. 实跑输出

### 6.1 `tests/test_cli_web.py`（修后分支）

```
$ cd .worktrees/feat-auto-20270101-a5e935ae
$ PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_cli_web.py -q
...................................                                      [100%]
35 passed in 36.20s
```

**必须带 `PYTHONPATH=<工作树>/src`。** 不带时：

```
$ .venv/bin/python -m pytest tests/test_cli_web.py -q
FAILED tests/test_cli_web.py::test_web_client_ignores_environment_proxy - Ass...
FAILED tests/test_cli_web.py::test_unreachable_upstream_is_502_envelope - jso...
2 failed, 33 passed in 40.61s
```

原因（本机事实，非代码缺陷）：`.venv` 里 `mini_harness` 是 **editable 安装**，`.pth` 指向**主目录** `/Users/vincento/work/develop/mini-harness/src`（该目录当前是 `main@17a81158`，无 `trust_env`）。黑盒用例通过 `sys.executable -m mini_harness.cli.main` 起子进程，子进程 import 到的是**主目录的代码**，不是工作树的。于是：

- `test_web_client_ignores_environment_proxy` 红：子进程跑的是修前代码 → 走死代理 → `502 {"error":{"code":"UPSTREAM_UNAVAILABLE","detail":"上游不可达：All connection attempts failed"}}`（断言 200 失败）。
- `test_unreachable_upstream_is_502_envelope` 红：子进程跑的是修前代码，502 的响应体与本分支期望的封装不一致，`response.json()` 抛 `JSONDecodeError`。

修前基线同口径对照（把 `17a81158` 的测试文件抽出来、用同一 venv 与 `PYTHONPATH` 跑）：

```
$ PYTHONPATH=$PWD/tests:$PWD/src .venv/bin/python -m pytest /tmp/acc/test_cli_web_prefix.py -q -p no:cacheprovider
..................................                                       [100%]
34 passed in 34.68s
```

（修前 34 条全绿；修后 35 条全绿 = 34 条 + 新增的 `test_web_client_ignores_environment_proxy`。）

**给实现的提醒**：在隔离工作树里跑黑盒用例时必须把 `PYTHONPATH` 指向工作树的 `src`，否则子进程跑的是主目录代码，判据结果没有意义。

### 6.2 ruff

```
$ .venv/bin/ruff check src tests
All checks passed!
```

### 6.3 mypy

```
$ .venv/bin/mypy src
Success: no issues found in 78 source files
```

## 7. 缺什么 / 未覆盖

| 项 | 状态 |
|---|---|
| `OPENROUTER_API_KEY`（`~/.config/minihns/openrouter.env`） | ✅ 有，且实测可用（`/api/v1/models` 200、`chat/completions` 200） |
| `DEEPSEEK_API_KEY` | ❌ 本机没有：`~/.minihns/` 不存在，`providers.json` 里 `dd3e16c13dda` 这条记录的密钥取不到（`Credentials.resolve` 三层全空） |
| `MINIHNS_PROVIDER_EC08FFA680DA_API_KEY`（`maas-api.antdigital.com`） | ❌ 同上，取不到 |
| deepseek / antdigital 上的**带凭据**调用 | ⚠️ 未做：端点可达（`api.deepseek.com` 无凭据 401、`maas-api.antdigital.com` 401），但本机无对应凭据，不做无凭据的“成功”判定 |
| `maas-api.antdigital.com` 的带凭据链路 | ⚠️ 未做（同上，缺凭据） |
| UAT 验收（独立代理跑与判决）、变异测试一轮、Learning Gate | 未做（属 tasks 2.2–2.4，另开范围） |

不阻塞结论：本次验收要判的是「控制面客户端是否继承环境代理」，用 openrouter 这个真实上游 + 真实凭据已经足以判定；deepseek / antdigital 缺凭据只影响“另外两个端点的带凭据调用”这一支，不影响结论。

## 8. 范围核对

- 只跑验收与回报：**未改任何产品代码**（`git status` 干净；本文件是新增的未跟踪验收记录）。
- **未推 origin、未开 PR、未 merge**。
- 主目录未动：`main@17a81158`，`git status` 干净，`stash@{0}`（`s2c-uncommitted-2027-01-01`）仍在。
- 其它工作树未动。
- 验收脚本与日志在 `/tmp/acc/`（临时产物，不入库）：`accept.py`（控制面三情形）、`chain.py`（端到端链路）、`prefix_web.py`（`17a81158` 的 web.py 副本）、各 `*.log`。

## 9. rebase 后的独立复跑（2027-01-02，推 PR 前）

rebase 到 `origin/main@6917a46f` 后，本轮重新实跑了一遍，脚本与日志在 `/tmp/acc2/`（临时产物，不入库）。

### 9.1 控制面 → 真实上游矩阵（真实 `https://openrouter.ai/api/v1`）

被测对象 = 本分支 `src`（修后）与 `git archive origin/main` 抽出的 `src`（修前基线）；两者同一个 httpx 版本、同一个 venv。

| 情形 | 修后 `fe4a37b1` | 修前 `origin/main@6917a46f` |
|---|---|---|
| clean（代理环境变量全清） | **200**，真实 openrouter 模型清单 | 200 |
| poison A（`HTTP_PROXY/HTTPS_PROXY=http://127.0.0.1:1`，`NO_PROXY=""`） | **200** | **502** `{"error":{"code":"UPSTREAM_UNAVAILABLE","detail":"上游不可达：All connection attempts failed"}}` |
| poison B（`HTTP_PROXY=http://127.0.0.1:7897`，`NO_PROXY=localhost,127.0.0.1,::1,[::1]`） | **200** | **启动期崩溃**：`httpx.InvalidURL: Invalid port: ':1]'` |

修后 200 的响应体是真实 openrouter 报文（节选）：`{"data":[{"id":"river/river-1-base",...}]}`。

### 9.2 端到端链路（web → host → 真实模型）

真 host（`127.0.0.1:19511`，`--provider openrouter --model qwen/qwen4-35b-a3b:tee`，真实凭据 `OPENROUTER_API_KEY`）＋真控制面（`127.0.0.1:19521`，`--upstream http://127.0.0.1:19511`），**控制面进程环境带死代理**（`HTTP_PROXY/HTTPS_PROXY=http://127.0.0.1:1`、`NO_PROXY=""`）：

| 步骤 | 实测 |
|---|---|
| `POST /api/sessions`（经控制面） | **201**，返回 `session_id=2241fe67f4364fdc9c99233b93f6346d` |
| `POST /api/sessions/{id}/messages` | **202**，`turn_id=s1` |
| 事件流里的真实模型回答 | `model/response` 的 `content` = **收到**（真实 openrouter 模型输出） |

结论：带死代理时控制面仍能直连本地 host 并驱动真实模型答出「收到」。

### 9.3 门禁复跑（rebase 后）

| 门禁 | 实测输出 |
|---|---|
| `ruff format --diff src tests` | `214 files already formatted` |
| `ruff check src tests` | `All checks passed!` |
| `mypy --strict src` | `Success: no issues found in 78 source files` |
| `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_cli_web.py -q` | `35 passed in 35.44s` |
| `uv run openspec validate web-client-trust-env --strict` | `Change 'web-client-trust-env' is valid` |
