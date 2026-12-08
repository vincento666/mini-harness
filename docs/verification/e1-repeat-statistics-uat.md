# e1-repeat-statistics — UAT 场次手册

**状态**：2026-12-02 独立执行代理完成四场 UAT；2026-12-02 基于 `b3616a3` 复验，F2–F4 已消除、F1 降级；判决见 `e1-repeat-statistics-judgment-independent.md`，证据见 `e1-repeat-statistics-uat-evidence/`。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 同配置各 3 trial 后 compare | 差值 CI 含 0 | 结论是否诚实 |
| 2 | 注入 10 pp 差异 fixture | CI 不含 0 | 检验力说明是否可读 |
| 3 | 缺 CI 的旧 summary | compare 拒绝并退出非 0 | 错误是否可操作 |
| 4 | 人读 summary | 能区分差异与噪声 | 是否还会误读单次分数 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | 2026-12-02 | 独立执行代理 | 见 `e1-repeat-statistics-uat-evidence/scene1/command.txt`（A/B 各 `--repeat 3` 后 `--compare`） | A/B 均 exit 0；`success_ci` 均为 `0.4385 .. 1.0`、method `wilson`；pass@3 = pass^3 = 1.0；power `10 pp / 193`；compare exit 0，`stabler ci_low=0.0 <= 0 <= ci_high=0.0`，winner `insufficient` | PASS |
| 2 | 2026-12-02 | 独立执行代理 | 见 `e1-repeat-statistics-uat-evidence/scene2/command.txt`（n=400 fixture：A 160/400、B 200/400） | compare exit 0；`samples_per_side=400`；success `0.4 vs 0.5`，`ci_low=0.0225 > 0`，`ci_high=0.1725`；winner `b` | PASS |
| 3 | 2026-12-02 | 独立执行代理 | 见 `e1-repeat-statistics-uat-evidence/scene3/command.txt`（删 `success_ci` 与 `samples` 后 compare） | exit 2；stderr `summary A missing CI fields: success_ci, samples`；未产出 `compare.json`（目标目录未创建） | PASS |
| 4 | 2026-12-02 | 独立执行代理 | 阅读场 1、2 的 `summary.md` / `compare.md` | 1 分钟内可区分真实差异（场 2：CI 不含 0、winner b）与噪声（场 1：CI 含 0、winner insufficient）；单次分数误读被 summary 的 CI/power 抑制，但 report 单文件无提示；残留 F1–F4 可读性问题 | PASS WITH FINDINGS |
| 1（复验） | 2026-12-02（`b3616a3`） | 独立执行代理 | 见 `e1-repeat-statistics-uat-evidence/scene1/command.txt`（重跑 A/B 各 3 trial 后 compare） | A/B 均 exit 0；`success_ci` 均 `0.4385 .. 1.0`、wilson；pass@3 = pass^3 = 1.0；compare exit 0，新增 `power=193` 与 `underpowered=true`，`stabler 0.0 <= 0 <= 0.0`、winner `insufficient`，Metrics 全行 `否` | PASS |
| 2（复验） | 2026-12-02（`b3616a3`） | 独立执行代理 | 见 `e1-repeat-statistics-uat-evidence/scene2/command.txt`（重跑 n=400 fixture） | compare exit 0；`samples_per_side=400`、`underpowered=false`；success `0.4 vs 0.5`，`ci_low=0.0225 > 0`，winner `b`；success 行标 `是` | PASS |
| 3（复验） | 2026-12-02（`b3616a3`） | 独立执行代理 | 见 `e1-repeat-statistics-uat-evidence/scene3/recheck-b3616a3/command.txt`（原始场 3 证据保留） | exit 仍为 2；stderr 仍为 `summary A missing CI fields: success_ci, samples`；仍未产出 `compare.json` | PASS |
| 4（复验） | 2026-12-02（`b3616a3`） | 独立执行代理 | 重读场 1、2 的 `summary.md` / `compare.md` | 仍能 1 分钟内区分真实差异与噪声；F2–F4 已消除；F1 降级——自然场次冲突消失，探针 `scene1/f1-label-probe/` 显示 underpowered 时表格标「描述性（样本不足）」但 attribution 仍给 winner（note 已提示只作描述性） | PASS WITH FINDINGS |
