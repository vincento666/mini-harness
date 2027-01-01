# schedule-vendored-core UAT 场次

**状态**：**待独立代理执行与判决**（骨架在 propose 时立，ADR-0025 / ADR-0050）。执行者与判决者都不得是实现者。
**实现状态（2026-12-31）**：整包落地已完成（分支 `change/schedule-vendored-core`，自 `origin/main@17a81158` 切出；未 push／未开 PR／未合入）；A1–A6 已由实现者实跑，**本文件仍未由独立代理执行**。
**判据来源**：`openspec/changes/schedule-vendored-core/specs/schedule-vendored-core/spec.md`（ADDED 6 条）与 `proposal.md` 的可执行验收 A1–A6。

## 人专场次

预计 0 个——纯副本落地，无 tty 交互、无屏幕观感。若实测出现需要人眼的场次，先问人「继续代跑还是人来跑」。

## 不在本 UAT 判据内

- 适配进程与 11 契约面、补丁 P1–P7 的行为（另起 PR）。
- Node 门禁（`tsc --noEmit` / `vitest run`）与冻结源 `tests/core` 移植（本轮不建）。
- 壳收件箱收窄、undo 改服务端、审批内容对齐（A-7）：归后续 change。

## 跑前准备

```bash
cd <工作树>            # 含 openspec/changes/schedule-vendored-core 的仓库根
python3 --version      # 3.9+ 即可，脚本只用标准库
```

负向场次（U2–U4）不要改工作树里的副本：先把 `sidecar/` 复制到 `.tmp/` 下的临时目录，再用 `--root` 指过去。

## 场次

| 场次 | 做法 | 观察表 |
| --- | --- | --- |
| U1 整包一致 | 仓库根运行 `python3 scripts/check-vendored-core-drift.py` | 退出码 0；15 项 OK / 0 漂移；13 个 TS 合计 1,494 行 |
| U2 未声明改动 | 临时副本里给 `src/today.ts` 追加一个字节后运行检查 | 退出码 1；该文件判 DRIFT 并给出期望与实得 sha256 |
| U3 已声明补丁 | 临时副本的 `SOURCE.md` 补丁表登记该文件与补丁号后再运行 | 退出码 0；该文件判 PATCHED，其余仍 OK |
| U4 缺文件 / 清单外文件 | 临时副本里删掉一个清单文件；再另加一个清单未登记的文件 | 两次均退出码 1，分别判 MISSING 与 EXTRA |
| U5 源仓只读 | 源仓 `git status --porcelain`、`git rev-parse --abbrev-ref HEAD` | 输出为空；HEAD 仍为 `main`（未切分支、未回写） |
| U6 规格校验 | `openspec validate schedule-vendored-core --strict` | 退出码 0，无 error |

## 观察表（判决栏待独立代理填）

| 场次 | 原始证据（命令输出/日志片段） | 判决 |
| --- | --- | --- |
| U1 |  |  |
| U2 |  |  |
| U3 |  |  |
| U4 |  |  |
| U5 |  |  |
| U6 |  |  |
