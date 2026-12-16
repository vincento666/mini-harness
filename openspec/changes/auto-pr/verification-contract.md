# auto-pr：验证契约

**日期**：2026-12-16。基线 `trial/agent-rd`（`f4b81075`）；只新增 `.github/workflows/auto-pr.yml`，
零运行时改动。

## 0. 目标与证据等级

**一句话目标**：`trial/**` 一推就让远端流水线判定「有没有开放 PR」，没有才用 `github.token`
建 draft PR（base `main`），已有就跳过且 job 成功。

**可观察行为**：

1. 工作流 YAML 可解析；`on.push.branches` 恰为 `["trial/**"]`（本地，**跑到**）。
2. `permissions` 恰两项 `contents: read` / `pull-requests: write`；`concurrency.group` 为
   `auto-pr-${{ github.ref }}`、`cancel-in-progress: true`（本地，**跑到**）。
3. job 唯一、`runs-on: ubuntu-latest`、`timeout-minutes: 5`；step 为
   `checkout(fetch-depth: 0)` → `git fetch --no-tags origin main` → 判定步（本地，**跑到**）。
4. 判定步 env 恰 `GH_TOKEN: ${{ github.token }}` / `BRANCH: ${{ github.ref_name }}`，
   `gh pr list` 与 `gh pr create` 的 flag 逐项齐全（本地，**跑到**）。
5. 远端 run 在 PR #1 已存在时走「跳过」分支：日志含「已存在开放 PR #1」、job 结论 success
   （**只有 CI 能跑**，见 §0.1）。
6. 「没有开放 PR 时真建出 draft PR」这条分支（**unverified**：本 change 不建新 PR、不删 PR #1）。

**证据等级**：1–4 = **跑到**（本机 `yaml.safe_load` + 18 条结构断言，全 PASS，退出码 0）；
5 = **真实应用复现**（推送后取 GitHub 上的 run / job 结论与 PR 账，结果回填在 §0.1；
   未取得日志原文）；
6 = **没有证据**，并依赖一个外部前置（仓库需允许 Actions 用 `GITHUB_TOKEN` 创建 PR，见 §3）。

### 0.1 远端 run（回填）

- 提交 `7f0bf213`（`trial/agent-rd`）推送后自动触发：run `49699481163`，job `153092989398`
  （`auto-pr`），创建时间 `2026-12-16T02:12:47Z`；run 页与 job 页的状态图标均为
  `completed successfully`，三个 step（`checkout` / `取 main 的引用` /
  `已有开放 PR 就跳过，否则建草稿 PR`）全部成功。
- 「走的是跳过分支」的判定依据：该步是全 job 唯一可能执行 `gh pr create` 的地方，job 为绿；
  而 `pull/1` 仍为 open draft、`pull/2` 与 `pull/3` 均 404（未新建 PR），故只可能是
  `gh pr list` 命中后 `exit 0`。
- **证据边界**：本沙箱没有 GitHub token（`/trae/shared/.../github/token` 不存在），未认证的
  日志接口返回 404，因此**没有读到日志原文**（「已存在开放 PR #1」这行文字未直接核对）；
  行为 5 按「run 绿 + 未新建 PR」判为成立，等级仍是**真实应用复现**，但日志原文为空缺。


## 1. 判据（映射）

| 行为 | 坏法清单 | 判据 |
|---|---|---|
| 只认 trial 分支 | `branches` 写成 `main` / `change/**`；漏引号使 `**` 被当通配不同 | `on.push.branches == ["trial/**"]` |
| 最小权限 | 忘写 `permissions`（落到默认宽权限）；顺手给 `contents: write` | `permissions` 恰两项且值 `read` / `write` |
| 连推不打架 | `concurrency` 缺 `cancel-in-progress`；group 不带 `github.ref`（跨分支互相取消） | group 等于 `auto-pr-${{ github.ref }}`，`cancel-in-progress` 为 `true` |
| 不重复建 PR | 没有 `gh pr list` 前置查询；命中后不 `exit 0`（job 红） | 判定步含 `--state open` 的查询与命中分支 `exit 0` |
| 完整历史 | `checkout` 没带 `fetch-depth: 0`，`origin/main..HEAD` 算不出 | `with.fetch-depth == 0` 且显式 `git fetch --no-tags origin main` |
| 零密钥 | 引用 `secrets.*`；写死 PAT | 文件里没有 `secrets.` 字样，env 只有 `github.token` |
| 建 PR 形状 | 漏 `--draft`；`--base` 不是 `main`；标题不带分支名；body 不落文件 | `gh pr create` 行含 `--draft --base main --head "$BRANCH" --body-file /tmp/pr-body.md`，标题 `[trial] $BRANCH` |

## 2. 不验什么

- 不验 `src/`、`tests/`、`shell/`：本 change 不改它们，也不跑全量测试。
- 不验 `gates.yml`：两个工作流各管一件事，本 change 不动它。
- 不验「新建 PR」分支的行为（行为 6）：需要先删 PR #1 或另起一个无 PR 的 `trial/*` 分支，
  两者都会改远端 PR 账，超出本任务范围。
- 不验 `openspec validate --all --strict`：本沙箱无该 CLI。

## 3. 待裁决

- **仓库设置**：若 Settings → Actions → General 的「Allow GitHub Actions to create and
  approve pull requests」关闭，`gh pr create` 会以 `GitHub Actions is not permitted to create
  or approve pull requests` 失败。这是外部前置，本 change 不改仓库设置；是否请人打开由人裁。
- **title 前缀**：`[trial] <branch>` 与 PR #1 现有标题风格可能不一致；是否统一由人裁。
- 是否把 `auto-pr` 设为必需检查（branch protection）由 CI 接入方决定。

## 4. UAT（未执行）

本 change 无 TTY / 界面场次；能看的只有 Actions 日志。是否接受「CI 日志即证据」、或补一场
「删掉 PR #1 后重推、确认新 draft PR 真被建出」的破坏性场次，须由人裁决；在此之前 UAT 记
**未做**。

## 5. Attention（交付前证据审计）

- **本段不是 §0.4 第三道门的产物**：独立上下文的证据审计尚未跑；下面是同一上下文按证据
  清单自查的结论，归档前须由独立代理复判。
- **最弱的证据**：行为 6（真能建出 PR）没有任何证据——而「零密钥自动开 PR」的价值全在那条
  分支上；本轮只证明了「已存在 PR 时正确跳过」。
- **被跳过的验证**：真实端点、UAT、变异、Learning Gate 未做（`tasks.md` §4），本 change
  不得归档、不得合入 `main`。
- **事后看会冒险的地方**：本工作流对每个 `trial/*` 推送都写远端 PR 账（建 draft PR），这是
  有副作用的自动化；`permissions: pull-requests: write` 一旦被别的工作流复用成更宽用途，
  权限就超出本意。

## 6. run 记录

见 §0.1（run `49699481163` / job `153092989398`，`completed successfully`，未新建 PR）。
日志原文未取得（无 token，未认证日志接口 404）。
