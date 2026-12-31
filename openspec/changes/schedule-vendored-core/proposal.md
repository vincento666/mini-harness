# schedule-vendored-core：proposal

> 基线 `origin/main@17a81158`；分支 `change/schedule-vendored-core`（自基线切出；**未 push、未开 PR、未合入**）。**本轮只做整包落地**：把 schedule-workbench 冻结基线 `trial/agent-rd@690eed0` 的 `packages/core` 逐字节复制成可改副本；不写适配进程、不打补丁 P1–P7。依据 ADR-0082（A-1 形态＝Node 适配进程 + workbench core 可改副本）与 09 §7 条件 5 的体积豁免（2026-12-30 人审）。

## 术语

- **副本**：`sidecar/schedule-adapter/vendor/core/` 下的 workbench core 可改副本（vendored）。
- **冻结基线**：`schedule-workbench` `trial/agent-rd@690eed0`（提交 `690eed0b4e1a2b3057721ea54ae663c3815ff590`），只读、只单向重放、禁止回写。
- **补丁 P1–P7**：ADR-0082 §4 的有意偏差清单，本轮一律不打。

## Why

1. **形态已裁**：A-1（2026-12-30）＝独立 Node 适配进程 + workbench core 可改副本；Python 自持与纯 HTTP 转发已否决（ADR-0082 §6）。副本是适配进程的运行前提，先原样落地。
2. **漂移检查要求整包同提交**：ADR-0082 §5.4 要求「未修改文件与 `690eed0` 的 SHA-256 一致、修改文件差异只等于 P1–P7」，整包进同一提交才能对账（§3 第 6 条）。
3. **落点要定死且不污染内核与壳**：ADR-0082 未写死路径；`sidecar/schedule-adapter/vendor/core/` 与独立 Node 适配进程形态一致——不进 `src/`（内核保持纯 Python，外部模块只经适配层通信），不进 `shell/`（D-2 不给壳加 zod，壳有 import 边界测试）。

## What Changes

1. **新增副本** `sidecar/schedule-adapter/vendor/core/`：13 个 TS 文件（1,494 行）+ core 自带 `package.json` 与 `tsconfig.json`，逐字节复制，sha256 与 `690eed0` 全部一致。
2. **新增来源清单** `sidecar/schedule-adapter/vendor/SOURCE.md`：源仓库、ref、每文件源路径与 sha256、已声明补丁表（本轮空）、未纳入范围、复核记录。
3. **新增漂移检查** `scripts/check-vendored-core-drift.py`：以清单 sha256 为唯一真源（不依赖源仓本地路径、不联网）；未声明差异判 DRIFT，已声明补丁判 PATCHED。
4. **新增本 change 目录**：记录豁免依据与范围、验收口径与判据。

## 体积豁免（依据与范围）

- **依据**：09 §7 条件 5 与 ADR-0082 §3 第 6 条（2026-12-30 人审已裁）；迁移规划 D-3 的默认「不豁免」被该次人审推翻。
- **范围**：**仅限本 PR**（vendored core 整包这一个 PR）。适配层与补丁 P1–P7 另起 PR，仍受单 PR ≤400 行 / ≤20 文件约束。
- **实测**：15 个副本文件（13 TS / 1,494 行 + 2 个配置文件）+ `SOURCE.md` + 漂移脚本 + 本 change 目录。

## 明确不做

- 不写适配进程（Node）、不实现 11 契约面、不打补丁 P1–P7、**不改副本任何字节**。
- 不改 mini 内核（`src/mini_harness/**`）、不改壳（`shell/**`）、不改 `schedule-workbench`。
- 不安装 Node 依赖、不引入 `node_modules` 或锁文件、不新增运行时依赖或基础设施；不把副本接进任何运行路径或门禁（本轮无 import、无接线）。
- 不改 09 / 迁移规划 / ADR-0082 正文（口径同步已在前一轮完成）；不 push、不建 PR、不合 main。

## DSH 对齐

- 无 DSH 对应物：DSH 没有 vendored 副本与跨仓漂移检查，这是 mini 自定的双栈承接（inferred）。六条不变量不受影响：副本不写会话事件日志、不进工具管线、不参与围栏与上下文预算。

## 可执行验收

| # | 判据 | 怎么跑 |
| --- | --- | --- |
| A1 | 15 个副本文件 sha256 与 `690eed0` 一致；13 个 TS 合计 1,494 行 | `python3 scripts/check-vendored-core-drift.py` 退出码 0 |
| A2 | 未声明差异判漂移 | `--root` 指向临时副本、改 1 字节 → 退出码 1 且 DRIFT |
| A3 | 已声明补丁不判漂移 | 清单补丁表登记该文件 → PATCHED、退出码 0 |
| A4 | 缺文件 / 清单外文件判违规 | 删文件 → MISSING；加文件 → EXTRA，均退出码 1 |
| A5 | 源仓零改动 | 源仓 `git status --porcelain` 为空、HEAD 未变 |
| A6 | 规格校验通过 | `openspec validate schedule-vendored-core --strict` |
