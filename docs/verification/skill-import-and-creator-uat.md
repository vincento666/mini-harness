# skill-import-and-creator UAT（场次与观察表）

**状态**：骨架（propose 时立，apply 后由独立代理跑并独立判决）。执行者与判决者都不是实现者。
**前置**：`change/skill-import-and-creator` 分支；`npm run build` 产物可用；宿主可起（`minihns host --http --port <free>`）；用一个临时 `MINIHNS_HOME` 与临时 workspace，避免污染真实目录。

## 场次

| # | 场次 | 前置 | 观察 |
|---|---|---|---|
| U1 | 说明是一句话 | 打开设置 →「技能」 | 说明只有一句、≤ 60 字、不含 `~/.mini-harness`、`rank`、层级优先级 |
| U2 | 默认用户级导入 `.skill` | 选一个合法 `.skill` 包，不动层级 | 默认选项是「用户级」；导入后新行徽标「用户」，提示含层级；来源指向 `$MINIHNS_HOME/skills/<name>` |
| U3 | 项目级导入 `.zip` | 切到「项目级」再导入另一个合法包 | 新行徽标「项目」；文件落在 workspace 的 `.mini-harness/skills/<name>` |
| U4 | 三负例 | 分别导入缺 `SKILL.md`、frontmatter 非法、`name` 非法的包 | 三次都拒收；文案可操作、无 `INVALID_ARGUMENT`；目录里没有半成品 |
| U5 | 同名跨层冲突 | 项目级先放 `shadow-demo`，再用默认用户级导入同名包 | 出现显式冲突框；点「取消」后列表只有一行 `shadow-demo`（仍为项目级），用户级没有新目录 |
| U6 | 覆盖 | U5 改为点「覆盖」 | 包落到用户级，项目级同名副本消失，列表一行 |
| U7 | 根级 SKILL.md | 造一个根级直接是 `SKILL.md` 的 zip 导入 | 成功；落盘是 `<name>/SKILL.md`，不是散落在技能根目录 |
| U8 | 创建闭环 | 一句「帮我创建一个技能……」，模型加载 `skill-creator` 后按指引创建、校验、打包 | 产物是 `<name>.zip`；导入成功；新会话目录里能看到新技能；全程无需手动改后缀或解压 |
| U9 | 截图 | 按 `shell/e2e/skill-import.spec.ts` 跑一次 | 产出说明、导入成功、冲突框、错误提示四类截图 |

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

判决只用 `PASS` / `PASS WITH FINDINGS` / `FAIL` / `PWF`（平台/环境不可用）。

## Attention

（交付前证据审计的结论写在这里：哪些证据弱、哪一场被跳过、事后看冒险的地方。归档前必须填。）
