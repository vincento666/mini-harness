# team-preset-hot-reload：UAT 场次（骨架）

> **状态**：骨架，未跑。判据来源：`openspec/changes/team-preset-hot-reload/specs/config-layering/spec.md`
> 与 `specs/subagent-delegation/spec.md`。执行者与判决者 MUST 不是实现者（ADR-0025 / ADR-0050）；
> 只有 tty 交互、屏幕观感等真正需要人的场次才升级，先问人「继续代跑还是人来跑」。
>
> 实现基线 `exp/agent-team-0.1.5@7df16aa`，实现按 PR 体积拆成五支并依次叠加：
> `-o1-config` → `-o1-bind` → `-catalog` → `-wiring` → `-docs`（propose 文档在更早三段）。
> 本文件仍是骨架：UAT 须由独立代理执行与判决，实现会话不自证通过。

## 前置

- 一份带 `[team] enabled = true` 与至少两个 `[team.presets.*]` 的 `mini.config.toml`；
- Lead 会话保持运行，能连续多次 `team_spawn`；
- 能编辑同一个配置文件并观察进程 stderr；
- 若基线含 D4，另需同一 provider 下的两个模型名与 `[team] allowed_models`。

## 场次

### U1 合法重载只影响下一次派生

1. Lead 用 `explorer` 建成员 A，记下 A 的工具面。
2. 把 `[team.presets.explorer].tools` 增加一个工具（如 `grep`）。
3. Lead 再建成员 B，打开 B 的 `session/start` 与工具调用。

**观察**：B 的工具面含新工具；A 与 Lead 的工具面不变；stderr 只有一行 `applied`。

### U2 非法重载保持旧表且只一条错误

1. 把某条 preset 的 `tools` 写成未注册的工具名（或未知键）。
2. 连续三次 `team_spawn`。

**观察**：三次都按旧表成功；stderr 恰好一行 `rejected`，含 `CONFIG_*` 与键路径；没有半套新表。

### U3 删除装配期已授权的 preset

1. 从文件删掉 `A0` 里的一个 preset，其余不变。
2. 再 `team_spawn` 用这个 id。

**观察**：整表被拒绝；派生仍按旧内容成功；stderr 一行 `rejected`。

### U4 新增 preset 当前 Lead 不可选

1. 文件新增一个不在装配期白名单里的 preset。
2. 当前 Lead 请求它；再新开一个 Lead 会话（白名单包含它）请求它。

**观察**：当前 Lead 得到 `TOOL_ARGS_INVALID`；新 Lead 能选中并派生；当前 Lead 的工具面不变。

### U5 并发派生跨交换

1. 同时发两个 `team_spawn`，并在两者之间改两条 preset。
2. 打开两个成员的 `session/start` 与工具面。

**观察**：每个成员的事实全旧或全新，没有「工具新、persona 旧」的混合。

### U6 运行中成员完全不动

1. 成员 A 派生后，连续两次改表（tools 与 persona）。
2. 让 A 收尾进入 `idle`，再给它发消息唤醒。

**观察**：A 的工具面、persona、技能层与 `model/request.model` 始终是派生时的值；A 的 `idle` 新轮不回读。

### U7 可观测与冻结面

1. 记录重载前后新成员的 `session/start.payload.components[subagent].config_hash`。
2. 检查事件词表与 `protocol`。

**观察**：前后 hash 不同；没有新 durable 事件；`protocol=1`；`GET /sessions` 十键不变。

### U8 默认关零回归

1. 不写 `[team.presets]` 跑既有团队场次；再写 `[team] enabled = false` 跑一次。

**观察**：行为与基线逐点相同；没有 preset 重载日志；`team_*` 工具不出现。

### U9 旧键仍生效且不覆盖新表（ISSUE-1 判据）

1. 配置只写 `[subagent].presets` + `allowed_presets`（C-10 落地形态），不写 `[team.presets.*]`；
   用其中一个 id `team_spawn` 建成员 A。
2. 在同一个文件里加 `[team.presets.<同一 id>]`，tools 与旧键措辞不同；新开一个 Lead 会话
   用同一个 id 建成员 B。

**观察**：第 1 步按旧键派生成功，且**没有**任何 `team.presets.reload` 行（旧键静默映射、不额外提示，
ISSUE-1 维持 design §6.4）；第 2 步的 B 只取 `[team.presets.*]` 的工具面，旧键不覆盖新表。

## 观察表

| # | 场次 | 判据 | 实测 | 判决（PASS / FAIL / BLOCKED） | 证据 |
| --- | --- | --- | --- | --- | --- |
| U1 | 合法重载 | 新成员新工具、旧成员与 Lead 不变；一行 applied | 未跑 | 未判 | — |
| U2 | 非法重载 | 旧表继续、一行 rejected、无半套 | 未跑 | 未判 | — |
| U3 | 删除授权 id | 整表拒绝、旧内容仍可用 | 未跑 | 未判 | — |
| U4 | 新增 id | 当前 Lead `TOOL_ARGS_INVALID`、新 Lead 可选 | 未跑 | 未判 | — |
| U5 | 并发交换 | 每个成员全旧或全新 | 未跑 | 未判 | — |
| U6 | 运行中不动 | 工具/persona/技能/模型全冻结，含 idle 唤醒 | 未跑 | 未判 | — |
| U7 | 可观测 | hash 变、无新事件、protocol=1 | 未跑 | 未判 | — |
| U8 | 默认关 | 零回归、无重载日志 | 未跑 | 未判 | — |
| U9 | 旧键映射 | 旧键仍生效且零日志；写了新表后旧键不覆盖新表 | 未跑 | 未判 | — |

## 判决记录

- **执行者**：待填（非实现者）
- **判决者**：待填（非实现者，独立上下文）
- **结论**：待填（三态 PASS / ISSUES / BLOCKED）
- **失败回流**：FAIL / BLOCKED 时写恢复路径与负责人；不得在实现者会话里自证通过。
