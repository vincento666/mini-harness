# auto-pr：proposal

> `trial/**` 分支一推就自动建 draft PR（base `main`），已存在开放 PR 则原地跳过。
> 只改 CI，新增 `.github/workflows/auto-pr.yml`，不动 `src/`、`tests/`、`shell/` 与运行时契约。
> 基线 `trial/agent-rd`（`f4b81075`）。

## Why

- **试运行分支的 diff 没有入口**：`gates.yml` 的 `on.push` 已含 `trial/**`，但推送后没有 PR
  承载 diff 与评论位；每个 trial 分支都要人手工开 PR，漏开就只剩 Actions 日志可看。
- **零密钥是硬要求**：token 不进仓库、不进 secret；GitHub 自动注入的 `github.token` 足够建
  PR（`pull-requests: write`），权限收到最小——不给 `contents: write`。
- **不能重复建 PR**：PR #1（`main ← trial/agent-rd`）是手工 umbrella；同一 head → base 已有
  开放 PR 时必须跳过，否则每次推送都红一次「already exists」。

## What Changes

- 新增唯一文件 `.github/workflows/auto-pr.yml`：
  - `on.push.branches: ["trial/**"]`；`permissions: contents: read` + `pull-requests: write`；
    `concurrency: {group: auto-pr-${{ github.ref }}, cancel-in-progress: true}`（同分支连推只
    留最后一次，避免前一次半路被取消后仍撞 created）。
  - job `auto-pr`：`runs-on: ubuntu-latest`，`timeout-minutes: 5`；`actions/checkout@v4`
    带 `fetch-depth: 0`（`git log origin/main..HEAD` 要完整历史），再 `git fetch --no-tags
    origin main`。
  - 单步判定：`GH_TOKEN: ${{ github.token }}`、`BRANCH: ${{ github.ref_name }}`；先
    `gh pr list --head "$BRANCH" --base main --state open --json number --jq '.[0].number // empty'`，
    非空就 echo 并 `exit 0`（job 成功）；为空才写 `/tmp/pr-body.md`（`git log --oneline
    origin/main..HEAD` + 一行「Draft PR created automatically… Do not merge; final merge split
    per change」）并 `gh pr create --draft --base main --head "$BRANCH" --title "[trial] $BRANCH"
    --body-file /tmp/pr-body.md`。
- `docs/CURRENT.md` 的「开放缺口」补一行（未合入主线）。

## 明确不做

- **不改 `src/` / `tests/` / `shell/`**：无运行时行为变化，**无 spec delta**，主规格零改动。
- **不新增 secret 或 PAT**：只用 `github.token`；也不改仓库的 Actions 权限设置（
  「允许 GitHub Actions 创建 PR」若关闭，是本 change 的外部前置，见 `tasks.md` §4.1）。
- **不动 `gates.yml`**：触发、矩阵、步骤逐字不变；两个工作流各管一件事。
- **不建 PR、不碰 `main`**：本 change 的推送只到 `trial/agent-rd`，PR #1 不重复创建。
- **不补真实端点 / UAT / 变异 / Learning Gate**：四项收尾见 `tasks.md` §4，未做前不得归档。

## DSH 对齐

DSH 没有对应的自动开 PR 机制可引（`inferred`：`docs/dsh-reference/` 无 CI / PR 自动化章节）。
本 change 只补本仓库的 CI 入口形状，沿用既有 `gates.yml` 的注释风格与最小权限做法，不引入
新机制。
