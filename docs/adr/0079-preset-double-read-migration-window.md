---
status: accepted
---

# 迁移窗口内 preset 双读：`[team.presets]` 优先，`[subagent.presets]` 标 deprecated

（编号：0078 已被 N2 的 win32 覆盖率 ADR 占用并保留，本 ADR 顺延 0079。）

用户 02:00 裁决（D1）把 O1 的「一旦写了 `[team.presets]`，它就是成员 preset 的唯一来源」放宽为一个**有时间边界的迁移窗口**：两表并存时**双读**——`[team.presets.<id>]`（v2，规范名）优先，`[subagent.presets.<id>]`（v1，deprecated）只补 v2 没有定义的缺口，且缺口仍必须落在 `[subagent] allowed_presets` 这道既有白名单里（双读不扩大授权）；没有 v2 表时不造合并表，成员照 C-10 逐点回落 v1 策略，行为与本次改动之前相同。窗口内每次装配在 stderr 追加一行 `config.preset_deprecated`（列 v1 的全部 id 与去向 `[team.presets]`），同名 id 每个再追加一行 `config.preset_conflict`；两者都是进程级告警，**不写会话日志、不新增 durable 事件、`protocol` 仍 `1`**，热重载的候选复用同一把合并尺但不重复告警。装配期唯一的接线是把 `[subagent]` 节传进 `build_team_presets`（`legacy=layered.subagent`）——`session/assembly.py` 是唯一持有该节的入口。窗口在部署配置里不再有 `[subagent.presets]` 后关闭：届时删掉合并与告警，只留 `[subagent.presets.*].model` 那条既有迁移提示。`openspec/changes/team-model-tiering` 的 delta 已在本 change 内改写：`config-layering` 的「成员 preset 来自部署的 Team 预设表」从「唯一来源」改成迁移窗口内双读、「旧表独有的 id 不被选中」拆成「白名单内仍可派生」与「白名单内不可选」两个场景，并新增「迁移窗口的 preset 告警只出在装配期」；`subagent-delegation` 的「唯一来源」同句同步。

Considered options：坚持 O1 单源——否，部署加一张 `[team.presets]` 的瞬间 v1 独有的成员就不可派生，只能一次性搬完，与用户裁决冲突；双读但不设白名单门（v1 全部 id 进合并表）——否，那是把 C-10 的可选面从 `allowed_presets` 放宽成「写了就能选」；双读且 v1 覆盖 v2——否，v2 是规范名；退成「v1 只读兼容 + v2 新写」——不需要，两处都只是配置读取，不引入第二套写路径。

Cost：① 窗口内同一个 id 在两个入口可能给出不同工具面（普通 `subagent` 仍只读 v1 表）——这是 O1 就有的分叉，双读没有消除它，只是让成员侧不再因为写 v2 而丢 v1 条目；② 告警只在 stderr，会话日志与重放看不到，事后只能从部署侧日志追；③ 合并表的 `revision` / `config_hash` 现在也覆盖 v1 缺口，混合部署与纯 v2 部署的同名配置哈希不同（预期，且已派生成员不回读）；④ 窗口没有自动截止日，靠「v1 表清空」这条人工信号，残留代码要等后续 change 删；⑤ 热重载沿用合并尺，装配期已授权的 v1 缺口若在候选里消失，仍按既有语义保持上一张好表而不是静默缩表；运行中缩表不受支持，需新开会话 + 清理 `allowed_presets` 中只指向 v1 的 id；⑥ 迁移窗口内 `[subagent] allowed_presets` 仍是 v1 表的白名单，往里写只存在于 v2 的 id 会按 C-10 既有校验以 `INVALID_ARGUMENT`（退出码 2）失败，搬表时要先删掉这些 id 或保留其 v1 定义。
