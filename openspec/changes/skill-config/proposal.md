# skill-config：多级技能发现与启用开关

> 基线：`integration/nightly-2026-12-17` @ `9709099b`。分支 `change/skill-config`。

## 做什么

让人把自己的 skill 文件夹放进约定目录就能被识别，并在设置里开关。

- **多级发现**：用户级 `$MINIHNS_HOME/skills/<name>/SKILL.md`（默认 `~/.mini-harness/skills/`）；项目级从启动目录**向上逐级**找 `<dir>/.mini-harness/skills/<name>/SKILL.md` 与既有的 `<dir>/.minihns/skills/<name>/SKILL.md`；同名 skill 取更具体的一层（项目 > 用户 > 内置），更近的项目目录胜更远的；每条记录带来源路径。
- **容错**：frontmatter 缺 `name` / `description`、frontmatter 未闭合、单个文件读不出——一律记一条 warning 后跳过，MUST NOT 让会话启动失败。
- **启用开关**：宿主持久化到 `~/.mini-harness/skills.json`（0600，形如 `{version, disabled:[name]}`），缺省全部启用；禁用的 skill 不进模型目录、`skill` 工具与命令面。
- **端点**：`GET /api/skills` 回 `{skills:[{name, description, source, enabled}]}`；`PATCH /api/skills/{name}` 体 `{enabled}`，回 `{skill}`。都是加法，`protocol` 仍 `1`。
- **设置界面**：设置新增「技能」页（独立组件 `SkillsSettings.tsx`）：来源路径、描述、启用开关、重新扫描，并写明三个投放目录。

## 第二批：内置 skill-creator 与技能管理缺口

**内置层**：`skill-creator`（创作/校验/打包技能的元技能，来自用户提供的 `skill-creator.zip`）落进包内
`src/mini_harness/builtin_skills/`，走既有发现路径、rank 600、来源 `bundled`；项目/用户同名技能照旧胜出，
禁用逻辑对它一视同仁。包里的 `scripts/` 只被当作技能资产（不递归发现、覆盖率不计），但 ruff 与
`mypy --strict` 照跑，所以没有为它新开 lint/类型例外。

**先列缺口（按现有实现）**：

| 缺口 | 现状 | 这一批做没做 |
|---|---|---|
| 来源标记 | 只有路径，看不出内置/项目/用户 | **做了**：`GET /skills` 加 `layer`，设置页显示层徽标 |
| 查看详情 | 只有 `description`，正文要自己开文件 | **做了**：`GET /skills/{name}` 回剥掉 frontmatter 的正文，设置页按需展开 |
| 导入 zip | 只能手动解压到目录再重新扫描 | **做了**：`POST /skills/import`（按路径、单顶层目录、拒 `..`/符号链接/超限、不覆盖同名、不合格回滚） |
| 重新扫描 | 已有 | 复用 |
| 打开所在目录 | 无 | **没做**：宿主可能在远端/无桌面（`xdg-open` 静默失败），且多一个 OS 副作用面；用户可从详情里的路径自己开 |
| 新建 | 无 | **没做**：与「导入 + `init_skill.py`」重叠，且要先定模板与命名策略（属产品决策） |
| 删除 | 无 | **没做**：破坏性操作要确认交互与「内置层只读」判定，单独一个 change 更合适 |

**取舍**：只做「看得见（layer/详情）+ 进得来（导入）」这一组最小闭环，三者都只加宿主端点与壳层，
不碰内核协议（`protocol` 仍 1）。导入只接受本机绝对路径、不接收浏览器上传字节——上传要 multipart 与
更大的体量上限，留到有真实需求再说。

## 不做什么

- 不做技能热更新：开关在**下一次发现**（新会话 / 重新扫描）生效，已装配的会话不改目录。
- 不做技能编辑 / 新建 / 删除，不做市场与远程源；目录里放文件夹仍是唯一入口。
- 不暴露凭据类字段，不加新的事件类型，不改 `session/start.payload.skills` 形状。
- 不改 `SettingsPanel.tsx` 里「审批与沙箱」段（含 0.1.5 线要加的「允许联网」段），只加一个 tab 与一行挂载。
- 不改 CLI `--workspace` 语义：发现根仍是「显式 workspace，否则启动目录」。

## DSH 对照

- **DSH 这么做**：技能 provider 按 scope 层注册，近层同名直接胜出（`docs/dsh-reference/` 只有索引，未取一手赋值点）。
- **mini 版简化**：不引入 provider 生命周期与热更新，仍是一次装配一次快照；「向上逐级找项目目录」是 mini 自选的便利性扩展，DSH 侧未取得一手依据。启用开关不在 DSH 技能面内，属 mini 自定，收在 `~/.mini-harness/skills.json`。

## 风险与代价

- 向上查找会把父目录的项目技能带进更深的子目录会话；同名裁决按「更近者胜」写死，跨仓嵌套时的预期要写进文档。
- `skills.json` 只存禁用名单：文件损坏时按「全部启用」处理（fail-open 到可用），与「默认启用」一致，但会丢掉用户的禁用意图。
- 设置页只反映宿主默认发现根（`--workspace` 或宿主启动目录）；每次 `POST /sessions` 自带的 `workspace` 会看到不同的项目技能，这个差不在本 change 收敛。
