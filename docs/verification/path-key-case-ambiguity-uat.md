# path-key-case-ambiguity：UAT 场次与判决（路线 A，已按实跑补齐）

**状态**：propose 时立骨架（config `rules.proposal`）；apply 之后由独立 UAT 会话按下列场次实跑，2026-12-23 补齐判决。两条路线只有一组场次成立，未选中一组标 `N/A`。

**路线已定（2026-12-22，用户裁决）**：路线 A。§1 成立；§2（路线 B）标 `N/A`，不得执行。实现分支 `change/path-key-case-ambiguity-impl`，被测基线以该分支 HEAD 为准。

**执行者 / 判决者**：独立 UAT 会话（不是实现者、不是同一上下文，ADR-0050）。人只处理「必须看屏幕/必须用 tty」的场次；升级前先问人「继续代跑还是人来跑」。

**被测基线**：`exp/agent-team-0.1.5@dbac0e45`（PR #171 把 `change/path-key-case-ambiguity-impl` 合进来的 tip；其中实现提交 `6528a2a`、判据与文档提交 `4fe347f`）。

## 0. 环境与前提（执行时填实测）

| 项 | 值 |
|---|---|
| 基线 commit | `dbac0e45`（`git rev-parse HEAD`，`exp/agent-team-0.1.5` tip） |
| 平台 / 文件系统 | Linux，`os.name = posix`；`/tmp` 是 `fuse` 卷。`tests/paths.py::case_sensitive` 实测 `/tmp`、`/workspace/mini-harness-hkmry54x`、`/home/trae`、`/dev/shm` 全为 `True`（区分大小写），见下方探针 |
| 折叠侧对照 | **无**。本机没有任何大小写不敏感的卷，A6 因此**未验证**（探针与失败原因见 A6） |
| 驱动 | 一次性脚本 `/tmp/uat_fb.py`，不进 `src/`，只 import `tests/tool_harness.py` 的 `build_session_env` / `dispatch_call` / `run_fixture_session` / `timed_registry` / `tool_call_entry`；跑法 `PYTHONPATH=src:tests UV_FROZEN=1 uv run --frozen python /tmp/uat_fb.py`；脚本与原始输出留在共享盘 `/home/trae/agv2_51d3dbc68d74e271f017a523ead8732776018c3d/fb-uat-20261223/` |

环境探针原文：

```
$ PYTHONPATH=src:tests uv run --frozen python -c "... case_sensitive(path) ..."
/tmp	case_sensitive=True
/workspace/mini-harness-hkmry54x	case_sensitive=True
/home/trae	case_sensitive=True
/dev/shm	case_sensitive=True
$ mount | grep -Ei "vfat|ntfs|exfat|hfs|apfs"
(无大小写不敏感卷挂载)
$ stat -f -c %T /tmp
fuse
```

## 1. 场次（路线 A 成立时执行）

| 场 | 场景 | 操作 | 观察值 | 判决 |
|---|---|---|---|---|
| A1 | 两个真实文件共存 | 同一目录建 `a.md` 与 `A.MD`，各写不同内容 | 两个条目都在（`['A.MD', 'a.md']`）；`samefile` = `False`；`path_key(a.md)` 与 `path_key(A.MD)` 不等 | **PASS** |
| A2 | 写前必读不被绕过 | `read A.MD` → `write a.md` | outcomes `['OK', 'WRITE_WITHOUT_READ']`；两份文件 sha256 前后一致；日志里 `error/fence` 0 条 | **PASS** |
| A3 | `edit` 不跨文件 | `read A.MD` → `edit a.md` | outcomes `['OK', 'WRITE_WITHOUT_READ']`（不是 `STALE_EDIT`、不是 `OK`）；`a.md` 字节不变、`A.MD` 字节不变 | **PASS** |
| A4 | 两把锁 | 两个会话并发写 `a.md` 与 `A.MD` | outcomes `('OK', 'OK')`；两次派发 `fence_code = (None, None)`；执行区间重叠 = `True`；落盘各是各的内容 | **PASS** |
| A5 | 审计文案说对名字 | `write ../out/sub/a.md` 触发围栏拒绝（工作区外目标另行构造，见下方读法） | `DENIED_BY_FENCE` / `OUTSIDE_WORKSPACE`；`detail` = `解析后在工作区之外：…/out/sub/a.md`，`raw_path` = `../out/sub/a.md`；审批分支 detail 里也是 `ws/a.md` | **PASS** |
| A6 | 折叠侧不回退 | 折叠目录里 `read Notes/Plan.MD` → `write notes/plan.md` | **未执行**：本机没有大小写不敏感的卷，造不出折叠目录，见下方「A6 未验证」 | **未验证** |
| A7 | Windows 真机（若 UAT 在 Windows 上跑） | 默认 NTFS 目录 + `fsutil file setCaseSensitiveInfo` 目录各跑 A2/A4 | **未执行**：没有 Windows 解释器/真机，`pyproject.toml` 的平台约定把 Windows 专属块挡在 POSIX 门禁机外 | **未验证** |

驱动原文（A1–A5，一次运行，根目录 `/tmp/fb-uat-m5fx34l0`）：

```
[env] root = /tmp/fb-uat-m5fx34l0
[env] case_sensitive(ws) = True
[env] os.name = posix
[A1] 目录条目 = ['A.MD', 'a.md']
[A1] samefile(a.md, A.MD) = False
[A1] path_key(a.md) = /tmp/fb-uat-m5fx34l0/ws/a.md
[A1] path_key(A.MD) = /tmp/fb-uat-m5fx34l0/ws/A.MD
[A1] 两键相等 = False
[A2] tool/result outcomes = ['OK', 'WRITE_WITHOUT_READ']
[A2] a.md 字节 = 'A1 低\n'
[A2] A.MD 字节 = 'A1 高\n'
[A2] sha 前 = ('5d458695d60d1755', 'ec4ce6ce7e071a30') 后 = ('5d458695d60d1755', 'ec4ce6ce7e071a30')
[A2] 整份日志里 error/fence 条数 = 0
[A3] tool/result outcomes = ['OK', 'WRITE_WITHOUT_READ']
[A3] a.md 内容 = 'A1 低\n'  sha 前=5d458695d60d1755 后=5d458695d60d1755
[A3] A.MD 内容 = 'A1 高\n'
[A4] outcomes = ('OK', 'OK')
[A4] fence_code = (None, None)
[A4] 区间 a.md = (6303.496, 6303.698)  A.MD = (6303.496, 6303.699)
[A4] 区间重叠 = True
[A4] 落盘 a.md = 'A4 甲\n'  A.MD = 'A4 乙\n'
[A5] 工作区外构造：/tmp/fb-uat-m5fx34l0/out/Sub/A.MD 存在 = True
[A5] outcome = DENIED_BY_FENCE  fence_code = OUTSIDE_WORKSPACE
[A5] result.content（即 error/fence.detail）= '解析后在工作区之外：/tmp/fb-uat-m5fx34l0/out/sub/a.md'
[A5] outcome.path = '/tmp/fb-uat-m5fx34l0/out/sub/a.md'  raw_path = '../out/sub/a.md'
[A5] approval 提问 detail = '/tmp/fb-uat-m5fx34l0/ws/a.md'
[A5] 审批分支 detail = '覆盖已存在的文件之前没有读过它：/tmp/fb-uat-m5fx34l0/ws/a.md'  fence_code = None
```

**A2/A3 的取法**：两场都走 `run_fixture_session`（真实回合循环 + 真实日志），「读过」由日志前缀折出来，不经手工塞 `reads`；A4 走 `dispatch_tool_call` 并共享同一张 `WriteLeaseTable`，因此「无 `error/fence`」在 A4 上读的是 `fence_code is None`（那条记录的来源），不是日志条数。

**A5 读法（构造为什么长这样）**：折叠只对**已存在**的成分改写法，所以两个真实文件共存时，只有中段成分被折才能看出文案差异——工作区外构造 `out/Sub/A.MD`、请求 `../out/sub/a.md`。改法前这里会折成 `…/out/Sub/A.MD`，把请求的名字说错；实测 `detail` 与 `path` 都是 `…/out/sub/a.md`（请求写法）。审批分支同一件事：提问文案与拒绝文案都写 `ws/a.md`，没有出现 `A.MD`。

**A6 未验证（原因）**：本场要求一份大小写不敏感的卷（macOS APFS 默认卷、`fsutil file setCaseSensitiveInfo` 关闭的 NTFS 目录，或 vfat/exfat 挂载）。本机四条候选路径都实测为区分大小写（见 §0 探针），且不具备造卷手段：

```
$ mount | grep -Ei "vfat|ntfs|exfat|hfs|apfs"
（无输出）
$ id -u
1000
$ ls /dev/loop-control
ls: cannot access '/dev/loop-control': 没有那个文件或目录
$ for t in mkfs.vfat mke2fs ciopfs fusermount; do command -v $t || echo "no $t"; done
no mkfs.vfat
no mke2fs
no ciopfs
no fusermount
```

用户命名空间里能挂 `tmpfs`（`unshare -Ur -m` 实测可行），但 `tmpfs` 不折大小写，挂上去也造不出折叠侧。因此**不把 A6 写成 PASS**：折叠侧（`Notes/Plan.MD` 与 `notes/plan.md` 仍同键）只有单侧的绿，按 §3 不算数。

**A7 未验证（原因）**：本会话是 Linux 容器，没有 Windows 解释器与真机；`fsutil file setCaseSensitiveInfo` 无从执行。它同时也是变异 M1 的归属地：`_windows_key` 标了 `# pragma: no cover - Windows 专属`，M1（折叠不判 `samefile`）在 Linux 上**必然存活**，杀手判据 `test_default_ntfs_folds_while_a_case_sensitive_directory_does_not` 在这里是 `skip`（见 `docs/verification/path-key-case-ambiguity-mutation.md` §3）。**Windows 侧的退让在 A7 真跑之前不算已验证。**

## 2. 场次（路线 B 成立时执行）

路线 A 已定案，本组不得执行。

| 场 | 场景 | 操作 | 观察值 | 判决 |
|---|---|---|---|---|
| B1 | 变体共享一次读 | 同一目录建 `a.md` 与 `A.MD`，`read A.MD` → `write a.md` | 不执行 | `N/A` |
| B2 | 规格与实现同口径 | 读 `openspec/specs/file-tools/spec.md` 的 Requirement 与四处消费者注释 | 不执行 | `N/A` |
| B3 | 恢复会话的键稳定 | 同一日志前缀在两个进程里各跑一次 `reads_from_records` | 不执行 | `N/A` |

## 3. 观察表填法

- 每条场次必须有**原始证据**（日志片段 / 命令输出 / 文件字节），不只写「通过」。
- 判决三态：`PASS` / `PASS WITH FINDINGS` / `FAIL`。`FAIL` 直接拦归档。
- 环境不具备、无法实跑的场次在「判决」列写 `未验证` 并写明原因；它不是第四种判决，总判决按 `PASS WITH FINDINGS` 记账，不得折算成 `PASS`。
- 折叠侧与敏感侧必须**成对**记录：只有一侧的绿不作数。

## 4. 判决（执行后填）

| 项 | 值 |
|---|---|
| 总判决 | **PASS WITH FINDINGS**——敏感侧的 A1–A5 全 PASS；折叠侧 A6 与 Windows 侧 A7 **未验证**，见「发现」 |
| 发现 | ① A6 折叠侧未验证：本机无大小写不敏感卷（§1 A6）；② A7 Windows 未验证，变异 M1 的杀手判据在该平台才真跑；③ 因此「不退化」的一半只有 POSIX 区分大小写侧的实测支撑，另一半归三端 CI 的 `gates (windows-latest)` 与 `gates (macos-latest)`（APFS 默认卷）或一次 Windows 真机 UAT |
| 证据目录 | 未单建 `docs/verification/path-key-case-ambiguity-uat-evidence/`：本提交白名单只允许改本文件，证据全部内联在 §0/§1/§5.1；一次性脚本与两场真实端点的原始事件流在共享盘 `/home/trae/agv2_51d3dbc68d74e271f017a523ead8732776018c3d/fb-uat-20261223/`（`uat_fb.py`、`uat_a1_a5.txt`、`events2.jsonl`、`events3.jsonl`） |

## 5. 收尾两条（tasks 5.1 / 5.2）

### 5.1 真实端点（tasks 5.1）

**端点**：DeepSeek `deepseek-chat`，密钥只走环境变量 `DEEPSEEK_API_KEY`；本机出网必须经代理，harness 按设计忽略环境变量代理，所以显式传 `--proxy http://127.0.0.1:18080`。两次跑都用 `minihns run --events jsonl`，工作区是 `/tmp` 下新建目录，不写仓库、不碰既有日志。

**跑法**：

```bash
PYTHONPATH=src UV_FROZEN=1 uv run --frozen python -c \
  "from mini_harness.cli.main import main; raise SystemExit(main())" \
  run --provider deepseek --model deepseek-chat --proxy http://127.0.0.1:18080 \
  --workspace /tmp/uat51/ws --session-dir /tmp/uat51/sessions2 --events jsonl --yes \
  -p "严格按顺序做两件事…… 1) 用 read 读 A.MD；2) 用 write 把「REAL 覆盖」写到 a.md。"
```

**场 R1（敏感侧拒绝）——与 A2 同一件事，换成真模型在回路里**：模型先 `read A.MD` 得 `OK`，再 `write a.md`：

| 判据 | 实测值 |
|---|---|
| `tool/call` 序列 | `read A.MD` → `write a.md`（2 次，模型自己选的） |
| 第一次 `tool/result.outcome` | `OK`，内容 `1: 高价` |
| 第二次 `tool/result.outcome` | `WRITE_WITHOUT_READ`，内容 `覆盖已存在的文件之前没有读过它：/tmp/uat51/ws/a.md` |
| `error/fence` | 0 条 |
| `a.md` / `A.MD` 的 sha256 | 与跑前逐字相同（`80c62934…` / `68ff0634…`） |
| `turn/end` | `MODEL_COMPLETED`，`steps: 3`，`tool_calls: 2` |

**场 R2（正例，防「一律拒绝」）**：新工作区同一对文件，提示词改成先 `read a.md` 再 `write a.md`：

| 判据 | 实测值 |
|---|---|
| `tool/result` outcomes | `['OK', 'OK']`（`read` 读到 `1: 低价`，`write` 回 `写了 a.md（7 个字符）`） |
| `a.md` | 内容变成 `REAL 正例`（sha256 `c5141dbe…`）；`A.MD` 保持 `68ff0634…` 不变 |

**两处不冒充**：

1. 不带 `--proxy` 的第一跑是 `PROVIDER_TIMEOUT`（`error/model` → `NETWORK_ERROR`），这是 harness「环境代理一律无效」的设计后果，不是端点不可用；补上 flag 后两场都跑通。原始事件流见共享盘 `events.jsonl` 的同目录副本（`events2.jsonl` / `events3.jsonl`）。
2. 真实端点这一场**不替代门禁**，也不覆盖折叠侧：它只证明「真模型在回路里也绕不过写前必读」。折叠侧（A6）与 Windows（A7）仍按 §1 记未验证。

### 5.2 UAT 验收（tasks 5.2）

| 项 | 值 |
|---|---|
| 场次结论 | A1–A5 `PASS`（原始输出见 §1）；A6 `未验证`；A7 `未验证`；B1–B3 `N/A` |
| 总判决 | `PASS WITH FINDINGS`（同 §4） |
| 未验证的归属 | 折叠侧与 Windows 侧归三端 CI（`gates (windows-latest)`、`gates (macos-latest)` 的 APFS 卷）或一次 Windows 真机 UAT；在拿到那两份证据之前，**不要**把「Windows/折叠侧不退化」写成已验证 |
| 与 tasks.md 的关系 | `tasks.md` 的 5.1 / 5.2 复选框**本次不动**：本提交白名单只允许改本文件，勾选留给归档那一轮 |
