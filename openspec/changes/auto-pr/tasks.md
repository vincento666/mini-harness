# auto-pr：tasks

## 1. 实现

- [x] 1.1 新增 `.github/workflows/auto-pr.yml`：`on.push.branches: ["trial/**"]`、
      `permissions: contents: read` + `pull-requests: write`、`concurrency: auto-pr-${{ github.ref }}`
      （`cancel-in-progress: true`）
- [x] 1.2 job `auto-pr` 跑在 `ubuntu-latest`、`timeout-minutes: 5`；`actions/checkout@v4`
      带 `fetch-depth: 0`，随后 `git fetch --no-tags origin main`
- [x] 1.3 判定步：`GH_TOKEN: ${{ github.token }}`、`BRANCH: ${{ github.ref_name }}`；
      先 `gh pr list --head "$BRANCH" --base main --state open --json number --jq '.[0].number // empty'`，
      非空 echo + `exit 0`；为空才写 `/tmp/pr-body.md` 并 `gh pr create --draft --base main --head
      "$BRANCH" --title "[trial] $BRANCH" --body-file /tmp/pr-body.md`

## 2. 判据（本地）

- [x] 2.1 `yaml.safe_load` 可解析；`on.push.branches` 恰为 `["trial/**"]`
- [x] 2.2 `permissions` 恰两项且值为 `read` / `write`；`concurrency.group` 等于
      `auto-pr-${{ github.ref }}`、`cancel-in-progress` 为 `true`
- [x] 2.3 job 唯一、`runs-on: ubuntu-latest`、`timeout-minutes: 5`；step 序列为
      `checkout(fetch-depth: 0)` → `git fetch --no-tags origin main` → 判定步
- [x] 2.4 判定步 env 两项、`gh pr list` 与 `gh pr create` 的 flag 齐全（判据见
      `verification-contract.md` §1）
- [x] 2.5 `git diff --stat` 只含 `.github/workflows/auto-pr.yml`、`openspec/changes/auto-pr/*`、
      `docs/CURRENT.md`；`src/`、`tests/`、`shell/`、`gates.yml` 零改动

## 3. 文档账

- [x] 3.1 本 change 落盘（proposal / tasks / 验证契约），**无 spec delta**
- [x] 3.2 `docs/CURRENT.md` 的「开放缺口」补一行本 change 状态（未合入主线）
- [ ] 3.3 `openspec validate --all --strict`：**本沙箱无该 CLI**，未执行；归档前须补跑

## 4. 收尾（change 末尾固定）

- [ ] 4.1 真实端点验收（**部分：跑到了**推送 `trial/agent-rd` 后 auto-pr run `49699481163`
      为 `completed successfully`、三个 step 全成功、未新建 PR（`pull/2` 404），即「跳过」分支
      已被真实流水线走到；**没跑到**「没有 PR 时真建出 draft PR」——PR #1 已存在，且仓库设置
      「允许 GitHub Actions 创建 PR」未核。日志原文未读（无 token，未认证日志接口 404））
- [ ] 4.2 UAT 验收（**未做**：本 change 无 TTY / 界面场次，场次骨架未单列；归档前须人裁
      是否用「删掉 PR #1 后重推」的破坏性场次，或接受 CI 日志作为唯一证据）
- [ ] 4.3 变异测试一轮（**未做**：候选「去掉 `--draft`」「去掉 `--base main`」
      「判定改成 `--state all`」「去掉 `exit 0`」「`branches` 改 `main`」，均能由本地结构断言
      杀死；等有时间窗补记录）
- [ ] 4.4 Learning Gate（**未做**：等 run 结果齐后写入 `docs/lessons.md` 收件箱）
