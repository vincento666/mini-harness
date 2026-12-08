# e1-repeat-statistics — 独立 UAT 判决

- **日期**：2026-12-02（初次）；2026-12-02 复验
- **执行与判决**：独立执行代理（非实现者；未修改 `scripts/eval/run.py`、`scripts/eval/tests/`、README 或任何实现代码）
- **仓库 / 分支**：`/Users/vincento/work/develop/mini-harness` · `change/e1-repeat-statistics`
- **被测提交**：初次 `47b47a4`；复验 **`b3616a3`**（`fix(e1): compare 标注检验力不足与差值零宽语义`，呈现层修复）
- **判据来源**：`docs/verification/e1-repeat-statistics-contract.md` + `docs/verification/e1-repeat-statistics-uat.md`
- **证据根目录**：`docs/verification/e1-repeat-statistics-uat-evidence/`（清单见其 `README.md`）
- **已知变异证据不作为本判决证据**；本判决只引用本次实际跑出的产物。

## 判决总表（复验 b3616a3）

| 场次 | 内容 | 判定 | 与初次（47b47a4）相比 | 证据 |
|---|---|---|---|---|
| 1 | 同配置各 3 trial 后 compare | **PASS** | 仍 PASS | `scene1/` |
| 2 | 注入 10 pp 差异 fixture（n=400） | **PASS** | 仍 PASS | `scene2/` |
| 3 | 缺 CI 的旧 summary 被拒绝 | **PASS** | 仍 PASS（exit 2 复核） | `scene3/`、`scene3/recheck-b3616a3/` |
| 4 | 人读 summary / compare 产物 | **PASS WITH FINDINGS**（F1 降级残留） | 仍为 PWF；F2–F4 消除、F1 降级 | `scene1/`、`scene2/` 的 `*.md`、`scene4/reading-notes.md` |

**总体**：复验场 1/2/3 全部 PASS，场 4 仍为 **PASS WITH FINDINGS**，**无 FAIL**。初次四条 findings 中 F2–F4 已消除，F1 降级（自然场次冲突消失；探针显示 underpowered 时 attribution 仍给 winner）。

---

## 场次 1：同配置各 3 trial 后 compare（复验）

**命令**（完整见 `scene1/command.txt`）

```bash
uv run python scripts/eval/run.py --task fix-tests --mode mock --repeat 3 --config-label A --out .../scene1/a
uv run python scripts/eval/run.py --task fix-tests --mode mock --repeat 3 --config-label B --out .../scene1/b
uv run python scripts/eval/run.py --compare .../scene1/a/summary.json .../scene1/b/summary.json --out .../scene1/compare
```

**读数（b3616a3）**

| 项 | A | B |
|---|---|---|
| 退出码 | 0（`a.exit.txt`） | 0（`b.exit.txt`） |
| `runs` / `successes` / `success_rate` | 3 / 3 / 1.0 | 3 / 3 / 1.0 |
| `success_ci` | `0.4385 .. 1.0`，`method = wilson` | `0.4385 .. 1.0`，`method = wilson` |
| `pass_at_k`（k=3） | 1.0 | 1.0 |
| `pass_hat_k`（k=3，1 组） | 1.0 | 1.0 |
| `power.delta_pp` / `power.runs_per_side` | 10 / 193 | 10 / 193 |

compare 退出码 0；`samples_per_side = 3`；新增 `power`（`runs_per_side = 193`）与 `underpowered = true`。`attribution.stabler = {a:1.0, b:1.0, delta:0.0, ci_low:0.0, ci_high:0.0, winner:"insufficient"}`；`faster`、`cheaper` 同为 `insufficient`。Metrics 表所有行标 `否`（`wall_clock` CI `-0.001 .. 0.011` 含 0），头部有 power 行，note 说明零宽差值不代表个体无不确定性。

**判据核对**

- exit 0：成立。
- `ci_low <= 0 <= ci_high`：`0.0 <= 0 <= 0.0`，成立。
- winner 为 `insufficient`：成立。
- `success_ci.method` 在 n=3 为 `wilson`：成立。
- `pass@3` / `pass^3` / `power.runs_per_side` 可读：成立，且 summary.md 新增 pass 口径说明。

**判定：PASS。**

---

## 场次 2：注入 10 pp 差异 fixture（复验）

**构造**：一次性脚本 `/tmp/uat_scene2_fixture.py`（不入库；内容嵌入 `scene2/command.txt`），用 `importlib` 载入 `scripts/eval/run.py` 的 `write_summary`，构造两组各 400 份 report（`task=fix-tests`、`split=held-in`、`mode=mock`、`digest="d"*64`、`commit=abc1234`），A 随机 160 个 success、B 随机 200 个 success，分别写入 `scene2/a`、`scene2/b`，再用 CLI compare。

**读数（b3616a3）**

| 项 | A | B |
|---|---|---|
| attempts | 400 | 400 |
| successes / rate | 160 / 0.4 | 200 / 0.5 |
| `success_ci` | `0.3525 .. 0.45`（bootstrap） | `0.4525 .. 0.5475`（bootstrap） |
| `pass@3` | 0.7851 | 0.8759 |
| `pass^3`（133 组） | 0.0677 | 0.1579 |

compare 退出码 0；`samples_per_side = 400`；`power.runs_per_side = 193`；`underpowered = false`；`stabler = {a:0.4, b:0.5, delta:0.1, ci_low:0.0225, ci_high:0.1725, winner:"b"}`；Metrics 表 success 行标 `是`。

**判据核对**

- exit 0：成立。
- `ci_low > 0`：`0.0225 > 0`，成立。
- winner = `b`：成立。
- 每侧样本量 400 ≥ `power.runs_per_side = 193`，`underpowered = false`，与“可分辨 10 pp”一致。

**判定：PASS。**

---

## 场次 3：缺 CI 的旧 summary（复验）

**构造**：原始 `scene3/broken/summary.json`（初次从 `scene1/a/summary.json` 删去 `success_ci` 与 `samples`）保持不动；复验时与新的 `scene1/b/summary.json` compare，输出到 `scene3/recheck-b3616a3/`。

**读数（b3616a3）**

- 退出码：**2**（`scene3/recheck-b3616a3/compare.exit.txt`）。
- stderr：`summary A missing CI fields: success_ci, samples`。
- 产物：`scene3/recheck-b3616a3/compare/` 未被创建，**无 `compare.json`**。
- stdout：空。

**判据核对**

- 退出非 0：成立（初次证据与复验复核一致）。
- stderr 指明缺哪个字段：同时点名 `success_ci`、`samples`，成立。
- 不产出 `compare.json`：成立。

**判定：PASS。**

---

## 场次 4：人读产物（复验）

阅读对象（b3616a3 重跑产物）：`scene1/a|b/summary.md`、`scene2/a|b/summary.md`、`scene1/compare/compare.md`、`scene2/compare/compare.md`。

**一分钟可读性测试**

- **区分真实差异与噪声**：能。场 2 首屏 `samples per side: 400` + `power: ... 193 trial` + success `0.4 vs 0.5` + `CI 0.0225 .. 0.1725` + `可分辨 = 是` + `winner: 'b'`；场 1 同位置 `samples per side: 3` + `power: ... 193 trial` + `CI 0.0 .. 0.0` + `可分辨 = 否` + `winner: 'insufficient'`，note 明说样本不足只作描述性。
- **是否还会误读单次分数**：summary 层 `runs`、`success 95% CI`、`pass@k / pass^k`、`口径`、`power` 五行齐全，明显抑制误读；单次 `report.md` 仍无提示（本次范围外）。
- **F1–F4 状态**：F2–F4 已消除；F1 降级（见下表）。

**判定：PASS WITH FINDINGS（F2–F4 消除，F1 降级残留）。**

### Findings 状态

| 编号 | 初次严重度 | 复验状态 | 证据 / 说明 |
|---|---|---|---|
| F1 | 低 | **降级（部分消除）** | 场 1 自然重跑 `wall_clock` 已为 `否`（CI `-0.001 .. 0.011`），不再与 `faster: insufficient` 冲突；补充探针 `scene1/f1-label-probe/compare.md` 在 `underpowered = true` 且 CI `0.5 .. 0.5` 时标 `描述性（样本不足）`。但探针的 Attribution 仍写 `faster ... winner: 'a'`，表格与结论层在“样本不足却给赢家”上仍有轻微张力，note 已提示只作描述性。 |
| F2 | 低 | **已消除** | `compare.json` 新增 `power` / `underpowered`；`compare.md` 头部有 `power: 分辨 10 pp 差异约需每侧 193 trial`；note 写明样本不足只报告描述性差异。 |
| F3 | 低 | **已消除** | compare note 写明“差值 CI 为 0.0..0.0 表示配对差恒定，不代表个体无不确定性”。 |
| F4 | 中 | **已消除** | `summary.md` 新增 `口径: pass@3 是 3 次里至少 1 次通过的无偏估计；pass^3 是连续 3 次全过的组占比`（场 1、场 2 均出现）。 |

### 不构成 finding 的残留

- F1 降级后的残留：`underpowered = true` 且差值 CI 不含 0 时，Metrics 表标 `描述性（样本不足）`，Attribution 仍给 `winner`；note 已提示只作描述性。
- `compare.md` 列名仍为「可分辨」，单元格混排 `是 / 否 / 描述性（样本不足）`；语义可懂，属轻微文案同型性问题。
- 单次 `report.md` 仍无样本量/不确定性提示（本次 change 范围外）。

---

## 结论

- 复验场 1/2/3 **PASS**，场 4 **PASS WITH FINDINGS**，**无 FAIL**。
- F2–F4 已消除；F1 降级（主症状消除，underpowered 下 attribution 仍给 winner，note 已提示）。
- 本次复验只读实现，未修改任何代码；残留由人决定是否跟进。
