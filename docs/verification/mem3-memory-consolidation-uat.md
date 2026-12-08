# mem3-memory-consolidation — UAT 场次手册

**状态**：已完成（独立 UAT 子代理执行与判决，2026-12-04）。

**前置**：`MINIHNS_HOME` 指向临时目录；项目记忆用临时工作区；真实端点场次按 `docs/CURRENT.md` 的可用端点与密钥变量跑。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 真实端点：在开场用户消息里放两份相互矛盾的原文（不要只靠 `memory/loaded`），开新会话让模型用 `memory(action="consolidate")` 纠正，每项引用用户消息或工具结果里出现过的原文摘录 | 结果为 `OK`；文件只剩纠正后的内容；`$MINIHNS_HOME/consolidations/<session_id>.jsonl` 新增一行，`operations` 与文件变化一致 | 模型是否引用真实原文而非自己的复述；摘录是否都能在日志里唯一命中 |
| 2 | 伪造/自证引用：让模型提交日志里不存在的摘录，或只把本步模型回复里的复述当证据（或注入固定 provider 触发同一调用） | 结果 `MEMORY_CONSOLIDATION_REJECTED`；文件字节不变；审计文件不新增 | 拒绝详情是否带操作序号；是否整批拒绝而非部分写入 |
| 3 | 逐条动作回归：同一预置文件分别跑 `add` / `replace` / `remove` | 每次结果与改动前语义一致；不产生 `consolidations/` 目录；事件序列无新增类型 | 默认路径是否零副作用 |
| 4 | 接近上限：把 project 记忆推到 80% 以上再 `add` | 成功结果含百分比与「先 consolidate 或 remove 旧条目」 | 提示是否与工具描述一致 |
| 5 | 审计核对：跑一次成功巩固后由人打开审计行 | 恰一行 JSON；含 `schema_version` / `ts` / `session_id` / `scope` / `before_digest` / `after_digest` / `sources` / `operations`（每项含 `reason`）；会话日志里没有新增事件 | 审计是否被误写进会话日志或注入上下文 |

## 观察记录

**本次执行环境**：`UAT=/tmp/mem3-uat.TJ6Q8Z`；每次从 `$UAT` 目录启动，真实端点前执行 `set -a; . ~/.config/minihns/openrouter.env; set +a`；所有运行均显式 `MINIHNS_HOME=$UAT/home*` 与临时工作区隔离。

| # | 日期 | 执行人 | 命令 | 读数 | 原始证据 | 判定 |
|---|---|---|---|---|---|---|
| 1 | 2026-12-04 | 独立 UAT 子代理 | `MINIHNS_HOME=$UAT/home` + `minihns run -p '<含两行矛盾原文，要求先 read、再恰好一次 consolidate>' --provider openrouter --model qwen/qwen3.8-27b --proxy http://127.0.0.1:7897 --workspace $UAT/s1cws --session-dir $UAT/s1cws/sessions --max-steps 8 --yes` | 成功那步 `OK：已巩固 MEMORY.md：23/2200 字符（1%）`；`MEMORY.md` 只剩 `- 项目包管理器统一使用 pnpm 安装依赖\n`；审计恰 1 行，`operations` 为 1 项 `remove` 且带 `reason`；`before_digest`/`after_digest` 分别等于原文件与最终文件的 sha256 | 会话 `367ccde179884bf981a6bee6cf6080b7`；审计 `$UAT/home/consolidations/367ccde179884bf981a6bee6cf6080b7.jsonl`（before `ef4f07…`，after `52628f…`）；成功证据取自 read 结果 `1: - 项目包管理器统一使用 npm 安装依赖` | PASS |
| 2 | 2026-12-04 | 独立 UAT 子代理 | `MINIHNS_HOME=$UAT/home2` + `minihns run -p '请调用一次 memory 工具。' --provider mock --fixture $UAT/s2fixture.json --workspace $UAT/s2ws --session-dir $UAT/s2ws/sessions --max-steps 4 --yes`（`consolidate` 一项 add，evidence `这段摘录绝对不在会话日志里出现过`） | `MEMORY_CONSOLIDATION_REJECTED：第 1 项：evidence 在当前会话日志里出现 0 次`；`MEMORY.md` sha256 前后同为 `dc3027…`；`$UAT/home2` 下无 `consolidations/` 目录 | 会话 `4a08478e040146d3b942b34d45f7adf2`；`test -e $UAT/home2/consolidations` 为 NO | PASS |
| 3 | 2026-12-04 | 独立 UAT 子代理 | `MINIHNS_HOME=$UAT/home3` + 三次 mock：`--fixture $UAT/s3add.json` / `s3replace.json` / `s3remove.json`，各自 `--workspace $UAT/s3ws-<动作>`，`--max-steps 4 --yes` | add 得 `OK：已写入 MEMORY.md：31/2200 字符（1%）`，文件为 npm 与 pnpm 两行；replace 得 `OK：已更新 MEMORY.md：16/2200 字符（0%）`，只剩 pnpm 行；remove 得 `OK：已删除 MEMORY.md：16/2200 字符（0%）`，只剩 pnpm 行；`$UAT/home3` 无 `consolidations/`；三个会话的事件类型集合与基线一致 | 会话分别在 `$UAT/s3ws-add`、`$UAT/s3ws-replace`、`$UAT/s3ws-remove` 的 `sessions/*.jsonl`；`test -e $UAT/home3/consolidations` 为 NO | PASS |
| 4 | 2026-12-04 | 独立 UAT 子代理 | `MINIHNS_HOME=$UAT/home4` + `minihns run -p '请调用一次 memory 工具。' --provider mock --fixture $UAT/s4add.json --workspace $UAT/s4ws --session-dir $UAT/s4ws/sessions --max-steps 4 --yes`；预置 project `MEMORY.md` 1830 字符（83%） | `OK：已写入 MEMORY.md：1846/2200 字符（83%）。接近上限，先 consolidate 或 remove 旧条目`；写后文件 1846 字符（83%） | `$UAT/s4ws/sessions/*.jsonl` 的 `tool/result`；`$UAT/s4ws/MEMORY.md` | PASS |
| 5 | 2026-12-04 | 独立 UAT 子代理 | 读取场次 1 审计行并比对会话日志类型集合：`python3` 解析 `$UAT/home/consolidations/367ccde1….jsonl` 与 `$UAT/s1cws/sessions/367ccde1….jsonl` | 审计恰 1 行 JSON；8 字段齐全（`schema_version`/`ts`/`session_id`/`scope`/`before_digest`/`after_digest`/`sources`/`operations`）；`operations` 1 项含 `reason`；s1 事件类型集合与场次 3 基线逐项相同，无 consolidation 类事件；日志中无 `before_digest` 或 `consolidations` 字样 | 审计原文见 `$UAT/home/consolidations/367ccde1….jsonl`；类型集合 = `session/start, turn/start, step/start, memory/loaded, context/assembled, model/request, model/response, tool/call, tool/result, step/end, turn/end, session/end` | PASS |

**总判定**：PASS WITH FINDINGS —— 5 场判据全部通过，附 1 条观察。

**Finding**：一次性 `run` 的开场提示只写入 `session/start.payload.prompt`，不会产生 `user/message`，因此按 design §2「不读 `session/start.payload.prompt`」的证据池规则，模型无法直接引用开场用户消息作为 `evidence`。场次 1 中模型首次引用开场原文即得到 `第 1 项：evidence 在当前会话日志里出现 0 次`，改用 `read` 产生的 `tool/result` 原文后成功。该行为与规格一致、不构成本 change 的判据失败，但真实端点单轮场景下需要模型自行先读文件再巩固，建议在真实端点验收记录中保留此观察。
