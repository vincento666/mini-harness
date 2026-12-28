# team-model-tiering：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。基线：本分支从
> `change/team-model-tiering-v2` 拆出 P1/P2 两段——`[team.presets.*]` 的表形状、整表校验器
> `_preset_entries`、`TeamPresetCatalog` 与装配接线已在 P1/P2 落地；`model` 一位的线路生效与
> 收尾四项不在本分支。
> **状态（2026-12-24）**：P1（配置位、整表校验、派生读表）与 P2（`TeamPresetCatalog` 与装配接线）
> 已落地；P3（`rejected` 事件形状与热重载语义，交 `change/team-preset-hot-reload`）与 P4（线路生效
> `rebind_model`、模型绑定判据、收尾四项）未开工。**勾选口径：代码与判据都在本分支才勾**；只有代码、
> 判据随 P3/P4 的，留未勾并在括号里写明。
> **门禁基线**：当前 exp 头 `d8cbbade` 的 `openspec validate --all --strict` 是 **23 绿 / 30 红（53 项）**。
> 本分支实测 22 绿 / 30 红（52 项），红集与基线逐条相同（零新增红）；少的一条是 exp 已合入、本分支
> 尚未接入的 `change/main-gate-fix`。

## 0. 开工前置

- [x] 0.1 D4 的三条硬边界已由用户拍板（2026-12-21）：preset 表即白名单 / mock 下写 `model` 直接失败 / 装配期拒绝；`docs/agent-team/03-decisions-and-risks.md` 的 D4 状态已改为已拍板
- [x] 0.2 基线：本分支自 v2 拆出，`[team.presets.*]` 的表形状与整表校验器 `_preset_entries` 在 P1 落地，`TeamPresetCatalog` 与装配接线在 P2 落地；两者不再重复实现
- [x] 0.3 F1–F5 已裁并写回 design §6
- [x] 0.4 C-08 的会话级预算已在基线（`TEAM_BUDGET_EXCEEDED` 在 `STOP_REASONS`）
- [x] 0.5 UAT 骨架按新形状重写（`[team.presets.*].model`，去掉 `allowed_models`）

## 1. 配置位与装配期校验（seam ⑥ 黑盒 / 配置层；P1）

- [x] 1.1 `_PRESET_KEYS` 加 `model`；`_preset_entries` 收 `models_allowed` 与 `models`，并让 `TeamPresetEntry.model` 进 `facts()`（判据：`tests/test_team_presets.py::test_the_team_presets_table_is_accepted_and_compiled`、`::test_bad_team_presets_are_config_failures` 钉住「表能编出来」与「未知键仍拒」；`model` 取值的断言见 2.3）
- [ ] 1.2 形状失败：非字符串 / 空串 / 纯空白 → `CONFIG_INVALID_VALUE`，`detail` 点名 preset（实现已在 `_preset_entries`；三种输入的判据在 `tests/test_team_model_tiering.py`，本分支未带，随 P4 补）
- [ ] 1.3 mock 下写 `model` → `CONFIG_INVALID_VALUE`（实现已在 `build_team_presets` 与 `TeamPresetCatalog` 的候选校验；判据随 P4 补）
- [x] 1.4 `[subagent.presets.<name>].model` → `CONFIG_INVALID_VALUE` 的迁移提示，`detail` 指向 `[team.presets.<name>]`（判据：`tests/test_team_presets.py::test_a_model_on_the_legacy_table_is_a_migration_hint`）
- [x] 1.5 `tier` / `auto` 之类仍是 `CONFIG_UNKNOWN_KEY`（判据：`tests/test_team_presets.py::test_bad_team_presets_are_config_failures` 的 `extra` 参数；键名换成 `tier` / `auto` 时走同一条未知键闸）
- [ ] 1.6 CLI 黑盒：mock + `model` → 退出码 2、stderr 含 `INVALID_ARGUMENT`、`sessions/` 下无日志（判据随 P4 补）

## 2. 派生期快照（seam ⑦ 委派）

- [x] 2.1 成员 preset 有 `model`：子 `model/request.model` 是该值，`provider` / `base_url` / `api_key_env` 与父逐字相同，且 HTTP 请求体发的是绑定值（判据：`tests/test_team_model_tiering.py::test_the_member_request_body_carries_the_bound_model`，只认假端点收到的请求体）
- [x] 2.2 成员 preset 无 `model`：子 `model/request.model` 等于父（判据：`tests/test_team_model_tiering.py::test_a_member_picks_the_live_provider_after_a_runtime_switch` 的 `reviewer` 那一支——继承的是活实例的模型）
- [ ] 2.3 `TeamPresetEntry.facts()` 每档带 `model`，`revision` / `config_hash` 随绑定变化（`facts()` 已带该字段；「只改 `model` → revision 变」的判据随 P4 补）
- [ ] 2.4 快照语义：改表后新派生用新模型、已派生成员的日志与 `components` 不变（整表交换与「失败保持上一张好表」已有判据：`tests/test_team_preset_catalog.py`、`tests/test_team_presets.py::test_a_broken_new_table_keeps_the_last_good_table`；「新派生用新模型」那一半依赖 P3 的重载语义，随 P3/P4 补）
- [x] 2.5 线路上的模型：派生期按绑定 `model` 克隆 live provider（`rebind_model`），假端点收到的请求体 `model` 是绑定值、`Authorization` / 路径 / `reasoning_effort` 随父；父会话与兄弟成员都不串（判据：`tests/test_team_model_tiering.py` 的四个用例，另 `test_with_model_copies_every_endpoint_fact` 钉 `transport` / `proxy` / `timeout_s` 逐项透传）

## 3. 冻结面与解耦（seam ② 工具管线 / ⑥ 黑盒 / ① 回合循环）

- [ ] 3.1 工具 schema 无模型字段：`subagent` / `team_spawn` 的入参 schema 递归扫描不到 `model` / `tier` / `auto`（判据随 P4 补）
- [ ] 3.2 解耦：只改 preset 的 `model` 时，子 `session/start.tools`、`turn/start.sandbox` / `approval`、`max_steps` 逐字不变（判据随 P4 补）
- [ ] 3.3 无退路：被 `TEAM_BUDGET_EXCEEDED` 收尾的成员日志里 `model/request.model` 只有一个取值（判据随 P4 补）
- [x] 3.4 事件词表快照不变（无 `model/selected`），`protocol=1`、`features` 两项（复用 `tests/test_event_vocabulary.py`，零改动、全绿）

## 4. 收尾（P4）

- [ ] 4.1 真实端点验收（记录 `docs/verification/team-model-tiering-real-endpoint.md`）：同一 provider 的两个模型（如 `deepseek-chat` / `deepseek-reasoner`）各绑一个 preset，跑「根会话建一个成员 → 成员的 `model/request.model` 是绑定的那个、父不是」；端点只给一个模型时保持 BLOCKED 并写恢复路径，**不得伪 PASS**
- [ ] 4.2 UAT 验收（记录 `docs/verification/team-model-tiering-uat.md`；独立代理跑与判决，非实现者）
- [ ] 4.3 变异测试一轮（记录 `docs/verification/team-model-tiering-mutation.md`）：按 design §5 的八个种子逐个改坏，确认每个都至少被一条判据杀死；还原前先看 `git status`
- [ ] 4.4 Learning Gate：可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`
- [ ] 4.5 归档时 sync delta 进主规格（`config-layering` / `subagent-delegation`），`openspec validate --all --strict` 全量重跑；不手改主规格假绿

## 5. P3 交付项（不属于本 change 的实现面）

- [ ] 5.1 `rejected` 事件的 event 名、字段、出口（进程日志 / 结构化 sink）与去重键随 P3 `change/team-preset-hot-reload` 的规格交付；本 change 只钉「失败保持上一张好表、不回落旧表」，不在本 delta 定义该事件形状（design §3 第 3 条）

## 6. D1 迁移窗口（preset 双读，分支 `change/d1-preset-double-read`，PR #201）

D1 是同一份 delta 上的一次交付，不另立 change：它要 MODIFIED 的 Requirement 只存在于本 change 的 delta 里，主规格尚未 sync，另开 change 会让 MODIFIED 头找不到宿主。

- [x] 6.1 迁移窗口的机制与代价：ADR [0079](../../../docs/adr/0079-preset-double-read-migration-window.md)（v2 优先、v1 只补 `allowed_presets` 白名单内的缺口、不扩大授权、告警只在装配期）
- [x] 6.2 delta 改写：「成员 preset 来自部署的 Team 预设表」由「唯一来源」改成「迁移窗口内双读」，`subagent-delegation` 的同句同步；新增「迁移窗口的 preset 告警只出在装配期」
- [x] 6.3 装配面判据（seam ② / ⑦）：`tests/test_team_presets.py` 的双读 6 条 + 「两入口同码同文案」+ 热重载同尺
- [x] 6.4 进程面判据（seam ⑥）：`tests/test_cli_config.py::test_the_legacy_preset_table_warns_on_stderr`（退出码 0 + stderr 两行告警）
- [x] 6.5 `openspec validate team-model-tiering --strict` 与 `--all --strict` 的新增红为 0（head 与 base `exp/agent-team-0.1.5@1ccbb6e` 的失败集合逐项相同：23 passed / 30 failed）
- [x] 6.6 `src/mini_harness/session/assembly.py` 的 `legacy=layered.subagent` 两行（L455 注释 + L462 实参）：白名单已由用户批准（选项 A，两处白名单都补），无行为变更，见 ADR-0079 与 PR #201 正文「装配层的两行」
- [x] 6.7 验收记录落盘（`docs/verification/`，收尾证据、不是产品代码）：变异一轮 `d1-preset-double-read-mutation.md`（4/4 杀死）；UAT `d1-preset-double-read-uat.md` U1–U4 全 PASS（U4 期望已按用户 2026-12-26 裁决修订为 ADR-0079 语义，原骨架「重载后缩回 v2」作废，首轮 ISSUES 记录保留）；真实端点 `d1-preset-double-read-real-endpoint.md` PASS（5/5）；Learning Gate L-202/L-203 落 `docs/lessons.md`；证据分支 `evidence/d1-preset-double-read-6.7@0acd84e`
