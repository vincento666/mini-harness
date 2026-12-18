# skill-import-and-creator UAT（场次与观察表）

**状态**：已执行并独立判决（2026-12-18，测试工程师新会话；未参与实现）。**总判决：ISSUES**——场次 U1–U7、U9 全过，U8 按约定记 `PWF`（无真实 provider 密钥，不算缺陷）；拦下 1 条 P2 缺陷：覆盖失败路径会丢失已有技能（见 Attention 第 1 条）。
**前置**：`change/skill-import-and-creator` 分支；`npm run build` 产物可用；宿主可起（`minihns host --http --port <free>`）；用一个临时 `MINIHNS_HOME` 与临时 workspace，避免污染真实目录。

**本次执行环境**：`ca9c7189`（base `1ad74894`）；Python 3.13.5 / Node 22.23.4 / npm 10.9.9；Linux；临时 `MINIHNS_HOME=/tmp/uat-skill/home`、workspace `/tmp/uat-skill/ws`；宿主 `127.0.0.1:19555`、壳 `127.0.0.1:19600`（`shell/dist` 构建产物）。**该环境跑 `uv run`/vitest 必须带 `UV_DEFAULT_INDEX=https://pypi.org/simple`**（内网默认索引解析不到 aiohttp>=3.14.5）。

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
| U1 | 真实浏览器（Playwright + `shell/dist`）读 `skills-desc`：`"导入技能包会自动安装到所选层级，也可以手动放入技能目录后重新扫描。"`；脚本计数 `33` 字；`包含 "/" = false`、`包含 "~" = false`、按句号切分 1 句。选择器 `skill-import-layer` 取值 `user`。文件选择器 `accept=".zip,.skill"`。截图 `/tmp/uat-skill/ui-skills-panel.png` | PASS |
| U2 | `POST /skills/import` 裸字节（`Content-Type: application/octet-stream`，无 `X-Skill-Layer`）→ `201`，`{"skill":{"name":"alpha","layer":"user","source":"/tmp/uat-skill/home/skills/alpha/SKILL.md"}}`；磁盘 `home/skills/alpha/SKILL.md` 存在。壳侧覆盖后提示 `"已安装「uat-demo」到用户级"`、徽标 `"用户"` | PASS |
| U3 | `X-Skill-Layer: project` → `201`，`source=/tmp/uat-skill/ws/.mini-harness/skills/beta/SKILL.md`；`GET /skills` 的 `layer=project` | PASS |
| U4 | 缺 `SKILL.md`：`400` `"技能包里缺少 SKILL.md；请把 SKILL.md 放在技能目录的第一层后重新打包。"`；frontmatter：`400` `"SKILL.md 的 frontmatter 无法解析：请在文件第一行写 \`---\`，补全 name 与 description 后再用 \`---\` 闭合。"`；name 非法：`400` `"技能名必须是小写字母、数字与单个连字符组成，且不超过 64 个字符；请把 name 改成 \`my-skill\` 这种形式后重新打包。"`。三条 `detail` 均不含 `INVALID_ARGUMENT` / `MISSING_SKILL_MD` / `BAD_NAME`；拒收后 `home/skills/nofile` 不存在（零半成品）。浏览器侧同样只显示这几句中文 | PASS |
| U5 | 项目级预置 `shadow-demo` 后用户级导入同名包 → `409` `"「shadow-demo」已存在于项目级；覆盖会替换那一份，取消则保持原样。"`；`home/skills/shadow-demo` 未创建；`GET /skills` 中 `shadow-demo` 计数 1、`layer=project`。浏览器：冲突框文案同上，点「取消」后总行数 `10 → 10`、`uat-demo` 行数 1 | PASS |
| U6 | 同场景 `X-Skill-Overwrite: true` → `201`；`home/skills/shadow-demo/SKILL.md` 存在，`ws/.mini-harness/skills/shadow-demo` 已消失；列表计数 1、`layer=user`。浏览器点「覆盖」后徽标 `"用户"`、提示 `"已安装「uat-demo」到用户级"` | PASS |
| U7 | 根级 `SKILL.md` + `scripts/run.py` 的 zip → `201`；落盘 `home/skills/rooty/SKILL.md`、`home/skills/rooty/scripts/run.py`；`home/skills/SKILL.md` 不存在 | PASS |
| U8 | **未跑真实模型**：本环境 `OPENROUTER_API_KEY` / `OPENAI_API_KEY` / `DEEPSEEK_API_KEY` / `ANTHROPIC_API_KEY` 全部 UNSET，`~/.config/minihns/` 下无 `.env`（只有 `attachments/`）。按仓库纪律不拿桩冒充。可执行部分独立复跑通过：`init_skill.py "Uat Demo" --path …` → `Note: generated skill id '20261218-f4dc47'`（无 `--id`、无外部工具）；`quick_validate.py` → `Skill is valid`；`package_skill.py` → `dist/uat-demo.zip`（`namelist()=['uat-demo/SKILL.md','uat-demo/_meta.json']`）；该产物导入 → `201`，`layer=user`，落盘 `home/skills/uat-demo/{SKILL.md,_meta.json}` | PWF |
| U9 | `npx playwright test`（默认门禁套件，含 `e2e/skill-import.spec.ts`）：`85 passed`、`5 skipped`、退出码 0。仓库内已提交 `01-skills-panel.png` … `06-creator-install.png`（`06` 69684 B）；本次另存 `/tmp/uat-skill/ui-skills-panel.png` | PASS |

判决只用 `PASS` / `PASS WITH FINDINGS` / `FAIL` / `PWF`（平台/环境不可用）。

## Attention

**1）新发现缺陷（建议修，P2）：覆盖不是原子操作，写盘失败会把技能从所有层抹掉。**
`_import_skill` 先调 `_remove_skill_copies` 删除其它层同名副本，再写临时目录；写盘失败时只清理临时目录并回 500，已删掉的旧副本不恢复。复现（`chmod` 构造，无需特殊权限）：

```text
1) 用户级导入 atomic-demo            -> 201
2) 覆盖到项目级                       -> 201
3) 覆盖回用户级                       -> 201
   chmod 555 /tmp/uat-skill/ws/.mini-harness/skills
4) 覆盖到项目级（目标不可写）          -> 500 "技能包写入失败；请检查目录权限后重试。"
   用户级副本还在: False   项目级副本还在: False   GET /skills 计数: 0
```

与 spec「先落临时目录再原子替换」的意图相悖：整体操作不原子，失败后用户既没有新包也没有旧包（旧实现只写用户级、无跨层删除，故这是本 change 新引入的风险）。建议顺序改为「写临时目录成功 → 删其它层副本 → 替换目标」，让失败路径保持原状。正常覆盖路径（U6）不受影响。

**2）U8 的证据强度（按约定不算缺陷）**：`skill-import-and-creator-real-endpoint.md` 的 BLOCKED 判断**如实**——本环境确实没有任何 provider 密钥，也没有用桩结果冒充真实模型。但那次桩会话的脚本（`/tmp/skill-stub.mjs`）与会话日志（`/tmp/skill-live/...`）**未随仓库提交**，桩路径不可复跑，只剩截图与日志摘录；真实 provider 的补跑命令与 3 条判据写清了，可照做。creation 的可执行链路（init → validate → package → import）由本次 UAT 独立复现通过。

**3）门禁复跑的两点环境事实**：① 首轮全量 pytest 有 1 个 teardown 抖动——`tests/test_cli_web.py::test_user_token_cannot_open_data_plane` 的 web 进程返回 `-15`（该文件与 web 层本 change 未触碰），单测独跑 1.56s 通过，停掉并行负载后重跑全量绿；② `openspec validate --all --strict` 有 31 个失败，与 nightly `1ad74894` 基线**逐项一致**（基线 8 passed / 39 项，本分支 9 passed / 40 项，多出的一项正是 `change/skill-import-and-creator` ✓），非本 change 引入。

**4）判据偏松（观察项）**：U1/spec 只钉了「≤ 60 字、不含 `/` `~`、一句」，用户要求的是**那一句 33 字**；实测 33 字符合，但换成另一句 40 字同样会过。建议改成整句等值断言（值不钉形状）。同理 `design.md` 写「只看 ZIP magic bytes」，实现实际交给 `zipfile` 解析中央目录——可观察行为等价（改扩展名收、纯文本拒），但机制描述与代码不一致。

**5）流程项**：本 PR 32 文件 / +1966 −351，超过团队 §13「单 PR ≤ 400 行且 ≤ 20 文件」硬约束，需拆分或书面说明；`tasks.md` 的 Learning Gate 写 `NO-PROMOTION`，但 `docs/lessons.md` 收件箱没有对应落条（AGENTS.md 要求写进收件箱）；`accept=".zip,.skill"` 会让原生选择器默认过滤掉改了扩展名的包（宿主本身不按扩展名判定，属 UI 提示范围的取舍）。
