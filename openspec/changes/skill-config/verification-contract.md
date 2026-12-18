# skill-config：验证契约

**日期**：2026-12-17。本页是实施契约（propose 时立），判决在收尾四项。

## 0. 目标与证据等级

**一句话目标**：把 skill 文件夹放进约定目录就能被发现，坏文件只告警不阻断，并在设置页逐条开关。

**可观察行为（按层）**：

1. **多级发现（pytest，③）**：用户级 `$MINIHNS_HOME/skills/`；项目级从发现根向上逐级取 `.mini-harness/skills/` 与 `.minihns/skills/`；更近的项目目录胜出，同目录新根胜旧根；`Skill.path` 是来源 `SKILL.md` 绝对路径。
2. **容错（pytest，③）**：缺 `name` / 缺 `description` / 名字不合规 / frontmatter 未闭合 / 读不出 → warning + 跳过，同一根下的好技能仍进清单，会话照常启动。
3. **启用开关（pytest，②③）**：`~/.mini-harness/skills.json`（0600）只存 `disabled`；缺省全部启用；坏文件按全部启用 + warning；禁用后目录消息、`skill` 工具、命令面都没有它；禁用名字不复活被遮蔽的层。
4. **端点（pytest，⑥）**：`GET /skills` 回 name/description/source/enabled（含禁用项）；`PATCH /skills/{name}` 往返、重启后保持；404 / 400 且不写盘；`/health.protocol == 1` 且 `capabilities` 键集合不变。
5. **设置页（vitest + tsc）**：技能页独立组件，切到该页即 `GET`（未切到不发请求），行显示来源/描述/勾选态；开关发一次 `PATCH` 且不重拉整表；失败保留原状态并显示错误；重新扫描重发 `GET`；空列表是空态不是错误。

**证据等级**：1–4 = 跑到（pytest 真实进程 / 临时目录）；5 = 跑到（vitest jsdom）；真实端点与 UAT 见收尾文档。

**判据钉「值」不钉「形状」**：每条判据先列坏法清单，再写具体断言（名字列表、rank 值、文件权限位、响应字段值、请求次数）。

## 判据（按行为）

| 行为 | 坏法清单 | 断言（值） |
|---|---|---|
| 1 多级发现 | 只扫启动目录不向上；更远目录胜出；新旧根同 rank 时旧根胜；`source` 报层名不报路径 | 祖先两层的技能都在清单里；同名时 `path` 落在更近那一层；同目录只留一条且 `path` 含 `.mini-harness/skills`；`path` 是绝对路径且以 `SKILL.md` 结尾 |
| 2 容错 | 坏文件抛异常；未闭合 frontmatter 把正文里的 `name:` 当技能；坏文件把同目录好技能挤掉 | 发现结果名字列表等于 `["good"]`；`caplog` 里有一条 warning 且文本含坏文件路径；会话装配不抛 |
| 3 开关 | 默认禁用；坏文件崩；禁用项仍进目录消息 / 工具可调；禁用后回落到被遮蔽的层 | 无 `skills.json` 时 `enabled` 全 `true`；`disabled` 含 `tdd` 时目录消息不含 `tdd`、`skill("tdd")` 是 `TOOL_ARGS_INVALID`、`GET /skills` 里 `tdd.enabled === false`；项目/用户同名且禁用时清单里没有该名字；文件权限 `stat.S_IMODE == 0o600` |
| 4 端点 | 端点回 500；`PATCH` 写盘前不校验；404 也写盘；列出时把禁用项隐藏；`protocol` 变化 | `GET` 回 200 且 `skills` 按名字升序、每条四键；`PATCH` 200 且 `skill.enabled` 与新 `GET` 一致；404 `SKILL_NOT_FOUND` 后 `skills.json` 不存在；400 `INVALID_ARGUMENT` 后文件内容不变；`/health` 的 `protocol == 1` 且 `capabilities` 键集合与改动前相同 |
| 5 设置页 | 挂载前就发请求；开关不发 `PATCH`；成功后整表重拉；失败照改 UI；空列表报错 | fetch 调用序列：`["GET /api/skills"]`；点击开关后追加 `PATCH /api/skills/review` 且 `GET` 计数仍 1；404 后 checkbox 仍 `checked` 且 `skills-error` 有文本；`skills-rescan` 点击后 `GET` 计数 +1；空列表时 `skills-empty` 存在且 `skills-error` 不存在 |

## 坏法清单（变异种子）

1. 向上查找只走一层（改 `MAX_PROJECT_DEPTH` 或 `_ancestors` 提前 break）。
2. 同目录新根 rank 不小于旧根（交换 100/101）。
3. 过滤放在同名裁决之前（禁用项目级会让用户级顶上来）。
4. 禁用直接删条目而不是在合并后过滤（`GET /skills` 少了禁用项）。
5. `skills.json` 缺省当「全部禁用」。
6. `_frontmatter` 把未闭合块按行解析。
7. `PATCH` 先写盘后校验名字。
8. 壳的开关成功后重拉整表而不是用响应更新。

## 不验什么

- 不验技能热更新（已装配会话不改目录，非目标）。
- 不验技能编辑 / 新建 / 删除 / 远程源（非目标）。
- 不验 `POST /sessions` 自带 `workspace` 时的项目技能差异（设置页只反映宿主默认根，已记风险）。
- 不验审美与像素观感（UAT 观察表）。
