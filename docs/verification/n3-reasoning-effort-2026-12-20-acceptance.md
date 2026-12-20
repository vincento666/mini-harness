# N3 独立验收报告 — `change/shell-reasoning-effort`

- 验收时间：2026-12-20 夜
- 验收角色：测试工程师（独立会话，未使用开发上下文，不接受开发自述）
- 验收对象：shared 盘 `n3-reasoning-effort-2026-12-20/0001-fix-shell-reasoning-effort-on-create.patch`（sha256 `97af1197d3ab582ee6ed06d7bb30924bbd8627ffe68af48cbf9eb426b60e6332`）与 `HANDOFF.md`
- 基线：`integration/nightly-2026-12-20@c0a16c163196293bc26200da5b76154ae2f4c9b0`
- 开发声明 head：`669988d9fa227b3003bb27aa009506fb412b3d8e`

## 总结论：**PASS**（仅限本验收卡的 5 项判据）

代码行为与判据全部通过；机制已在真实宿主上实测。另发现 **3 处交接文档与实况不符（低）**、**2 个开发已披露的残余缺口（低）**、**1 项流程性缺口**，均不构成本次验收失败项；但本报告**不构成合入 `main` 的发布门禁通过**（UAT / 真实模型端点 / 变异 / 三端 CI 未跑）。

| # | 判据 | 结论 |
|---|---|---|
| 1 | 红→绿：无修复跑新增用例失败，补丁后同用例通过 | PASS |
| 2 | 改动面仅 2 个壳侧文件，无内核协议 / Python 改动 | PASS |
| 3 | 无会话选强度 → 恰好一次 `POST /providers`，body 带 `id` 与 `reasoning_effort`；有会话路径不回归 | PASS |
| 4 | Composer.test.tsx 29 passed；typecheck 0；全量 vitest 仅 `kernel-diff` 失败且干净基线同失败 | PASS |
| 5 | `provider_id` + `reasoning_effort` 互斥是否真 400（真实宿主实测） | PASS（实测 400） |

## 一、验收环境与基线

- 干净克隆：`/tmp/n3/repo`（`git clone --filter=blob:none`，检出 `c0a16c1`）
- 基线对照工作树：`/tmp/n3/base`（`git worktree add -b n3-base /tmp/n3/base c0a16c1`）
- Node `v22.23.4` / npm `10.9.9` / vitest `2.1.9`；`shell` 依赖 `npm ci` 退出码 0（246 packages）
- 补丁应用：

```
cd /tmp/n3/repo && git checkout -b n3-verify c0a16c1
git am /trae/shared/.../0001-fix-shell-reasoning-effort-on-create.patch
AM_EXIT=0
HEAD = 82c676db（本地重建提交）
git diff --stat c0a16c1 HEAD → 2 files changed, 61 insertions(+)
git diff c0a16c1 HEAD > patch.diff; git diff c0a16c1 669988d > remote.diff; diff 两者 → 无差异
⇒ 补丁树与远端分支 669988d 完全等价
```

- 远端实况：`git ls-remote origin refs/heads/change/shell-reasoning-effort` → `669988d9...`（分支已在远端，见问题 P1）

## 二、逐条证据

### 1. 红 → 绿（命令、退出码、输出）

红态构造方式：应用补丁后仅把实现文件回退到基线，保留新增判据（等价于「只有测试、没有修复」）。

```
cd /tmp/n3/repo && git checkout c0a16c1 -- shell/src/components/Composer.tsx
git status --short → M shell/src/components/Composer.tsx
```

| 步骤 | 命令 | 退出码 | 关键输出 |
|---|---|---|---|
| 红（定向） | `cd /tmp/n3/repo/shell && npx vitest run tests/components/Composer.test.tsx -t "还没有会话时选强度"` | **1** | `× 模型菜单的推理等级 > 还没有会话时选强度写回默认 provider 记录…`；`- Expected 1 / + Received 0`（`Composer.test.tsx:1137:41`）；`Tests 1 failed | 28 skipped (29)` |
| 红（整文件） | `npx vitest run tests/components/Composer.test.tsx` | **1** | `Tests 1 failed | 28 passed (29)`，失败项仅新增判据 |
| 绿（定向） | 恢复后 `npx vitest run tests/components/Composer.test.tsx -t "还没有会话时选强度"` | **0** | `✓ tests/components/Composer.test.tsx (29 tests | 28 skipped)`；`Tests 1 passed | 28 skipped (29)` |
| 绿（整文件） | `npx vitest run tests/components/Composer.test.tsx` | **0** | `Tests 29 passed (29)` |

红态失败原因是断言值（POST 次数 0≠1），不是渲染/编译异常。

### 2. 改动面

```
git diff --name-only c0a16c1 669988d
shell/src/components/Composer.tsx
shell/tests/components/Composer.test.tsx
git diff --stat → 2 files changed, 61 insertions(+), 0 deletions(-)
git diff --name-only c0a16c1 669988d | grep -E '\.py$|^src/|^tests/|openspec|docs/' → 无命中
git diff c0a16c1 HEAD --check → 退出码 0
```

结论：仅壳侧实现 + 对应测试；无内核协议、无 Python、无 openspec/docs 改动。

### 3. 行为

**（a）无会话选强度 → 恰好一次 `POST /providers`，body 带 `id` 与 `reasoning_effort`**
新增判据（`shell/tests/components/Composer.test.tsx:1095`）用 fetch 桩只记录 `POST …/providers`，断言：

```
await waitFor(() => expect(patches).toHaveLength(1));
expect(JSON.parse(patches[0]!)).toMatchObject({ id: "p1", reasoning_effort: "low" });
```

`patches` 长度 1 即「恰好一次」；`toMatchObject` 钉住 `id` 与 `reasoning_effort` 两个值。绿态实测通过（见上表）。

**（b）真实宿主上壳侧 payload 可用**
按壳侧 `saveProviderEffort` 实际发出的 body（无 token、`id`+`reasoning_effort`）对真实宿主实测：

| 步骤 | 请求 | 结果 |
|---|---|---|
| 1 | `POST /providers {mode:preset, preset:deepseek, token:sk-test}` | **201**，`reasoning_effort: ""`、`has_token: true` |
| 2 | `POST /providers {id, mode:preset, preset, base_url, model, proxy:"", vision:false, reasoning_effort:"low"}` | **200**，`reasoning_effort: "low"`，**`has_token: true`（token 未被清空）** |
| 3 | `GET /providers` | **200**，记录里 `reasoning_effort: "low"`、`has_token: true` |
| 4 | `POST /sessions {provider_id}` | **201** |
| 5 | `POST /sessions/{id}/model {}` | **200**，`selection.reasoning_effort: "low"` |

⇒ 壳侧写入 → 宿主记录 → 新会话注入，整条链在真实宿主上闭合。

**（c）有会话路径不回归**
- 既有判据「推理等级一行列出该模型的档位，选中后立刻提交强度」等 28 条在同一文件内全绿；
- 补丁实现只在 `switchModel` 返回 `"no-session"` 时新增早退分支，`"ok"` 分支代码未动（diff 仅 14 行新增）；
- 全量 vitest 由基线 745 passed 变为 746 passed，增量恰为新增 1 条，无其它用例转红（见 §4）。

### 4. 单测 / 类型 / 全量

| 检查 | 命令 | 退出码 | 输出 |
|---|---|---|---|
| Composer 单文件 | `cd shell && npx vitest run tests/components/Composer.test.tsx` | **0** | `Tests 29 passed (29)` |
| 类型 | `npm run typecheck`（`tsc --noEmit`） | **0** | 无输出 |
| 全量（补丁态） | `npx vitest run` | **1** | `Test Files 1 failed | 90 passed (91)`；`Tests 1 failed | 746 passed (747)` |
| 全量（干净基线） | 同上，`/tmp/n3/base` | **1** | `Test Files 1 failed | 90 passed (91)`；`Tests 1 failed | 745 passed (746)` |

两态唯一失败项相同：`tests/core/kernel-diff.test.ts > 内核 fold ↔ 壳 reducer 差分 > 同一段捕获帧的消息序列逐条相等`，原因相同：

```
Command failed: uv run --project .. python tests/kernel_projection.py tests/fixtures/mock-turn.jsonl
× No solution found ... aiohttp>=3.14.5 cannot be used（镜像只有 aiohttp<3.14.5）
```

⇒ 与本次改动无关，环境性失败（与任务提示一致）。

### 5. 机制核对：`provider_id` + `reasoning_effort` 互斥确为 400（真实宿主实测）

源码：`src/mini_harness/cli/host.py:291` `_PROVIDER_ENDPOINT_FIELDS` 含 `reasoning_effort`；`_bind_provider` 用 `conflicts = (_PROVIDER_ENDPOINT_FIELDS | {"vision"}) & set(body)` 生成 400。

本地起宿主（uv 镜像缺 `aiohttp 3.14.5`，改用 PyPI 直连 venv：CPython 3.12.14 + aiohttp 3.14.5，仅用于机制验证，不作为仓库门禁结论）：

| 场景 | 请求 | 结果 |
|---|---|---|
| 对照：只给 provider_id | `POST /sessions {provider_id}` | **201** |
| 关注：provider_id + 强度 | `POST /sessions {provider_id, reasoning_effort:"low"}` | **400** `INVALID_ARGUMENT`，detail=`provider_id 与 reasoning_effort 互斥：端点与视觉能力只从 provider 记录读` |
| 记录注入 | 记录 `reasoning_effort:"high"`，建会话后 `POST /sessions/{id}/model {}` | **200**，`selection.reasoning_effort: "high"` |

既有 Python 判据（真实宿主）：
- `test_the_effort_is_persisted_and_binds_into_the_next_session`（provider 记录强度进 `session/start.payload`）→ **2 passed**（含 `test_editing_without_effort_keeps_it_and_garbage_is_rejected`）
- `test_session_rejects_provider_conflicts_and_unknown_id` → **passed**，但它断言的是 `provider_id` + **`model`** 冲突，**未**专门断言 `reasoning_effort`（见问题 P3）

## 三、问题与严重度

| 编号 | 严重度 | 问题 | 证据 | 建议 |
|---|---|---|---|---|
| P1 | 低 | 交接写「推送 BLOCKED（沙箱无 GitHub 凭据）」，但远端分支已存在且等于 669988d | `git ls-remote` → `669988d9… refs/heads/change/shell-reasoning-effort`；补丁树与 669988d 一致 | 更正交接（若为他人代推请注明），避免后续按「无远端分支」重复重建 |
| P2 | 低 | 交接行数口径不准：写「2 个文件 +60/−1」「Composer +15」「测试 +46」 | 实测 `61 insertions(+), 0 deletions`；Composer +14；测试 +47 | 更正交接数字 |
| P3 | 低 | 交接称 `tests/test_cli_host_providers.py:539` 断言「`provider_id` + `reasoning_effort` 互斥 400」；该用例实际断言 `provider_id` + `model` 冲突 | 源码 539 行附近用例体；`reasoning_effort` 互斥目前无仓库内判据 | 补一条钉 `reasoning_effort` 的 Python 判据（或在交接里改成「同一代码路径、未单测」） |
| P4 | 低（残余缺口） | 完全没有 provider 记录（仅旧档案 profiles）时，无会话选强度仍静默丢弃：`target` 为 null 直接不发请求 | 新增逻辑 `target !== null` 才 PATCH；开发 HANDOFF 第 3 条已披露 | 记入后续缺口单，不阻塞本次 |
| P5 | 低（残余缺口） | 无会话时「推理等级」显示「不支持」，写入记录后菜单当次不回显 | `currentEffort` 取自 projection（空会话为 null）；开发 HANDOFF 第 4 条已披露 | UI 文案/取值口径另立 |
| P6 | 观察 | 无会话切换 provider 候选（`providerOptions` 的 body 会带记录里的 `reasoning_effort`）现在也会多发一次幂等 `POST /providers`，把同一档写回同一记录 | `shell/src/core/model-menu.ts:89-90` + 新分支 | 非回归（全量测试绿），仅提示行为面轻微扩大 |
| P7 | 流程 | 未走 OpenSpec change，无 `docs/verification/`、无真实端点/UAT/变异记录 | 补丁仅 2 文件；开发 HANDOFF 第 5 条已披露 | 按团队规范属「缺陷修复自助 PR」；但合入 `main` 前仍需 PR 门禁（三端 CI + 独立验收 + UAT/变异） |

无高/中severity问题；未发现功能错误、凭据丢失或数据破坏风险（token 在同一 `id` 覆盖时保留，已实测）。

## 四、与开发声明的一致性

| 开发声明 | 实测 | 一致？ |
|---|---|---|
| 基线 `integration/nightly-2026-12-20@c0a16c1` | 分支自 c0a16c1 切出，单提交，`git am` 干净 | 是 |
| 本地 head `669988d` | 远端分支 head 即 669988d，补丁树与之一致 | 是 |
| 红：`expected [] to have a length of 1 but got +0` | 红态 `Expected 1 / Received 0`，1 failed / 28 skipped | 是 |
| 绿：同命令 1 passed | 1 passed / 28 skipped；整文件 29 passed | 是 |
| `Composer.test.tsx` 29 passed | 29 passed | 是 |
| `npm run typecheck` 干净 | 退出码 0 | 是 |
| 全量 746 passed / 1 failed；基线同失败 | 补丁 746/1，基线 745/1，失败项同为 kernel-diff | 是 |
| `provider_id` + `reasoning_effort` 互斥 400 | 真实宿主实测 400，detail 与源码一致 | 是 |
| 改动文件 2 个：Composer.tsx + 测试 | 一致 | 是 |
| 「+60/−1」「+15」「+46」 | 实际 61 insertions / 0 deletions；+14；+47 | **否**（P2） |
| 「推送 BLOCKED」 | 远端已有 `change/shell-reasoning-effort@669988d` | **否**（P1） |
| 「tests/test_cli_host_providers.py:539 也断言这条 400」 | 该用例断言 `provider_id`+`model`，非 `reasoning_effort` | **否**（P3） |

## 五、未覆盖路径（不推断为 PASS）

1. 浏览器 E2E（Playwright）未跑：无真实点击建会话的端到端观感验证。
2. 真实模型端点未接：只起宿主 + 本地 provider 记录；`session/start.payload` 带档位由既有 Python 判据与 `POST /sessions/{id}/model {}` 观察证明，**未**对真实模型发 chat 请求。
3. UAT 场次未跑（无会话「推理等级」显示「不支持」等观感问题未列入本次判据）。
4. 变异测试未跑（本次为单点缺陷修复，未按里程碑收口）。
5. 仓库官方 Python 门禁（`uv run ruff/mypy/coverage`）未跑：本次无 Python 改动，且本机 uv 镜像缺 `aiohttp 3.14.5`（基线与补丁态同失败）；机制验证使用的 PyPI 直连 venv 不作为门禁结论。
6. 旧宿主（不认 `reasoning_effort` 字段）路径未验证：壳侧写入会因 400 失败，`saveProviderCompat` 只对 `vision` 做降级重发，强度失败会静默落 `providersError`。属兼容性问题，非本次改动引入。

## 六、复现命令汇总

```bash
# 0) 干净克隆与基线
git clone --filter=blob:none https://github.com/vincento666/mini-harness.git /tmp/n3/repo
cd /tmp/n3/repo && git checkout c0a16c163196293bc26200da5b76154ae2f4c9b0
git worktree add -b n3-base /tmp/n3/base c0a16c1
cp -r shell/node_modules /tmp/n3/base/shell/node_modules
cd shell && npm ci

# 1) 应用补丁并核对树等价
git checkout -b n3-verify c0a16c1
git am /trae/shared/agv2_51d3dbc68d74e271f017a523ead8732776018c3d/n3-reasoning-effort-2026-12-20/0001-*.patch
git diff c0a16c1 HEAD > /tmp/n3/patch.diff
git diff c0a16c1 669988d > /tmp/n3/remote.diff && diff /tmp/n3/patch.diff /tmp/n3/remote.diff

# 2) 绿
cd /tmp/n3/repo/shell && npx vitest run tests/components/Composer.test.tsx
npm run typecheck

# 3) 红（仅回退实现）
cd /tmp/n3/repo && git checkout c0a16c1 -- shell/src/components/Composer.tsx
cd shell && npx vitest run tests/components/Composer.test.tsx -t "还没有会话时选强度"
cd /tmp/n3/repo && git checkout HEAD -- shell/src/components/Composer.tsx

# 4) 全量对照
cd /tmp/n3/repo/shell && npx vitest run
cd /tmp/n3/base/shell && npx vitest run

# 5) 机制（PyPI 直连 venv，仅验证用）
uv venv /tmp/n3/venv --python 3.12
uv pip install --python /tmp/n3/venv/bin/python --index-url https://pypi.org/simple -e . pytest pytest-asyncio coverage
/tmp/n3/venv/bin/python /tmp/n3/check_effort_conflict.py
/tmp/n3/venv/bin/python /tmp/n3/check_shell_payload.py
/tmp/n3/venv/bin/python -m pytest -q \
  tests/test_cli_host_providers.py::test_the_effort_is_persisted_and_binds_into_the_next_session \
  tests/test_cli_host_providers.py::test_editing_without_effort_keeps_it_and_garbage_is_rejected
```

## 七、只读声明

- 未合并、未 force push、未触发 workflow、未修改产品代码；所有构建/测试在 `/tmp` 临时克隆中完成。
- 交付仓库 `/workspace/mini-harness-uapets9r` 未改动，仅新增本报告（未提交，`git status --short` 可见）。
- 两份实测脚本随报告放在共享盘同目录：`check_effort_conflict.py`、`check_shell_payload.py`。
