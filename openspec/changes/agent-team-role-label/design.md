# agent-team-role-label：design

> 基线：apply 时的 `exp/agent-team-0.1.5` tip（2026-12-25 复核时为 `3673af1`）。落点行号按 `3673af1`。

## 1. 目标与非目标

**目标**：给成员一个进程内的角色标签，让 Lead 能在 `list_agents` 里看到「谁负责哪类活」，且不改变 `protocol`、不写新 durable 事实、不改名字语义。

**非目标**：按角色投递（`agent-team-role-delivery`）；`interrupt_agent` / `team_stop` / `wait_agent` 的角色语义；role → preset / model 映射；durable 角色标签；壳面板。

## 2. 形状

### 2.1 数据（全部进程内）

```python
# loop/settings.py：和 team_member_name 同一层，进程内、不进 session/start
team_member_role: str | None = None

# session/host.py：活条目上多一个字段，和 name / preset 同一层
@dataclass
class ChildEntry:
    ...
    name: str | None = None
    preset: str | None = None
    role: str | None = None          # 新增：角色标签
    roster_root: str | None = None

# session/host.py：roster 投影多一个字段，只给进程内消费者
@dataclass(frozen=True)
class MemberView:
    ...
    role: str | None
```

- `ChildEntry.role` 不进 `ChildEntry.view()`（`GET /sessions` 仍十键）。
- `team_member_role` 不进 `session/start.payload`（`turn_loop.py` 写 payload 的地方不动）。
- 宿主重启即消失，与 roster 同一条代价（ADR-0071）。

### 2.2 传递路径

成员名字怎么到宿主，角色就怎么到宿主：

1. `TeamSpawnArgs.role` → `SubagentRequest.role`（`components.py:215`）。
2. 策略在 `_child_settings`（`tools/subagent.py`，`team_member_name=request.name` 的同一处）里写 `team_member_role=request.role`。缺省值不在这一步结算，原样透传（可能是 `None`）。
3. 宿主的 `on_child_started` 回调（`session/host.py:1323-1342`）读 `settings.team_member_role`，连同 `team_member_name`、`subagent_preset` 一起传给 `register_child_started(..., role=…)`。
4. **缺省值在登记时结算**：`role is None` → `preset or "default"`（`preset` 就是同一次登记传入的 `settings.subagent_preset`）。结算后的值写进 `ChildEntry.role`，之后不可改。

`on_child_started` 的四参回调签名（`session/delegation.py:128`）不动。

### 2.3 接口

- `TeamSpawnArgs.role: str | None = Field(default=None, pattern=MEMBER_NAME_PATTERN)`。
- `AgentMember` 加 `role_label: str | None`，`payload()` 多一个加法键 `role_label`；Lead 的 `role_label` 为 `null`。
- `register_child_started` 与 `roster_of` / `MemberView` 各加一个 `role` 字段透传，不新增函数签名之外的语义。

### 2.4 落点

| 文件 | 现状（`3673af1`） | 本 change 的改动 |
| --- | --- | --- |
| `src/mini_harness/tools/team_messaging.py:186-204` | `TeamSpawnArgs` 三字段 | 加 `role`（可选），描述补一句 |
| `src/mini_harness/tools/team_messaging.py:80-99` | `AgentMember` 六键 | 加 `role_label` |
| `src/mini_harness/components.py:215` | `SubagentRequest` 无角色 | 加 `role` |
| `src/mini_harness/tools/subagent.py` | `_child_settings` 写 `team_member_name` | 加一行 `team_member_role=request.role` |
| `src/mini_harness/loop/settings.py:162` | `team_member_name` | 加 `team_member_role` |
| `src/mini_harness/session/host.py:277-308` | `ChildEntry` 无角色 | 加 `role` |
| `src/mini_harness/session/host.py:369-401` | `MemberView` / `roster_of` | 加 `role` |
| `src/mini_harness/session/host.py:501` | `register_child_started(…, name, preset)` | 加 `role` 关键字 |
| `src/mini_harness/session/host.py:1323-1342` | `on_child_started` 读 settings | 多读一个 `team_member_role` |
| `src/mini_harness/config/assembly.py:128-131` | preset id 只校验「非空字符串」 | 加一条：id 为 `default` → `CONFIG_INVALID_VALUE` |

## 3. `default` 保留值落在共用校验器

`_preset_entries`（`config/assembly.py:100-131`）同时服务 `[subagent.presets]` 与 `[team.presets]`，它的 docstring 写明「两处不允许出现第二套规则」。检查加在 preset id 校验的紧后面：

```python
if preset_id == "default":
    return _invalid(f"{section} 的 id 不能是 default（保留角色值）")
```

这样三处同时生效，不写第二套：

| 入口 | 路径 | 行为 |
| --- | --- | --- |
| `[subagent.presets]` 装配 | `_presets` → `_preset_entries` | 装配失败 `CONFIG_INVALID_VALUE` |
| `[team.presets]` 装配 | `build_team_presets` → `_preset_entries` | 装配失败 `CONFIG_INVALID_VALUE` |
| `[team.presets]` 热重载 | `_candidate` → `build_team_presets` → `_preset_entries` | 候选被拒、旧表保留，记 `team.presets.reload` rejected |

理由：`team_spawn`（成员）读的是 `[team.presets]`（`tools/subagent.py:280`），没有这张表时才回落 `[subagent].preset`。只查其中一张表，另一张表里的 `default` 仍会与「无 preset 成员」的缺省标签撞值。

## 4. 语义

- **默认值（F2 已裁）**：`team_spawn.role` 缺省 = 本次生效的 preset id；没有 preset 时 `"default"`。「生效」以登记进活条目的 `preset` 为准。
- **非法标签**：不合模式 → 既有 `TOOL_ARGS_INVALID`，不创建子会话、不写日志。
- **角色不是身份**：可重复、不参与 `TEAM_NAME_TAKEN`。
- **错误词**：本 change 不新增任何结果词。
- **冻结面**：`GET /sessions` 十键、`session/start` 键集、事件词表、`protocol` 全部不变。
- **代价**：既有部署若有一个叫 `default` 的 preset，升级后装配失败，需要改名。

## 5. seam 与测试策略

只写在既有缝上，不新增缝：

| # | seam | 判据 | 测试文件 |
| --- | --- | --- | --- |
| S1 | ⑦ 委派 | 标签随 spawn 进活条目；缺省结算 | `tests/test_team_role_label.py` |
| S2 | ⑦ 委派 / ④ 日志 | 不落盘：`session/start` 无角色键、十键不变、子日志字节相同 | 同上 |
| S3 | ⑦ 委派 | `list_agents` 的 `role_label`；既有键不变 | 同上 |
| S4 | ② 装配 | `default` 保留值：两张表各一条、热重载一条 | `tests/test_subagent_presets.py`、`tests/test_team_presets.py`、`tests/test_team_preset_catalog.py` |
| S5 | ⑥ 冻结面 | `protocol=1`、事件词表不变、十键不变、`ToolOutcome` 仍 39 词 | `tests/test_event_vocabulary.py`、`tests/test_cli_host_protocol_surface.py`、`tests/test_tool_registry.py` |

**坏法清单（变异种子）**：① 缺省标签不结算（`ChildEntry.role` 留 `None`）→ S1 的缺省两条红；② 缺省值在 `_child_settings` 里提前结算 → S1 的「生效 preset」判据红（无 Team 表时回落 `[subagent].preset` 的情形）；③ `role` 顺手写进 `ChildEntry.view()` 或 `session/start` → S2 红；④ `team_member_role` 进了 `session/start.payload` → S2 红；⑤ `role_label` 覆盖了既有 `role` 键 → S3 红；⑥ `default` 检查只加在 `[subagent.presets]` 的入口 → S4 的成员表那条红；⑦ 允许 `presets.default` 装配通过 → S4 红；⑧ 热重载候选含 `default` 时换上了新表 → S4 的热重载那条红；⑨ 角色参与了名字唯一性判断 → S1 的「角色可重复」红。

## 6. 已裁分叉（人裁）

- **F2 已裁**（2026-12-23）：无 preset 时缺省标签 `default`，且 `default` 是保留角色值，重名按装配期拒绝。
- **F3 已裁**（2026-12-23）：读面键是 `role_label`，既有 `AgentMember.role` 一字不动。
- **2026-12-25 人裁**：`default` 检查落在共用校验器 `_preset_entries`，不另起一套；角色经 `team_member_role` 传递，不动回调签名。

## 7. 已知代价

1. **标签不跨重启**：宿主重启后角色全消失。与 roster 同族（ADR-0071），阶段二把标签 durable 化。
2. **`role_label` 与 `role` 两个词并存**：模型可能混淆。缓解只能是描述文案。
3. **`preset` 不能叫 `default`**：唯一会打到存量配置的一条。

## 8. ADR

apply 前立一份 ADR，记三条代价：角色标签只在进程内；`preset` 不能叫 `default`；读面上 `role_label` 与 `role` 并存。编号按 proposal 的规则在 apply 时取。

## 9. DSH 对齐

见 `docs/verification/agent-team-role-addressing-dsh-review.md`。
