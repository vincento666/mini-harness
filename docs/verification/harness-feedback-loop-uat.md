# harness-feedback-loop：UAT 场次骨架

**状态**：草案，propose 阶段立骨架；未执行、未判决，不得据此归档。
**判决者**：独立代理（执行者与判决者都不是实现者）；只有 tty 交互/屏幕观感等真正需要人的场次才升级给人。

## 环境

- 分支：`change/harness-feedback-loop`
- 命令：`uv run --frozen ...`；默认 mock，不消耗真实模型配额。
- 不要求真实 GitHub 仓库写权限的场次用本地事件 JSON + dry-run 验证；线上 issue 分流另列人工抽检，不混入 UAT。

## 场次与观察表

| # | 场次 | 操作 | 期望观察 | 判决 |
|---|---|---|---|---|
| U1 | agent 自报 | 用 `feedback.py agent` 提交一条带 `--session-log` 的证据，再重复同证据一次 | 台账新增 1 条；第二次返回 `duplicate`；`stats` 显示计数 1 | PENDING |
| U2 | 用户反馈 | 用 `feedback.py user` + `--issue-url` 提交；再用 `import-issue` 导入表单事件 | 两条均 `channel=user`；`origin` 带 issue；不写 `main` | PENDING |
| U3 | 复发候选 | 同一 fingerprint 提交 3 条不同证据（跨 session），其中 1 条用户渠道 | `stats` 出现 `state=candidate`、`channels=["agent","user"]` | PENDING |
| U4 | 分流边界 | 对安全 issue、评测 issue、论文 issue、工作内容 issue 各跑一次 `triage_issue` | 只出现 `component/*` / `route/*`；安全/blocker 为 `route/needs-human`；论文为 `route/needs-repro`；无 `triage/accepted` | PENDING |
| U5 | 预算/频率硬闸 | real 不带 `--weekly-slot`；再把预算台账写成本周已花 10 USD 后启动 real | 两次均非零退出，不产生 trial；日报/台账无伪造成功 | PENDING |
| U6 | mock 日报 | `eval_daily.py --mode mock` 跑默认任务集 | 退出 0；`daily.json`/`daily.md`/`candidates.jsonl` 存在；不消耗模型配额 | PENDING |

## 通过判据

- U1–U6 全部 PASS；任一 FAIL 则回到实现补红证，不得归档。
- 场次记录必须附命令、退出码与关键输出；不接受「看起来对」。
- 线上 GitHub workflow 的真实分流不在本表替代，另做人工抽检并记录误分率。

## 待裁决

无；预算/配额/频率/标签范围已由 L3 于 2026-12-16 批准。
