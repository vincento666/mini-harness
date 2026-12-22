# team-preset-hot-reload：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交
> 最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-21）**：O1 / O2 已裁（`[team.presets.*]`
> 为唯一规范名、ADR-0076 已落）；实现按 PR 体积上限（≤400 改动行、≤20 文件）拆成 propose
> 三段 + 实现五支，依次叠加：`-propose-spec`（proposal/tasks/spec delta）、`-propose-design`、
> `-propose-uat`、`-o1-config`（配置源与校验器）、`-o1-bind`（成员派生读新表）、
> `-catalog`（目录与整表校验）、`-wiring`（派生门快照与子 config_hash）、`-docs`（ADR、
> 文档增量、候选与授权场次）。propose 三段的内容与 `e670382` 逐字一致，基座是
> `exp/agent-team-0.1.5@7df16aa`。
> `model` 字段不在基线（D4 仍是 propose），4.3 随 D4 补验，本实现不伪 PASS。
>
> **复验返修（2026-12-21）**：I3 —— 版本判据从 stat 签名改成字节哈希，同尺寸、0 / 2 ms
> 间隔的原地改写必须检出，touch 不改内容仍零行（§4.1）；I2 —— 错误码两层分工写进
> §6.3（CLI 只给 `INVALID_ARGUMENT`，`CONFIG_*` 只在核内与 rejected 行），判据两面分别
> 断言；I4 —— 删掉 `test_cancelling_a_running_child_aborts_only_that_child` 里过严的
> 「末条不是 session/end」断言，保留收尾顺序检查；I1 —— 远端只有 `docs@e416ec9`、其余七支
> 不存在，返修后重新导出 patch，推送后由复验核对最终树，不得 force。

## 0. 开工前置

- [x] 0.1 **O1 配置源裁定**：`[team.presets.*]`（用户裁定）vs C-10 落地的
      `[subagent].presets`；把结论写回本 change 的 design，并在 apply 前修正 C-10 的 spec
      delta / 实现（二选一，不得两张表并存）
- [x] 0.2 **ADR 落盘**：按 design §10 写「部署 preset 表可整表热交换、会话仍冻结」的 ADR；
      未落不 apply
- [x] 0.3 **D4 状态**：确认 `model` 字段是否已在基线；未在则本 change 只做
      tools/persona/skills 的冻结，`model` 判据随 D4/`team-model-tiering` 补验
- [x] 0.4 **C-10 基线复核**：`[team] enabled` 缺省 false、成员派生七步顺序、`MAX_MEMBERS`、
      `TOOL_ARGS_INVALID` / `TEAM_NAME_TAKEN` 词表与 `openspec/specs/config-layering/spec.md`
      的当前文本逐条对上
- [x] 0.5 **O2–O5 裁定**：授权冻结（A1）、校验范围（V1）、触发器（T1）、可观测（O1）写回
      design §7；未裁项不进入 apply

## 1. 配置源与整表校验（seam ⑥ CLI 黑盒 / 配置层）

- [x] 1.1 `[team.presets.<name>]` 字段形状 + 启动期校验；判据：不写该表时全量既有判据零
      回归；写了未知子键 / 坏工具名 / 坏 skills 形状 → 退出码 2、`CONFIG_*`、无新日志
- [x] 1.2 `[team]` 段接受 `presets`，`enabled` 缺省 false；判据：`[team] enabled = true` 但
      无 `presets` 时与 C-10 落地版逐点相同
- [x] 1.3 启动与重载共用同一个校验/编译函数；判据：同一份坏表在启动与重载得到同一个
      `code` + 键路径（不许两套规则）
- [x] 1.4 重载候选非法 → 旧表继续；判据：一条 preset 坏、另一条好时，下一次派生仍用旧表，
      好条目也不生效（I2）
- [x] 1.5 同一内容版本只记一条错误；判据：同一坏字节重复派生 N 次，rejected 日志恰好 1 行；
      文件 touch 但内容不变 → 0 行

## 2. 派生快照与运行中不变（seam ⑦ 委派）

- [x] 2.1 `_prepare` 在深度/额度之后、preset 解析之前取一次快照；判据：合法重载后下一次
      派生的子工具表/persona/skills 是新值，父会话与已派生成员逐字不变
- [x] 2.2 子环境不持有 catalog、不在轮循环回读；判据：成员 `idle` 唤醒开新轮后仍是派生
      时的工具面/persona/skills；`model/request.model` 在整份成员日志里只有一个取值（若 D4 在基线）
- [x] 2.3 子 `session/start.payload.components[subagent].config_hash` 由快照派生；判据：连续
      两次重载之间起跑的子会话仍记第一次快照的 hash（构造「派生后、起跑前又改表」的竞态）
- [x] 2.4 preset 在快照里不存在 → `TOOL_ARGS_INVALID`；判据：不建子日志、不留 roster 条目；
      深度/额度错误仍优先

## 3. 原子交换与并发（seam ⑦ / ①）

- [x] 3.1 单引用 + 一次赋值；判据：`snapshot()` 内无 `await`，交换点只有一处（code review +
      测试）
- [x] 3.2 并发两个派生跨一次交换；判据：各自工具表全旧或全新，不出现「A 工具新、B 工具旧」
      （以「一次赋值 + 旧表事后不变」的判据覆盖；没有两个并发 `team_spawn` 的确定性用例，
      单事件循环的同步 `snapshot()` 是这条判据的前提）
- [x] 3.3 文件写到一半的竞态；判据：一个派生用旧表成功、一行 rejected；下一个派生用完整新表
      成功，不出现半套生效

## 4. 授权冻结与边界（seam ⑦ / ②）

- [x] 4.1 新表必须覆盖装配期 `A0`；判据：删除 `A0` 里的 id → 整表拒绝、旧表继续
- [x] 4.2 新增 id 当前 Lead 不可选；判据：当前 Lead 选它 `TOOL_ARGS_INVALID`；新 Lead 会话
      能选中并派生
- [ ] 4.3 模型白名单 `M0` 冻结（若 D4 在基线）；判据：preset 写 `M0` 外的 model → 整表拒绝；
      重载不能给运行中的团队扩模型权限。**基线无 D4**：`model` 是 `CONFIG_UNKNOWN_KEY`
      （判据已写），本项随 D4 补验
- [x] 4.4 工具 schema 冻结：`team_spawn` / `subagent` 递归扫描无 `model` / `tier` / `auto`；
      `team_spawn` 签名与结果词不变（本 change 没改 schema 与结果词，既有判据照旧）
- [x] 4.5 无 fallback：`PROVIDER_ERROR` / `TEAM_BUDGET_EXCEEDED` 都不触发重载或换 preset；
      判据：故障/熔断前后 active revision 不变、成员日志只有一个模型（重载只由内容版本
      触发，代码里没有第二种触发点）

## 5. 可观测与零回归（seam ⑥ / ④）

- [x] 5.1 成功/拒绝日志每个内容版本恰好一行；判据：字段含 outcome、revision、code、键路径。
      `rejected` 的 code 一律 `CONFIG_*`，坏工具名的 detail 带 `[team.presets].<id>.tools`
      （UAT ISSUE-3）；`[subagent].presets` 维持 C-10 的 `UNKNOWN_TOOL_NAME` 不变
- [x] 5.2 无新 durable 事件、`protocol=1`、事件词表快照不变；判据：复用
      `tests/test_event_vocabulary.py` 与宿主协议面判据
- [x] 5.3 默认关零回归；判据：`[team.presets]` 缺失、`[team] enabled=false`、普通 `subagent`
      三类路径与基线逐点相同

## 6. 收尾

- [ ] 6.1 真实端点验收（记录 `docs/verification/team-preset-hot-reload-real-endpoint.md`）：
      同一 provider 下准备两个 preset（只读 explorer / 可写 implementer），运行中的 Lead 改表
      后建新成员，新成员工具面按新表、老成员不变；端点不具备条件时保持 BLOCKED 并写恢复路径，
      **不得伪 PASS**
- [ ] 6.2 UAT 验收（记录 `docs/verification/team-preset-hot-reload-uat.md`；独立代理跑与判决，
      非实现者）
- [ ] 6.3 变异测试一轮（记录 `docs/verification/team-preset-hot-reload-mutation.md`）：按 design
      §8 的十个种子逐个改坏，确认每个都被至少一条判据杀死；还原前先看 `git status`
- [ ] 6.4 Learning Gate：可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱；
      没有就写 `NO-PROMOTION`
- [ ] 6.5 归档时 sync delta 进主规格（`config-layering` / `subagent-delegation`），
      `openspec validate --all --strict` 全量重跑；不手改主规格假绿
