# skill-config UAT（场次与观察表）

**状态**：骨架（propose 时立，apply 后由独立代理跑并独立判决）。执行者与判决者都不是实现者。
**前置**：`change/skill-config` 分支；宿主可起（`minihns host --http --port <free>`）；壳构建产物可用。

## 场次

| # | 场次 | 前置 | 观察 |
|---|---|---|---|
| U1 | 用户级技能被发现 | 在 `$MINIHNS_HOME/skills/uat-demo/SKILL.md` 放一个合法技能 | 设置 →「技能」出现 `uat-demo`，来源指向该路径，默认勾选 |
| U2 | 项目级多级发现 | 在启动目录与上一层各放一个同名同描述不同的技能，另放一个只在上层的技能 | 同名只出现一次且来源是更近那一层；上层独有的也出现 |
| U3 | 坏文件跳过 | 放一个缺 `description` 的技能目录、一个未闭合 frontmatter 的 `SKILL.md` | 两者都不在列表；新会话仍能正常开始；宿主日志/终端有一条 warning |
| U4 | 开关生效 | 关掉某个技能后新建会话 | 新会话的模型目录消息里没有该技能；`/` 命令面也没有它；重新打开后下一会话恢复 |
| U5 | 关闭后设置页仍列出 | U4 之后刷新设置页 | 该技能仍在列表且未勾选（不是消失） |
| U6 | 端点错误信封 | 用 curl 对不存在的名字发 `PATCH`；对已有名字发 `{"enabled":"yes"}` | 分别 404 `SKILL_NOT_FOUND` 与 400 `INVALID_ARGUMENT`；`skills.json` 不被创建/改写 |
| U7 | 持久化与权限 | U4 之后重启宿主，再 `ls -l ~/.mini-harness/skills.json` | 重启后仍是关闭；权限位 `-rw-------` |
| U8 | 内置技能可见可关 | 打开设置 →「技能」 | `skill-creator` 在列表里，徽标是「内置」、来源指向包内 `builtin_skills/skill-creator/SKILL.md`；关掉后新会话的目录消息里没有它 |
| U9 | 详情 | 点 `skill-creator` 的「详情」，再收起、再点开 | 首次展开出现正文（不含 frontmatter），收起后消失；再展开不重复请求（Network 面板只有一次 `GET /api/skills/skill-creator`） |
| U10 | 导入合法包 | 把任意合法技能打成 `a.zip`（单顶层目录 + `SKILL.md`），在技能页填路径点「导入」 | 列表立刻多出该技能、徽标「用户」，来源指向 `~/.mini-harness/skills/<name>/SKILL.md`；输入框清空 |
| U11 | 导入拒绝 | 再导一次同一个包；再造一个含 `../outside.txt` 的包 | 分别提示 409 `SKILL_EXISTS` 与 400 `INVALID_ARGUMENT`；用户目录里没有 `outside.txt`，同名技能不被覆盖 |
| U12 | 设置页截图 | 按 `shell/e2e/skills-settings-audit.spec.ts` 跑一次 | 产出与 `docs/verification/skill-config-settings/0{1,2}-*.png` 同形的两张图；层徽标、来源、开关、导入框都在 |

## 观察表

| # | 原始证据（命令输出 / 截图路径 / 响应原文） | 判决 |
|---|---|---|
| U1 | | |
| U2 | | |
| U3 | | |
| U4 | | |
| U5 | | |
| U6 | | |
| U7 | | |
| U8 | | |
| U9 | | |
| U10 | | |
| U11 | | |
| U12 | | |

判决只用 `PASS` / `PASS WITH FINDINGS` / `FAIL` / `PWF`（平台/环境不可用）。
