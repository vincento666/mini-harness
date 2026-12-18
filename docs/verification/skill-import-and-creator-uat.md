# skill-import-and-creator UAT（场次与观察表）

**状态**：P2 修复后**复判完成**（2026-12-18，第 2 轮；执行与判决均未参与该修复的实现）。**总判决：PASS**——U1–U7、U9 全过，U8 仍按约定记 `PWF`（环境无真实 provider 密钥，如实记录，不算缺陷）。首轮拦下的 P2（覆盖失败丢副本）已修复并复验，见 Attention 1。
**前置**：`change/skill-import-s9-evidence` 分支（本文件所在提交）；`shell/dist` 可用；宿主可起；临时 `MINIHNS_HOME` 与临时 workspace。

**本次执行环境**：修复前基线 `133ce971`（s9 tip）+ 本次修复提交；Python 3.13.5 / Node 22.x；Linux；`MINIHNS_HOME=/tmp/uat2/home`、workspace `/tmp/uat2/ws`、宿主 `127.0.0.1:19557`。跑 `uv run` / vitest / Playwright 必须带 `UV_DEFAULT_INDEX=https://pypi.org/simple`（内网默认索引解析不到 `aiohttp>=3.14.5`）。

## 场次

| # | 场次 | 前置 | 观察 |
|---|---|---|---|
| U1 | 说明是一句话 | 打开设置 →「技能」 | 说明只有一句、≤ 60 字、不含 `~/.mini-harness`、`rank`、层级优先级，且含「自动安装到所选层级」「手动」「重新扫描」三个语义要点 |
| U2 | 默认用户级导入 `.skill` | 选一个合法 `.skill` 包，不动层级 | 默认选项是「用户级」；导入后新行徽标「用户」，提示含层级；来源指向 `$MINIHNS_HOME/skills/<name>` |
| U3 | 项目级导入 `.zip` | 切到「项目级」再导入另一个合法包 | 新行徽标「项目」；文件落在 workspace 的 `.mini-harness/skills/<name>` |
| U4 | 三负例 | 分别导入缺 `SKILL.md`、frontmatter 非法、`name` 非法的包 | 三次都拒收；文案可操作、无 `INVALID_ARGUMENT`；目录里没有半成品 |
| U5 | 同名跨层冲突 | 项目级先放 `shadow-demo`，再用默认用户级导入同名包 | 出现显式冲突框；点「取消」后列表只有一行 `shadow-demo`（仍为项目级），用户级没有新目录 |
| U6 | 覆盖 | U5 改为点「覆盖」 | 包落到用户级，项目级同名副本消失，列表一行 |
| U7 | 根级 SKILL.md | 造一个根级直接是 `SKILL.md` 的 zip 导入 | 成功；落盘是 `<name>/SKILL.md`，不是散落在技能根目录 |
| U8 | 创建闭环 | 一句「帮我创建一个技能……」，模型加载 `skill-creator` 后按指引创建、校验、打包 | 产物是 `<name>.zip`；导入成功；新会话目录里能看到新技能；全程无需手动改后缀或解压 |
| U9 | 截图 | 按 `shell/e2e/skill-import.spec.ts` 跑一次 | 产出说明、导入成功、冲突框、错误提示四类截图 |

## 观察表（复判）

| # | 原始证据（命令输出 / 截图路径 / 响应原文） | 判决 |
|---|---|---|
| U1 | `shell/e2e/skill-import.spec.ts` 在真实页面断言 `skills-desc`：`"导入技能包会自动安装到所选层级，也可以手动放入技能目录后重新扫描。"`（33 字，1 句，无 `/`、`~`），并同含「自动安装到所选层级」「手动」「重新扫描」；`SkillsSettings.test.tsx` 同判据。选择器 `skill-import-layer` 取值 `user`；`skill-import-file` 的 `accept=".zip,.skill"` | PASS |
| U2 | 裸字节 `POST /skills/import`（`X-Skill-Layer: user`，`.skill` 包）→ `201` `{"skill":{"name":"alpha","layer":"user","source":"/tmp/uat2/home/skills/alpha/SKILL.md",…}}`；磁盘 `home/skills/alpha/SKILL.md` 存在 | PASS |
| U3 | `X-Skill-Layer: project` + `.zip` → `201`，`source=/tmp/uat2/ws/.mini-harness/skills/beta/SKILL.md`，`layer=project` | PASS |
| U4 | 缺 `SKILL.md` → `400` `"技能包里缺少 SKILL.md；请把 SKILL.md 放在技能目录的第一层后重新打包。"`；frontmatter 非法 → `400` `"SKILL.md 的 frontmatter 无法解析：请在文件第一行写 \`---\`，补全 name 与 description 后再用 \`---\` 闭合。"`；name 非法 → `400` `"技能名必须是小写字母、数字与单个连字符组成，且不超过 64 个字符；请把 name 改成 \`my-skill\` 这种形式后重新打包。"`。三条 `detail` 均不含 `INVALID_ARGUMENT` / 内部码；拒收后目标目录不存在 | PASS |
| U5 | 项目级预置 `shadow-demo` → 用户级导入同名包 `409` `"「shadow-demo」已存在于项目级；覆盖会替换那一份，取消则保持原样。"`；`home/skills/shadow-demo` 未创建 | PASS |
| U6 | 同场景 `X-Skill-Overwrite: true` → `201`，`home/skills/shadow-demo/SKILL.md` 存在、`ws/.mini-harness/skills/shadow-demo` 已消失，`layer=user` | PASS |
| U7 | 根级 `SKILL.md` + `scripts/run.py` → `201`；落盘 `home/skills/rooty/SKILL.md` 与 `home/skills/rooty/scripts/run.py`；`home/skills/SKILL.md` 不存在 | PASS |
| U8 | **未跑真实模型**：本环境 `OPENROUTER_API_KEY` / `OPENAI_API_KEY` / `DEEPSEEK_API_KEY` / `ANTHROPIC_API_KEY` 全部 UNSET，`~/.config/minihns/` 下无 `.env`。按仓库纪律不拿桩冒充真实端点。可执行部分独立复跑通过：`init_skill.py`（无 `--id`）→ `Note: generated skill id '20261218-f4dc47'`；`quick_validate.py` → `Skill is valid`；`package_skill.py` → `dist/uat-demo.zip`（`namelist()=['uat-demo/SKILL.md','uat-demo/_meta.json']`）；该产物导入 → `201`、`layer=user` | PWF |
| U9 | `npx playwright test`（默认门禁套件，含 `e2e/skill-import.spec.ts`）：`85 passed`、`5 skipped`、退出码 0；仓库内 `docs/verification/skill-import-and-creator/01-skills-panel.png` … `06-creator-install.png` 已提交 | PASS |

判决只用 `PASS` / `PASS WITH FINDINGS` / `FAIL` / `PWF`（平台/环境不可用）。

## Attention（复判后）

**1）覆盖原子性（首轮 P2，已修复并复验）**：实现改为「先写临时目录 → 把同名旧副本挪进各层 `<root>/.skill-import-backup-<suffix>/` → 最后 `os.replace`」，任一步失败按备份逐份还原。复验证据：

```text
$ uv run pytest -q tests/test_cli_host_skills.py -p no:cacheprovider
25 passed in 7.28s
# 其中：
#   test_a_failed_write_keeps_every_existing_copy      目标层父路径建不出来 → 500，两层旧副本与计数不变
#   test_a_failed_replace_restores_the_overwritten_target  替换失败 → 500，两层旧副本逐份还原、无残留备份容器
```

失败构造已改成**平台无关**（把父路径 / 目标路径占成普通文件），不再用 `os.chmod(0o555)`——Windows 上权限位不阻止建文件，那条判据会静默变成 201。三个原子性变异（跳过备份、替换前清备份、回滚不还原）均被杀死，见 `skill-import-and-creator-mutation.md`。

**2）U8 的证据强度（按约定不算缺陷）**：`skill-import-and-creator-real-endpoint.md` 的 BLOCKED 判断如实——本环境没有任何 provider 密钥，也没有用桩结果冒充真实模型。桩会话的脚本与会话日志未随仓库提交，桩路径不可复跑；真实 provider 的补跑命令与 3 条判据写清了，可照做。

**3）门禁复跑的环境事实**：① 首轮全量 pytest 与 Playwright 并发跑时有 1 个 teardown 抖动（`test_process_containment.py::test_run_exits_143_and_reaps_the_tree_on_sigterm`），单文件独跑与空载全量复跑均绿；② `openspec validate --all --strict` 的失败项与 nightly `1ad74894` 基线逐项一致，非本 change 引入；本 change 的 `openspec validate skill-import-and-creator --strict` 为 `valid`。

**4）判据偏松（已修）**：U1 现在钉「自动安装到所选层级」「手动」「重新扫描」三个语义要点（换一句同长度异义文案会红，缺陷注入见变异 M7）；`design.md` 的机制描述已改为「用 `zipfile` 解析请求体（校验本地文件头/EOCD）、不看扩展名」，与实现一致。

**5）流程项（已处理）**：本 change 已按 §13 拆成 9 支堆叠分支（每支 ≤ 400 行、≤ 20 文件，各自带测试与 openspec delta）；Learning Gate 已补 `docs/lessons.md` 的 L-199（可执行，Executor=两条回滚判据），`tasks.md` 6.4 同步改正。
