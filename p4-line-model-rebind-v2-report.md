# P4 线路模型重绑（#187 / `43b9996` → `exp/agent-team-0.1.5`）交付报告

日期：2026-12-25 · 执行：开发工程师（agv2_dc7d3d02ebdd6693d52c04b674c427764ef2f6e8）

## 1. 结论

- 分支：`change/p4-line-model-rebind-v2`，head **`8493a08`**，base **`exp/agent-team-0.1.5`（`3673af1`）**。
- PR：[#208](https://github.com/vincento666/mini-harness/pull/208)（**draft**，`mergeable=true`，8 文件 / +378 / −15）。
- 内容与 #187 提交 `43b9996` **逐字节一致**（tree `d0ff5660`），提交信息带 `(cherry picked from commit 43b99963…)`。
- #187 未动：仍 open，head `change/tiering-p4-wire-model@43b9996`，`updatedAt=2026-12-24T07:48:26Z` 未变。
- 本地四道门禁（ruff format / ruff check / mypy --strict / 全量 pytest + 覆盖率）全绿；openspec 无新增失败。

## 2. 关键发现：分支与 PR 上一轮已存在

本轮按任务从 `exp@3673af1` 切 `change/p4-line-model-rebind-v2` 并 `cherry-pick -x 43b9996`，得到本地提交 `02a567f`（无冲突，8 文件 +378/−15）。推送时被拒（non-fast-forward），查明：

| 对象 | 值 | 说明 |
| --- | --- | --- |
| 远端同名分支 | `8493a08`（committer 时间 2026-12-25 08:53） | 上一轮 P4 尝试在取消前已推送；tree 与本轮 `02a567f` 相同（`git diff 02a567f 8493a08 --stat` 为空） |
| 已有 PR | **#208**，`[auto] change/p4-line-model-rebind-v2`，github-actions 自动建 | 原 base 为 **`main`**（错误），草稿，正文是自动占位 |

处置（未 force、未改写任何已推送提交）：

1. 本地重置到远端 head `8493a08`，避免出现内容相同的两条分支/两个提交。
2. 把 #208 的 base 由 `main` 改为 `exp/agent-team-0.1.5`，标题改为 `fix(team): 成员绑定模型落到 HTTP 请求体（tiering P4，重绑 #187）`，按任务要求重写正文（REST `PATCH /pulls/208`；`gh pr edit` 因 Projects classic 弃用报错未生效，故改用 REST）。
3. #208 保持 **draft**，未合并、未触碰 `main` / `trial` / UI。

## 3. 验证证据（measured，ubuntu / Python 3.13.5 / uv 0.12.5）

| 门禁 / 判据 | 命令 | 读数 |
| --- | --- | --- |
| 格式 | `uv run --frozen ruff format --diff src tests` | exit 0，`178 files already formatted` |
| lint | `uv run --frozen ruff check src tests` | exit 0，`All checks passed!` |
| 类型 | `uv run --frozen mypy --strict src` | exit 0，`no issues found in 62 source files` |
| P4 判据 | `uv run --frozen pytest -q tests/test_team_model_tiering.py` | **5 passed**（2.77s） |
| 全量测试 | `coverage erase` → `coverage run -m pytest -q` → `coverage combine` → `coverage report --fail-under=94` | **1760 passed, 31 skipped**（747s）；`TOTAL 9596 / miss 535 / 94.42%` → 过 94 地板 |
| 判据有效性（红） | 三个 `src` 文件临时退回 `3673af1` 后跑同一测试，再 `git checkout HEAD --` 还原 | **5 failed**（如 `live-model` vs `cheap-model`）；还原后 `git status` 干净 |
| 规格（本 change） | `openspec validate team-model-tiering --type change --strict` | `Change 'team-model-tiering' is valid` |
| 规格（全量） | `openspec validate --all --strict` | 23 passed / 30 failed，与基线 `3673af1`（临时 worktree 实测）**同一 30 项**，无新增失败 |
| 冲突面 | `git diff --stat d07c267 3673af1 -- <8 个路径>` | 空 → cherry-pick 无冲突 |
| PR 结构 | `GET /pulls/208` | `files=8, additions=378, deletions=15, draft=true, base=exp/agent-team-0.1.5` |

## 4. 已知基线问题（不记作 P4 失败）

- `exp@3673af1` 尚未含 **#206**（windows 覆盖率 92.44% 未收口、shell vitest 编码红）。本 PR 的 windows gates 若红，属既有基线问题；等 #206 合入后按新 exp 再跑三端 gates。
- 本次实测点：**draft PR 下 `gates` 未产生 check run**（`gates.yml` 在 job `if` 里跳过 draft，注释已写明这是设计）。因此三端 gates 需等 PR 转 ready 才会跑。
- 该提交上已有的其它 check（push 触发）：`real-endpoint` pass、`key-check` pass、`auto-pr` pass、打包 linux/windows pass、macos dmg **cancelled**、发布 release skipped。这些不是三端 gates，不作为 P4 验收证据。
- 环境注记：本机不带 `--frozen` 的 `uv run` / `uv lock --check` 会因 `aiohttp>=3.14.5` 无上界 + Python 3.13 重新解析而失败（`scripts/coverage-report.sh` 已有同样注记）；统一用 `--frozen`，与 P4 无关。

## 5. 改动文件（8）

| 文件 | 改动 |
| --- | --- |
| `src/mini_harness/provider/openai_compat.py` | 新增 `with_model()`：克隆实例只换 `_model`，透传 base_url / 密钥值 / reasoning_effort / transport / proxy / timeout_s |
| `src/mini_harness/provider/__init__.py` | 新增 `rebind_model()` 分派；`FixtureProvider` 原样返回 |
| `src/mini_harness/tools/subagent.py` | `_prepare` 有绑定就换 provider 实例，`settings` 与线路同源 |
| `tests/test_team_model_tiering.py` | 新增 5 条判据，只认假端点收到的请求体 |
| `openspec/changes/team-model-tiering/design.md` | 头部改「线路与日志同源」 |
| `openspec/changes/team-model-tiering/specs/subagent-delegation/spec.md` | 线路判据进 Scenario |
| `openspec/changes/team-model-tiering/specs/config-layering/spec.md` | 补「绑定在线路上生效」Scenario |
| `openspec/changes/team-model-tiering/tasks.md` | 勾选 2.1 / 2.2 / 2.5 |

## 6. 回滚

`git revert 8493a08`（单提交）：回到「日志写绑定模型、线路发父模型」的旧行为，不涉及数据格式、迁移或配置字段。

## 7. 遗留风险与待决（上报）

1. **分支/PR 复用**：本轮未新建分支，而是复用上一轮已推送的 `change/p4-line-model-rebind-v2` 与自动 PR #208（已改 base 与正文）。若流程要求「本任务必须自建 PR」，需人裁是否另开一条（内容会重复）。
2. **#208 原 base = `main`**：自动 PR 的 base 映射规则可能对 `change/**` 一律指向 `main`；本次已手动改到 exp，后续自动 PR 机制是否会把 base 改回，需要在下一次推送后观察一次。
3. **#187 处置**：本 PR 合并后由人关闭 #187 为 superseded（本 PR 未关闭、未评论、未改写 #187）。
4. **三端 gates 未跑**：draft 下按设计不跑；#206 合入、PR 转 ready 后需按新 exp 重跑三端 gates 并复验。
5. 工作区状态：当前分支 `change/p4-line-model-rebind-v2`（tracking `origin/change/p4-line-model-rebind-v2`），无未提交改动；本报告为仓库根下的未跟踪文件，未提交。

## 8. 复现命令

```bash
git switch change/p4-line-model-rebind-v2 && git log --oneline -2
git diff 43b9996 8493a08 --stat          # 空：内容一致
uv run --frozen ruff format --diff src tests
uv run --frozen ruff check src tests
uv run --frozen mypy --strict src
uv run --frozen pytest -q tests/test_team_model_tiering.py
uv run --frozen coverage erase && uv run --frozen coverage run -m pytest -q \
  && uv run --frozen coverage combine && uv run --frozen coverage report --fail-under=94
openspec validate team-model-tiering --type change --strict
```
