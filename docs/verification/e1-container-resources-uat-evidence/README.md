# e1-container-resources UAT 证据清单

**执行**：独立执行代理（非实现者）
**日期**：2026-12-02
**被测提交**：`c6531df`（分支 `change/e1-container-resources`）
**环境**：macOS，Docker `29.8.2`，OpenRouter `qwen/qwen3.8-27b`，代理 `http://127.0.0.1:7897`

## scene1 — 资源对照 + 独立 1x 复跑

| 文件 | 内容 |
|---|---|
| `scene1/command.txt` | 场 1 命令（资源 `1x`，`--max-steps 30`） |
| `scene1/stdout.log` / `scene1/stderr.log` | 进程输出 |
| `scene1/exit.txt` | 进程退出码（`0`） |
| `scene1/fresh-1x/report.json` | 本次独立复跑的完整报告 |
| `scene1/fresh-1x/report.md` | 人读版报告 |
| `scene1/fresh-1x/session.jsonl` | 会话日志 |

既有三份证据的审计对象（未复制，直接读取）：

- `docs/verification/e1-container-resources-evidence/1x/`
- `docs/verification/e1-container-resources-evidence/3x/`
- `docs/verification/e1-container-resources-evidence/{1x,3x}-repeat3/`

审计读数：

| 来源 | resources | cpu | mem_limit | image_digest | infra_error | success |
|---|---|---|---|---|---|---|
| `1x` | 1x | 1.0 | 2048m | `sha256:61e431c0…`（非空） | 0 | True（16 steps） |
| `3x` | 3x | 3.0 | 6144m | `sha256:61e431c0…`（非空） | 0 | True（10 steps） |
| `1x-repeat3` trial 1/2/3 | 1x | 1.0 | 2048m | 同上（非空） | 0 | True / True / True |
| `3x-repeat3` trial 1/2/3 | 3x | 3.0 | 6144m | 同上（非空） | 0 | True / True / False（verifier_exit=1） |
| `scene1/fresh-1x` | 1x | 1.0 | 2048m | 同上（非空） | 0 | True（18 steps） |

## scene2 — Docker 不可用隔离

| 文件 | 内容 |
|---|---|
| `scene2/command.txt` | 场 2 命令（`--docker-binary /bin/false`） |
| `scene2/stdout.log` / `scene2/stderr.log` | 进程输出（stderr 一行 infra 提示） |
| `scene2/exit.txt` | 进程退出码（`3`） |
| `scene2/report.json` | 完整 infra 报告 |
| `scene2/report.md` | 人读版 infra 报告 |

## scene3 — 人读判断

| 文件 | 内容 |
|---|---|
| `scene3/1x/{report.json,report.md}` | 既有 1x 单次报告副本 |
| `scene3/3x/{report.json,report.md}` | 既有 3x 单次报告副本 |
| `scene3/1x-repeat3/summary.{json,md}` | 1x 三次汇总副本 |
| `scene3/3x-repeat3/summary.{json,md}` | 3x 三次汇总副本 |

判断正文见 `docs/verification/e1-container-resources-judgment-independent.md`。

## 备注

- 既有证据的 `commit` 字段为 `36935af`（本 change 前一提交），本次复跑为 `c6531df`；同一分支、同一实现路径。
- 密钥只从 `~/.config/minihns/openrouter.env` 读入，未写入任何证据文件。
