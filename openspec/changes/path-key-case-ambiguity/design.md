# path-key-case-ambiguity：design

> 基线 `exp/agent-team-0.1.5@00d7ae4`；行号以该基线为准。本 design 不写实现代码，只定形状、机制与语义；两条路线的取舍在 §6，**定案权在人**。

## 1. 缺陷的机制：谁在何时把两个文件折成一个键

| 时点 | 谁 | 做什么 |
|---|---|---|
| 每次工具调用 | `file_tools.write_file`（`:143`）、`edit_file`（`:158`） | 用 `path_key(workspace, file_path)` 判定「这个路径读没读过」 |
| 每次有目标路径的改动 | `dispatch.py:197` | 用 `path_key` 当租约键 |
| 每次判定围栏边界 | `fences.py:385` → `:206` | 用 `path_key` 判是否在工作区内，并把键写进 `error/fence.detail` / 审批文案 |
| 每个回合装配 | `fences.py:352`（`reads_from_records`） | 从日志前缀重算「哪些路径被成功读过」，键仍是 `path_key` |

`path_key`（`:147-162`）的 POSIX 分支是缺陷所在，`_folded_existing_prefix`（`:168-202`）逐成分做四步：

1. 成分在磁盘上不存在 → 停止折叠，其后成分保持调用给的写法；
2. 为父目录建 `{条目名.casefold(): 条目名}` 的映射（`:190`），按目录缓存（`_fold_cache`，`:165`）；
3. `disk_name = mapping.get(name.casefold(), name)`（`:194`）；
4. 用 `disk_name` 继续往下一层。

第 2 步的字典把两个只在大小写上不同的条目折进同一格：`a.md` 与 `A.MD` 里只有一个能留下，`iterdir()` 的顺序决定留谁。第 3 步于是把两份真实文件映射到同一个字符串。

**关键判据**：两个只有大小写不同的条目能同时存在，本身就是「这份文件系统在这一点上区分大小写」的证据。所以判定折叠与否不需要扫平台、不需要写探针文件——把「候选磁盘写法与请求写法是不是同一个文件」直接比一次即可。这是路线 A 的全部依据。

## 2. 影响面：同一个键被三处共用

| 消费者 | 位置 | 折叠错误时的可观察后果 | 路线 A 后 | 路线 B 后 |
|---|---|---|---|---|
| 写前必读（`write`） | `file_tools.py:143` | 读了 `A.MD` 就能覆盖没读过的 `a.md`（实测 `OK`） | 修好：`WRITE_WITHOUT_READ` | 合法化：仍 `OK`，写进规格 |
| 写前必读（`edit`） | `file_tools.py:158-169` | 内容相同时静默改到没读过的文件；不同时报 `STALE_EDIT`（把「没读过」误报成「过期」） | 修好：`WRITE_WITHOUT_READ` | 合法化：跨文件基线写进规格 |
| 写作用域租约 | `dispatch.py:197` | 两个不相关文件共用一把锁；可能凭空 `DENIED_BY_FENCE` | 修好：两把锁 | 合法化：仍然一把锁 |
| 围栏边界与审计文案 | `fences.py:385`、`:206`、`:390` | `error/fence.detail` 与审批提示把 `a.md` 说成 `A.MD` | 修好 | 文案仍是折叠键，需写进规格 |
| `read` 本身 | `file_tools.py:126` `resolve_target` | 不受影响：`read` 走 realpath，不折叠 | 不变 | 不变 |

**不受影响的部分**：围栏边界判定的正确性。`_is_inside_workspace` 用 `Path.is_relative_to`，`PureWindowsPath` 的比较在 Windows 上本来就大小写不敏感，且折叠发生在同一目录内，不改变「在不在工作区」的结论。符号链接、junction、`..` 都由 `realpath` 先解析，两条路线都不动这一步。

## 3. 路线 A：折叠前加一条「同一个文件」校验

### 3.1 规则

对每个**已存在**的成分 `n`（父目录 `d`）：

- 先按今天的办法拿到候选磁盘写法 `dn`；
- 当 `dn` 与 `n` 指向同一个文件（`os.path.samefile(d/n, d/dn)`）时折成 `dn`；
- 否则保留 `n`，并继续用 `n` 往下走（`n` 在磁盘上确实存在，只是它自己的写法）；
- 首个不存在的成分及其后的成分保持调用给的写法（今天的行为不变）；
- 任何 `OSError`（`iterdir`、`stat` 失败）一律**不折叠**：折叠是便利，不是权限；不折最坏只是多一把锁、多要一次读，绝不放宽任何判定。

`dn == n` 时不必做 samefile（同一个字符串天然同一文件），这也让绝大多数调用不多付一次 `stat`。

### 3.2 Windows：保留 `normcase`，只加退让

今天 Windows 分支是整条 `normcase`（`:158-160`），无条件折叠，包括**不存在**的尾部。删掉它并不安全：真 Windows 上 `os.path.realpath` 走 `GetFinalPathNameByHandleW`，已把**现存**路径折成磁盘写法（`docs/lessons-archive.md:151` 的实测；`m2` 变异记录里「删 `normcase`」曾是语义等价 dud mutant），`normcase` 真正兜的正是「不存在的路径」。

所以路线 A 的 Windows 规则是**加一层退让**而不是换掉折叠来源：

- 计算 `folded = normcase(resolved)`；
- 若 `folded` 存在但**不是** `resolved` 同一个文件 → 不折叠，返回 `resolved` 的磁盘写法；
- 否则返回 `folded`（与今天的键逐字相同）。

在默认 NTFS 上 `folded` 与 `resolved` 总是同一个文件，键逐字不变；只有在按目录开启大小写敏感的 NTFS 上（`fsutil file setCaseSensitiveInfo`）才会退让，而那正是本缺陷。

### 3.3 缓存

`_fold_cache` 的语义不变（按目录存 `casefold → 磁盘写法`），路线 A 只在取值之后多一次 samefile 复核，因此**陈旧缓存不会造成跨文件合并**：即使映射里留着早已删掉的条目，samefile 也不成立，最坏退化成「不折叠」。缓存本身永不失效这一既有缺口见 §8。

### 3.4 会不会让 Windows 的同键保证退化

| 场景（Windows） | 今天 | 路线 A | 判定 |
|---|---|---|---|
| 折叠目录里读 `Notes/Plan.MD`，再写 `notes/plan.md` | 同键 | 同键（`realpath` 折现存路径，且 samefile 成立） | 不退化 |
| 写不存在的 `notes/NewFile.txt`，随后读 `NOTES/newfile.txt` 再写 | 同键（`normcase` 全路径小写） | 同键（那时文件已存在，samefile 成立） | 不退化 |
| 两个成员并发**创建** `NewFile.txt` 与 `newfile.txt`（两者都还不存在） | 同键 → 互斥 | 同键（`normcase` 仍折叠不存在的尾部） | 不退化 |
| 目录开启大小写敏感，`a.md` 与 `A.MD` 共存 | **同键**（本缺陷） | 两键 | 是修复，不是退化 |
| 键的字符串写法 | 小写 | 小写（`normcase` 未删） | 不变 |

结论：路线 A 在 Windows 上不改任何既有保证。它把「按平台猜」留在原处，只把「折叠会不会跨到另一个真实文件」这一条用实测补上。

### 3.5 备选形状 A′（已弃，记录取舍）

删掉 `normcase`，Windows 与 POSIX 走同一条逐成分实测。优点是只有一条代码路径、键与磁盘逐字一致；代价是三处可观察差异：① 不存在的尾部不再小写，键的字符串写法变化（`tests/test_file_write.py:207-211` 现在钉的正是这个形状）；② 并发创建同名不同写法的两个成员失去互斥（上表第 3 行）；③ 依赖「键是规范化小写」的日志读者需要重新校准。为了让「一组判据覆盖三端」而牺牲一条既有保证，不划算——**按平台猜的旧账不扩大，见 §4**。

## 4. 已有的平台教训（为什么不在 POSIX 分支上按 `os.name` 判）

`docs/lessons-archive.md:1274`（`fix-case-insensitive-path-keys`）：旧判据按 `os.name` 分支（Windows 折、POSIX 不折），在 macOS APFS（POSIX + 大小写不敏感）上直接错，只能整条 `skip`；改成**运行期探测文件系统行为**后三端同一条判据各自成立。路线 A 沿用这条：探测的粒度是「这一对写法是不是同一个文件」，比平台名更细，也比「探测一次整卷」更准（NTFS 可以按目录翻转）。

## 5. 路线 B：一律折叠，改规格

### 5.1 要改的规格

- `openspec/specs/file-tools/spec.md:76`：把「因此大小写不敏感的文件系统上…同一个键；大小写敏感的文件系统上它们是两个键」改成「一律按折叠键：`notes/plan.md` 与 `Notes/Plan.MD` MUST 是同一个键」。
- `:89-93` 的 Scenario「不折叠时是另一个文件」与 `:86-88` 互为镜像，必须替换为一条「大小写变体共享一次读」的 Scenario。
- 新增 ADR（现有最大编号 `0076`，`0075` 缺号；本 proposal 不预写正文）记录：不变量 E 的「写前必读」在大小写变体之间**收窄**，以及 `edit` 的基线内容可能来自另一个文件。

### 5.2 语义后果（必须写进规格，否则下一个人会当成 bug 再修一遍）

1. **键不再是文件身份**：spec:76 现在把键定义为「已存在的成分规范化成磁盘上的写法」，即一份文件一个键；B 之后一个键可以对应两份真实文件。凡是把键当身份的消费者（CAS、租约、审计文案）都要按「键 ≠ 文件」重读。
2. **`edit` 的隐藏绕过**：读 `A.MD` 后 `edit` `a.md`，内容相同时 CAS 通过并改到 `a.md`；内容不同时报 `STALE_EDIT`（把「没读过」误报成「过期」）。B 只把前者合法化，后者仍是误报。
3. **键的确定性变差**：折叠到哪个写法由 `iterdir()` 顺序决定。同一进程内有 `_fold_cache` 兜住，**跨进程**重算（`reads_from_records` 在恢复会话时重算）可能得到另一个字符串，于是「读过」在恢复后丢失或错配。A 没有这个问题：歧义时两个文件各自保留自己的写法，键是确定的。
4. **租约粒度**：两个不相关文件串行化，`LEASE_WAIT_SECONDS` 的等待会出现在「毫不相干」的写之间。

### 5.3 判据

`tests/test_fences.py:25-36`、`tests/test_file_write.py:183-197` 现在按探测结果分别断言「同键 / 两键」；B 之后必须在**两种文件系统上都断言同键**，并新增一条「读 `A.MD` 后写 `a.md` 是 `OK`」把它固定成规格行为。Windows CI 不需要额外一条（行为未变）。

## 6. 两条路线的取舍

| 维度 | 路线 A | 路线 B |
|---|---|---|
| 改动面 | `tools/fences.py` 一个函数 + 一个分支（约 +15 行） | spec 两条 + 一份 ADR + 测试改判（`src/` 0 行） |
| 与 spec:76 的关系 | 实现追上规格，规格不动 | 规格改写以承认现状 |
| 不变量 E | 守住 | **收窄**（须 ADR + 人裁） |
| 大小写敏感 FS 上的写前必读 | 生效 | 变体之间共享，等于失效 |
| 租约粒度 | 一份文件一把锁 | 一个折叠键一把锁 |
| 审计文案 | 说对文件名 | 继续说折叠后的写法 |
| 键的确定性 | 确定 | 依赖 `iterdir` 顺序，跨进程可能漂移 |
| Windows 同键保证 | 不退化（§3.4） | 不退化 |
| 回滚成本 | 还原一个函数与一个分支；无数据迁移 | 还原两条规格、ADR 标 `superseded`；已恢复会话的行为会变 |
| 可逆性 | 完全可逆（键是内存派生物，不落盘） | 文档可逆，语义债留在旧会话上 |
| 风险 | 多一次 `stat`（可忽略）；折叠逻辑更绕，须靠判据钉住 | 把「没读过就写」合法化，且与「键即文件身份」的既有理解冲突 |

**建议 A**：它以最小改动让实现兑现已写入的规格，不动六条不变量；B 的收益只是「少一条分支」，代价是把 CAS 的语义削掉一角，且要背一条跨进程不确定的键。定案权在人（AGENTS.md：放宽 A–F 与改判据必须人裁）。

## 7. seam 与测试策略

不新增缝，只用既有两个：

- **seam ③（文件工具契约）**：`tests/test_file_write.py` + `tests/test_file_edit.py` 各加一条「读 `A.MD` 后写/改 `a.md`」。
- **seam ②（工具注册与管线）**：`tests/test_fences.py` 加键判据；`tests/test_write_scope_lease.py:193` 的「不同文件不互斥」扩成「`a.md` 与 `A.MD` 在区分大小写的 FS 上不互斥」。
- **文件系统探测 helper**：三个测试文件共用一次「同目录能否共存两份仅大小写不同的文件」的探测（写两份 → 看是否同一 inode），收进 `tests/` 的既有 helper 模块，不新增 seam。MUST NOT 按 `os.name` 分支。
- **Windows CI 一条**（判据 5）：默认 NTFS 走折叠侧；`fsutil file setCaseSensitiveInfo <tmp> enable` 成功则走两键侧，失败 `skip` 并把原因写进证据。这条是路线 A 独有的——B 不需要。

## 8. 已知缺口（本次不修，记账）

1. **`_fold_cache` 永不失效**：目录在首次列举后新增的条目不会进映射。非 Windows 的大小写不敏感卷（macOS APFS 默认）上会出现「新建文件后换个写法不折叠」，与本次缺陷同族但根因不同（缓存陈旧 vs 跨条目合并）。修它要引入失效策略或负缓存，属另一次判据；本 change 只保证 A 的 samefile 复核不被陈旧缓存放大成跨文件合并。
2. **Windows 目录级大小写敏感**只在测试里被覆盖，产品不做平台判定。
3. **Unicode NFC/NFD**（HFS+ 的规范等价）不折叠——今天也不折叠，行为不变。
4. **`bash` 写的文件不产生 `read` 记录**，写前必读对 `bash` 不适用（既有边界）。
5. **两处真机未验**：真实 Windows 解释器上的 `realpath`/`normcase` 行为、macOS APFS 的折叠侧。二手模拟证据：共享盘 `agv2_f0ca96fb17e8e9211f600817ed9261cdb3a0e84a/bl-final-verify-20261222/report.md` §3（模拟 Windows 语义下 `a.md`/`A.MD` 同键、同一把锁、派发互斥；明写「真机 BLOCKED」）。

## 9. 判据的坏法清单（先列坏法，再写 Scenario）

| 坏法 | 被哪条判据钉住 |
|---|---|
| POSIX 分支一律不折（修过头） | 折叠 FS 上 `Notes/Plan.MD` 与 `notes/plan.md` 仍同键（既有用例） |
| 按 `os.name` 判折叠 | macOS APFS 的「两键侧」判据（探测分支，非平台分支） |
| 「目录里有大小写冲突就整目录不折」代替逐文件 samefile | 「冲突文件所在的同一目录里，其它文件与子目录仍正常折叠」 |
| 删掉 Windows 的 `normcase` | 「新建文件的两种写法仍同键」 |
| 保留 `normcase` 但不加 samefile 退让 | 「Windows 大小写敏感目录上两键」 |
| 用文件名、mtime 或大小代替 `samefile` | 「同目录同大小的两份文件不被合并」 |
| 折叠到候选名却不校验存在性 | 「`dn` 不存在时不折叠」 |
| 把 `OSError` 当折叠成功 | 「目录不可读时保留请求写法」（`iterdir` 失败路径） |

路线 B 的坏法只有一条：规格改了而 `read`/`write`/`edit`/租约四处仍按「键即文件」写的注释与文案没跟着改——判据是「四处注释与规格用同一句话描述变体关系」（靠 `code-review` 的 Spec 轴，不靠测试）。

## 10. 规模、切段与顺序

| 路线 | 文件 | 改动量 |
|---|---|---|
| A | `tools/fences.py` | +15 |
| A | `tests/test_fences.py`、`tests/test_file_write.py`、`tests/test_file_edit.py`、`tests/test_write_scope_lease.py` | +90（含 Windows 分支与探测 helper） |
| B | `openspec/specs/file-tools/spec.md`、新 ADR、上述测试改判 | +110，`src/` 0 行 |

两条路线都在单 PR ≤ 400 行 / ≤ 20 文件之内，**不拆段**。apply 顺序（若裁 A）：先补探测 helper 与红判据，再改 `path_key`，最后跑「折叠侧」既有用例确认没有修过头；Windows CI 那条与 Linux 同一提交落地，避免「只在 Linux 绿」。
