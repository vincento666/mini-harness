# e1-repeat-statistics — UAT 证据目录

- **执行日期**：2026-12-02（初次 47b47a4；**复验 b3616a3**）
- **执行/判决**：独立执行代理（非实现者）
- **仓库 / 分支**：`/Users/vincento/work/develop/mini-harness` · `change/e1-repeat-statistics`
- **被测提交**：初次 `47b47a4`；复验 **`b3616a3`**（`fix(e1): compare 标注检验力不足与差值零宽语义`）
- **运行方式**：在仓库根目录执行 `uv run python scripts/eval/run.py ...`，原始 stdout / stderr / exit code 均落盘。
- **覆盖说明**：场 1 / 2 / 4 的证据已由 b3616a3 复验重跑**覆盖**；场 3 原始 47b47a4 证据**保留**，b3616a3 的退出码复核另存 `scene3/recheck-b3616a3/`。

## 目录清单

```
scene1/                     同配置各 3 trial 后 compare（复验 b3616a3）
  command.txt               完整命令
  a.stdout.txt a.stderr.txt a.exit.txt
  b.stdout.txt b.stderr.txt b.exit.txt
  a/summary.json a/summary.md
  b/summary.json b/summary.md
  compare.stdout.txt compare.stderr.txt compare.exit.txt
  compare/compare.json compare.md
  f1-label-probe/           F1 标签路径补充探针（n=3、恒定差 0.5ms）
    command.txt
    a/summary.json a/summary.md
    b/summary.json b/summary.md
    probe.stdout.txt probe.stderr.txt probe.exit.txt
    compare.stdout.txt compare.stderr.txt compare.exit.txt
    compare/compare.json compare.md

scene2/                     注入 10 pp 差异 fixture（n=400，复验 b3616a3）
  command.txt               一次性 fixture 脚本内容 + 命令
  fixture.stdout.txt fixture.stderr.txt fixture.exit.txt
  a/summary.json a/summary.md
  b/summary.json b/summary.md
  compare.stdout.txt compare.stderr.txt compare.exit.txt
  compare/compare.json compare.md

scene3/                     缺 CI 的旧 summary（原始 47b47a4 证据保留）
  command.txt
  broken/summary.json       从初次 scene1/a/summary.json 删去 success_ci 与 samples
  compare.stdout.txt compare.stderr.txt compare.exit.txt
  （无 compare/ 目录，即未产出 compare.json）
  recheck-b3616a3/          复验退出码（exit 2，仍未产出 compare.json）
    command.txt compare.stdout.txt compare.stderr.txt compare.exit.txt

scene4/                     人读产物（复验 b3616a3）
  reading-notes.md          一分钟可读性测试记录与 F1–F4 复验
```

## 各场入口

| 场次 | 命令证据 | 主要产物 | 判决（复验 b3616a3） |
|---|---|---|---|
| 1 | `scene1/command.txt` | `scene1/compare/compare.json` | PASS |
| 2 | `scene2/command.txt` | `scene2/compare/compare.json` | PASS |
| 3 | `scene3/command.txt`、`scene3/recheck-b3616a3/command.txt` | `scene3/compare.stderr.txt`、`recheck-b3616a3/compare.stderr.txt` | PASS |
| 4 | — | `scene1/*/summary.md`、`scene2/*/summary.md`、两场 `compare.md`；`scene4/reading-notes.md` | PASS WITH FINDINGS（F1 降级残留） |

## 说明

- 场次 2 的一次性 fixture 脚本放在 `/tmp/uat_scene2_fixture.py`（按要求不入库），其完整内容已嵌入 `scene2/command.txt` 可复现。
- F1 补充探针的一次性脚本放在 `/tmp/uat_f1_probe.py`（不入库），内容嵌入 `scene1/f1-label-probe/command.txt`。
- `scene1/a`、`scene1/b`、`scene2/a`、`scene2/b`、`scene1/compare`、`scene2/compare` 内的 `summary.*` / `compare.*` 即产物副本本身，直接归档于此。
- 场次 3 的 compare 目标目录未被创建，证明拒绝路径未写出 `compare.json`；复验仍为 exit 2。
