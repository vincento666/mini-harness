# skill-config design

## 形状

### 发现根与 rank

`skill_roots(workspace, environ)` 改成按「层」生成，rank 只用于同名裁决：

| 层 | 根 | rank |
|---|---|---|
| 项目（最近一层，depth 0） | `<dir>/.mini-harness/skills` | 100 |
| 项目（最近一层，legacy） | `<dir>/.minihns/skills` | 101 |
| 项目（depth d，d ≤ 20） | 同上两个根 | `100 + 2d` / `101 + 2d` |
| 项目共享（仅启动目录） | `<workspace>/.agents/skills` | 200 |
| 用户 | `$MINIHNS_HOME/skills`（默认 `~/.mini-harness/skills`） | 400 |
| 内置 | `src/mini_harness/builtin_skills` | 600 |

- 向上最多 20 层（`MAX_PROJECT_DEPTH`）：保证「任何项目技能 > `.agents` > 用户 > 内置」这条序不被深目录打破。
- 同一层里新目录 `.mini-harness` 胜旧的 `.minihns`（rank 差 1）；两者都在时只留一条。
- 同名裁决沿用既有 `(rank, path)` 比较，`Skill.path` 即来源路径，API 的 `source` 直接用它。

### 容错与告警

`_skill_at` 的失败从「静默返回 None」改成「返回 None + 一条 warning」，warning 走
`logging.getLogger("mini_harness.skills").warning`，文本含路径与原因（缺 `name`、缺 `description`、
名字不合规、frontmatter 未闭合、读取失败、策略值非法）。所有 warning 都不改变控制流：
根目录本身扫不动仍只把 `complete` 置假，启动照常。

「frontmatter 未闭合」从「读到文件尾」改成「整条跳过」：未闭合的 `---` 块没有可用语义，
硬按行解析会让 `name:` 出现在正文里的文件被误认成技能。

### 开关存储

`~/.mini-harness/skills.json`：`{"version": 1, "disabled": ["name", ...]}`。

- 缺省启用 → 只存禁用名单，写入时排序去重。
- 原子写：临时文件先 0600 再 `os.replace`，目录 0700（照 `provider_store` 的做法）。
- 坏文件 / 坏条目 → 视为空集合（全部启用）并记一条 warning；MUST NOT 崩。

### 过滤点

过滤发生在 `FilesystemSkillCatalog` 的快照（`SkillRegistry.snapshot()` 已完成同名裁决），
只按胜出者的名字丢弃。理由：否则「项目里同名技能被禁用」会让被它遮蔽的用户级同名技能顶上来——
用户禁的是这个名字，不是某一层的文件。

装配期读一次 `skills.json` 并把禁用名单交给目录组件（`session/assembly.py` 是生产侧唯一的
`FilesystemSkillCatalog` 构造点），因此目录消息、`skill` 工具、slash 命令面、`session/start.payload.skills`
与子会话继承全部同源；preset 层（`subagent.presets.*.skills.dirs`）经 `scoped()` 派生时也带着同一份名单。
`GET /skills` 走**不过滤**的 `discover_skills`，再用 `enabled` 标注，否则禁用项无法再打开。

### HTTP

- `GET /skills` → `{"skills": [{"name", "description", "source", "enabled"}]}`，按名字排序。
- `PATCH /skills/{name}` 体 `{"enabled": bool}` → 200 `{"skill": {...}}`；非布尔或缺键 400
  `INVALID_ARGUMENT`；不存在的名字 404 `SKILL_NOT_FOUND`（新词，只加法）。
- 发现根 = 宿主默认 `workspace`，没有就用宿主启动目录，与装配期 `discovery_workspace` 同源。
- 鉴权、来源栅栏、限流全部复用既有 guard；`PATCH` 已在变更类方法表里。

### 第二批：内置技能与技能管理

### 内置技能的落位与资产边界

`skill-creator` 整包放在 `src/mini_harness/builtin_skills/skill-creator/`，`_scan` 只认
`<name>/SKILL.md`，所以 `scripts/` 与 `_meta.json` 不会被递归成技能，也不再产生额外告警。
包里的 `scripts/*.py` 是**技能资产**：门禁的 ruff 与 `mypy --strict` 照跑（已修到零告警），
只有覆盖率 `omit`（`harness` 的测试不导入它们；与 `docs/tools/*.py` 同理）。

副作用要写清：内置技能一进目录，**每个会话的日志都会多一条 `user/message`（`source:
skill-catalog`）**，且 `session/start.payload` 多一个 `skills` 键。既有判据分两类处理——列表类把
内置项写进期望值，计数类按 `source` 剔掉目录消息再判；`test_skill_catalog` 的「空目录」判据
改成只看项目/用户层，内置层另有专属判据。MUST NOT 为了迁就测试把内置技能设成
`disable-model-invocation`（那会让模型看不见它）。

### 层标记、详情与导入

- `layer` 直接取 `Skill.source`（`project` / `project-shared` / `user` / `bundled` / `preset:<id>`），
  壳层只做中文映射；`source` 仍是 `SKILL.md` 的路径。
- 详情复用 `read_skill_body`（与 `skill` 工具同一条读取与 32 KiB 截断），正文按需拉、壳里缓存。
- 导入只接受**本机绝对路径**：不接收浏览器字节，避免 multipart 与更大体量上限；形状先钉死
  （单顶层 kebab-case 目录、`..`/绝对路径/符号链接/根上文件一律拒、解压 ≤4 MiB、≤200 文件），
  先写盘再发现，过不了发现就撤目录——不留半成品。目标固定用户级，不覆盖同名（409）。
- 不做「打开所在目录」「新建」「删除」：前者依赖桌面会话且多一个 OS 副作用面，后两者要么与
  「导入 + `init_skill.py`」重叠，要么需要确认交互与内置只读判定，单独一个 change 更合适。


## 壳

- `runtime/types.ts`：`SkillView` / `SkillList` / `SkillDetailResponse`。
- `runtime/controller.ts`：`listSkills()` / `patchSkill()` / `getSkill()` / `importSkill()`。
- `stores/app.ts`：`skills` / `skillsError` / `skillsLoading` / `loadSkills()` / `setSkillEnabled()` /
  `importSkill()`；正文不进 store，展开时由组件按需拉并缓存。
- `components/SkillsSettings.tsx`：独立组件，自己拉列表；行内层徽标 + `checkbox` + 路径 + 描述 +
  「详情」，顶部「重新扫描」与「按路径导入」。
- `SettingsPanel.tsx`：只加 `TABS` 一项与一个 `<section>` 挂载；不碰「审批与沙箱」段。

## seam 与测试策略

| seam | 判据 |
|---|---|
| ② 工具注册与管线 | 禁用的技能不在目录消息里、`skill` 工具对它是 `TOOL_ARGS_INVALID`；内置项在目录里且可禁用 |
| ③ 文件工具契约 | 走 `discover_skills`：多级优先级、更近项目目录胜出、来源路径、坏文件跳过、内置 rank 600 |
| ⑥ CLI 黑盒 / 宿主 | `GET /skills`（含 `layer`）、`GET /skills/{name}`、`PATCH`、`POST /skills/import` 的往返与错误信封；`skills.json` 的 0600 |
| 壳（vitest） | 设置页列出层徽标/name/source/enabled、开关发 PATCH、详情按需拉且缓存、导入发 POST、重新扫描重发 GET |

不新增 seam；装配层不写新判据（`global_roots` 的过滤由上表 ② 覆盖）。
