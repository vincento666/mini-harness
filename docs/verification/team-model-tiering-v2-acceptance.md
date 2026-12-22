# team-model-tiering-v2（56f164fa）独立验收记录

**结论：PASS**（三项检查全部通过；两条观察项不影响判决，见 §6）
**验收人**：测试工程师（独立会话、独立上下文，未参与实现）
**验收对象**：`change/team-model-tiering-v2` @ `56f164fafd8615f1e646b7b8724faa223a2e33d0`
**改动**：子代理派生时按绑定模型重建 provider（`rebind_model` + `with_model` + `_prepare` 换 provider）
**方法**：只认执行证据。测试与抓包均由本会话独立重跑；抓包端点、断言与场景均为本会话自建，**未复用开发写的断言**。

---

## 1. 对象与环境

| 项 | 值（实测） |
|---|---|
| 远端 | `https://github.com/vincento666/mini-harness.git` |
| v2 head | `56f164fafd8615f1e646b7b8724faa223a2e33d0` |
| v1 head（旧支） | `a2e8126690d0f0d3182588484f790833f1a2809f` |
| 平台 | linux，Python 3.13.5，uv 0.12.5，pytest 9.1.1，aiohttp 3.14.5 |
| 验收工作树 | `/tmp/uat-v2`（`git worktree add --detach 56f164fa`），`git diff HEAD -- src tests docs openspec` 为空——**未改产品代码** |

本地 clone 是浅克隆（`grafted`，只有 `dd45448`），故先抓分支再建工作树。

```console
$ git rev-parse origin/change/team-model-tiering-v2 origin/change/team-model-tiering
56f164fafd8615f1e646b7b8724faa223a2e33d0
a2e8126690d0f0d3182588484f790833f1a2809f

$ git ls-remote origin refs/heads/change/team-model-tiering refs/heads/change/team-model-tiering-v2
a2e8126690d0f0d3182588484f790833f1a2809f	refs/heads/change/team-model-tiering
56f164fafd8615f1e646b7b8724faa223a2e33d0	refs/heads/change/team-model-tiering-v2

$ git ls-remote origin | grep -E 'team-model'
a2e8126690d0f0d3182588484f790833f1a2809f	refs/pull/148/head
56f164fafd8615f1e646b7b8724faa223a2e33d0	refs/pull/167/head
a2e8126690d0f0d3182588484f790833f1a2809f	refs/tags/nightly-20261221-a2e8126
56f164fafd8615f1e646b7b8724faa223a2e33d0	refs/tags/nightly-20261222-56f164f
```

**head 与旧支核对**：head = `56f164fa` ✔；旧支 `change/team-model-tiering` 仍是 `a2e8126`（与 `pull/148`、`nightly-20261221-a2e8126` 三处一致，**未被移动**）✔。
注：v2 的父提交是 `8ad1690`（`nightly-20261222-8ad1690`）；`git merge-base v1 v2 = 7df16aa`，即 **v2 并不包含 v1 的 tip**。「fast-forward」只能解释成 v2 自身远端引用的快进（事后不可复核），与「旧支未被移动」不冲突。

---

## 2. 检查一：测试与覆盖率门禁

### 2.1 指定测试文件

```console
$ .venv/bin/pytest tests/test_team_model_tiering.py -v
tests/test_team_model_tiering.py::test_a_member_preset_model_binds_the_child_endpoint PASSED
tests/test_team_model_tiering.py::test_a_member_preset_without_a_model_inherits_the_parent PASSED
tests/test_team_model_tiering.py::test_a_reloaded_model_only_changes_the_next_member PASSED
tests/test_team_model_tiering.py::test_a_budget_break_keeps_a_single_model PASSED
tests/test_team_model_tiering.py::test_the_tool_face_has_no_model_field PASSED
tests/test_team_model_tiering.py::test_changing_the_model_does_not_touch_tools_or_fences PASSED
tests/test_team_model_tiering.py::test_the_member_request_body_carries_the_bound_model PASSED
============================== 7 passed in 1.24s ===============================
=== targeted EXIT: 0 ===
```

### 2.2 全量 pytest

```console
$ .venv/bin/pytest -q
1696 passed, 29 skipped in 754.95s (0:12:34)
=== FULL PYTEST EXIT: 0 ===
```

### 2.3 覆盖率门禁（四步不可拆）

```console
$ .venv/bin/coverage erase && .venv/bin/coverage run -m pytest -q \
  && .venv/bin/coverage combine && .venv/bin/coverage report --fail-under=94 --show-missing
1696 passed, 29 skipped in 780.73s (0:13:00)
Combined 401 files, skipped 202
TOTAL                                            9469    535  94.35%
=== coverage report EXIT: 0 ===
```

**94.35% ≥ 94，退出码 0，门禁绿** ✔

**方法学披露（必须记）**：首次跑该链时我并发跑了一条 `coverage report` 探进度，把运行中的 partial 提前吃掉了——那次只 `Combined 71 files`、`TOTAL 85.33%` 并报 `Coverage failure`，**是无效测量**。`erase` 后**无并发**重跑得 `Combined 401 files`、`94.35%`，退出码 0。上面贴的是重跑结果。同一读法在修复前提交上的对照为 `Combined 401 files`、`94.37%`（§5），两次一致。

### 2.4 文档命令的坑（环境问题，非本改动）

```console
$ uv run pytest tests/test_team_model_tiering.py -q
× No solution found when resolving dependencies for split (markers: python_full_version >= '3.15'):
... aiohttp>=4.0.0a0 was yanked ... aiohttp>=3.14.5 cannot be used ... unsatisfiable
=== PYTEST EXIT: 1 ===
```

`uv run` 会重解析并撞上 `aiohttp` 的 yank 状态；`uv sync --frozen` + `.venv/bin/*` 正常。`pyproject.toml` 不在本次 diff 内，属既有环境问题（§6 观察项 O1）。

---

## 3. 检查二：自建 loopback 端点抓请求体

**不复用开发的 `_FakeEndpoint` 与开发断言**。我自写 `http.server` 端点，记录原始请求行、请求头、请求体字节与解析后的 JSON，断言只看服务端收到的东西（日志只用来做「同源」比对）。探针：`docs/verification/team-model-tiering-v2-wire-probe.py`。

场景 S1：父 provider `deepseek-reasoner` / 密钥 `parent-secret-uat`；成员 preset 绑 `deepseek-chat`。

```console
$ .venv/bin/python docs/verification/team-model-tiering-v2-wire-probe.py --repo /tmp/uat-v2 --tmp /tmp/probe-v2
### repo=/tmp/uat-v2 head=56f164fafd8615f1e646b7b8724faa223a2e33d0
[PASS] S1 请求条数: 1 条：['/v1/chat/completions']
[PASS] S1 线路 model: 发送='deepseek-chat' 期望='deepseek-chat'
[PASS] S1 Authorization 与父逐字相同: 收到='Bearer parent-secret-uat' 期望='Bearer parent-secret-uat'
[PASS] S1 路径: 收到='/v1/chat/completions'
[PASS] S1 日志 session/start.model 与线路同源: 日志='deepseek-chat' 线路='deepseek-chat'
[PASS] S2 装配期端点零命中: 旧端点收到 0 条
[PASS] S2 活端点收到请求: 1 条
[PASS] S2 线路 model 是绑定值: 发送='bound-model-v2'
[PASS] S2 密钥来自活实例（非装配期环境变量）: 收到='Bearer runtime-secret-uat' 期望='Bearer runtime-secret-uat'（装配期密钥='assembly-secret-uat'）
[PASS] S2 未被装配期模型打回: 发送='bound-model-v2'
[PASS] S2 日志与线路模型一致: 日志='bound-model-v2'
### 场景结果：[True, True]
=== PROBE EXIT: 0 ===
```

对四条要求逐条落点：

| 要求 | 证据 | 结论 |
|---|---|---|
| model 是绑定值 | 服务端 `body["model"] == "deepseek-chat"`（父是 `deepseek-reasoner`） | ✔ |
| Authorization 与父逐字相同 | `Bearer parent-secret-uat`，与父 provider 的密钥字节相同 | ✔ |
| 路径 `/v1/chat/completions` | 原始请求行 `/v1/chat/completions` | ✔ |
| 日志 `session/start.model` 与线路同源 | 日志 `deepseek-chat` = 线路 `deepseek-chat`；且**只有父端点收到请求**，不存在「日志一处、线路另一处」 | ✔ |

---

## 4. 检查三：父会话运行期切换过端点/模型

构造方式对齐 `session/host.py::_apply_pending`：装配期用端点 A（模型 `assembly-time-model`、密钥 `assembly-secret-uat`，并**故意把旧密钥写进环境变量** `PARENT_API_KEY`、旧地址写进 `DEEPSEEK_BASE_URL`），随后 `replace(env, provider=runtime_provider, settings=replace(settings, endpoint=...))` 换成端点 B（模型 `runtime-switch-model`、密钥 `runtime-secret-uat`），再派生绑 `bound-model-v2` 的成员。

判别位是 **Authorization**：若实现退回「按 provider 名 + 环境变量重建」（`build_provider`），子进程会拿到环境里的 `assembly-secret-uat`；只有克隆活实例才拿到 `runtime-secret-uat`。

```console
[PASS] S2 装配期端点零命中: 旧端点收到 0 条
[PASS] S2 线路 model 是绑定值: 发送='bound-model-v2'
[PASS] S2 密钥来自活实例（非装配期环境变量）: 收到='Bearer runtime-secret-uat' 期望='Bearer runtime-secret-uat'（装配期密钥='assembly-secret-uat'）
```

**结论** ✔：成员克隆的是**活实例**——地址、密钥取自运行期切换后的那份，模型被替换成绑定值；**没有被打回装配期旧值**。对应实现：[openai_compat.py](../../src/mini_harness/provider/openai_compat.py#L461-L475) 的 `with_model` 逐字转发 `__init__` 的 7 个入参（base_url/model/api_key/reasoning_effort/transport/proxy/timeout_s，无遗漏），[provider/\_\_init\_\_.py](../../src/mini_harness/provider/__init__.py#L20-L30) 的 `rebind_model`，[subagent.py](../../src/mini_harness/tools/subagent.py#L365) 的 `_prepare` 换 provider。

---

## 5. 反向对照：同一探针打修复前提交

用同一份探针跑 `8ad1690`（`56f164f` 的父提交），以证明探针**有判别力**、且绿灯是这次修复带来的：

```console
$ .venv/bin/python docs/verification/team-model-tiering-v2-wire-probe.py --repo /tmp/uat-prefix --tmp /tmp/probe-prefix
### repo=/tmp/uat-prefix head=8ad1690f53a1e8ce9e3aa6b3e95f1293e94c3abe
[FAIL] S1 线路 model: 发送='deepseek-reasoner' 期望='deepseek-chat'
[FAIL] S1 日志 session/start.model 与线路同源: 日志='deepseek-chat' 线路='deepseek-reasoner'
[FAIL] S2 线路 model 是绑定值: 发送='runtime-switch-model'
[FAIL] S2 日志与线路模型一致: 日志='bound-model-v2'
### 场景结果：[False, False]
=== PREFIX PROBE EXIT: 1 ===
```

修复前的现象被逐字复现：**日志写 `deepseek-chat`、请求体发父模型 `deepseek-reasoner`**，与缺陷描述一致；修复后同一探针全绿。覆盖率对照 `94.37%`（8ad1690，9460 语句）→ `94.35%`（56f164f，9469 语句），差值来自新增 9 条语句，未跌破地板。

---

## 6. 观察项（不影响本次判决，供 owner 处置）

- **O1（环境，非本改动）**：`uv run ...` 会因 `aiohttp>=3.14.5` 在 `python_full_version >= '3.15'` split 上不可满足而失败（PyPI 上 `aiohttp>=4.0.0a0` 已 yank）。谁按 `AGENTS.md` 的 `uv run coverage ...` 原样执行都会撞到；当前需 `uv sync --frozen` + `.venv/bin/*`。`pyproject.toml` 不在本 diff 内。
- **O2（谱系，非本改动）**：v2 与 v1 是共享 `7df16aa` 的分叉谱系，v2 不含 v1 的 tip；「fast-forward」若指「v1 被 v2 快进包含」则不成立，若指 v2 自身远端引用快进则无法事后复核。
- **O3（低优先）**：`rebind_model` 用 `assert isinstance(provider, OpenAICompatProvider)` 兜非 mock 实现，`python -O` 下 assert 会被剥离而退化成 `AttributeError`；当前只有两个 provider 实现，装配期已挡掉「mock + model」，不构成现实缺陷。

---

## 7. 复现步骤

```bash
# 1) 取分支（本地是浅克隆，先抓再建工作树）
git fetch origin refs/heads/change/team-model-tiering-v2:refs/remotes/origin/change/team-model-tiering-v2
git worktree add --detach /tmp/uat-v2 56f164fafd8615f1e646b7b8724faa223a2e33d0
cd /tmp/uat-v2 && uv sync --frozen

# 2) 测试
.venv/bin/pytest tests/test_team_model_tiering.py -q
.venv/bin/pytest -q

# 3) 覆盖率门禁（一步都别拆，也别并发跑任何 coverage 命令）
.venv/bin/coverage erase
.venv/bin/coverage run -m pytest -q
.venv/bin/coverage combine
.venv/bin/coverage report --fail-under=94 --show-missing

# 4) 独立抓包（S1 线路与日志同源 / S2 运行期切换）
.venv/bin/python docs/verification/team-model-tiering-v2-wire-probe.py --repo /tmp/uat-v2 --tmp /tmp/probe-v2

# 5) 反向对照（判据有判别力）
git worktree add --detach /tmp/uat-prefix 8ad1690f53a1e8ce9e3aa6b3e95f1293e94c3abe
cd /tmp/uat-prefix && uv sync --frozen
.venv/bin/python <workspace>/docs/verification/team-model-tiering-v2-wire-probe.py --repo /tmp/uat-prefix --tmp /tmp/probe-prefix
# 期望：修复前 4 条 FAIL、退出码 1
```

---

## 8. 证据清单

| 证据 | 位置 |
|---|---|
| 抓包探针（本会话自建） | `docs/verification/team-model-tiering-v2-wire-probe.py` |
| 覆盖率明细（全量重跑） | `/tmp/cov-report.txt`（临时，命令见 §7） |
| 抓包运行产物 | `/tmp/probe-v2/`、`/tmp/probe-prefix/`（临时日志，命令可重建） |
| 验收工作树 | `/tmp/uat-v2`（head 56f164fa，`git diff HEAD` 为空）——**已回收**，按 §7 重建 |
| 对照工作树 | `/tmp/uat-prefix`（head 8ad1690）——**已回收**，按 §7 重建 |
