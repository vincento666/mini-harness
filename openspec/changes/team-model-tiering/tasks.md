# team-model-tiering：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-21）**：propose 已落盘，**未开工**；等 D4 拍板、C-10 合入与 F1–F4 裁定。

## 0. 开工前置

- [ ] 0.1 D4 拍板落盘（`docs/agent-team/03-decisions-and-risks.md` 的状态列从「待拍板」改判），并按 ADR 格式补一份「模型只由 preset 静态绑定」的 ADR（若人裁认为 `[team] allowed_models` 改变了配置契约）
- [ ] 0.2 C-10 已合入基线：`[team] enabled` 与 `[team.presets.*]` 的 tools/skills/persona 已在主规格与代码里；本 change 的 delta 按当时的 `openspec/specs/config-layering/spec.md` 复核一次
- [ ] 0.3 F1–F4 裁定写回 design §6；未裁定的不进入 apply
- [ ] 0.4 确认 C-08 的会话级预算已在基线（`TEAM_BUDGET_EXCEEDED` 与 `NO_CONTINUE_REASONS` 都在），否则串行在其后

## 1. 配置与白名单（seam ⑥ 黑盒 / 配置层）

- [ ] 1.1 顶层允许键加 `team`（判据：不写 `[team]` 时全量既有判据零回归；写了未知子键仍 `CONFIG_UNKNOWN_KEY`）；先红 → 转绿
- [ ] 1.2 `[team.presets.<name>].model` 解析 + `[team] allowed_models` 白名单（判据：白名单外 → `CONFIG_INVALID_VALUE`、退出码 2、无新日志；空串 / 非字符串同码）；先红 → 转绿
- [ ] 1.3 `allowed_models` 缺省时任何 preset 写 `model` 都失败（判据：只配 `model` 不配白名单 → `CONFIG_INVALID_VALUE`）；先红 → 转绿

## 2. 派发期查表（seam ⑦ 委派）

- [ ] 2.1 preset 有 `model`：子 `model/request.model` 是该值、`provider` / `base_url` / `api_key_env` 与父逐字相同（判据：三个字段的断言）；先红 → 转绿
- [ ] 2.2 preset 无 `model`：子 `model/request.model` 等于父（判据：不配 `[team.presets]` 时与基线逐点相同）；先红 → 转绿
- [ ] 2.3 `_deploy_facts()` 带 `model`，`config_hash` 随模型绑定变化（判据：改模型 → `config_hash` 变；改工具名 → 也变；两处互不遮蔽）；先红 → 转绿

## 3. 冻结面与解耦（seam ② 工具管线 / ⑥ 黑盒）

- [ ] 3.1 工具 schema 无模型字段：`team_spawn` / `subagent` 的入参 schema 快照里没有 `model` / `tier` / `auto`（判据：递归扫描 schema 的键名）；先红 → 转绿
- [ ] 3.2 解耦：只改 preset 的 `model` 时，子 `session/start.tools`、`turn/start.sandbox` / `approval`、`max_steps` 逐字不变（判据：两次运行的差量只有 `model`）；先红 → 转绿
- [ ] 3.3 无退路：被 `TEAM_BUDGET_EXCEEDED` 收尾的成员日志里 `model/request.model` 只有一个取值（判据：计数 == 1 个取值）；先红 → 转绿
- [ ] 3.4 事件词表快照不变（无 `model/selected`），`protocol=1`、`features` 两项（复用既有判据，零改动）；先红 → 转绿
- [ ] 3.5 成本口径（seam ⑤ 计量）：一次运行两种模型时，估算按每次调用模型的 `[pricing]` 求和，不等于「单一模型 × 总 token」（判据：两个数不相等，且前者等于逐调用求和）；先红 → 转绿

## 4. 收尾

- [ ] 4.1 真实端点验收（记录 `docs/verification/team-model-tiering-real-endpoint.md`）：同一 provider 的两个模型（如 `deepseek-chat` / `deepseek-reasoner`）各绑一个 preset，跑「根会话建一个成员 → 成员的 `model/request.model` 是绑定的那个、父不是」；端点只给一个模型时保持 BLOCKED 并写恢复路径，**不得伪 PASS**
- [ ] 4.2 UAT 验收（记录 `docs/verification/team-model-tiering-uat.md`；独立代理跑与判决，非实现者）
- [ ] 4.3 变异测试一轮（记录 `docs/verification/team-model-tiering-mutation.md`）：按 design §5 的七个种子逐个改坏，确认每个都至少被一条判据杀死；还原前先看 `git status`
- [ ] 4.4 Learning Gate：可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`
- [ ] 4.5 归档时 sync delta 进主规格（`config-layering` / `subagent-delegation`），`openspec validate --all --strict` 全量重跑；不手改主规格假绿
