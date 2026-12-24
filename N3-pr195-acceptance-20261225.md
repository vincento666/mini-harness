# N3 独立验收报告 · PR #195

- 结论：**PASS**
- 验收对象：`vincento666/mini-harness` PR #195（draft），base `exp/agent-team-0.1.5@3da2602fdc590c47cb65e98384e5244563b1fbaa`，head `docs/sandbox-three-platforms@95b055fccdc3711d8ad2a522431acf8d693553fa`
- 验收时间：2026-12-25 00:17–00:22（Asia/Shanghai）
- 方式：只读验收（仅 `git fetch` 到 FETCH_HEAD / 远端跟踪引用；未切分支、未合入、未改 PR、未 push、未改产品代码）
- 结论：**可合入 exp（待 N1/N2 合入后按顺序执行）**

## 判据逐条核对

| # | 判据 | 结果 | 证据摘要 |
|---|---|---|---|
| 1 | PR 仅 1 个文件 `docs/reference/sandbox-three-platforms.md` | PASS | PR API `changed_files=1`；`pulls/195/files` 仅该文件（added，+489/−0） |
| 2 | head 处文件 sha256 = `5974477620fffc495b7f84b6dd937068e5835ba2f58783c7e3e85b3b2b061c21` | PASS | `git show <head>:docs/reference/sandbox-three-platforms.md \| sha256sum` 输出完全一致；blob `2d8640c4b7626c16f78d61bb9554e5b881f70e44` |
| 3 | diff 仅新增该文件，489 insertions，无 `src/` 或其他文件改动 | PASS | `git diff --name-status` 仅 `A docs/reference/sandbox-three-platforms.md`；`--numstat` 为 `489 0`；`-- src tests openspec` 命中 0 行 |
| 4 | 正文未被改动（不裁决读法 A/B，只核字节） | PASS | 字节级 sha256 与判据 2 一致；未做 A/B 裁决 |
| 5 | 分支未 force、未改其他 PR | PASS | PR timeline 仅 `committed 95b055f`，无 `head_ref_force_pushed`；单提交且 parent=base；`refs/pull/195/head` = 分支 head；PR `created_at == updated_at == 2026-12-24T15:26:19Z` |

## 命令与原文证据

### 1) 远端引用 / PR 元数据

```text
$ git ls-remote origin | grep -E "sandbox-three-platforms|exp/agent-team|refs/pull/195"
95b055fccdc3711d8ad2a522431acf8d693553fa	refs/heads/docs/sandbox-three-platforms
3da2602fdc590c47cb65e98384e5244563b1fbaa	refs/heads/exp/agent-team-0.1.5
95b055fccdc3711d8ad2a522431acf8d693553fa	refs/pull/195/head
b1a64fa7434888ff0c96ef2e2f60264ef7444162	refs/pull/195/merge
```

```text
$ gh api repos/vincento666/mini-harness/pulls/195 --jq '{mergeable,mergeable_state,merge_commit_sha,commits,changed_files,additions,deletions}'
{"additions":489,"changed_files":1,"commits":1,"deletions":0,"merge_commit_sha":"b1a64fa7434888ff0c96ef2e2f60264ef7444162","mergeable":true,"mergeable_state":"clean"}
```

```text
$ gh api repos/vincento666/mini-harness/pulls/195 --jq '[.created_at,.updated_at,.head.sha,.base.sha,.draft,.state] | @tsv'
2026-12-24T15:26:19Z	2026-12-24T15:26:19Z	95b055fccdc3711d8ad2a522431acf8d693553fa	3da2602fdc590c47cb65e98384e5244563b1fbaa	true	open
```

```text
$ gh api repos/vincento666/mini-harness/pulls/195/files --paginate --jq '.[] | [.filename,.status,.additions,.deletions,.sha] | @tsv'
docs/reference/sandbox-three-platforms.md	added	489	0	2d8640c4b7626c16f78d61bb9554e5b881f70e44
```

### 2) 提交与 diff 范围

```text
$ git cat-file -p 95b055fccdc3711d8ad2a522431acf8d693553fa
tree 052fac65e3a838a7c6254496a89ffff8ccc5f776
parent 3da2602fdc590c47cb65e98384e5244563b1fbaa
author trae-solo-agent <solo-agent@trae.ai> 1798125916 +0800
committer trae-solo-agent [origin=trae_team] <solo-agent@trae.ai> 1798125916 +0800

docs(reference): 新增沙箱三端机制说明文档 (N3)

只新增 docs/reference/sandbox-three-platforms.md，正文与产出稿逐字节一致
（sha256 5974477620fffc495b7f84b6dd937068e5835ba2f58783c7e3e85b3b2b061c21）。
不裁决读法 A/B，不碰 src。
```

```text
$ git diff --name-status 3da2602f... 95b055fc...
A	docs/reference/sandbox-three-platforms.md

$ git diff --numstat 3da2602f... 95b055fc...
489	0	docs/reference/sandbox-three-platforms.md

$ git diff --stat 3da2602f... 95b055fc...
 docs/reference/sandbox-three-platforms.md | 489 ++++++++++++++++++++++++++++++
 1 file changed, 489 insertions(+)

$ git diff --name-only 3da2602f... 95b055fc... -- src tests openspec | wc -l
0

$ git merge-base 3da2602f... 95b055fc...
3da2602fdc590c47cb65e98384e5244563b1fbaa

$ git cat-file -e 3da2602f...:docs/reference/sandbox-three-platforms.md
致命错误：路径 'docs/reference/sandbox-three-platforms.md' 不在 '3da2602f...' 中   # base 无此文件，属纯新增
```

### 3) 文件 sha256 / blob / 行数

```text
$ git show 95b055fccdc3711d8ad2a522431acf8d693553fa:docs/reference/sandbox-three-platforms.md | sha256sum
5974477620fffc495b7f84b6dd937068e5835ba2f58783c7e3e85b3b2b061c21  -

$ git ls-tree 95b055fccdc3711d8ad2a522431acf8d693553fa docs/reference/sandbox-three-platforms.md
100644 blob 2d8640c4b7626c16f78d61bb9554e5b881f70e44	docs/reference/sandbox-three-platforms.md

$ git show 95b055fccdc3711d8ad2a522431acf8d693553fa:docs/reference/sandbox-three-platforms.md | wc -lc
    489   39446
```

### 4) 未 force / 未改其他 PR

```text
$ gh api repos/vincento666/mini-harness/issues/195/timeline --paginate --jq '.[] | [.event,.created_at,(.actor.login // ""),(.sha // "")] | @tsv'
committed			95b055fccdc3711d8ad2a522431acf8d693553fa
# 无 head_ref_force_pushed / edited / closed 等事件
```

```text
$ gh api repos/vincento666/mini-harness/pulls/195/commits --jq '.[] | [.sha,.commit.author.date,.commit.message] | @tsv'
95b055fccdc3711d8ad2a522431acf8d693553fa	2026-12-24T15:25:16Z	docs(reference): 新增沙箱三端机制说明文档 (N3)...
# 仅 1 个提交，parent = base 3da2602，非重写历史形态

$ git cat-file -p b1a64fa7434888ff0c96ef2e2f60264ef7444162 | head -4
tree 052fac65e3a838a7c6254496a89ffff8ccc5f776
parent 3da2602fdc590c47cb65e98384e5244563b1fbaa
parent 95b055fccdc3711d8ad2a522431acf8d693553fa
author vincento666 <31055483+vincento666@users.noreply.github.com> 1798125979 +0800
# merge ref 的两个父正好是 base 与 head，未夹带其他提交
```

- 相邻 PR 头部核对（均与 00:15 盘点基线一致，未被本次改动）：
  - `#187` head `43b99963481a6e755cb2f759956eda57c1febb87`，updated `2026-12-24T07:48:26Z`
  - `#193` head `60a302105482dd7920305189d975601438f71d11`，updated `2026-12-24T09:55:51Z`
  - `#190` head `aa4db3eba6e72c814519a7d49f651818b98802fb`（与盘点一致；updated `15:38:31Z` 为后续 CI/其他工作）
  - `#191` head `aa4db3eba6e72c814519a7d49f651818b98802fb`
- 15:25–15:27Z 窗口内其他 PR 动作仅有 `#183` 在 `15:25:31–32Z` 的评论并关闭，评论原文为「18:00 决策 D6=B：关闭本草案，不再推进」，与 N3 无关；`#195` 创建于 `15:26:19Z`。未发现 N3 分支对其它 PR 的编辑/强推事件。

## 非阻塞观察（不影响本次判据 PASS）

1. **PR #195 正文证据里的 SHA 写错**：正文「可执行证据」写 head 为 `3da2602f...`（实际是 base），「回滚」也写 revert `3da2602f...`；实际 head 为 `95b055fccdc3711d8ad2a522431acf8d693553fa`，提交信息与文件内容本身无误。建议合并前顺手修正 PR 正文，避免后续按错误 SHA 操作。
2. **产出稿原件未在共享盘检出**：`/home/trae` 下未找到 N3 产出稿文件，本次按判据给定的 sha256 做字节核验（结果一致）；PR 正文所称「产出稿首次落盘 blob 相同」未独立复核。
3. 本次未运行测试/门禁（判据未要求；纯文档新增，且 PR 为 draft）。`gates` 状态：`mergeable_state=clean`，无冲突。
