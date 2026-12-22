# team-model-tiering：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。基线
> `change/team-preset-hot-reload-impl@b080fbc`：`[team.presets.*]`、整表校验器与派生快照已在
> 那里；本 change 只加 `model` 一位。**状态（2026-12-21）**：1–3 已落地，4.1–4.4 未跑（理由见各条）。

## 0. 开工前置

- [x] 0.1 D4 的三条硬边界已由用户拍板（2026-12-21）：preset 表即白名单 / mock 下写 `model` 直接失败 / 装配期拒绝；`docs/agent-team/03-decisions-and-risks.md` 的 D4 状态已改为已拍板
- [x] 0.2 rebase 到 `change/team-preset-hot-reload-impl@b080fbc`；`[team.presets.*]` 的表形状与校验器不再重复实现
- [x] 0.3 F1–F5 已裁并写回 design §6
- [x] 0.4 C-08 的会话级预算已在基线（`TEAM_BUDGET_EXCEEDED` 在 `STOP_REASONS`）
- [x] 0.5 UAT 骨架按新形状重写（`[team.presets.*].model`，去掉 `allowed_models`）

## 1. 配置位与装配期校验（seam ⑥ 黑盒 / 配置层）

- [x] 1.1 `_PRESET_KEYS` 加 `model`；`_preset_entries` 收 `models` 并进 `TeamPresetEntry`（判据：`build_team_presets` 的条目与 `facts()` 命中；不写 `model` 时为空、既有判据零回归）
- [x] 1.2 形状失败：非字符串 / 空串 / 纯空白 → `CONFIG_INVALID_VALUE`，`detail` 点名 preset（判据：三种输入三种红）
- [x] 1.3 mock 下写 `model` → `CONFIG_INVALID_VALUE`（判据：`provider="mock"` 时红、`provider="deepseek"` 时同一份配置绿；MUST NOT 静默忽略）
- [x] 1.4 `[subagent.presets.<name>].model` → `CONFIG_INVALID_VALUE` 的迁移提示，`detail` 指向 `[team.presets.<name>]`（判据：配置层与 CLI 各一条）
- [x] 1.5 `tier` / `auto` 仍是 `CONFIG_UNKNOWN_KEY`（判据：`tests/test_cli_config.py` 的未知键用例改用 `tier`）
- [x] 1.6 CLI 黑盒：mock + `model` → 退出码 2、stderr 含 `INVALID_ARGUMENT`、`sessions/` 下无日志（判据：同一轮断言）

## 2. 派生期快照（seam ⑦ 委派）

- [x] 2.1 成员 preset 有 `model`：子 `model/request.model` 是该值，`provider` / `base_url` / `api_key_env` 与父逐字相同（判据：四个字段的断言）
- [x] 2.2 成员 preset 无 `model`：子 `model/request.model` 等于父（判据：同一形状两档各派生一次）
- [x] 2.3 `TeamPresetEntry.facts()` 每档带 `model`，`revision` / `config_hash` 随绑定变化（判据：只改 `model` → revision 变；只改工具名 → 也变；两处互不遮蔽）
- [x] 2.4 快照语义：改表后新派生用新模型、已派生成员的日志与 `components` 不变（判据：`TeamPresetCatalog` 重载 + 两次派生）
- [x] 2.5 线路上的模型：派生期按绑定 `model` 重建 provider（`rebind_model`），假端点收到的请求体 `model` 是绑定值、`Authorization` 与 `base_url` 随父（判据：真适配器 + loopback 假端点；只钉 `model/request` 会漏判——UAT 抓到过「日志一个模型、线路另一个」）

## 3. 冻结面与解耦（seam ② 工具管线 / ⑥ 黑盒 / ① 回合循环）

- [x] 3.1 工具 schema 无模型字段：`subagent` / `team_spawn` 的入参 schema 递归扫描不到 `model` / `tier` / `auto`（判据：递归扫键名）
- [x] 3.2 解耦：只改 preset 的 `model` 时，子 `session/start.tools`、`turn/start.sandbox` / `approval`、`max_steps` 逐字不变（判据：两次运行的差量只有 `model/request.model` 与 `components`）
- [x] 3.3 无退路：被 `TEAM_BUDGET_EXCEEDED` 收尾的成员日志里 `model/request.model` 只有一个取值（判据：取值集合大小 == 1）
- [x] 3.4 事件词表快照不变（无 `model/selected`），`protocol=1`、`features` 两项（复用既有判据，零改动）

## 4. 收尾

- [x] 4.1 真实端点验收（记录 `docs/verification/team-model-tiering-real-endpoint.md`）：同一 provider 的两个模型各绑一个成员 preset，跑「Lead 建一个成员 → 成员的 `model/request.model` 是绑定的那个、父不是」；端点只给一个模型时保持 BLOCKED 并写恢复路径，**不得伪 PASS**。**已跑**（独立验收，2026-12-22）
- [x] 4.2 UAT 验收（记录 `docs/verification/team-model-tiering-uat.md`；独立代理跑与判决，非实现者）。**已跑**（独立验收，2026-12-22；U7 事件计数等返修订正见该文件）
- [x] 4.3 变异测试一轮（记录 `docs/verification/team-model-tiering-mutation.md`）：按 design §5 的八个种子逐个改坏；还原前先看 `git status`。**已跑**，返修轮补 M10
- [x] 4.4 Learning Gate：可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`。**已跑**：NO-PROMOTION
- [x] 4.5 归档时 sync delta 进主规格（`config-layering` / `subagent-delegation`），`openspec validate --all --strict` 全量重跑；不手改主规格假绿。**本返修轮不执行 archive**：delta 已在分支上 `openspec validate team-model-tiering --strict` 全绿、`--all --strict` 无新增红；sync 到主规格留待归档
