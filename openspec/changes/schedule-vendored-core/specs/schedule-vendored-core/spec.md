## ADDED Requirements

### Requirement: 副本与冻结基线逐字节一致

`sidecar/schedule-adapter/vendor/core/` 下未在补丁表登记的文件，其 sha256 SHALL 等于 `SOURCE.md` 清单登记的冻结基线值。清单 SHALL 记录每个文件的源路径与基线 sha256。漂移检查 SHALL 以清单为唯一真源，MUST NOT 依赖源仓本地路径或网络。

#### Scenario: 整包落地后检查通过

- **WHEN** 在仓库根运行 `python3 scripts/check-vendored-core-drift.py`
- **THEN** 退出码为 0，15 个文件全部判 OK，其中 13 个 TS 文件合计 1,494 行

#### Scenario: 未声明的改动判漂移

- **WHEN** 副本里某个文件被改动一个字节且未在补丁表登记，再运行漂移检查
- **THEN** 退出码为 1，并指出该文件的 DRIFT、期望 sha256 与实得 sha256

#### Scenario: 缺文件或清单外文件判违规

- **WHEN** 副本里删掉一个清单文件，或新增一个清单未登记的文件，再运行漂移检查
- **THEN** 退出码为 1，分别判 MISSING 与 EXTRA

#### Scenario: 清单读不到或没有清单行

- **WHEN** 清单路径不存在，或清单里没有可解析的清单行，运行漂移检查
- **THEN** 退出码为 2，且不产生任何漂移判决

### Requirement: 副本范围只含 packages/core

副本 SHALL 只包含 `packages/core` 的 13 个 TS 文件与 core 自带的 `package.json`、`tsconfig.json`。副本 MUST NOT 包含 `web/app/api/**` 路由、`web/app/adapters/http-adapter.ts` 或 workbench 测试。

#### Scenario: 目录树只含 core

- **WHEN** 列出 `sidecar/schedule-adapter/vendor/core/` 下的全部文件
- **THEN** 只有 15 个文件：13 个 `src/**/*.ts`、`package.json`、`tsconfig.json`，没有 `web/` 或 `tests/` 路径

### Requirement: 相对基线的差异只等于已声明补丁

副本相对冻结基线的任何差异 SHALL 在 `SOURCE.md` 的「已声明补丁」表登记，并对应 ADR-0082 §4 的 P1–P7。已登记文件 SHALL 仍出现在文件清单里；未登记的差异 MUST 判为漂移。

#### Scenario: 已声明补丁不判漂移

- **WHEN** 某个清单文件被补丁改动，且补丁表登记了该文件与补丁号，再运行漂移检查
- **THEN** 该文件判 PATCHED 并带补丁号，其余文件仍判 OK，退出码为 0

#### Scenario: 补丁表登记清单外文件

- **WHEN** 补丁表登记了一个文件清单里没有的路径，再运行漂移检查
- **THEN** 退出码为 1，并判 PATCH_UNKNOWN

### Requirement: 副本留在内核与壳之外

副本 SHALL 位于 `sidecar/schedule-adapter/vendor/core/`。`src/mini_harness/**` 与 `shell/src/**` MUST NOT import 副本；本轮 MUST NOT 安装 Node 依赖，MUST NOT 把副本接入任何运行路径或门禁。

#### Scenario: 内核与壳不引用副本

- **WHEN** 在仓库根检索 `src/mini_harness/**` 与 `shell/src/**` 对 `sidecar/` 的引用
- **THEN** 没有任何 import 或路径引用

#### Scenario: 本轮没有 Node 依赖落地

- **WHEN** 检查本 PR 的改动文件清单
- **THEN** 没有 `node_modules/`、锁文件或依赖安装脚本，副本目录只含 15 个源文件

### Requirement: 体积豁免只限本 PR

vendored core 整包这一个 PR SHALL 按 09 §7 条件 5 与 ADR-0082 §3 第 6 条（2026-12-30 人审）记为体积豁免。适配层与补丁 P1–P7 的后续 PR MUST 仍受单 PR ≤400 行 / ≤20 文件约束。

#### Scenario: 本 PR 记录豁免依据与范围

- **WHEN** 阅读 `openspec/changes/schedule-vendored-core/proposal.md`
- **THEN** 写明豁免依据（09 §7 条件 5、ADR-0082 §3 第 6 条）与范围（仅限本 PR，后续 PR 不豁免）

### Requirement: 上游只读

落地过程 SHALL 只读源仓：MUST NOT 切换源仓分支，MUST NOT 改动或回写 `schedule-workbench`。

#### Scenario: 源仓保持干净

- **WHEN** 复制完成后在源仓运行 `git status --porcelain` 并查看 HEAD
- **THEN** 输出为空，HEAD 与复制前相同
