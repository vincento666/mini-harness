# mini-harness 全量代码审查（内核 + 外壳）· 2026-12-16

**审查对象**：`dd45448`（`main` 上「归档已结束会话自动恢复变更」之后的 HEAD），工作区干净。
**审查者角色**：架构规划（本文件只出结论与证据，不改 `src/` / `shell/`）。
**审查方式**：能跑的门禁全跑；跑不动写清原因。所有条目按证据强度标注 `measured`（本机实测）/ `inferred`（读代码可推出，未实测）/ `guess`（经验判断）。
**本文件是待审版本**：清单里每一条都要先经人审，才允许进入 `docs/plan/kernel-ui-roadmap-2026-12-16.md` 的排期。

---

## 0. 环境与口径

| 项 | 值 |
|---|---|
| 机器 | Linux 6.18.5，5 vCPU（cgroup 配额 4.0 核） |
| Python | 3.13.5（`.venv`；仓库声明 `requires-python >=3.12`） |
| uv | 0.12.5 |
| Node / npm | v22.23.4 / 10.9.9 |
| 依赖 | `uv sync --frozen` 成功；`shell/npm ci` 成功（246 包） |
| 分支 | `main` @ `dd45448`，`git status --short` 为空 |

**证据分级**
- `measured`：本文件写作时在本机跑出的命令输出或基准数值，命令与数值都写在条目里。
- `inferred`：读代码可确定行为，但没有在本机跑出可观察结果（例如需要特定平台或多进程竞争）。
- `guess`：只有经验判断，没有代码或实测支撑；本条最多用于排期参考，不得当结论。

**严重度**
- **P0**：数据丢失、安全越界、或让「完成判据」失去意义的缺陷。
- **P1**：主要能力受损 / 门禁不可复现 / 一次调用即可打死会话。
- **P2**：明显缺陷或有量级的性能与资源问题，但有绕行手段。
- **P3**：打磨项、一致性、可访问性细节。

---

## 1. 门禁实测

命令按 `AGENTS.md`「命令」一节执行；**唯一的偏离是全部加 `--frozen`**，原因见 A-01。

| 门禁 | 命令 | 结果 | 证据 |
|---|---|---|---|
| ruff format | `uv run --frozen ruff format --diff src tests` | ✅ 退出码 0 | `163 files already formatted` — measured |
| ruff check | `uv run --frozen ruff check src tests` | ✅ 退出码 0 | `All checks passed!` — measured |
| mypy strict | `uv run --frozen mypy --strict src` | ✅ 退出码 0 | `Success: no issues found in 60 source files` — measured |
| pytest + 覆盖率 | `coverage erase` → 4 分片 `coverage run -m pytest` → `combine` → `report --fail-under=94` | ⚠️ 1514 passed / 29 skipped / **1 failed**；覆盖率 **94.22%** 过线 | 见 A-06、A-07：红的那条是 macOS 专属用例缺 `skipif`，不是内核逻辑失败 |
| 壳 typecheck | `npx tsc --noEmit` | ✅ 退出码 0 | — measured |
| 壳 vitest | `npx vitest run` | ❌ 535 通过 / 1 失败 | 失败用例 `tests/core/kernel-diff.test.ts`，根因 A-01 — measured |
| 壳 build | `npm run build` | ✅ 1.63 s | `index-*.js 325.96 kB`（gzip 100.50 kB）、`index-*.css 25.90 kB`（gzip 5.79 kB） — measured |
| 壳边界扫描 | `bash scripts/shell-gates.sh` | 扫描 ✅ / 整体 ❌ 退出码 1 | `shell-gates: 边界扫描通过`，随后 vitest 失败带红整条脚本 — measured |
| Playwright E2E | `npx playwright test e2e/sessions.spec.ts` | ❌ 起不来 | `webServer` 里 `uv run --project ..` 解析失败，`Process from config.webServer was not able to start` — measured |
| E2E 规模 | `npx playwright test --list` | 信息 | 主套件 48 条 / 15 个文件（另有 p15 / model / permission / resume / uat 独立配置） — measured |
| `uv lock --check` | `uv lock --check` | ❌ | 同 A-01 的解析失败 — measured |

**结论**：内核的 ruff / mypy / 覆盖率地板在本机是绿的，**pytest 本体是红的（A-07，一条 macOS 用例没跳过）**；**壳的门禁在本机是红的**，红的原因不是代码回归，而是一条可复现的环境/锁定问题（A-01）。这与 `docs/CURRENT.md` 里「壳 536 vitest 全绿」的记录不矛盾——那是归档时的机器状态，但**任何新机器现在都复现不出这条绿**。

---

## 2. 问题清单

编号规则：`A-*` 构建与门禁，`K-*` 内核，`S-*` 外壳（跨层与文档项并入 A 组）。

### 2.1 构建、门禁与可复现性

#### A-01 `uv run` 在本机必然失败，文档里的门禁命令跑不动 —— P1 · 影响全部线

- **位置**：`pyproject.toml:7`（`requires-python = ">=3.12"`，无上界）、`uv.lock:19-21`（`aiohttp 3.14.5`）、`docs/CURRENT.md`「uv.lock 镜像漂移」
- **现象**：按 `AGENTS.md` 写的 `uv run ruff check …` 直接失败：

```text
× No solution found when resolving dependencies for split (markers: python_full_version >= '3.15'):
╰─▶ Because aiohttp>=4.0.0a0 was yanked … and only the following versions of aiohttp are available:
        aiohttp<3.14.5
        aiohttp>=4.0.0a0
    we can conclude that aiohttp>=3.14.5 cannot be used.
```

- **证据**：`measured`。同一台机器上加 `--frozen` 全部通过（见 §1）；`uv sync --frozen` 也成功。差别只在「是否允许重新解析」。
- **机制**：`uv.lock` 钉的 `aiohttp 3.14.5` 现在已经不能用于 `>=3.15` 那个解析分片（PyPI 侧该版本对新解析不可用），而 `requires-python` 没有上界，于是**任何一次重新解析都失败**；`--frozen` 走已有锁，故可跑。
- **影响面**：所有本地/CI 的 `uv run` 入口；`shell/tests/kernel-diff.test.ts`、`shell/playwright.config.ts` 的 `uv run --project ..` 都因此失败（A-02、A-03）。团队流程「每 change 跑四道门禁」在新机器上实际不可执行。
- **建议方向**：给 `requires-python` 加上界（如 `<3.15`）或换掉 `aiohttp>=3.14.5` 这条约束（`cli/serve.py` 是唯一用点，见 X-01），然后重新 `uv lock`；同时把 `scripts/*.sh`、`shell/tests/*`、`playwright.config.ts` 里的 `uv run` 统一改成显式策略（要么 `--frozen`，要么先 `uv sync --frozen`）。
- **可逆性**：可逆（只动 pyproject/lock 与脚本；不触碰运行时语义）。改 `requires-python` 属于「影响支持面」的决定，按团队规则需人裁。

#### A-02 壳的 `kernel-diff` 用例在干净环境必然红 —— P1 · 外壳

- **位置**：`shell/tests/kernel-diff.test.ts:34-36`
- **现象**：`execFileSync("uv", ["run", "--project", "..", "python", "tests/kernel_projection.py", …])` 因 A-01 抛错，用例红。
- **证据**：`measured`（`npx vitest run` → `535 passed / 1 failed`；失败堆栈指向该文件）。
- **影响面**：这条用例是「内核 fold ↔ 壳 reducer」唯一的差分判据，红了等于**壳与内核的投影一致性在门禁里失守**，而 `docs/CURRENT.md` 仍写「536 全绿」。
- **建议方向**：不依赖 `uv run` 的重解析（改 `--frozen`，或直接用 `python -m` 走已装环境）；配套加一条「门禁命令自身可跑」的冒烟。
- **可逆性**：可逆（测试侧改动）。

#### A-03 Playwright E2E 在本机完全起不来 —— P1 · 外壳

- **位置**：`shell/playwright.config.ts:38`、`:50`（两处 `uv run --project .. minihns host|web`）
- **现象**：`webServer` 启动即失败，E2E 0 条被执行。
- **证据**：`measured`：`Error: Process from config.webServer was not able to start. Exit code: 1`，上游日志是 A-01 的解析失败。
- **影响面**：48 条主 E2E（对话、分组、渲染、历史、会话、安全、composer、token 门）在本机全部无法验证；UAT 与视觉验收同理。**这是本次审查里唯一「整类判据不可执行」的项**。
- **建议方向**：同 A-01；另外 E2E 的 `webServer` 应在失败时打印被代理命令的 stderr 摘要（现在只有退出码）。
- **可逆性**：可逆。

#### A-04 CI 只覆盖两端、且不跑壳 —— P2 · 跨层

- **位置**：`.github/workflows/gates.yml:18-19`（`matrix.os: [windows-latest, ubuntu-latest]`）、全文件（无壳步骤）
- **现象**：CI 只跑 Python 四道门禁，**没有 macOS 端、没有 `tsc` / `vitest` / `shell-gates.sh` / Playwright**。
- **证据**：`measured`（读 workflow 全文）。
- **影响面**：团队规范要求三端 `gates`（ubuntu/windows/macOS）且壳有独立门禁；现状下 A-02/A-03 这类「壳侧回归」不会在 PR 上暴露。macOS 缺失也意味着 Seatbelt 写拒绝（K-09）没有平台级门禁。
- **建议方向**：加 `macos-latest`；把 `shell-gates.sh` 作为独立 job（可只跑 ubuntu）。
- **可逆性**：可逆。

#### A-05 `AGENTS.md` 的技术选型与实际依赖已漂移 —— P3 · 文档

- **位置**：`AGENTS.md`「技术选型」写「`aiohttp`（M7 的 serve 服务端与 SSE）」；`pyproject.toml:9-12` 已有 `aiohttp` + `fastapi` / `uvicorn`（ADR-0061 的控制面）
- **现象**：新人按 AGENTS.md 读会以为只有一个 HTTP 栈。
- **证据**：`measured`（两处文本对照）。`docs/CURRENT.md` 与 ADR-0061 已写清 FastAPI 是控制面，故这是**文档滞后**，不是实现错。
- **建议方向**：AGENTS.md 技术选型补一行 FastAPI/uvicorn 与其角色；`uv run` 命令加 `--frozen` 或说明。
- **可逆性**：可逆。

#### A-06 pytest 单进程全量要小时级，分片后是分钟级 —— P2 · 门禁成本

- **位置**：`tests/`（1544 条；`asyncio_mode=auto`，seam ⑥ 大量真实子进程）
- **现象**：单进程 `coverage run -m pytest -q` 跑到 23% 用了约 55 分钟（期间零失败，卡在若干真实子进程用例上）。改成 4 分片并行（每片 386 条）后：**123–255 s/片**，合计墙钟约 4 分钟；总账 1514 passed / 29 skipped / 1 failed。
- **证据**：`measured`（进度百分比、墙钟、分片汇总）。

| 分片 | 结果 | 墙钟 |
|---|---|---|
| 0 | 381 passed / 5 skipped | 255 s |
| 1 | 381 passed / 4 skipped / **1 failed（A-07）** | 203 s |
| 2 | 367 passed / 19 skipped | 190 s |
| 3 | 385 passed / 1 skipped | 124 s |
| 合并覆盖率 | `TOTAL 8241 476 94.22%`，`--fail-under=94` 退出码 0 | — |

- **影响面**：本机门的反馈循环过长，`devops-loop` 的「自动推进」会被单条命令卡住数小时；但**分片是现成解法**，不必等新依赖。注意 CI 的 `timeout-minutes: 20` 对单进程 ubuntu/windows 端本来就偏紧。
- **建议方向**：把「4 分片 + combine」写成 `scripts/` 里的一条命令（不引入 `pytest-xdist` 也能做，代价是自管分片表）；若允许新增开发依赖，`pytest-xdist` 更省心（需人裁 R5）。
- **可逆性**：可逆。

#### A-07 macOS 专属用例缺 `skipif`，Linux/CI 上全量必红 —— P1 · 门禁（一行修）

- **位置**：`tests/test_write_deny.py:251-263`（`test_seatbelt_profile_lists_exactly_the_writable_roots`）；对照同文件 `:290`、`:334` 的两条 macOS 用例都带 `@pytest.mark.skipif(not MACOS, …)`
- **现象**：该用例直接构造 `MacSeatbeltWriteDeny().confine(...)`，而 `confine` 会 `shutil.which("sandbox-exec")` 并在找不到时抛 `SandboxUnavailable`；Linux 上必然失败。
- **证据**：`measured`：

```text
.venv/bin/python -m pytest tests/test_write_deny.py::test_seatbelt_profile_lists_exactly_the_writable_roots -q
# 1 failed in 0.50s — SandboxUnavailable: 找不到 sandbox-exec：OS 写拒绝不可用
```

- **影响面**：`AGENTS.md` 的完成判据是「四道门禁全绿」，而这道在 ubuntu/Windows 上结构性不可绿；也说明「覆盖率 94.22% 过线」**不等于**「pytest 绿」。`gates.yml` 的 ubuntu 端同样会红。
- **建议方向**：补 `@pytest.mark.skipif(not MACOS, reason="Seatbelt 只在 macOS 上可用")`（与相邻两条一致）；再加一条「平台专属用例必须带 marker」的 lint（脚本级 grep 即可）。
- **可逆性**：完全可逆（1 行测试标记）。

### 2.2 内核：工具执行与沙箱边界

#### K-01 一次 `glob` 绝对路径调用把整个会话打死 —— P1 · 内核

- **位置**：`src/mini_harness/tools/file_tools.py:214`（`root.glob(args.pattern)`）；逃逸路径 `src/mini_harness/loop/turn_loop.py:441-456`（`escaped` → `error/internal`）
- **现象**：`glob` 的 `pattern` 若是绝对路径，`pathlib` 抛 `NotImplementedError: Non-relative patterns are unsupported`；它不是 `OSError` 子类，`dispatch.py:199-220` 的三条捕获都不接，于是逃出派发层 → `escaped()` 写 `error/internal` → 本轮判为内部失败 → host 把会话置 `ended`。
- **证据**：`measured`。复现：

```bash
.venv/bin/python -c "…dispatch_tool_call(ToolCall(id='c1', name='glob', arguments={'pattern':'/etc/*'})…)"
# → dispatch 抛出 NotImplementedError : Non-relative patterns are unsupported
```

- **影响面**：模的一次幻觉入参即可让「已结束」状态覆盖整个会话（用户需重新 resume）；更重要的是它**违反了不变量 B（失败也是结果）**，而现有 547 条内核测试没有一条覆盖这条入参。
- **建议方向**：入参层拒绝绝对 pattern（`field_validator`），或 `glob_files` 内 `try/except NotImplementedError` 收成 `TOOL_ARGS_INVALID`；补一条 seam ② 判据（用「族里不显眼的那个成员」：`NotImplementedError`）。
- **可逆性**：可逆（局部收口 + 一条用例）。

#### K-02 `workspace-write` 对 `bash` 没有边界轴，且 OS 写拒绝默认关 —— P2 · 内核

- **位置**：`src/mini_harness/tools/fences.py:372-376`（`raw_path is None` 直接放行）；`src/mini_harness/loop/settings.py:91`（`os_write_deny=False` 默认）
- **现象**：`bash` 的 `mutates=True` 但没有目标路径，围栏只做档位判定；`workspace-write` 名义下的「工作区边界」对 `bash` 完全无效，除非用户显式开 `os_write_deny`（默认关）。ADR-0008 已记录这个取舍。
- **证据**：`inferred`（代码可确定）；`measured` 侧证：`approval=ask` 时 `bash` 走 `NEEDS_APPROVAL`，`approval=auto` 时直接执行。
- **影响面**：`workspace-write` 的安全承诺在默认配置下是「只对 write/edit 成立」；一旦切到 `--allow-auto-approval`，模型可以用 `bash` 写工作区外任何可写路径。
- **建议方向**：默认值取舍交人裁（变更默认 = 语义变更）；壳侧在「auto + 未开写拒绝」组合上给出显式提示即可先降低误判。
- **可逆性**：改默认值可逆，但属于语义变更，需 ADR。

#### K-03 `read` / `grep` / `glob` 不受任何围栏约束，可读宿主任意文件 —— P2 · 内核（远程形态下升 P1）

- **位置**：`src/mini_harness/tools/fences.py:360-361`（`not mutates` 立即 `ALLOWED`）；`file_tools.py:75-80`（相对/绝对都接受）
- **现象**：`read --file_path /etc/hostname` 成功；`grep --path ../../etc` 会列出工作区外的文件（`glob ../../etc/*` 实测列出 `/etc/mtab` 等）。
- **证据**：`measured`（`read /etc/hostname → OK '1: team-7-qlbfg'`；`glob ../../etc/* → OK` 返回 `../../etc/mtab` …）；`read /etc/shadow` 因权限被 `OSError` 收成 `TOOL_IO_FAILED`（这一条是对的）。
- **影响面**：本地单用户是合理设计（读多写少、模型要读依赖）；但 `minihns web` 已经支持 0.0.0.0 + 令牌的远程形态，此时「读」等价于把宿主文件内容送到模型供应商。当前 `docs/CURRENT.md` 只记了「子进程环境未清理」，没记这条读面。
- **建议方向**：给读面加一条可选根白名单（`--read-root`），默认全开、远程模式默认收紧；这属于边界变更，须人裁。
- **可逆性**：可逆（新增可选约束，不改默认行为）。

#### K-04 `bash` 输出先全量读进内存、再截断 —— P2 · 内核

- **位置**：`src/mini_harness/tools/command_runner.py:104`（`await process.communicate()`）；截断在 `bash_tools.py:47-64` 之后才发生
- **现象**：`communicate()` 会一直累积 stdout+stderr 到进程结束；16 KiB 的上限只在写日志前生效。一条 `yes` / `cat 大文件` / 高频日志的构建命令会把宿主内存吃满。
- **证据**：`inferred`（代码路径确定；未做 OOM 实测，避免影响本机）。
- **影响面**：宿主是单进程多会话，一次失控输出会拖垮全部会话；这也让「工具失败也是结果」在极端输入下退化成进程级失败。
- **建议方向**：改成流式读取 + 有界环形缓冲（超限后仍继续 drain 以免子进程被管道阻塞），把「保留尾部 + spill」的现有策略前移到读取阶段。
- **可逆性**：可逆（行为等价、只改读取方式；需要一条「输出 200 MB 不 OOM」的判据）。

#### K-05 spill 落在工作区且没有 ignore / 回收，可能把密钥写进仓库 —— P2 · 内核

- **位置**：`src/mini_harness/tools/retention.py:18-27`、`src/mini_harness/tools/bash_tools.py:55`（`.mini-harness/spill/`）；`.gitignore`（**没有** `.mini-harness/`）
- **现象**：超过 8 KiB 的工具结果与超过 16 KiB 的 bash 输出，全文写入 `<workspace>/.mini-harness/spill/*.txt`；这些文件不会被 `.gitignore` 忽略，也没有任何回收策略。
- **证据**：`measured`（`.gitignore` 全文不含该路径；两个 spill 写入点如上）。
- **影响面**：① `git add -A` 会把 spill 提交进用户仓库；② `bash` 的 spill 保存的是**完整原始输出**，包含 `env`、`cat .env`、`kubectl config view` 之类内容时等于把密钥落盘到一个会被提交的目录；③ 长跑会话无限增长。
- **建议方向**：`.gitignore` 加 `.mini-harness/`（1 行、立即可做）；spill 加 TTL/上限与「被引用才保留」策略（M14b 已记「spill 的读回与回收」，见 `roadmap.md` M14b）。
- **可逆性**：可逆。

#### K-06 macOS 与 Linux 的写拒绝语义不一致 —— P3 · 内核（平台差异）

- **位置**：`src/mini_harness/tools/write_deny.py:48-59`（macOS 允许 `tempfile.gettempdir()` 与 `/tmp` 真实可写）、`:111-127`（Linux 用 `--tmpfs /tmp`，`/tmp` 是私有临时层）
- **现象**：同一个 `os_write_deny=true` 的会话，在 macOS 上可以写宿主真实 `/tmp`（跨会话可见），在 Linux 上 `/tmp` 是私有的；Windows 没有后端（fail closed）。
- **证据**：`measured`（代码）；Windows 分支标注 `pragma: no cover`，本机不可达。
- **影响面**：跨平台行为不一致会让「工作区外不可写」的验收结论无法跨平台复用；但三端当前都没有网络隔离（`docs/CURRENT.md` C 账已记）。
- **建议方向**：二选一——macOS 也私有化 tmp（`(deny file-write* (subpath "/tmp"))` + 允许 `TMPDIR`），或 Linux 显式绑定宿主 `/tmp`；先定语义，再改实现。
- **可逆性**：可逆。

### 2.3 内核：会话、事件与恢复

#### K-07 每一步都全量重读日志，且 fold 的缓存键还要再算一遍全量指纹 —— P1 · 内核（性能）

- **位置**：`src/mini_harness/loop/turn_loop.py:1519`（每步 `read_events`）、`:370`（每批再读一次）、`src/mini_harness/events/fold.py:282-287`（缓存键 = 全量 `sha256`）、`:301-302`（命中后 `model_copy(deep=True)`）
- **现象**：一次 11 步、79 条记录的轮内，`read_events` 被调用 **56 次**，累计 33 ms，占整轮 111 ms 的 **29.7%**；这是 O(步数 × 日志长度)。ADR-0002 #32 已经记了「每回合全量重读」，但没量过代价，也没记 fold 这一层。
- **证据**：`measured`。基准（`/tmp` 脚本，`EventLog` 真实写盘）：

| 日志规模 | `read_events` | 备注 |
|---|---|---|
| 1 000 条 / 217 KiB | 5.3 ms | |
| 10 000 条 / 2.2 MiB | 59.0 ms | |
| 50 000 条 / 10.8 MiB | 385.2 ms | 长会话每步要付两次以上 |

| fold 相关（7 601 条 / 1.8 MiB） | 耗时 |
|---|---|
| `_fold_cache_key` 一次 | 10.7 ms |
| `fold` 命中缓存（含深拷贝） | ≈17.9 ms/次 |
| `fold` 未命中（真折叠） | 21.5 ms |

- **影响面**：会话越长越慢，且慢在**每步固定开销**上（与模型延迟无关，用户体感是「每轮开头卡一下」）。流式让日志变长更快（每个 chunk 一条记录，ADR-0058），这条会持续恶化。
- **建议方向**：三层——① 进程内保留「已解析记录 + 增量追加」的词法缓存，只在文件被外部改动时全量重读；② fold 缓存键换成「(last_seq, 条数)」这类 O(1) 判据；③ 命中时返回不可变视图或只深拷贝被修改的部分。
- **可逆性**：可逆（纯性能重构，判据用现有 1544 条 + 一条「同输入同输出」差分）。

#### K-08 每条事件一次 `open`/`close` —— P2 · 内核（性能）

- **位置**：`src/mini_harness/events/writer.py:91-92`
- **现象**：`append` 每次用 `with self.path.open("a")` 打开-写-关闭。实测 **166–214 µs/条**（100/1000/5000 条分别为 214/175/166 µs），5 000 条 chunk ≈ 0.83 s 纯记账。
- **证据**：`measured`（见上基准）。
- **影响面**：流式逐 token 落盘时，日志开销与模型吞吐相乘；同时没有 `fsync`（K-10）。
- **建议方向**：按 session 持有追加句柄 + 显式 `flush` 策略；「durable 到哪一步」的语义要写进 ADR 再改。
- **可逆性**：可逆。

#### K-09 崩溃写半行 → 整份日志不可读 → 会话从列表消失 —— P2 · 内核（恢复）

- **位置**：`src/mini_harness/events/reader.py:22-48`（任何坏行 → `LogReadFailure`）、`src/mini_harness/session/host.py:171-177`（索引跳过不可读日志）
- **现象**：进程被硬杀时最后一行可能是半条 JSON；之后 `read_events` 整份失败，启动索引跳过它，`GET /sessions` 里这个会话**不见了**，`POST /resume` 返回 404。`writer.append` 没有 `fsync`，因此崩溃窗口比「一行写一半」更大。
- **证据**：`inferred`（代码路径确定）；`docs/CURRENT.md`「host-stream-hardening」UAT 记过「坏行杀死会话」，说明**行为已知**，但「会话从索引里消失、无法恢复」这一后果没有被写成判据。
- **影响面**：唯一的 durable 真相在崩溃后可能整体不可用，而规格承诺的是「日志唯一真源」。
- **建议方向**：`read_events` 增「截断到最后一个完整行」的修复策略（把坏尾行移到 `<id>.jsonl.bad`），并给索引一条「可修复」状态；这改变 A 不变量（只追加）的解释，须 ADR。
- **可逆性**：可逆但涉及不变量解释，须人裁。

#### K-10 `append` 无 fsync、无跨进程锁，`seq` 只在进程内唯一 —— P3 · 内核（不变量 F）

- **位置**：`src/mini_harness/events/writer.py:78-101`（`self._next_seq` 进程内自增）；`:96-101`（观察者异常被静默 `continue`）
- **现象**：两个进程同时打开同一会话（例如 `minihns chat --resume` 与运行中的 `host`）会各自从文件尾部续号并并发追加，`seq` 可重复、行可交错；观察者（SSE 发布）塌了只会「那条不推送」，没有任何日志或计数。
- **证据**：`inferred`（代码可确定；未构造双进程竞争的实测）。
- **影响面**：`seq` 是客户端去重与 `Last-Event-ID` 的唯一游标，重复即「丢事件」；观察者静默失败让不变量 F（全程可观测）在显示层失守。
- **建议方向**：加文件锁或「单写者」断言（同机 flock 足够），观察者异常至少计数进 `error/internal`。
- **可逆性**：可逆。

#### K-11 会话句柄永不回收 —— P2 · 内核（资源）

- **位置**：`src/mini_harness/session/host.py:669`（唯一一次 `state.sessions[id] = handle`）；`src/mini_harness/cli/host.py` `_delete_session` 只 `close_session`，不 `pop`
- **现象**：`DELETE /sessions/{id}` 只写 `session/end` 并置 `ended`，句柄（provider、log、SSE 订阅集合、stream）留在字典里直到进程退出；`MAX_SESSIONS=4` 只数「未结束」，所以额度不会回收但内存会一直涨。
- **证据**：`measured`（全仓只有一处写入 `state.sessions`，无删除点）。
- **影响面**：长跑宿主的常驻内存随「新建/结束」次数单调增长；`GET /sessions` 的响应体也随之变大（壳每 5 s 轮询一次，S-06）。
- **建议方向**：加「结束 N 分钟后逐出 + 需要时从索引重装配」的句柄缓存（`resume_session` 已有跨重启重装配路径，可直接复用）。
- **可逆性**：可逆。

#### K-12 会话启动索引全量扫描、无缓存 —— P3 · 内核（性能）

- **位置**：`src/mini_harness/session/host.py:160-191`
- **现象**：`HostState.__init__` 读遍 `session_dir/*.jsonl` 并逐条 `model_validate`。实测 5 / 50 / 200 个会话（45 KiB / 458 KiB / 1.8 MiB）分别 **2.2 / 15.9 / 62.6 ms**，线性增长。
- **证据**：`measured`。
- **影响面**：启动时间随历史会话数线性增长；与 K-07 共用「全量解析」成本。
- **建议方向**：索引落盘（`index.jsonl` 只追加「会话收尾摘要」）或按 mtime 增量。
- **可逆性**：可逆。

### 2.4 内核：provider 与网络

#### K-13 重试没有退避、忽略 `Retry-After`、只重试一次 —— P2 · 内核

- **位置**：`src/mini_harness/provider/openai_compat.py:463-481`（非流式）、`:531-550`（流式）
- **现象**：429/5xx 立刻再发一次，没有等待；服务端的 `Retry-After` 被忽略；两次都失败即放弃。
- **证据**：`measured`（代码）；`inferred`（对 429 无效：限流窗口通常 > 一次 RTT）。
- **影响面**：限流场景下「重试」基本不提高成功率，反而多打一次配额；用户看到的是 `PROVIDER_HTTP_STATUS` 而不是「等 3 秒后重试成功」。
- **建议方向**：指数退避 + 抖动 + 尊重 `Retry-After`（有上界），并把等待时长写进 `model/retry` 事件；`roadmap.md` 的「不做 fallback/重试策略」指的是**多模型路由**，这里的单端点退避不与之冲突（须人确认口径）。
- **可逆性**：可逆。

#### K-14 每次模型调用新建 `httpx.AsyncClient` —— P2 · 内核（延迟）

- **位置**：`src/mini_harness/provider/openai_compat.py:445-447`
- **现象**：每个 step 都新建 client（含 TLS 握手），没有连接复用；注释说明是为了避开 `transport is closed`。
- **证据**：`measured`（代码）；`inferred`（每步多一次 TCP+TLS，局域网 1–5 ms、公网 30–150 ms 量级）。
- **影响面**：多步任务的 wall-clock 里多出「步数 × 握手」；对本地 mock 无感，对真实端点可感。
- **建议方向**：会话级 client 生命周期（由 `SessionEnv` 持有、结束/切模型时关闭），transport 与 client 同寿。
- **可逆性**：可逆。

#### K-15 `grep` / `glob` / `read` 在事件循环里做同步文件 I/O —— P2 · 内核（并发）

- **位置**：`src/mini_harness/tools/file_tools.py:209-267`（`rglob` + 逐文件 `read_text`，全程无 `await`）
- **现象**：一次 `grep` 扫 600 个文件 / 7.2 MB 用时 **107 ms**，这段时间事件循环完全被占住（函数体内没有任何挂起点），同进程的其它会话、SSE 心跳、取消都排队。
- **证据**：`measured`（耗时）；`inferred`（事件循环停顿时长 ≈ 该耗时，随文件树线性增长；百万文件级仓库会到分钟级）。
- **影响面**：宿主是多会话单事件循环；一条 `grep` 会让所有会话的 UI 同时卡住，取消请求也进不来。
- **建议方向**：把这三条工具的执行放进 `asyncio.to_thread`（或复用 `CommandRunner` 的收容），并给扫描加总量上限。
- **可逆性**：可逆。

### 2.5 内核：小缺陷与死代码

#### K-16 `dispatch.py` 里有一段重复的死分支 —— P3 · 内核

- **位置**：`src/mini_harness/tools/dispatch.py:244-249`
- **现象**：`if tool_name == "read": return result` 连写两遍（含注释），第二段永不执行。
- **证据**：`measured`（逐行读）。ruff 不报，因为它不是语法/风格问题。
- **影响面**：读代码的人会以为两段有差别；`read` 剪枝策略的唯一出处因此含糊。
- **建议方向**：删掉第二段（改动等价、1 行）。
- **可逆性**：完全可逆。

#### K-17 `exit_code = process.returncode or 0` 把 `None` 悄悄变成 0 —— P3 · 内核

- **位置**：`src/mini_harness/tools/command_runner.py:114`
- **现象**：`communicate()` 正常返回后 `returncode` 不会是 `None`，所以这是防御性写法；但它把「拿不到退出码」伪装成「成功 0」。
- **证据**：`inferred`（时序上不可达；属代码卫生）。
- **建议方向**：显式 `if process.returncode is None` 判成 `TOOL_IO_FAILED`，或断言。
- **可逆性**：可逆。

#### K-18 三个 HTTP 服务端并存，`serve` 已是孤岛 —— P2 · 跨层（架构）

- **位置**：`src/mini_harness/cli/serve.py`（aiohttp，单会话 `/events`）、`src/mini_harness/cli/host.py`（aiohttp，多会话）、`src/mini_harness/cli/web.py`（FastAPI 反代）
- **现象**：`minihns serve` / `host` / `web` 三个子命令、两套 Web 框架、三份 SSE 帧实现（`serve.py` 的 `sse_frame` 与 `host.py` 的 `_write_frame` 各一套）。壳只连 `web → host`，`serve` 只剩测试在用。
- **证据**：`measured`（`main.py` 的子命令表 + 两个模块的帧编码函数）。
- **影响面**：A-01 的 `aiohttp` 约束由 `serve` 单独撑着；每加一条流式语义（ADR-0058 之后）要在两处对齐；新人要理解三条入口。
- **建议方向**：先出「`serve` 去留」的 ADR（若壳已完全覆盖，归档 `serve` 可一并解掉 A-01 的依赖约束）；`host` 与 `web` 的边界保持现状（ADR-0059/0061 已定）。
- **可逆性**：删 `serve` 不可逆（对外命令面变化），须人裁。

### 2.6 外壳 UI

#### S-01 大历史无虚拟化、无 `memo`，每帧整表重算重渲染 —— P2 · 外壳（性能）

- **位置**：`shell/src/components/SessionCanvas.tsx:201-223`（全量 `map`）；`shell/src/core/reduce.ts:16`（每帧复制整个数组）；全仓 `grep -n "React.memo\|memo("` = **0 命中**
- **现象**：每收到一条 durable 帧就重建整个 records 数组并重渲染所有行；`MarkdownText` 的解析有 `useMemo`，但组件本身不 memo，父级重渲染会重建整棵子树。
- **证据**：`measured` + `inferred`：
  - `measured`：`transcript()` 一次 0.3/0.4/0.7 ms（20/100/400 行），每帧重算 ≈0.7 ms；`reduce` 全量 5201 帧 32.5 ms；`parseMarkdown` 流式重解析 203 次共 37.9 ms（8 KB 文本）。
  - `inferred`：React 渲染与 DOM 提交没有测（jsdom 不反映真实布局）；按 400 行、50 tok/s 估算，主线程压力主要来自「每帧一次全树 diff」，属可感但不致命。
- **影响面**：长会话（>200 轮）滚动与流式输出会有掉帧风险；与 K-07 一起构成「越大越慢」的两端。
- **建议方向**：先量真实浏览器 profile（Playwright trace / performance.mark），确认瓶颈在 render 还是 commit；再决定 memo（行级）→ 虚拟化（turn 级）→ 增量投影（只重算尾部）的次序。
- **可逆性**：可逆。

#### S-02 `role="tablist"` 的子元素不是 `tab` —— P3 · 外壳（可访问性）

- **位置**：`shell/src/components/SessionCanvas.tsx:261-295`
- **现象**：容器声明 `role="tablist"`，三个子元素是普通 `<button>`，没有 `role="tab"` / `aria-selected` / `aria-controls` / 键盘方向键。
- **证据**：`measured`（读代码）。
- **影响面**：屏幕阅读器会把这段读成「一个空的标签列表」；键盘用户拿不到「当前是哪个视图」的状态。
- **建议方向**：要么补齐 tab 语义（role/aria-selected/roving tabindex），要么去掉 `role="tablist"` 当成普通按钮组（后者更省，且与现有 E2E 选择器兼容）。
- **可逆性**：可逆。

#### S-03 审批条出现时没有播报 —— P2 · 外壳（可访问性）

- **位置**：`shell/src/components/Composer.tsx:318-341`
- **现象**：`approval-bar` / `question-bar` 是纯 `<div>`，没有 `role="alert"` 或 `aria-live`；只有 `ref` 聚焦（`barRef`）而没有语义播报。计时器每秒变化也不在 live region 里（这点是对的）。
- **证据**：`measured`（读代码 + `grep aria-` 的命中分布：Composer 只有 6 处，均不在审批条上）。
- **影响面**：审批是安全关键交互；屏幕阅读器用户可能完全不知道有事在等他，只能靠 300 s 超时塌成 `UNAVAILABLE`。
- **建议方向**：审批条容器加 `role="alert"`（或 `aria-live="assertive"` + 一次性文案），并把「批准/拒绝」的快捷键写进 `aria-keyshortcuts`。
- **可逆性**：可逆。

#### S-04 令牌长期驻留 `localStorage`，无过期与轮换 —— P3 · 外壳（已知妥协）

- **位置**：`shell/src/runtime/http.ts:33-43`
- **现象**：`minihns.web.token` 永久留在 `localStorage`，浏览器任何 XSS 都能读走；没有「重新登录/轮换令牌」的 UI。
- **证据**：`measured`（代码）；`docs/CURRENT.md`「不抄清单」已把「令牌不进渲染层」标为桌面壳方案、纯浏览器壳下是已知妥协。
- **影响面**：单机 loopback + 人工值守下可接受；远程（0.0.0.0）形态下风险上升。
- **建议方向**：短期加「退出即清除 + 会话级过期提示」；远程形态再评估 ticket（CURRENT B 账已记「一次性 ticket」）。
- **可逆性**：可逆。

#### S-05 列表 5 s 定轮询，与「会话不回收」叠加 —— P3 · 外壳

- **位置**：`shell/src/runtime/controller.ts:389-393`（`watchSessions`）；`shell/src/stores/app.ts` 的 `loadSessions`
- **现象**：页面可见时每 5 s 拉一次 `GET /sessions`，响应包含索引 + 全部活句柄；K-11 让这个响应只增不减。
- **证据**：`measured`（代码）。
- **影响面**：长跑宿主上列表轮询的带宽与 JSON 解析成本单调增长；掉电式「空闲时不轮询」没有。
- **建议方向**：改用 `since=` 增量或 SSE 推送（host 已有事件面），或按「有活会话才高频」自适应。
- **可逆性**：可逆。

#### S-06 流式失败只有「连接中断」一种可见表达 —— P3 · 外壳

- **位置**：`shell/src/runtime/controller.ts:349-386`（无上限重连）、`shell/src/stores/app.ts:308-311`（非 401 的错误被吞）
- **现象**：`connectLiveSession` 无限退避重连；`startStream` 里 `loadSnapshot` 与 `connectLiveSession` 的非 `UnauthorizedError` 异常只 `return`，不落任何用户可见文案。
- **证据**：`inferred`（代码可确定；是否有文案取决于 `connection` 状态渲染，`SessionCanvas.tsx:239-253` 只覆盖 `reconnecting` / `ended`）。
- **影响面**：端点长期 500/404 时，用户看到的是永久「正在恢复…」，没有「放弃并重试」的出口。
- **建议方向**：加「连续 N 次失败 → 展示错误摘要 + 手动重试按钮」的状态。
- **可逆性**：可逆。

#### S-07 `aria-live` 只在相位文案上，正文流式不播报（核对结论：**不是缺陷**）

- **位置**：`shell/src/components/TurnGroup.tsx:86`、`shell/src/components/ReasoningRow.tsx:59`
- **核对**：两处 `aria-live="polite"` 都包在「相位词 / 正在思考」这类低频文案上；正文与思考正文不在 live region 内，不会逐 token 播报。
- **结论**：写法正确，此处**不构成问题**，列出来是为了避免下一轮审查重复怀疑。
- **证据**：`measured`（读代码）。

---

## 3. 重点方向的横向结论

| 方向 | 结论 | 关联条目 |
|---|---|---|
| 会话与事件模型一致性 | 词表/折叠/投影一致（`fold` 与 `reduce` 有差分判据）；风险集中在「坏尾行」与「seq 跨进程唯一性」 | K-09、K-10、A-02 |
| 工具执行边界与沙箱 | 写面有两条轴 + 可选 OS 层；**读面无约束**；`bash` 不受边界轴；三平台语义不一致；`glob` 有一个可打死会话的入参 | K-01、K-02、K-03、K-06 |
| 错误处理与用户可见文案 | 内核把失败统一成结果词（好）；CLI/HTTP 文案以中文短语为主，未发现密钥值进入文案或响应；问题在「异常逃逸」而非「文案泄漏」 | K-01、K-15、K-17 |
| provider / token 存储边界 | 密钥只从环境变量读、只进 `Authorization` 头，日志记变量名不记值（好）；问题在重试质量与连接复用 | K-13、K-14 |
| 并发与取消 | 取消是轮级协作事件、审批 future 会塌成 `UNAVAILABLE`（与 ADR-0007/0011 一致）；弱点在「同步 I/O 阻塞事件循环」 | K-15 |
| 恢复与重放 | `resume` 两段式（同进程置回 idle / 跨重启重装配）设计清楚；风险是坏日志与半行 | K-09、K-11 |
| 性能热点 | 三处有量级：每步全量重读 + fold 指纹（K-07）、逐条 open/close（K-08）、启动索引扫描（K-12）；壳侧尚未量到致命项（S-01） | K-07、K-08、K-12、S-01 |
| UI 状态机与可访问性 | 状态机分层清楚（`core/reduce` 单入口、`resume` 有 per-session 去重）；可访问性缺口集中在 tablist 语义与审批条播报 | S-02、S-03、S-05、S-06 |

---

## 4. 未验证项与本次审查的边界

1. **Playwright 的 48 条 E2E 一条都没跑**（A-03）。所有依赖「真实浏览器行为」的结论（S-01 的实际帧率、布局与视觉）本轮**没有实测**，都标了 `inferred`。
2. **Windows / macOS 分支全部未实测**：本机是 Linux，`process_containment` 的 taskkill/job object 与 Seatbelt 路径只有代码阅读（`pragma: no cover` 也说明它们在 Linux 门禁上不可达）。
3. **真实端点未接**：本轮不接 provider，不产生 token 花费；`PROVIDER_*` 相关结论只来自代码与既有 ADR。
4. **未做变异测试与 UAT**：本轮是审查，不是 change 收尾，两项按流程属于 change 的归档门槛，未执行。
5. **多进程竞争（K-10）未构造实测**：只读代码推断；要证实需要双进程同时 append 的复现脚本。
6. **性能基准是「本机 + 合成数据」**：绝对值只在同机可比，趋势（线性/二次）可迁移。

---

## 5. 需要人裁的点（先审这些，再进路线）

| # | 待裁事项 | 默认建议 | 影响 |
|---|---|---|---|
| R1 | 修 A-01 的路径：**收紧 `requires-python` 上界** vs **移除 `aiohttp` 依赖（连带 `serve` 去留）** | 先收紧上界（最小改动、当天可跑通门禁）；`serve` 去留另立 ADR | 决定壳门禁与 E2E 能否恢复 |
| R2 | K-03 读面是否需要工作区白名单（远程形态） | 默认全开 + 远程模式默认收紧 | 安全边界，属 L3 |
| R3 | K-02 是否把 `os_write_deny` 默认改开 | 暂不改默认，壳侧加提示 | 语义变更，需 ADR |
| R4 | K-09 半行修复是否放宽「只追加」不变量的解释 | 允许「尾部坏行截断到 `.bad`」 | 不变量 A 的解释 |
| R5 | A-06 是否允许引入 `pytest-xdist` | 允许（仅开发依赖） | 门禁耗时 |
| R6 | K-13 单端点退避是否算「重试策略」（`AGENTS.md` 明写不做） | 认定为「传输层退避」，与多模型 fallback 不同 | 口径 |

---

## 6. 附：本轮跑过的命令与关键输出

```bash
# 环境
uv sync --frozen                      # OK
cd shell && npm ci                    # OK（246 包）

# 内核门禁
uv run --frozen ruff format --diff src tests     # 163 files already formatted
uv run --frozen ruff check src tests             # All checks passed!
uv run --frozen mypy --strict src                # Success: no issues found in 60 source files
uv lock --check                                  # × aiohttp>=3.14.5 cannot be used（见 A-01）

# 壳门禁
cd shell && npx tsc --noEmit          # 退出码 0
npx vitest run                        # 535 passed / 1 failed（kernel-diff，见 A-02）
npm run build                         # 1.63 s；JS 325.96 kB（gzip 100.50 kB）
bash scripts/shell-gates.sh           # 边界扫描通过；整体退出码 1（vitest）
npx playwright test e2e/sessions.spec.ts   # webServer 起不来（见 A-03）
```

基准脚本都在仓库外（`/tmp`），入参为本仓真实模块：
`append/read/fold` 基准、`_scan_session_index` 基准、`glob/grep/read` 探针、`read_events` 每步调用计数（用 `tests/tool_harness.py` 的 `run_session_fixture`）、壳 `reduce/transcript/parseMarkdown` 基准（`vite-node`）。

---

## 补记（已填）

- **pytest 4 分片并行 + coverage combine 的最终数字**：`1514 passed / 29 skipped / 1 failed`（1544 总），墙钟约 4 分钟（各片 124–255 s）；`coverage combine` 合并 375 份数据文件，`TOTAL 8241 476 94.22%`，`--fail-under=94` 退出码 0。唯一失败是 A-07。
- **口径说明**：分片是「按文件按用例数均分 4 组」，每片独立 `coverage run`（`parallel = true` 已开），最后 `combine`；因此覆盖率与单进程全量等价。分片并行**不代表**项目已支持并行测试（有共享状态的用例未验证），只用于本轮取数。
- **与 CI 的差异**：CI 仍单进程跑（`gates.yml`），因此 CI 的真实墙钟未被本轮测量覆盖。
