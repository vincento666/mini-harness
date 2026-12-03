# e1-real-benchmark-subsets 验证契约

**状态**：2026-12-02 实现前冻结。**判据分层**：本 change 不进四道门禁（ADR-0034），验收按「`scripts/eval/tests/` 契约测试 + 真实端点 + 独立代理 UAT」三半。

## 1. 缓存与 manifest

- 缓存根：`$MINIHNS_HOME/eval-cache/`（未设时 `~/.mini-harness/eval-cache/`）；原始数据在 `sources/`，生成的任务在 `generated/`。
- 仓库只提交 `scripts/eval/external/manifests/*.json`：来源 URL、revision / commit、split、许可证、逐文件 sha256、选题 id 与期望产物哈希。**不提交题目、答案、附件内容。**
- 生成前逐文件校验 sha256；不符即退出非 0，且不写半成品任务目录。
- `.gitignore` 增加 `eval-cache/`，防止缓存误入库。

## 2. τ-bench（retail，单轮）

- 来源固定 commit `59a200c6d575d595120f1cb70fea53cef0632f6b`，split `test`。
- 选题（6）：`17, 61, 73, 75, 86, 88`，覆盖 `modify_pending_order_address` / `modify_pending_order_items` / `return_delivered_order_items` / `exchange_delivered_order_items` / `cancel_pending_order` / `modify_user_address`；全部 `outputs == []`。
- 生成任务目录含：`prompt.md`（官方 `instruction` 原文）、`workspace/{policy.md,db.json,request.md,db.py,tau_bench/…}`、`check.py`、`meta.json`、`expected.json`（`{"db_sha256": …}`）。
- 统一预算：生成的 `meta.json` 固定 `run_args: ["--max-steps=16"]`（默认 8 步会让需要两处变更的题在行动中途被截断，属于预算不足而不是模型失败）；实际值进 `report.budget.max_steps`。
- `db.py` 是官方工具类的本地 CLI：`python db.py <tool_name> '<json args>'`，加载 `db.json`、调用**官方同版** `invoke(data, **kwargs)`、写回并打印工具观察；工具实现逐文件 vendored 到 workspace 的 `tau_bench/` 下（保留原 import 路径），不在仓库提交。
- `check.py`：以官方 `to_hashable` + `consistent_hash`（sha256(str(...))）计算最终 `db.json` 的哈希，与 `expected.json` 精确相等才退出 0；不读模型自述，不判 `outputs`。
- 空动作（`--mode null`）下初始 DB 哈希必不等于期望哈希。

## 3. GAIA（validation，本地可解）

- 来源：HF `gaia-benchmark/GAIA` revision `682dd723…`，split `validation`，经 datasets-server 读取行；附件从同一 revision 下载。
- 选题（6）：L1 `f918266a-b3e0-4914-865d-4faa564f1aef`、`389793a7-ca17-4e82-81cb-2b3a2391b4b9`；L2 `7cc4acfa-63fd-4acc-a1a1-e8e529e0a97f`、`076c8171-9b3b-49b9-a477-244d2a532826`；L3 `9b54f9d9-35ee-4a14-b62f-d130ea00317f`、`9e1fc53b-46ff-49a1-9d05-9e6faac34cc5`。
- 生成任务目录含：`prompt.md`（官方 `Question` 原文 + 「把最终答案写到 `answer.txt`」）、`workspace/`（本题附件）、`check.py`、`meta.json`（`oracle: "absent"` 与原因）、`expected.json`（`{"answer": 官方 Final answer}`，位于任务目录、不在 workspace）。
- 统一预算：生成的 `meta.json` 固定 `run_args: ["--max-steps=24"]`（zip/Excel/XML 题在 16 步会中途被截断；τ-bench 用 16 步已足够，两套任务的实际预算各自记录在 `report.budget.max_steps`）。
- `check.py`：读 `workspace/answer.txt`，按官方 `scorer.py` 的 `question_scorer` 语义判定（数字用 `normalize_number_str`；含 `,`/`;` 视为列表逐项比较；否则 `normalize_str` 去空白、去标点、小写）；缺失或不等即退出 1。
- `oracle: absent` 的题跳过 `oracle/solve.py`，但 `--mode null` 必须失败（无 `answer.txt`）。

## 4. runner 支持

- `run.py` 新增 `--tasks-root`（默认 `scripts/eval/tasks`），用于指向生成目录；`--task all` / 单任务 / `--validate-tasks` 均走该根。
- `validate_task`：`meta.json` 的 `oracle` 为 `"absent"` 时跳过 oracle 执行，只做 null 基线；null 仍须非 0，否则判 fail 并记录 `oracle_reason`。
- 汇总沿用现有 `--repeat`：`summary.json` 的 `success_rate` / `pass_at_k` / `pass_hat_k` / 步数 / 成本分布即 n≥3 口径。

## 5. 必须成立的验收判据

1. 空缓存按 manifest 拉取 → 生成 12 个任务目录；逐文件哈希与 manifest 一致。
2. 篡改任一源文件 / 附件 → 校验失败退出非 0，不生成任务。
3. τ-bench：用官方 gold 动作改 `db.json` → check 退出 0；改错一项 → 退出 1；不调用官方用户模拟器。
4. GAIA：`answer.txt` 写官方答案（含数字 / 列表 / 大小写与标点差异）→ 退出 0；写错 → 退出 1；无文件 → 退出 1。
5. `--mode null` 对 12 个生成任务全部失败；`--validate-tasks` 对 `oracle: absent` 题不报 missing oracle。
6. 离线测试不触网：check 与哈希逻辑只用标准库，测试在禁用 socket 时仍通过。
7. 真实端点：GAIA / τ-bench 各 ≥3 trial，报告含 `success_rate` / `pass_at_k` / 步数 / 成本。

## 6. 变异（收尾）

- 哈希比较改成「只要 JSON 相等」以外的弱判据、GAIA 归一化跳过小写、列表长度不校验、manifest 校验跳过一项、`oracle: absent` 仍要求 `solve.py`、`--tasks-root` 忽略参数——每个至少被一条测试杀死。

## 7. 不验证什么

- 不做 GAIA 联网题、不做 τ-bench 多轮用户模拟器与完整 API 环境、不做官方全量。
- 不与公开榜单比较，不宣称 held-out 泛化。
- 不在 CI 下载数据或跑真实端点。
