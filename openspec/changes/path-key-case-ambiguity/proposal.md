# path-key-case-ambiguity：proposal

> 需求来源：F-B——大小写**敏感**的文件系统上 `a.md` 与 `A.MD` 是两个真实共存的文件，`_folded_existing_prefix` 把它们折成同一个键，导致「读了 `A.MD` 再写没读过的 `a.md` 返回 `OK`」，且两个文件共用一把写租约；与 `openspec/specs/file-tools/spec.md:76`「大小写敏感的文件系统上它们是两个键」冲突。复现读数见下。
> 基线：`exp/agent-team-0.1.5@00d7ae4`。本 proposal 只出提案与设计，**不落实现、不动 `src/`**；两条路线由人裁后再 apply。

## 现状：一个键，两个文件（实测）

`path_key`（`src/mini_harness/tools/fences.py:147-162`）在 POSIX 分支上逐成分折叠：给每个已存在的成分取「父目录里 `casefold` 相同的条目」，而这份映射（`:190`）用 `casefold()` 当字典键——两个只在大小写上不同的条目折进同一格，`iterdir` 顺序决定留谁。于是两份真实文件得到同一个字符串键。

Linux 实测（两份真实文件共存，`/tmp/casefold-*`）：

| 读数 | 值 |
|---|---|
| `path_key(ws,"a.md")` | `…/A.MD` |
| `path_key(ws,"A.MD")` | `…/A.MD` |
| 两键相等 | **是** |
| 读了 `A.MD` 之后写没读过的 `a.md` | **`OK`**（应为 `WRITE_WITHOUT_READ`） |
| 写后落盘 | `a.md` 变成「覆盖」，`A.MD` 原样——被覆盖的正是没读过的那个文件 |

三处后果：

1. **写前必读被绕过**（不变量 E 的 CAS）：`file_tools.py:143`（`write`）与 `:158`（`edit`）只按键判定。`edit` 更糟——`prior.content` 来自**另一个文件**：内容相同时静默改到没读过的文件，不同时报 `STALE_EDIT`，把「没读过」误报成「过期」。
2. **两个文件共用一把锁**：租约键同样是 `path_key`（`dispatch.py:197`），不相关的两个文件被串行化，并可能凭空拿到 `DENIED_BY_FENCE`。
3. **日志与审批文案说错文件名**：`judge_fence`（`fences.py:385`）把折叠后的键写进 `error/fence.detail` 与审批提示，写 `a.md` 时人看到的是 `A.MD`。

## 两条路线（择一，人裁）

**路线 A：改实现，规格不动。** 折叠只在「折叠结果确实是同一个文件」时生效：用 `os.path.samefile` 把请求写法与候选磁盘写法对比，不是同一个文件就保留请求写法。Windows 的 `normcase` 分支（`:158-160`）保留为折叠来源，只在「折叠会落到另一个真实存在的文件」时退让。大小写敏感 FS 上 `a.md` 与 `A.MD` 因此是两个键，实现追上 spec:76。

**路线 B：改规格，实现不动。** 维持一律折叠，把 spec:76 改成「一律按折叠键」，并接受「写前必读在大小写变体之间共享」。要同时改掉反向 Scenario（spec:90-93）、新增 ADR 记录对不变量 E 的收窄，并把 `edit` 基线取自另一文件这一后果写进规格。

**建议 A。** B 把「没读过就写」变成合法行为，代价落在六条不可让步的不变量之一；A 不改任何 Requirement，只是让实现兑现既有承诺。**建议不等于定案**——按仓库纪律，放宽不变量与改判据由人裁。

## 不做什么

- 不动 `src/`（本 change 交付只有文档）。
- 不改 `realpath` 对符号链接、junction、`..` 的解析；不改围栏两条轴；不改租约的获取、释放与等待语义。
- 不做 Unicode NFC/NFD 折叠；不修 `_fold_cache` 永不失效这一既有缺口（design §8 记账）。
- 不新增事件类型、结果词、配置项或 CLI flag；`protocol` 仍为 `1`。

## 会不会让 Windows 上原有的同键保证退化

- **路线 A**：默认 NTFS（折叠）上**不退化**——`realpath` 已把现存路径折成磁盘写法，加上 `samefile` 校验后，`Notes/Plan.MD` 与 `notes/plan.md` 仍同键；不存在的尾部仍由 `normcase` 折叠，所以「新建文件的两种写法同键」也保住。唯一变的是**按目录开启大小写敏感的 NTFS**（`fsutil file setCaseSensitiveInfo`）：那里今天同键（正是本缺陷）、路线 A 下变成两键。
- **路线 B**：Windows 不退化（照旧一律折叠），但把折叠语义推广到 POSIX：两个真实文件从此共用一个键、一次读、一把锁。

## 判据（要补哪些，含 Windows CI 一条）

1. **键**：同目录 `a.md` 与 `A.MD` 共存 → 两键不等；文件系统折叠（只有一个条目）→ 两键相等。用**运行期探测**分支，不按 `os.name` 分支（教训：`docs/lessons-archive.md:1274`）。
2. **`write`**：读 `A.MD` 后写 `a.md` → 区分大小写的 FS 上 `WRITE_WITHOUT_READ` 且 `a.md` 字节不变；折叠的 FS 上 `OK`。
3. **`edit`**：读 `A.MD` 后 `edit` `a.md` → 区分大小写的 FS 上 `WRITE_WITHOUT_READ`（不是 `STALE_EDIT`）。
4. **租约**：两会话并发写 `a.md` 与 `A.MD` → 区分大小写的 FS 上互不等待，两者 `OK`（扩 `tests/test_write_scope_lease.py:193`）。
5. **Windows CI 一条**：默认 NTFS 目录跑「折叠侧」，断言两写法同键；再用 `fsutil file setCaseSensitiveInfo <临时目录> enable` 在 Windows 上真造大小写敏感目录跑「两键侧」。`fsutil` 不可用 → `skip` 且把原因写进证据，MUST NOT 静默跳过。
6. **反向判据（防「一律不折」）**：折叠 FS 上 `Notes/Plan.MD` 与 `notes/plan.md` 仍同键（既有 `tests/test_fences.py:25-36` 保留）。

## 影响面、回滚与可逆性

- **A**：只改 `fences.py` 的折叠判据；三处消费者（CAS/租约/审计文案）随之正确。键是每步从日志前缀派生的**内存派生物**，不落盘，因此无数据迁移、无协议面；回滚是还原一个函数与一个分支。旧会话恢复时按新规则重算 reads，本轮不需要额外处理（唯一的可观察差异是冲突用例里那条假 read 消失）。
- **B**：只改规格与 ADR，`src/` 0 行；回滚是还原两条 spec 文本并把 ADR 标 `superseded`。语义债在「恢复的旧会话」上：一旦模型依赖跨文件读，回滚会改变已恢复会话的行为。

## 规模

A：`tools/fences.py` 约 +15 行，三个测试文件约 +90 行（含 Windows 分支），合计约 105 行 / 5 文件。
B：spec 两处 + 一份 ADR + 测试改判，合计约 110 行 / 5 文件，`src/` 0 行。
两者都在单 PR ≤ 400 行 / ≤ 20 文件之内，不拆段。

UAT 场次骨架：`docs/verification/path-key-case-ambiguity-uat.md`（两条路线各一组观察表，人裁后择一执行）。
