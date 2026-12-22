# path-key-case-ambiguity：UAT 场次与判决（骨架，待 apply 后由独立代理执行）

**状态**：propose 时立骨架（config `rules.proposal`）。**人裁路线之后再执行**：两条路线只有一组场次成立，未选中的一组标 `N/A`。

**路线已定（2026-12-22，用户裁决）**：路线 A。§1 成立；§2（路线 B）标 `N/A`，不得执行。实现分支 `change/path-key-case-ambiguity-impl`，被测基线以该分支 HEAD 为准。

**执行者 / 判决者**：独立 UAT 会话（不是实现者、不是同一上下文，ADR-0050）。人只处理「必须看屏幕/必须用 tty」的场次；升级前先问人「继续代跑还是人来跑」。

**被测基线**：apply 时的 change 分支 HEAD（记 commit 短 SHA）。

## 0. 环境与前提（执行时填实测）

| 项 | 值 |
|---|---|
| 基线 commit | 待填（`git rev-parse --short HEAD`） |
| 平台 / 文件系统 | 待填（必须含一份**大小写敏感**的卷：Linux ext4 或 `fsutil ... setCaseSensitiveInfo` 的 NTFS 目录） |
| 折叠侧对照 | 待填（同一台机器上的大小写不敏感目录，或 macOS APFS 默认卷） |
| 驱动 | 待填（UAT 会话自写，不进 `src/`；只用 `tests/tool_harness.py` 的建环境 helper） |

## 1. 场次（路线 A 成立时执行）

| 场 | 场景 | 操作 | 观察值 | 判决 |
|---|---|---|---|---|
| A1 | 两个真实文件共存 | 同一目录建 `a.md` 与 `A.MD`，各写不同内容 | 两个条目都在；`os.path.samefile` 为假 | 待填 |
| A2 | 写前必读不被绕过 | `read A.MD` → `write a.md` | `WRITE_WITHOUT_READ`；`a.md` 字节不变、`A.MD` 字节不变 | 待填 |
| A3 | `edit` 不跨文件 | `read A.MD` → `edit a.md` | `WRITE_WITHOUT_READ`（不是 `STALE_EDIT`、不是 `OK`） | 待填 |
| A4 | 两把锁 | 两个会话并发写 `a.md` 与 `A.MD` | 两次都 `OK`、执行区间重叠、无 `error/fence` | 待填 |
| A5 | 审计文案说对名字 | `write a.md` 触发围栏拒绝（工作区外目标另行构造） | `error/fence.detail` 里的路径是 `a.md`，不是 `A.MD` | 待填 |
| A6 | 折叠侧不回退 | 折叠目录里 `read Notes/Plan.MD` → `write notes/plan.md` | `OK`（同键未破） | 待填 |
| A7 | Windows 真机（若 UAT 在 Windows 上跑） | 默认 NTFS 目录 + `fsutil file setCaseSensitiveInfo` 目录各跑 A2/A4 | 默认目录同键；敏感目录两键 | 待填 / 无环境则记 BLOCKED 并说明 |

## 2. 场次（路线 B 成立时执行）

| 场 | 场景 | 操作 | 观察值 | 判决 |
|---|---|---|---|---|
| B1 | 变体共享一次读 | 同一目录建 `a.md` 与 `A.MD`，`read A.MD` → `write a.md` | `OK`（规格已改为允许） | 待填 |
| B2 | 规格与实现同口径 | 读 `openspec/specs/file-tools/spec.md` 的 Requirement 与四处消费者注释 | 都用同一句话描述「键 ≠ 文件身份」 | 待填 |
| B3 | 恢复会话的键稳定 | 同一日志前缀在两个进程里各跑一次 `reads_from_records` | 两次键一致（若不一致，按规格记为已知缺口） | 待填 |

## 3. 观察表填法

- 每条场次必须有**原始证据**（日志片段 / 命令输出 / 文件字节），不只写「通过」。
- 判决三态：`PASS` / `PASS WITH FINDINGS` / `FAIL`。`FAIL` 直接拦归档。
- 折叠侧与敏感侧必须**成对**记录：只有一侧的绿不作数。

## 4. 判决（执行后填）

| 项 | 值 |
|---|---|
| 总判决 | 待填 |
| 发现 | 待填 |
| 证据目录 | 待填（`docs/verification/path-key-case-ambiguity-uat-evidence/`） |
