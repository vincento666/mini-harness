# e1-real-benchmark-subsets — 独立 UAT 判决

- **日期**：2026-12-03
- **执行与判决**：独立执行代理（非实现者；未修改 `scripts/eval/` 下任何实现代码、测试或产物）
- **仓库 / 分支**：`/Users/vincento/work/develop/mini-harness` · `change/e1-real-benchmark-subsets`
- **被测提交**：`16dc3cf`（`fix(eval): GAIA 预算提到 24 步，解决文件解析题被截断 (3.2)`）
- **判据来源**：`docs/verification/e1-real-benchmark-subsets-uat.md`
- **证据根目录**：本次实测产物在 `.tmp/uat-cache/`、`.tmp/uat-validate*/`、`.tmp/uat-null*/`、`.tmp/uat-tau/`（未入库）；真跑产物在 `docs/verification/eval/2026-12-02/tau-bench-retail-n3/`、`docs/verification/eval/2026-12-03/gaia-validation-n3/`
- **原则**：判据以本次实际命令与读数为主，不引用实现者说法；实现缺陷只记录、不改代码。

## 判决总表

| 场次 | 内容 | 判定 | 关键读数 |
|---|---|---|---|
| 1 | 空缓存按 manifest 生成 GAIA 子集 | **PASS**（含 finding F1 观察） | 6 个任务目录；5 个附件 sha256 全部 OK；validate 6/6 pass，oracle absent 跳过 |
| 2 | GAIA 子集 `--mode null` | **PASS**（含 finding F1 观察） | 6 个 `report.json` success 全 false；input/output/cache token 全 0；steps 0 |
| 3 | τ-bench 终端态判据 | **PASS** | expected 库 exit 0；改一处 exit 1；初始库 exit 1；check 只读 `expected.json` 与 `db.json` |
| 4 | 两类各 3 trial 真跑结果 | **PASS** | τ 6 题全 3/3、pass^3=1.0；GAIA 4 题 3/3、`9b54f9d9` 1/3、`9e1fc53b` 0/3；budget.max_steps 与 run_args 全一致 |
| 5 | 断网跑 fixture | **PASS** | `1 passed`；check 模板仅 import 标准库 |

**总体判决：PASS，无 FAIL。** 5 个场次的判据全部成立；另发现一处不影响本场判据的潜在实现缺陷（F1，见文末），只报告不修复。

---

## 场次 1：空缓存按 manifest 生成 GAIA 子集

**命令**（仓库根；`hf.env` 只被 source，未打印任何 token）

```bash
set -a; . ~/.config/minihns/hf.env; set +a
uv run python scripts/eval/external/fetch_gaia.py --cache-root .tmp/uat-cache
# -> generated 6 tasks in .tmp/uat-cache/generated/gaia-validation  (exit 0)

uv run python scripts/eval/run.py --validate-tasks \
  --tasks-root .tmp/uat-cache/generated/gaia-validation --out .tmp/uat-validate
```

**读数**

- 生成目录数：`6`
  - `076c8171-…`、`389793a7-…`、`7cc4acfa-…`、`9b54f9d9-…`、`9e1fc53b-…`、`f918266a-…`
- manifest `rows=165`、`files=5`、`tasks=6`。
- 5 个附件逐文件重算 sha256 与 `scripts/eval/external/manifests/gaia.json` 全部 `OK`：
  - `.py 2f0d982c…79d9`、`.txt 2a8db9cf…1586`、`.xlsx 196b64ea…12b7`、`.xlsx bf519b6a…764c`、`.zip 63e5b88f…f3f8`
- `validation.json`（`commit=16dc3cf`）：6 个任务全部 `verdict=pass`，`oracle_exit=None`（oracle absent 被跳过），`null_exit=2`、`reason=None`。
- 生成的 GAIA `meta.json`：`run_args=["--max-steps=24"]`、`oracle="absent"`。

**判据核对**

- 6 个任务目录：成立。
- manifest 逐文件 sha256 与缓存一致：成立（5/5 OK）。
- 6 个 pass、oracle absent 跳过、null 全失败：成立。
- 附注：以相对 `--tasks-root` 运行时 `null_exit=2` 是“读不到 `expected.json`”造成的；改用绝对路径复跑 `null_exit=1`（“missing answer.txt”），两类都判失败。原因与影响见 finding F1，不改变本场判据。

**判定：PASS。**

---

## 场次 2：GAIA 子集 `--mode null`

**命令**

```bash
uv run python scripts/eval/run.py --task all --mode null \
  --tasks-root .tmp/uat-cache/generated/gaia-validation --out .tmp/uat-null
```

**读数**（6 个 `report.json`）

| 任务 | success | input_tokens | output_tokens | cache_read/write | steps | provider |
|---|---|---|---|---|---|---|
| 076c8171-9b3b-49b9-a477-244d2a532826 | false | 0 | 0 | 0/0 | 0 | null |
| 389793a7-ca17-4e82-81cb-2b3a2391b4b9 | false | 0 | 0 | 0/0 | 0 | null |
| 7cc4acfa-63fd-4acc-a1a1-e8e529e0a97f | false | 0 | 0 | 0/0 | 0 | null |
| 9b54f9d9-35ee-4a14-b62f-d130ea00317f | false | 0 | 0 | 0/0 | 0 | null |
| 9e1fc53b-46ff-49a1-9d05-9e6faac34cc5 | false | 0 | 0 | 0/0 | 0 | null |
| f918266a-b3e0-4914-865d-4faa564f1aef | false | 0 | 0 | 0/0 | 0 | null |

- `budget` 四项在 null 模式均为 `None`（与实现中 null 模式返回空预算一致）。
- 用绝对 `--tasks-root` 复跑（`.tmp/uat-null-abs/`）读数相同：6 个 success 全 false、token 全 0。说明“全不过 + 零 token”不是路径问题造成的偶然结果。

**判据核对**

- 6 个 success 全为 false：成立。
- 没有任何模型 token（input/output 为 0，cache 也为 0）：成立。
- null 是否真的没调模型：`steps=0`、`tool_calls=0`、`provider=null`、`agent_ms=0.0`，成立。

**判定：PASS。**

---

## 场次 3：τ-bench 终端态判据

**命令**（任务目录 `$HOME/.mini-harness/eval-cache/generated/tau-bench-retail/tau-retail-073`；工作区复制到 `.tmp/uat-tau/ws`）

```bash
cp -R "$TASK/workspace" .tmp/uat-tau/ws
cp "$TASK/expected_db.json" .tmp/uat-tau/ws/db.json
EVAL_TASK_DIR="$TASK" EVAL_WORKSPACE="$(pwd)/.tmp/uat-tau/ws" \
  uv run python "$TASK/check.py"                       # case A

# case B：把 orders 中 #W1006327 的 status 改为 delivered
EVAL_TASK_DIR="$TASK" EVAL_WORKSPACE="$(pwd)/.tmp/uat-tau/ws" \
  uv run python "$TASK/check.py"

# case C：未改动的初始 workspace
cp -R "$TASK/workspace" .tmp/uat-tau/ws-initial
EVAL_TASK_DIR="$TASK" EVAL_WORKSPACE="$(pwd)/.tmp/uat-tau/ws-initial" \
  uv run python "$TASK/check.py"
```

**读数**

| 情形 | 退出码 | 输出 |
|---|---|---|
| A：`db.json` = `expected_db.json` | **0** | 无 |
| B：改一处 orders 键（`#W1006327` status → `delivered`） | **1** | `db state mismatch: 72802d8b…9436 != 93a1a42a…875c` |
| C：初始 workspace（未执行任何动作） | **1** | `db state mismatch: 5a4b2cb5…49b5 != 93a1a42a…875c` |

- `task/check.py` 与 `scripts/eval/external/templates/tau_check.py` 完全一致（diff 无输出）。
- check 的输入只有两处：`task_dir/expected.json` 的 `db_sha256`、`workspace/db.json`；不读 `answer.txt`、transcript、`EVAL_SESSION_LOG` 或任何模型自述文本。
- 校验对象是 `to_hashable` → `consistent_hash` 的官方口径整库哈希，改任意一库值都会改变哈希。

**判据核对**

- expected → exit 0：成立。
- 改一处 → exit 1：成立。
- 初始 workspace → exit 1：成立。
- 不信模型自述：成立（check 无任何自述文本输入）。

**判定：PASS。**

---

## 场次 4：两类各 3 trial 真跑结果

**证据**

- τ：`docs/verification/eval/2026-12-02/tau-bench-retail-n3/*/summary.json`（每题 `run-1..3/report.json`）
- GAIA：`docs/verification/eval/2026-12-03/gaia-validation-n3/*/summary.json`（每题 `run-1..3/report.json`）

**读数：τ-bench-retail（6 题 × 3 trial）**

| 任务 | runs | successes | success_rate | pass^3 | pass@3 | mode |
|---|---|---|---|---|---|---|
| tau-retail-017 | 3 | 3 | 1.0 | 1.0 | 1.0 | real |
| tau-retail-061 | 3 | 3 | 1.0 | 1.0 | 1.0 | real |
| tau-retail-073 | 3 | 3 | 1.0 | 1.0 | 1.0 | real |
| tau-retail-075 | 3 | 3 | 1.0 | 1.0 | 1.0 | real |
| tau-retail-086 | 3 | 3 | 1.0 | 1.0 | 1.0 | real |
| tau-retail-088 | 3 | 3 | 1.0 | 1.0 | 1.0 | real |

**读数：GAIA validation（6 题 × 3 trial）**

| 任务 | successes | success_rate | pass^3 | pass@3 | 与预期一致 |
|---|---|---|---|---|---|
| 076c8171-9b3b-49b9-a477-244d2a532826 | 3/3 | 1.0 | 1.0 | 1.0 | 是（3/3） |
| 389793a7-ca17-4e82-81cb-2b3a2391b4b9 | 3/3 | 1.0 | 1.0 | 1.0 | 是（3/3） |
| 7cc4acfa-63fd-4acc-a1a1-e8e529e0a97f | 3/3 | 1.0 | 1.0 | 1.0 | 是（3/3） |
| 9b54f9d9-35ee-4a14-b62f-d130ea00317f | 1/3 | 0.333 | 0.0 | 1.0 | 是（1/3） |
| 9e1fc53b-46ff-49a1-9d05-9e6faac34cc5 | 0/3 | 0.0 | 0.0 | 0.0 | 是（0/3） |
| f918266a-b3e0-4914-865d-4faa564f1aef | 3/3 | 1.0 | 1.0 | 1.0 | 是（3/3） |

**预算一致性**（36 份 `report.json` 逐一核对 `budget.max_steps` 与 `config.run_args`）

- τ 18/18：`budget.max_steps=16`，`config.run_args` 含 `--max-steps=16`，`mode=real`。
- GAIA 18/18：`budget.max_steps=24`，`config.run_args` 含 `--max-steps=24`，`mode=real`。
- 违规数：0。

**判据核对**

- τ 6 题全 3/3、pass^k=1.0：成立。
- GAIA 4 题 3/3、`9b54f9d9` 1/3、`9e1fc53b` 0/3：成立。
- budget.max_steps 与 config.run_args 一致（τ=16、GAIA=24）：成立。
- 是否还会看单次分数：summary 均同时给出 `success_rate`、`success_ci`、`pass@k`、`pass^k` 与 power 提示，未被单次 `report.json` 替代。

**判定：PASS。**

---

## 场次 5：断网跑 fixture

**命令**

```bash
uv run pytest scripts/eval/tests/test_external.py::test_gaia_check_offline -q
```

**读数**

- `1 passed in 0.05s`，退出码 0。
- 该测试把 `socket.socket` / `socket.create_connection` 替成抛 `AssertionError`，check 仍返回 0，说明判分路径不触网。
- check 模板 import 静态核对：
  - `gaia_check.py`：`json / os / re / string / sys / warnings / pathlib`（全标准库）
  - `tau_check.py`：`hashlib / json / os / sys / pathlib / typing`（全标准库）
- 缓存自足：场次 1 的生成只从已下载并校验哈希的缓存读取附件；场次 3 的 tau check 只读本地 `expected.json` 与 `db.json`。

**判定：PASS。**

---

## Findings（只报告，未改代码）

### F1（中）：相对 `--tasks-root` 会让 check 读不到 `expected.json`

- **现象**：`run_check()` / `run_task()` 以临时 workspace 为 `cwd` 启动 `check.py`，但 `EVAL_TASK_DIR` 直接透传 `discover_tasks()` 返回的路径。若调用方用相对 `--tasks-root`（本手册场次 1/2 的命令就是这样），check 在临时目录下解析相对路径失败。
- **实测**：场次 1 用相对 root 时 6 个 GAIA 任务 `null_exit=2`（`cannot read expected.json`）；用绝对 root 复跑为 `null_exit=1`（`missing answer.txt`）。场次 2 两种 root 下 success/token 读数相同，均正确判失败。
- **影响**：真实 / mock 模式若同样用相对 `--tasks-root`，check 会因读不到 `expected.json` 而把任务判失败；本次真实产物（场次 4）显然使用了可解析的绝对路径，故未受影响。
- **建议**：在 `run_task` / `run_check` 设置 `EVAL_TASK_DIR` 前对 `task_dir` 调 `resolve()`；或 `discover_tasks` 返回绝对路径。本代理不修改实现，留人裁决。

### 观察（不构成缺陷）

- 场次 1 的 `validate_tasks` 只对 oracle absent 的 GAIA 生效；tau 子集未在本场次做 oracle 验证（场次 3 已用 gold DB 与初始库手工覆盖）。
- `.tmp/*` 为临时证据，未入库；需要长期留存的读数已写入本文件与 UAT 观察表。

---

## 结论

- 5 个场次全部 **PASS**，**无 FAIL**。
- 场次 4 的真实产物与 UAT 预期逐项吻合（τ 6/6 全 3/3；GAIA 4 题 3/3、`9b54f9d9` 1/3、`9e1fc53b` 0/3；预算 16/24 一致）。
- 发现 F1 一处潜在缺陷，不影响本手册 5 个场次的判据，交由人决定是否跟进；本代理未修改任何实现代码。

---

## 后续（实现者补充，不改本判决）

- F1 已修复：`scripts/eval/run.py::main` 在解析参数后对 `--tasks-root` 做 `expanduser().resolve()`，相对路径与绝对路径行为一致。
- 新增判据：`scripts/eval/tests/test_external.py::test_runner_tasks_root` 现在用相对 `--tasks-root` 再跑一次并断言退出 0；`uv run pytest scripts/eval/tests -q` 为 **106 passed**。
- 本判决 5/5 PASS 结论不变。
