# mini-harness 旧 nightly ↔ 新 nightly 只读盘点（2026-12-25）

> 范围：只读调研，未改任何分支、未 cherry-pick、未 push、未开 PR、未合并。仓库工作区保持干净；测试/合并冲突验证在 `/tmp` 的导出副本里做，不触碰仓库分支与工作树。
> 证据标注：**【measured】** = 命令/API/测试实测；**【inferred】** = 基于文件与代码的推断。

## 结论先行

1. 目标旧 nightly 是 `origin/integration/nightly-2026-12-22`，head `c956e4c6721a3e88ac8eb6f24ac16b457225a6cd`。相对新 nightly `origin/integration/nightly-2026-12-25@b5786bb`：**old ahead 40 / behind 117**（base=new，head=old）；merge-base 为 `7df16aa`。【measured】
2. 40 个提交 = **28 个内容提交 + 12 个集成合并提交**。`git cherry` 的 patch-id 对比显示 **0 个精确重复**；但按文件树/功能/测试对比：hot-reload 的 4 个代码提交功能已在 exp 的 tiering v2 P1/P2 中；旧 team-model-tiering 的 2 个提交已被 exp v2 取代且口径相反（旧把 `model` 放 `[subagent.presets]`，新放 `[team.presets]`），旧 12 条测试在新树全红。【measured】
3. **credentials-provider 组共 12 个内容提交（0f8501f..1f09fa8）+ 1 个合并包装（ddf49d6）**，基座 `edba530` 已在新 nightly 中；新 nightly/exp **没有**任何等价实现（无 `credentials.py`、无 `--api-key-file`、provider store 仍是 v1）。【measured】
4. 只回流 credentials-provider：净合并模拟只有 **1 个冲突文件** `src/mini_harness/session/host.py`（import 块）；按提交逐个模拟还会在 `session/assembly.py`、`cli/host.py`、`cli/main.py`、`cli/provider_store.py` 遇到上下文冲突。在 `/tmp` 解掉 import 冲突后：credentials 79 测试、host provider 24 测试、相关 172 测试、cli host/subagent 76 测试全过，ruff/mypy 全绿。【measured，模拟合并树；非真实 cherry-pick】
5. 其余独有项里**不能丢**的是：`c7be7d3` 的 live-visibility 两处缺陷修复（新 nightly 仍存在该 bug，净合并模拟无冲突）；旧 hot-reload 的 **11 条测试**（在新树上原样全绿，但新树缺这批派生门判据）；`openspec-lint-green` 的 ADR-0075/门禁/流程规则（可选，需解 1 处 spec 冲突）。
6. 建议：**选「只回流 credentials-provider」**；另把 `c7be7d3` 与 11 条 hot-reload 测试作为独立小项补回；**不要全量回流**（15 个冲突文件 + 与 v2 语义/ADR 编号冲突 + 13.5MB 二进制工件 + 旧 D4 测试全红）。credentials-provider 自身收尾四项（8.1–8.4）尚未完成，不能宣称已可归档；issue #8 的「无法选择模型和思考强度」部分不在该 change 范围内。【inferred】

---

## 1. 分支与 compare

| 项 | 值 | 证据 |
|---|---|---|
| 旧 nightly 分支 | `origin/integration/nightly-2026-12-22` | 【measured】`git ls-remote` / `git rev-parse` |
| 旧 nightly head | `c956e4c6721a3e88ac8eb6f24ac16b457225a6cd`（2026-12-22 13:51:10 +0800，dev-engineer，`feat: update workspace`） | 【measured】 |
| 新 nightly 分支 | `origin/integration/nightly-2026-12-25` | 【measured】 |
| 新 nightly head | `b5786bb2100f345957c2f4901c6f20e1c67cf47d`（2026-12-25 02:06:43 +0800，trae-solo-agent，merge exp/agent-team-0.1.5@1140016 into main@dd45448） | 【measured】 |
| merge-base | `7df16aa3af6a44b6445040aef1b7b59545e55761`（2026-12-21 14:09:07，`merge: docs/c10-closeout 进 exp/agent-team-0.1.5`） | 【measured】 |
| compare（base=new `b5786bb`，head=old `c956e4c`） | **ahead_by = 40，behind_by = 117** | 【measured】`git rev-list --left-right --count old...new` = `40 117` |
| 反向 compare（base=old，head=new） | ahead_by = 117，behind_by = 40 | 【measured】 |

补充【measured】：remote 上除 2026-12-25 外还有多条 `integration/nightly-*`，相对新线的 ahead/behind 分别为：12-17 `23/253`、12-18 `135/240`、12-20 `144/240`、12-21 `21/117`、12-22 `40/117`；其中 12-21 是 12-22 的祖先，12-22 是唯一恰好约 40 个提交且最晚的旧线。

旧 nightly 首父链（从 merge-base 之后）：
`dd45448`(main) → `ddf49d6`(merge creds) → `5e94098`(merge live-visibility) → `dbef74d`(merge openspec-lint) → `a345450`(merge team-model-tiering) → 8 个 hot-reload merge → `ed46e56` → `98a96f8` → `c956e4c`。

---

## 2. 40 个提交分类表

> 口径：按 `merge-base..c956e4c` 的 40 个提交逐条列出；改动文件数：普通提交对父提交，合并提交对第一父提交（合并提交的“文件数”会因第二父分支基线较旧而偏大，仅作形状参考）。
> 类别：**C** = credentials-provider / 与 issue #8 相关；**D** = 已被 exp 落地或 v2 取代（不应回流）；**U** = 仍独有功能/修复；**M** = 文档/CI/杂项。
> 注意：`git cherry` 显示 28 个非合并提交全部为 `+`（无 patch-id 精确重复）；D 类是按文件树/功能/测试对比判定。

| # | sha | 日期 | 作者 | 标题 | 改动文件数 | 类别 |
|---:|---|---|---|---|---:|---|
| 1 | `0f8501f` | 2026-12-20 | trae-agent | docs(openspec): credentials-provider 的 propose（受管凭据文件与解析优先级） | 8 | C |
| 2 | `e2f4ef1` | 2026-12-20 | trae-agent | docs(openspec): 明确 --api-key-file 显式缺失是失败 | 1 | C |
| 3 | `8be73f8` | 2026-12-20 | trae-agent | feat(credentials): 受管凭据层的三层解析、原子写与跨进程锁 (1.1/1.2/1.3) | 2 | C |
| 4 | `93cdbbe` | 2026-12-20 | trae-agent | feat(credentials): build_provider 接入、--api-key-file 与 provider 存储 v2 (2.1/2.2/3.1/3.2/4.1/6.1) | 10 | C |
| 5 | `002f731` | 2026-12-20 | trae-agent | fix(credentials): 同长度紧邻重写后缓存必读新值 (N1) | 3 | C |
| 6 | `74b8daa` | 2026-12-21 | vincento666 | docs(openspec): 三条超长 Requirement 按行为拆分，归档三条硬约束进流程 | 4 | M |
| 7 | `c01284f` | 2026-12-21 | vincento666 | docs(openspec): Purpose 占位清零、memory 补 THEN，并加 fail-on-new 门禁 | 17 | M |
| 8 | `39ea428` | 2026-12-21 | trae-agent | feat(credentials): 解析宽口径与 Linux 钥匙串真实后端 (1.2, 6.1) | 2 | C |
| 9 | `df73a1a` | 2026-12-21 | trae-agent | feat(tools): bash 子进程剔除已知密钥环境变量 (7.1) | 7 | C |
| 10 | `77bdcbe` | 2026-12-21 | trae-agent | feat(provider): 已建会话每次请求重解析密钥, resume 保留 --api-key-file (2.1, 2.2) | 6 | C |
| 11 | `08dfc78` | 2026-12-21 | trae-agent | feat(host): v1→v2 启动期迁移、占位兜底与脏凭据错误面 (4.1-4.3, 3.1) | 4 | C |
| 12 | `e0866ee` | 2026-12-21 | trae-agent | feat(shell): provider 表单只写不读密钥 (5.1) | 2 | C（shell UI） |
| 13 | `80ddaaa` | 2026-12-21 | trae-agent | docs(openspec): 同步 credentials-provider 决策、判据与 UAT 骨架 | 7 | C |
| 14 | `1f09fa8` | 2026-12-21 | trae-agent | test(credentials): 覆盖钥匙串命令真跑、未找到与不可用的回落 (6.1) | 1 | C |
| 15 | `e8aa3ac` | 2026-12-21 | traeagent | feat: update workspace（旧 D4 模型分层实现，`model` 放 `[subagent.presets]`） | 10 | D |
| 16 | `c7be7d3` | 2026-12-21 | traeagent | feat: update workspace（实际为 fix/live-visibility：I1 snapshot 坏日志 500 / I2 失败子会话不可查） | 8 | U |
| 17 | `a2e8126` | 2026-12-21 | traeagent | feat: update workspace（旧 D4 决策表/注释订正） | 2 | D |
| 18 | `ddf49d6` | 2026-12-21 | trae-agent | merge: change/credentials-provider-v3（176 提交）进 nightly-2026-12-21 | 564 | C（merge） |
| 19 | `5e94098` | 2026-12-21 | trae-agent | merge: fix/live-visibility-snapshot-and-failed-entry（1.2 I1/I2 两处缺陷）进 nightly-2026-12-21 | 230 | U（merge） |
| 20 | `dbef74d` | 2026-12-21 | trae-agent | merge: change/openspec-lint-green 进 nightly-2026-12-21 | 18 | M（merge） |
| 21 | `a345450` | 2026-12-21 | trae-agent | merge: change/team-model-tiering 进 nightly-2026-12-21 | 11 | D（merge） |
| 22 | `fc8ab99` | 2026-12-21 | agent | docs(team-preset-hot-reload): propose 第一段——proposal、tasks 与两个 spec delta | 4 | M |
| 23 | `aaf7500` | 2026-12-21 | agent | docs(team-preset-hot-reload): propose 第二段——design | 1 | M |
| 24 | `a672f7c` | 2026-12-21 | agent | docs(team-preset-hot-reload): propose 第三段——UAT 场次骨架 | 1 | M |
| 25 | `be28980` | 2026-12-21 | agent | feat(team): O1 修正——成员 preset 的配置源改为 [team.presets.*] | 10 | D |
| 26 | `9bf35e5` | 2026-12-21 | agent | feat(team): 成员派生读 [team.presets.*]，旧键按 C-10 口径映射 | 2 | D |
| 27 | `491ecff` | 2026-12-21 | agent | feat(team): TeamPresetCatalog——派生门上的整表校验与一次引用交换 | 4 | D |
| 28 | `c5cbfce` | 2026-12-21 | agent | feat(team): 派生门接上 catalog——快照派生、子 config_hash 锚定、idle 唤醒不回读 | 4 | D |
| 29 | `d7e5856` | 2026-12-21 | agent | docs(team-preset-hot-reload): ADR-0075、文档增量、候选场次判据与复验返修记录 | 6 | M（含独有测试） |
| 30 | `79aeb91` | 2026-12-22 | dev-engineer | merge: change/team-preset-hot-reload-propose-spec 进 nightly-2026-12-22 | 4 | M（merge） |
| 31 | `4440e68` | 2026-12-22 | dev-engineer | merge: change/team-preset-hot-reload-propose-design 进 nightly-2026-12-22 | 1 | M（merge） |
| 32 | `675aa2a` | 2026-12-22 | dev-engineer | merge: change/team-preset-hot-reload-propose-uat 进 nightly-2026-12-22 | 1 | M（merge） |
| 33 | `f46b5b6` | 2026-12-22 | dev-engineer | merge: change/team-preset-hot-reload-o1-config 进 nightly-2026-12-22 | 10 | D（merge） |
| 34 | `ab2ee16` | 2026-12-22 | dev-engineer | merge: change/team-preset-hot-reload-o1-bind 进 nightly-2026-12-22 | 2 | D（merge） |
| 35 | `054053c` | 2026-12-22 | dev-engineer | merge: change/team-preset-hot-reload-catalog 进 nightly-2026-12-22 | 4 | D（merge） |
| 36 | `d95bde2` | 2026-12-22 | dev-engineer | merge: change/team-preset-hot-reload-wiring 进 nightly-2026-12-22 | 4 | D（merge） |
| 37 | `5b0f39d` | 2026-12-22 | dev-engineer | merge: change/team-preset-hot-reload-docs-v3 进 nightly-2026-12-22 | 6 | M（merge） |
| 38 | `ed46e56` | 2026-12-21 | dev-engineer | docs(shell): 统计行速率收敛为 TTFT/TPOT，原型删无实现页 | 28 | M |
| 39 | `98a96f8` | 2026-12-22 | dev-engineer | chore(nightly): ADR 编号去重——热重载 0075→0076、统计行 0072→0077 | 10 | M |
| 40 | `c956e4c` | 2026-12-22 | dev-engineer | feat: update workspace（加入 artifacts/mini-harness-0.1.1-linux-x86_64.tar.gz 13.5MB + sha256） | 2 | M |

### 分类汇总

| 类别 | 内容提交 | 合并包装 | 合计 | 代表 sha |
|---|---:|---:|---:|---|
| C：credentials-provider / issue #8 相关 | 12 | 1 | **13** | `8be73f8`、`93cdbbe`、`1f09fa8`、`ddf49d6` |
| D：已在 exp 落地 / 被 v2 取代（不应回流） | 6 | 5 | **11** | hot-reload 代码 `be28980`/`491ecff`/`c5cbfce`；旧 D4 `e8aa3ac`；merge `a345450` |
| U：仍独有功能/修复 | 1 | 1 | **2** | `c7be7d3`（+ merge `5e94098`） |
| M：文档/CI/杂项 | 9 | 5 | **14** | `74b8daa`、`c01284f`、`d7e5856`、`ed46e56`、`c956e4c` |
| **合计** | **28** | **12** | **40** | |

D 类拆解【measured】：
- `be28980`、`9bf35e5`、`491ecff`、`c5cbfce`（+ 4 个对应 merge）：新 nightly 的 exp tiering v2 P1/P2（`d707405`、`33ade84`、`511e6cb`）已包含 `[team.presets]` 配置源、`TeamPresetCatalog`、派生门 `snapshot()`、子 `config_hash` 锚定；把旧 `test_team_preset_hot_reload.py` + `test_team_preset_reload_candidates.py` 原样放进新树跑：**11 passed**。
- `e8aa3ac`、`a2e8126`（+ merge `a345450`）：旧 D4 把 `model` 放在 `[subagent.presets]`，新 v2 把 `model` 放在 `[team.presets]` 且把 `[subagent.presets].model` 判为迁移提示；旧 `test_team_model_tiering.py` 放到新树跑：**12 failed**（`build_subagent_policy() got an unexpected keyword argument 'provider'` 等）。

---

## 3. credentials-provider 组

### 3.1 提交清单（12 个内容提交，按父链顺序）【measured】

基座：`edba530`（`merge: subagent-structured-receipt 进 exp`，**已在新 nightly 历史中**）。远端对应分支：`change/credentials-provider-v3 @ 1f09fa8`（另有较早的 `change/credentials-provider-impl-v2 @ 002f731`、并行旧实现 `change/credentials-provider-impl @ 6d2400d`；`6d2400d` 比 v3 少 10 个提交、日期更早，已被 v3 取代）。旧 nightly 里由 merge `ddf49d6` 合入；该 merge 的“176 提交”= 164 个已在 new 的 exp 历史 + 12 个本组提交。

| 顺序 | sha | 标题 | 文件数 |
|---:|---|---|---:|
| 1 | `0f8501f` | docs(openspec): credentials-provider 的 propose | 8 |
| 2 | `e2f4ef1` | docs(openspec): 明确 --api-key-file 显式缺失是失败 | 1 |
| 3 | `8be73f8` | feat(credentials): 受管凭据层三层解析、原子写与跨进程锁 | 2 |
| 4 | `93cdbbe` | feat(credentials): build_provider 接入、--api-key-file 与 provider 存储 v2 | 10 |
| 5 | `002f731` | fix(credentials): 同长度紧邻重写后缓存必读新值 (N1) | 3 |
| 6 | `39ea428` | feat(credentials): 解析宽口径与 Linux 钥匙串真实后端 | 2 |
| 7 | `df73a1a` | feat(tools): bash 子进程剔除已知密钥环境变量 (7.1) | 7 |
| 8 | `77bdcbe` | feat(provider): 已建会话每次请求重解析密钥, resume 保留 --api-key-file | 6 |
| 9 | `08dfc78` | feat(host): v1→v2 启动期迁移、占位兜底与脏凭据错误面 | 4 |
| 10 | `e0866ee` | feat(shell): provider 表单只写不读密钥 (5.1) | 2 |
| 11 | `80ddaaa` | docs(openspec): 同步 credentials-provider 决策、判据与 UAT 骨架 | 7 |
| 12 | `1f09fa8` | test(credentials): 覆盖钥匙串命令真跑、未找到与不可用的回落 (6.1) | 1 |

### 3.2 涉及文件（32 个文件，+3408/-87）【measured】

- 新增/核心：`src/mini_harness/credentials.py`（+601）、`tests/test_credentials.py`（+837）、`tests/test_credentials_provider.py`（+157）、`tests/test_cli_credentials.py`（+203）。
- 改运行时代码：`src/mini_harness/cli/host.py`、`src/mini_harness/cli/main.py`、`src/mini_harness/cli/provider_store.py`、`src/mini_harness/loop/settings.py`、`src/mini_harness/loop/turn_loop.py`、`src/mini_harness/provider/openai_compat.py`、`src/mini_harness/session/assembly.py`、`src/mini_harness/session/host.py`、`src/mini_harness/tools/bash_tools.py`、`src/mini_harness/tools/command_runner.py`。
- 壳侧（UI）：`shell/src/components/ProviderForm.tsx`、`shell/tests/components/StartDialog.test.tsx`。
- 既有测试：`tests/test_bash_tool.py`、`tests/test_cli_host_providers.py`、`tests/test_cli_run.py`、`tests/test_cli_runner_unavailable.py`、`tests/test_command_runner.py`、`tests/test_provider_openai.py`、`tests/test_vocabulary_reachability.py`。
- OpenSpec/文档：`openspec/changes/credentials-provider/{.openspec.yaml,proposal.md,design.md,tasks.md,specs/{cli,config-layering,host-api,web-shell}/spec.md}`、`docs/verification/credentials-provider-uat.md`。

### 3.3 exp 上是否有等价实现【measured】

**没有。**
- 新 nightly 文件树中无任何 `credential*` 文件；`git grep` 在新 nightly 的 `src/tests/docs` 中搜不到 `api-key-file` / `api_key_file` / `mini_harness.credentials`。
- 新 nightly 的 `src/mini_harness/cli/provider_store.py` 仍是 `STORE_VERSION = 1`（token 内联在 `providers.json`）；旧 nightly 是 `STORE_VERSION = 2`（token 迁到受管凭据文件 `$MINIHNS_HOME/.credentials.yaml`）。
- 新 nightly 的 `OpenAICompatProvider` 仍接收 `api_key: str | None` 固定值；旧 nightly 接收可调用对象，每次请求重解析。

### 3.4 测试与收尾状态

- 旧 nightly 导出树实测：`tests/test_credentials.py`、`tests/test_credentials_provider.py`、`tests/test_cli_credentials.py` **79 passed**。【measured】
- `/tmp` 模拟合并树（新 nightly + creds 净合并，解掉 `session/host.py` 的 import 冲突）实测：
  - 上述 credentials 三文件 **79 passed**；
  - `tests/test_cli_host_providers.py` **24 passed**；
  - `test_bash_tool / test_command_runner / test_provider_openai / test_cli_run / test_vocabulary_reachability / test_team_presets / test_team_preset_catalog` **172 passed**；
  - `tests/test_cli_host.py` + `tests/test_cli_subagent.py` **76 passed**；
  - `ruff check` / `ruff format --diff` / `mypy --strict` 全绿。【measured】
- 未跑：全量测试、shell vitest、真实端点、独立 UAT、变异测试；以上是模拟树局部验证，不等于验收。
- 流程状态：`openspec/changes/credentials-provider/tasks.md` 的 **8.1 真实端点、8.2 UAT、8.3 变异、8.4 Learning Gate 全部未勾选**；`docs/verification/credentials-provider-uat.md` 是未填写的骨架，明确写着“本表未填完不得归档、不得合入 main”。【measured】
- GitHub 状态（2026-12-25 09:09 CST 查询）：`change/credentials-provider-v3` 的 PR #150（base=main）仍 OPEN；其 `gates` run 结论 `action_required` 且 jobs 为空（无有效三端结果）；旧 nightly `c956e4c` 的 `gates` 为 ubuntu success / macos success / **windows failure**；新 nightly `b5786bb` 为 ubuntu success / macos cancelled / windows failure。【measured】
- 与 issue #8 的关系：issue #8 标题「接入外部apikey问题」，正文「接入外部模型apikey无法选择模型和思考强度」（2026-12-17 创建，OPEN，无评论）。credentials-provider 解决的是**密钥存放/解析/热更新/`--api-key-file`/provider store v2/bash 环境清洗**，没有新增模型或思考强度选择 UI/接口（壳侧只改 token 输入清空）。【measured（issue 正文、diff）+ inferred（是否闭合 #8）】结论：它只覆盖“接入外部 apikey”的凭据部分，不能据此认定 issue #8 已解决。

### 3.5 只回流这一组：cherry-pick 清单、冲突与风险

**需要 cherry-pick 的 sha（按顺序，12 个；不要带 merge `ddf49d6`）：**

```
0f8501f e2f4ef1 8be73f8 93cdbbe 002f731 39ea428
df73a1a 77bdcbe 08dfc78 e0866ee 80ddaaa 1f09fa8
```

- 若按团队「UI 侧一律挂起」口径，可跳过 `e0866ee`（仅 `shell/src/components/ProviderForm.tsx` + `shell/tests/components/StartDialog.test.tsx`，与后续提交无代码依赖，剩 11 个）；其余 11 个是凭据/宿主/CLI/测试/规格主体。
- 也可只取代码+测试（跳过 3 个 docs 提交 `0f8501f`、`e2f4ef1`、`80ddaaa`），但那样 OpenSpec change 不完整，需另补规格。

**预计冲突文件：**

| 方式 | 冲突文件 | 说明 | 证据 |
|---|---|---|---|
| 净合并模拟（new + `1f09fa8`，base=`edba530`） | `src/mini_harness/session/host.py`（仅 import 块） | 新侧 `components` 多导入 `SubagentStatus, subagent_status_of, with_team`，旧侧加 `credentials.CREDENTIALS_UNAVAILABLE`；合并保留双方即可 | 【measured】`git merge-tree`；`/tmp` 解冲突后测试全过 |
| 逐提交模拟（把每个提交单独 3-way 到 new） | `session/host.py`（`93cdbbe`）、`session/assembly.py`（`77bdcbe`）、`cli/host.py` / `cli/main.py` / `cli/provider_store.py`（`08dfc78`） | 多为上下文/函数体冲突：`_bind_provider` 的 token 注入 vs `Credentials.resolve`、`--api-key-file` 参数块、provider store v1/v2 常量与迁移函数、`build_provider` 密钥解析块；净合并能自动合，但顺序 cherry-pick 可能逐个弹冲突 | 【measured】逐提交 `git merge-tree --merge-base=<commit^>`；真实顺序 cherry-pick 未执行（按任务要求不做） |

**风险（按严重度）：**
1. **未收尾/未归档**：8.1–8.4 全空、UAT 未填、无真实端点/变异/Learning Gate；按流程不得归档/合入 main。回流后必须先补收尾，否则只是把未验收代码搬到新 nightly。
2. **迁移单向、回滚窗口**：`providers.json` v1→v2 把 token 迁到受管凭据文件并永久保留 `providers.json.bak`（含明文 token）；迁移后旧二进制读不到 token。新 nightly 已有宿主 provider 能力，升级用户会遇到一次性迁移。
3. **高影响面**：改动 host provider API 语义、`run/chat/serve/host` 四个入口参数、`build_provider`/请求鉴权、bash 子进程环境变量清洗、壳表单；自动合并的文件需逐个人工复核，不能只看“无冲突”。
4. **规格可能需重基**：credentials-provider 的 delta 写于旧 spec 文本上；新 nightly 的 host-api/config-layering 已演化，`openspec validate --all --strict` 未在模拟树跑（npx/网络未验证），可能需改 delta。
5. **UI 口径**：`e0866ee` 属壳侧 UI，按当前决策 UI 挂起且不应阻塞 exp；建议排除或单独裁决。
6. **issue #8 只解决一部分**：模型/思考强度选择未动；需要另行确认 #8 的剩余范围。
7. **CI 基线不绿**：新 nightly 本身 windows gates 红、macos cancelled；旧 nightly windows 也红；回流后仍需过三端 gates。

---

## 4. 其余独有提交里不能丢的东西

| 项 | 提交 | 现状/价值 | 是否可干净回流 | 建议 |
|---|---|---|---|---|
| live-visibility 两处修复 | `c7be7d3`（merge `5e94098`） | 修复 1.2 的 I1（`?snapshot=1` 遇坏日志返回 500，应为 SSE `stream/end` + `LOG_UNREADABLE`）与 I2（子日志坏掉导致失败收尾后条目消失，应登记为 `ended` 可查）。新 nightly 仍保留旧行为（`cli/host.py` snapshot 仍 `_error(500,...)`；`register_child_session` 读不出日志直接 return）。 | 净合并模拟 **rc=0 无冲突**【measured】 | **不能丢**；建议独立 cherry-pick（可剔除 `artifacts/live-visibility-fix.patch` / `readings.md` 两个工件） |
| hot-reload 派生门测试 | `d7e5856` 中的 `tests/test_team_preset_reload_candidates.py`；旧 nightly 的 `tests/test_team_preset_hot_reload.py` | 4 条派生门热重载判据 + 5 条候选/授权判据（共 11 条）在新树上**原样全过**【measured】；新 nightly 的 `test_team_preset_catalog.py` 只压目录本身，缺派生门接线回归网 | 测试文件可直接移植（无需代码改动）；代码提交本身已重复 | **不能丢**；建议把 11 条测试单独补到新 nightly，配合 tiering v2 P3/P4 |
| openspec-lint-green | `74b8daa`、`c01284f`（merge `dbef74d`） | ADR-0075（超长 Requirement 是存量债）、`scripts/check-openspec.sh`（fail-on-new 门禁）+ `scripts/openspec-baseline.txt`、拆 3 条超长 Requirement、Purpose 清零、3 条流程规则；新 nightly 完全没有。注：即使旧 nightly 也未把 `check-openspec.sh` 接进 `gates.sh`/CI（仅自身引用）【measured】 | 净合并模拟冲突 1 文件：`openspec/specs/subagent-delegation/spec.md`【measured】 | 可选；若要保治理债记录，单独开 docs/CI change 重基，别夹带进 creds |
| hot-reload 文档/ADR | `fc8ab99`、`aaf7500`、`a672f7c`、`d7e5856`（+ 4 个 docs merge） | `team-preset-hot-reload` proposal/design/tasks/UAT 骨架 + ADR-0076「部署 preset 表可整表交换、会话冻结」。对应实现已被 v2 取代，文档口径过时；ADR-0076 编号与新 nightly 的 `0076-write-scope-lease-in-process.md` 冲突 | 不适用（文档需重写/重编号） | 只保留决策要点，重编号后并入 v2 文档；不要原样回流 |
| 旧 team-model-tiering | `e8aa3ac`、`a2e8126`（merge `a345450`） | 旧 D4 口径与 v2 相反；12 条旧测试在新树全红【measured】 | 冲突 9 文件（代码+规格+UAT）【measured】 | **丢弃**，由 exp v2 P1/P2/P4 继续 |
| statusbar TTFT/TPOT 文档/原型 | `ed46e56`、`98a96f8` | 仅壳侧原型/PRD/ADR（ADR-0077 编号与新 nightly `0077-plan-mode-only-blocks-orchestration.md` 冲突）；UI 侧按当前决策挂起 | 与 new 原型/ADR 大量冲突 | 丢弃或挂起，不进 exp 阻塞项 |
| 0.1.1 Linux 发布包 | `c956e4c` | 13.5MB `artifacts/mini-harness-0.1.1-linux-x86_64.tar.gz` + sha256；新 nightly 无 `artifacts/` 目录 | 二进制工件，不应进源码树 | **丢弃** |

补充：新 nightly 的 `team-model-tiering` 任务书写明 P3（热重载语义/rejected 事件形状）与 P4（`rebind_model` 线路生效、模型绑定判据、收尾四项）未开工；远端有 OPEN PR #187 `change/tiering-p4-wire-model`（未进 `b5786bb`）。旧 hot-reload 的 11 条测试正好补 P2/P3 派生门回归缺口，但不等于 P4 已完成。【measured（任务书/PR 列表）+ inferred（范围对应）】

---

## 5. 三种方案对比与建议

| 维度 | 方案 A：只回流 credentials-provider | 方案 B：全量回流旧 nightly 40 个提交 | 方案 C：全部放弃 |
|---|---|---|---|
| 范围 | 12 个内容提交（可去 `e0866ee` 剩 11），不带 merge | 40 个提交（28 内容 + 12 merge），或净合并 `c956e4c` | 0 |
| 预期冲突 | 净合并 1 文件（`session/host.py` import）；顺序 cherry-pick 可能 5 文件（`session/host.py`、`session/assembly.py`、`cli/host.py`、`cli/main.py`、`cli/provider_store.py`）【measured 模拟】 | **15 个冲突文件**：5 个 src（`config/__init__.py`、`config/assembly.py`、`session/assembly.py`、`session/host.py`、`tools/subagent.py`）、2 个测试（`test_team_preset_catalog.py`、`test_team_presets.py`）、8 个 openspec/文档【measured】 | 0 |
| 语义风险 | 中：需人工复核 provider 迁移、host 绑定、`build_provider` 与 v2 共存；测试模拟全绿 | 高：旧 D4（`[subagent.presets].model`）与 v2（`[team.presets].model`）直接冲突；旧 12 条 D4 测试在新树全红；ADR 0076/0077 编号冲突；会带回 13.5MB 工件、过时文档、UI 原型；旧 nightly windows gates 本身红 | 低：不动代码；但 bug 与能力缺口保留 |
| 收益 | 补上凭据层/受管文件/`--api-key-file`/provider store v2/bash 清洗；覆盖 issue #8 的 key 部分 | 额外只多拿到 live-visibility 修复、openspec 治理、11 条测试；其余多为重复/过时 | 0（但旧分支/PR #150 仍在远端，可日后重取） |
| 代价 | 需补齐 8.1 真实端点、8.2 UAT、8.3 变异、8.4 Learning Gate、归档与 PR；决定 shell UI；核对 issue #8 剩余模型/思考强度诉求 | 15 文件手工解冲突 + 重跑三端 + 重做规格 + 清理工件；极可能引入回归；还要重写/丢弃旧文档 | 失去 issue #8 的 key 能力落地时机；live-visibility bug 留新线；hot-reload 11 条测试缺口留新线；openspec 债继续累积 |
| 建议 | **推荐** | 不推荐 | 仅资源不足时的保守备选，但需登记 `c7be7d3` 与 creds PR #150 |

**建议执行顺序（若采纳 A）：**
1. 从新 nightly 切独立 change 分支，只 cherry-pick 3.5 的 12 个（或 11 个，去 `e0866ee`）sha；先解 `session/host.py` import 冲突，再逐个复核自动合并的 `session/assembly.py`、`cli/host.py`、`cli/main.py`、`cli/provider_store.py`、`provider/openai_compat.py`、`tools/bash_tools.py`。
2. 补齐 `credentials-provider` 的 8.1–8.4（真实端点、独立 UAT、变异、Learning Gate），`openspec validate --all --strict` 全量跑通并归档，再走 PR/三端 gates。
3. 单独处理 `c7be7d3`（live-visibility 修复，净合并无冲突；建议剔除 `artifacts/` 两文件）与 11 条 hot-reload 测试移植；`openspec-lint-green` 若要做另开 docs/CI change（需解 `subagent-delegation/spec.md` 1 处冲突）。
4. 丢弃：旧 team-model-tiering、旧 hot-reload 代码/过时文档（保留决策要点重编号）、statusbar 文档/原型、0.1.1 tarball 工件。
5. 向 issue #8 报告时明确：credentials-provider 只覆盖 apikey 凭据接入；「无法选择模型和思考强度」需另行验证/修复，不得直接以该 change 关闭 #8。

---

## 6. 读不到 / 未验证项

- 未执行真实 cherry-pick、未改任何分支；顺序 cherry-pick 的真实冲突以 `git merge-tree` 净合并/逐提交模拟为准，可能与实际 `git cherry-pick` 的冲突提示略有差异（标为模拟实测）。
- `/tmp` 模拟合并树只跑了上述 351 条相关测试 + ruff + mypy；**未跑全量 pytest、shell vitest、覆盖率地板、`openspec validate --all --strict`、真实端点、UAT、变异**。
- GitHub 查询仅取到 `gates`/`real-endpoint` 等 check-runs 结论；未读取完整 job 日志，windows/macos 失败原因未定位。
- issue #8 仅读到标题/正文/状态（无评论、无标签）；其“无法选择模型和思考强度”的具体复现路径未在本次调研中验证，是否与 credentials-provider 有隐藏关联标为【inferred】。
