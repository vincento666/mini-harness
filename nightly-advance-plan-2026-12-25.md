# nightly 一次性推进方案：核对与步骤（2026-12-25）

> 只读核对，未建分支、未推送、未合并、未改远端。临时引用 `refs/verify/*` 已清理，工作区仍干净。
> 本文件是未跟踪的交付物，不要提交进仓库。

## 结论：ISSUES（口径需修正，不阻塞执行）

- 文件数与行数与口径一致（measured）。
- 口径「落后 exp 1 提交」与实测不符：实测落后 **6 个提交**，按 PR 计是 **3 个已合并 PR**（#202、#195、#206）。
- 推进方案可执行，前置条件是 #212 由用户合并。

## 1. 实测（measured，2026-12-25 16:07 +0800）

| 项 | 口径 | 实测 |
| --- | --- | --- |
| nightly | `b5786bb` | `integration/nightly-2026-12-25` = `b5786bb2100f`，一致 |
| exp | `1ccbb6e` | `exp/agent-team-0.1.5` = `1ccbb6e07bf4`，一致 |
| main | `dd45448` | `dd454487a615`，且是 exp 的祖先，一致 |
| 落后提交数 | 1 | **6**（first-parent 计 3，不含 merge 计 4） |
| diff --stat | 11 文件 +937−36 | 11 文件 +937−36，一致 |

`git log --oneline b5786bb..exp`：

```text
1ccbb6e change(n2+shell): 组合 N2 覆盖率收口与壳 vitest 编码修复（承 #203 + #204） (#206)
3673af1 Merge pull request #195 from vincento666/docs/sandbox-three-platforms
81efd6c Merge pull request #202 from vincento666/fix/win32-mypy-process-containment
4c604a3 docs(verification): 记录 process_containment win32 mypy 修复证据与回滚
88c6e08 fix(types): 修复 process_containment 的 win32 mypy 9 条既有错误
95b055f docs(reference): 新增沙箱三端机制说明文档 (N3)
```

nightly 的构造：

- `b5786bb` 是 **merge commit**，父提交依次为 `dd45448`（main）和 `1140016`（exp）。
- `b5786bb` 的树与 `exp@1140016` 的树完全相同，nightly 上没有任何 main 与 exp 之外的改动。
- `exp..nightly` 只有 `b5786bb` 这一个提交，nightly 不含 exp 之外的独有内容。
- `merge-base(nightly, exp)` = `1140016`。

## 2. 与口径的差异

1. **「1 提交」少算。** 1 只对应 #206 这一个 squash 提交；#202 与 #195 是 GitHub merge commit，连同各自底下的提交一并计入，总数是 6。
2. **交接里「落后 M0/N3 两提交（3 文件）」已过时。** 现在落后的是 3 个 PR：#202、#195、#206。
3. 文件数与行数无差异。

## 3. P4 合入后一次性推进 nightly（未执行）

### 前置条件

1. #212 已由用户合并。核对时它是 OPEN，三端 gates 中 macOS 仍在跑，状态为 UNSTABLE。
2. 合并后 exp 上只多出 #212 的内容：相对 `1ccbb6e` 应为 8 文件 +378−15。
3. `origin/main` 仍是 `dd45448`，`origin/integration/nightly-2026-12-25` 的头仍是 `b5786bb`。两者任一不符就停。

### 方式

用 `merge --no-ff`，不能用 fast-forward。`b5786bb` 是 nightly 独有的 merge commit，不在 exp 的历史上，exp 不包含它，所以无法快进。

已用 `git merge-tree` 预演：`b5786bb` 与 #212 头（`5304be9`）合并无冲突，结果树与 `5304be9` 的树相同（`3841fe02e`）。

### 步骤

在全新 clone 或分离的临时 worktree 里执行，不要在本会话的工作区分支上做：

```bash
git fetch --no-tags origin main exp/agent-team-0.1.5 integration/nightly-2026-12-25

# 前置核对，任一不符即停
test "$(git rev-parse origin/main)" = dd454487a615e50f0ba25d8f1e3e144fe832515b
test "$(git rev-parse origin/integration/nightly-2026-12-25)" = b5786bb2100f345957c2f4901c6f20e1c67cf47d
EXP=$(git rev-parse origin/exp/agent-team-0.1.5)
git diff --stat 1ccbb6e07bf492a752f30a8d8d6fef9321320b4f "$EXP"   # 期望 8 files changed, 378 insertions(+), 15 deletions(-)
git log --oneline --first-parent -2 "$EXP"                          # 头一条应是 #212 的合并提交

# 合并
git worktree add --detach /tmp/nightly-adv origin/integration/nightly-2026-12-25
git -C /tmp/nightly-adv merge --no-ff --no-edit \
  -m "merge: exp/agent-team-0.1.5 (${EXP:0:7}) into integration/nightly-2026-12-25" "$EXP"

# 验证：树与 exp 一致，main 只读，只多一个提交
git -C /tmp/nightly-adv diff --quiet HEAD "$EXP" && echo TREE_MATCH
git merge-base --is-ancestor origin/main "$EXP" && echo MAIN_UNTOUCHED
test "$(git rev-list --count origin/integration/nightly-2026-12-25..HEAD)" = 1 && echo ONE_COMMIT

# 推送（普通推送；远端若已被别人前移会被拒绝，这就是停止信号）
git -C /tmp/nightly-adv push origin HEAD:integration/nightly-2026-12-25
git worktree remove /tmp/nightly-adv
```

- **main 只读**：全程不检出、不推送 main。合并后的树等于 exp 的树，而 exp 本来就包含 main，所以 nightly 不会引入 main 之外的回写。
- **树一致**：`git diff --quiet HEAD $EXP` 无输出且退出码 0 即为一致。
- **推送后**：推送 `integration/**` 会触发三端 `gates`；#212 改了 `src/mini_harness/**`，`desktop-package` 也会触发。等两者跑完后记录 run 链接。

### 回滚

| 方式 | 操作 | 约束 |
| --- | --- | --- |
| revert（推荐） | 在 nightly 上 `git revert -m 1 <merge sha>` 后普通推送 | 不改写历史；回滚后 exp 上的内容仍视为「已合入过」，再次推进要用新的 merge commit |
| 回退指针 | `git push --force-with-lease=integration/nightly-2026-12-25:<merge sha> origin b5786bb2100f345957c2f4901c6f20e1c67cf47d:integration/nightly-2026-12-25` | 改写远端历史，属于破坏性 git 操作，必须由用户执行 |

## 4. 遗留

- exp 分支保护仍未设置，与本次推进无关，沿用交接里的待决项 B。
- #212 的合并方式（squash 或 merge commit）不影响本方案，步骤按 exp 头的树校验。
