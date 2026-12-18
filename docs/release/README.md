# 发布说明规范（每个 release 必带）

release 页面是用户能看到的唯一 changelog。**每个 prerelease 与正式 release 都必须带这份七段式 fix log**，
正文由 `scripts/release-notes.mjs` 从 conventional commits 生成，`desktop-package.yml` 用 `--notes-file` 写入；
生成失败或校验不过（缺段、Fixed 没挂 commit 短 SHA、Verification 是「无」）时 CI 直接红，不发 release。

## 七段（固定顺序，空段写「无」）

| 段 | 内容 | 来源 |
| --- | --- | --- |
| `Added` | 新功能 | `feat:` 提交 |
| `Changed` | 行为/结构变化 | `perf:` `refactor:` `docs:` `test:` `build:` `ci:` `chore:` 等 |
| `Fixed` | 修了什么 | `fix:` 提交，**每条末尾必须是 `（\`abc1234\`）`** |
| `Security` | 安全相关 | 标题或正文命中 安全 / security / CVE / 越权 |
| `Verification` | 怎么验的 | gates 的 check-runs 结论 + 三端冒烟与更新 E2E 的 `::notice::` 原文（代码块原样贴） |
| `Known Issues` | 未验证项与已知限制 | `docs/release/known-issues.md` |
| `Artifacts` | 本版产物 | `--artifacts` 目录里逐个算字节与 sha256（含 `SHA256SUMS-*.txt`） |

## 生成与校验

```bash
# 生成（CI 里由 publish job 跑）
node scripts/release-notes.mjs --version 0.1.4 --range nightly-20261217-fb9ebee..HEAD \
  --artifacts assets --annotations /tmp/annotations.jsonl --checks /tmp/checks.txt \
  --known-issues docs/release/known-issues.md --out release-notes.md

# 校验（发布门禁；缺段 / Fixed 无短 SHA / Verification 为「无」都会 exit 1）
node scripts/release-notes.mjs --check release-notes.md
```

`--annotations` 是 `gh api repos/<repo>/actions/runs/<run>/jobs/<id>/annotations` 的逐行 JSON；
脚本只保留 `SMOKE` / `NSIS` / `portable` / `MACOS_*` / `UPDATE E2E` 开头的原文行。`--checks` 是
`gh api repos/<repo>/commits/<sha>/check-runs` 拍出来的 `name conclusion` 行。

## 发布通道（2026-12-17 定，之后所有构建照此执行）

| 通道 | 来源 | 版本 | tag | release 标记 | 谁能 promote |
| --- | --- | --- | --- | --- | --- |
| nightly | `integration/nightly-2026-12-17` | `0.1.5-nightly.<UTC 日期>.<commit 短 SHA>` | `nightly-<日期>-<sha>` | `prerelease=true` | **永不** |
| RC | 从 nightly 切的 `release/0.1.5` | `0.1.5-rc.N`（人写，CI 不改写） | `v<version>` | `prerelease=true` | 全部门禁过后翻成 stable |
| stable | 同一个 RC tag 翻转 | 产物内仍是 `0.1.5-rc.1` | 不变 | `--latest --prerelease=false` | —— |

- 版本由 CI 现算：`desktop-package.yml` 的「计算本构建的版本」步骤把 `0.1.5-nightly.<日期>.<sha>` 写进
  `scripts/version.mjs` 的**五个落点**（pyproject / `__init__.py` / desktop / shell / uv.lock）+ 两个 lock。
  提交里保留基地版本 `0.1.5-nightly.0`，本地构建也不会冒充正式版。
- nightly 永不 `--latest`、永不被 promote；`releases/latest` 只由 stable 占据（当前仍是 0.1.1）。
- RC 只收 `fix:`；产物不可变，验不过只能 `rc.N+1`；修复先在 release 分支做，再 cherry-pick 回 nightly。
- 0.1.2 / 0.1.3 / 0.1.4 是 nightly 构建（prerelease），不是正式版。

## 规则

1. 发布顺序不变：先 prerelease 给 UAT，UAT 通过后 promote 成 latest（`promote-release.yml`，不重打字节）。
2. 正文与产物同源：`Artifacts` 的字节/sha256 必须是这次上传的那批文件算出来的。
3. 不写「优化体验」这类空话：`Changed` 的每条都要能指到文件或行为。
4. 未验证的就不写已验证：`Known Issues` 里如实列（跨 provider、旧数据迁移、未签名/未公证、portable/zip 不更新等）。
