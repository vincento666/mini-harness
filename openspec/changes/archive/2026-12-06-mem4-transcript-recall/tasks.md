# Tasks: MEM4 会话流水召回

> 人裁 2026-12-06：按「人裁提前」进入 apply；可搜三类；项目 = 发现根；线性扫描 + 默认关闭。触发证据 0/2 保留为已知缺口，不记为条件满足。

## 0. 门槛与证据

- [x] 0.1 记录触发证据：检索本机会话日志与 UAT 记录里的「想不起上次」场次；当前为 **0/2**，触发未满足
- [x] 0.2 人裁进入方式：按 MEM2b 先例记为「人裁提前」，效果由真实端点与 UAT 补证
- [x] 0.3 隐私评审：可搜字段、片段上限、脱敏正则、项目过滤、默认关闭、旧日志跳过六项逐条过审；未过审不进 apply

## 1. 项目锚（切片 1）

- [x] 1.1 红：默认模式 `session/start.project_root` 等于启动目录（不是 `$MINIHNS_HOME/workspaces/<sid>`）；显式 `--workspace` 时等于它；`run` / `chat` / `serve` / `host` / `subagent` 都写；子会话继承同值；旧日志缺字段时 replay 逐点相等；发现根缺失时省略字段（seam ① / ⑥）
- [x] 1.2 绿：`start_session` 写入 `project_root`；`test_cli_run.py` 的 payload 键集合同步（seam ①）

## 2. 开关与工具表（切片 2）

- [x] 2.1 红：默认 `[memory] recall = false` 时模型面与 `session/start.tools` 都不含 `recall`；`recall = true` 时都含；`[memory]` 未知键 / 非 bool 是配置错误（seam ② / ⑥）
- [x] 2.2 绿：`SETTINGS_FIELDS` / `BUILTIN_DEFAULTS` / `EffectiveSettings` 加 `memory`；`build_memory_options` 校验；`recall_enabled` 传入 `build_subagent_policy` 与 `build_registry`，关闭时目录里没有定义（seam ② / ⑥）
- [x] 2.3 红：`tools = ["recall"]` 或 preset 引用 `recall` 而开关关闭时是 `UNKNOWN_TOOL_NAME`，不建日志（seam ⑥）

## 3. 检索、过滤与脱敏（切片 3）

- [x] 3.1 红：同项目历史命中返回 `session_id#seq + 片段`；不传 `--workspace` 跑，同项目旧日志的 `workspace` 与当前会话不同仍能召回；其它项目、`/p2` 相似前缀、无 `project_root`、当前会话、坏日志、旧 schema 字段齐全的日志各一条；其它项目的独有字符串一次都不出现；空目录精确返回 `OK 没有命中（扫描 0 份会话）`（seam ②）
- [x] 3.2 红：`limit` 默认 5 / 上限 20 / 越界拒绝；查询 200/201 码点、20/21 个空白片段、NUL、内部多空白与正则元字符各一条；片段空白折叠且 ≤ 200 码点；`ts` 倒序含 naive / 坏时间；201 份日志的上限与跳过计数（seam ②）
- [x] 3.3 红：六类脱敏各一条（`sk-`、键值对、Bearer、AWS、GitHub、私钥块）与一条普通文本不误伤；密钥跨窗口边界与超过 200 码点的 PEM 块仍不漏；查询词只在密钥里时不命中；截断不切断 `[REDACTED]`；原始日志字节不变，当前会话 `tool/result.content` 是脱敏后片段（seam ②）
- [x] 3.4 红：`user/message` / `tool/result` / `model/response` 各一条正例，`tool/call` 与其它记录类型不召回；`user/message` 的注入来源按同一规则参与（seam ②）
- [x] 3.5 绿：`recall.py` 的扫描/锚过滤/匹配/片段/脱敏/排序与 `tools/recall.py` 接线；只读、无审批（seam ②）

## 4. 规格、文档与 ADR（切片 4）

- [x] 4.1 新增 `docs/adr/0054-transcript-recall-linear-grep.md`：线性扫描 + 时间倒序 + 项目锚过滤相对 DSH FTS5 的代价与触发条件；默认关闭的理由；项目 = 发现根（非 git root）的限制
- [x] 4.2 更新 `docs/reference/memory.md`（新增召回一节与「MEM4 仍默认关闭」的现状）与 `docs/roadmap.md` MEM4 行（状态、触发、出口判据）
- [x] 4.3 确认没有新增运行时依赖、没有改 A–F 不变量、没有新增 `SessionComponents` 项

## 5. 收尾

- [x] 5.1 真实端点验收（OpenRouter `qwen/qwen3.8-27b`）：预置两份同项目旧会话与一份其它项目会话，问「上次怎么发布」→ 只召回同项目片段且脱敏生效；`docs/verification/mem4-transcript-recall-real-endpoint.md`
- [x] 5.2 UAT 验收（独立代理跑与判决；隐私与跨项目场次开跑前先问人「继续代跑还是人来跑」）：`docs/verification/mem4-transcript-recall-uat.md`
- [x] 5.3 变异测试一轮：至少覆盖项目过滤、当前会话排除、脱敏（含跨边界）、`limit`、默认关闭五处；记录 `docs/verification/mem4-transcript-recall-mutation.md`
- [x] 5.4 Learning Gate：把本轮可复用教训写进 `docs/lessons.md` 收件箱；没有就写 `NO-PROMOTION`
