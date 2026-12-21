# team-model-tiering：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-21）**：propose 已按人裁三条重写，**apply 已开工**（配置位与派发绑定）；4.1–4.4 未跑，理由见各条。

## 0. 开工前置

- [x] 0.1 D4 的三条硬边界已由用户拍板（2026-12-21）：preset 表即白名单 / mock 下写 `model` 直接失败 / 装配期拒绝；`docs/agent-team/03-decisions-and-risks.md` 的状态列由团队助理同步改判
- [x] 0.2 C-10 已在本基线（`[subagent].presets` + `allowed_presets` + `team_spawn`）；`[team]` 只接受 `enabled` / `budget`
- [x] 0.3 F1–F4 已裁并写回 design §6
- [x] 0.4 C-08 的会话级预算已在基线（`TEAM_BUDGET_EXCEEDED` 在 `STOP_REASONS`，`NO_CONTINUE_REASONS` 含它）
- [x] 0.5 UAT 骨架按新形状重写（`[subagent.presets.*].model`，去掉 `allowed_models` 与 `[team.presets]`）

## 1. 配置位与装配期校验（seam ⑥ 黑盒 / 配置层）

- [x] 1.1 `_PRESET_KEYS` 加 `model`，非空字符串被接受并进 `models`（判据：`build_subagent_policy` 返回的 `models` 命中该键；不写 `model` 时 `models` 为空、既有判据零回归）
- [x] 1.2 形状失败：非字符串 / 空串 / 纯空白 → `CONFIG_INVALID_VALUE`，`detail` 点名 preset（判据：三种输入三种红）
- [x] 1.3 mock 下写 `model` → `CONFIG_INVALID_VALUE`（判据：`provider="mock"` 时红、`provider="deepseek"` 时同一份配置绿；MUST NOT 静默忽略）
- [x] 1.4 preset 表的 `tier` / `auto` 仍是 `CONFIG_UNKNOWN_KEY`（判据：两个键各一条）
- [x] 1.5 CLI 黑盒：mock + `model` → 退出码 2、stderr 含 `INVALID_ARGUMENT`、`sessions/` 下无日志（判据：三条同一轮断言）

## 2. 派发期查表（seam ⑦ 委派）

- [x] 2.1 preset 有 `model`：子 `model/request.model` 是该值，`provider` / `base_url` / `api_key_env` 与父逐字相同（判据：四个字段的断言 + 父会话自己的 `model` 不变）
- [x] 2.2 preset 无 `model`：子 `model/request.model` 等于父（判据：同一份配置里两档各起一个子会话，一档变一档不变）
- [x] 2.3 `_deploy_facts()` 每档带 `model`，`config_hash` 随绑定变化（判据：只改 `model` → hash 变；只改工具名 → 也变；两处互不遮蔽）

## 3. 冻结面与解耦（seam ② 工具管线 / ⑥ 黑盒 / ① 回合循环）

- [x] 3.1 工具 schema 无模型字段：`subagent` / `team_spawn` 的入参 schema 递归扫描不到 `model` / `tier` / `auto`（判据：递归扫键名）
- [x] 3.2 解耦：只改 preset 的 `model` 时，子 `session/start.tools`、`turn/start.sandbox` / `approval`、`max_steps` 逐字不变（判据：两次运行的差量只有 `model/request.model`）
- [x] 3.3 无退路：被 `TEAM_BUDGET_EXCEEDED` 收尾的子会话日志里 `model/request.model` 只有一个取值（判据：取值集合大小 == 1）
- [x] 3.4 事件词表快照不变（无 `model/selected`），`protocol=1`、`features` 两项（复用既有判据，零改动）

## 4. 收尾

- [ ] 4.1 真实端点验收（记录 `docs/verification/team-model-tiering-real-endpoint.md`）：同一 provider 的两个模型各绑一个 preset，跑「根会话建一个成员 → 成员的 `model/request.model` 是绑定的那个、父不是」；端点只给一个模型时保持 BLOCKED 并写恢复路径，**不得伪 PASS**。**本轮未跑**：本任务只交代码与 mock 门禁，真实端点由验收方另起
- [ ] 4.2 UAT 验收（记录 `docs/verification/team-model-tiering-uat.md`；独立代理跑与判决，非实现者）。**本轮未跑**：实现者不得给自己判 UAT
- [ ] 4.3 变异测试一轮（记录 `docs/verification/team-model-tiering-mutation.md`）：按 design §5 的七个种子逐个改坏；还原前先看 `git status`。**本轮未跑**
- [ ] 4.4 Learning Gate：可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`。**本轮未跑**（留给 change 收尾）
- [ ] 4.5 归档时 sync delta 进主规格（`config-layering` / `subagent-delegation`），`openspec validate --all --strict` 全量重跑；不手改主规格假绿
