# ci-sandbox-evidence：验证契约

**日期**：2026-12-16。基线 `trial/agent-rd`（`e84a8e29` → `f4b81075`）；只改 `.github/workflows/gates.yml`。

## 0. 目标与证据等级

**一句话目标**：CI 的三端门禁能产出真实平台证据——ubuntu 端装得上 `bubblewrap`，让 S2/S3 的
Linux 真行为判据真跑；macOS 端不再被 20 分钟上限掐断。

**可观察行为**：

1. 工作流 YAML 可解析，`matrix.include` 恰三端且 `os` 逐项相等（本地，**跑到**）。
2. 每端 `timeout` 为 20 / 20 / 40，job `timeout-minutes` 取 `${{ matrix.timeout }}`，
   `runs-on` 仍取 `${{ matrix.os }}`（本地，**跑到**）。
3. 恰有一个 step 带 `if`，条件是 `runner.os == 'Linux'`，命令是
   `sudo apt-get update && sudo apt-get install -y bubblewrap`，位置在 pytest 之前；
   其余 step 与改动前逐项一致；`on.push.branches` 是 `main` / `change/**` / `trial/**`
   （`trial/**` 由 `f4b81075` 加，本地，**跑到**）。
4. ubuntu runner 上 `skipif(not (LINUX and BWRAP))` 的用例 pass（只有 CI 能跑，
   当前 **unverified**）。
5. macOS 端在 40 分钟预算内跑完四道门禁（只有 CI 能跑，当前 **unverified**）。

**证据等级**：1–3 = 跑到（本机 `yaml.safe_load` + 结构断言已跑）；4–5 = 真实应用复现，
**没有证据**；本 change 不产生「读到」与「推到」两档——没有一手实现可对，也没有靠推理顶替实测。

## 1. 判据（映射）

| 行为 | 坏法清单 | 判据 |
|---|---|---|
| 三端仍在 | `include` 只写两条；拼错 runner 名；改回 `os` 平铺顺手丢 timeout | `include` 三条，`os` 逐项等于 `windows-latest` / `ubuntu-latest` / `macos-latest` |
| per-OS 超时 | 仍写死 job 级 20；把 40 给错端；只改注释 | `timeout` 分别 20 / 20 / 40，`timeout-minutes` 是 `${{ matrix.timeout }}` |
| 三端同构 | 给 ubuntu 单开 job；`runs-on` 写死某端 | gates job 唯一，`runs-on` 仍是 `${{ matrix.os }}` |
| bubblewrap 只 Linux | step 没有 `if`；`if` 写 Windows / macOS；装了但排在 pytest 之后 | 带 `runner.os == 'Linux'` 的 step 恰一个（bubblewrap），命令含 `apt-get update` 与 `apt-get install -y bubblewrap`，下标小于 pytest 那步 |
| 失败可观测 | pytest 不写 junit；上传步骤无条件跑；artifact 名不带 OS | pytest 命令含 `--junitxml=junit-${{ matrix.os }}.xml`；上传步骤 `if: failure()`、名称与路径都含 `${{ matrix.os }}`、`if-no-files-found: ignore` |
| 其余不缩水 | 顺手删 mypy / ruff / coverage 步骤；丢 `trial/**`、改回只 `main` / `change/**` | 去掉新增 step 后 step 序列与改动前逐项相等；`on.push.branches` 恰为 `main` / `change/**` / `trial/**` |
| 真跑（CI） | 装了仍 skip；apt 失败被吞掉 | ubuntu 端对应用例 passed、skip 名单里没有它们；bubblewrap step 退出码 0 |

## 2. 不验什么

- 不验 `src/`、`tests/`、`shell/` 与运行时契约：本 change 不改它们。
- 不验 macOS 的具体耗时：只判「是否在 40 分钟内完成」，不设性能判据。
- 不验 apt 源稳定性与镜像差异。
- 不验 `openspec validate --all --strict`：本沙箱无该 CLI。

## 3. 待裁决

- ubuntu 若装不上 `bubblewrap`（包缺失 / 权限 / 源不可达），是换官方 PPA、换 runner 镜像，
  还是接受 skip 降级，须由人裁决；本 change 不自行放宽。
- 是否把三端设为必需检查（branch protection）由 CI 接入方决定。

## 4. UAT（场次骨架，未执行）

场次与观察表在 `docs/verification/ci-sandbox-evidence-uat.md`（未跑未判）：U1 ubuntu 端装上
`bubblewrap` 且在 pytest 之前；U2 `test_bwrap_*` 由 skip 变 pass；U3 macOS 端在 40 分钟内跑完；
U4 反向删掉该步或把 `if` 改成 Windows，对应用例回到 skip。

判决：PASS / FAIL / PWF（平台或环境限制，需写证据）；由独立代理执行并独立判决，需人眼的
场次先问人。

## 5. Attention（交付前证据审计）

- **本段不是 §0.4 第三道门的产物**：独立上下文（或另一厂商模型）的证据审计尚未跑；下面是
  同一上下文按证据清单自查的结论，归档前须由独立代理复判。
- **最弱的证据**：行为 4–5 是 `unverified`，而它们正是本 change 的全部目的（Linux 真行为
  判据不再 skip、macOS 端不再超时）；CI 跑通前，「CI 补好了」只有 YAML 形状，没有行为证据。
- **被跳过的验证**：真实端点、UAT、变异、Learning Gate 全未做（`tasks.md` §4），本 change
  不得归档、不得合入 `main`。
- **事后看会冒险的地方**：apt-get 每次跑都联网，ubuntu 端多了一个外部依赖与几十秒耗时；
  装上 `bwrap` 后 S2/S3 的真行为用例会第一次在 CI 上约束内核，之前「CI 全绿」的假象可能
  首跑就红——这是本 change 的目的，但要先接受它会先暴露既有缺口。
