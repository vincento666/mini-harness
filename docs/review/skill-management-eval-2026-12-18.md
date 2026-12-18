# 技能创建 / 导入 / 管理能力评估（nightly 2026-12-18）

**评估对象**：`integration/nightly-2026-12-18` @ `1ad74894`（`git log -1` 为 `Merge branch 'change/session-hierarchy-dsh'`）。**日期**：2026-12-18。**范围**：创建（含内置 `skill-creator` 引导）、导入、管理（查看 / 启停 / 编辑 / 删除）与首次使用体验。**不改产品代码**。

**结论先行**：**整体未成型**。发现、查看、启停与「手工打好的 `.zip` 按宿主绝对路径导入」这四个子能力基本可用；但「创建 → 导入 → 编辑 → 停用 → 删除」这条首用闭环有三处硬断点：创建只存在于包内脚本与模型对话里、`skill-creator` 的产物 `.skill` 被导入端点拒绝、产品面没有编辑与删除。另有同名跨层导入静默成功并产生重复行、删除后禁用名单残留、100 条规模下无法查找等体验缺口。详见 §3。

> 证据标签：**[实测]** 为本次启动真实 host + 壳后的命令输出 / 浏览器行为 / 截图；**[代码]** 为代码路径与行号；**[推断]** 为从代码结构推出但未单独触发；**[未验证]** 见 §5。

---

## 0. 环境与复现

| 项 | 值 |
|---|---|
| 代码 | `integration/nightly-2026-12-18` @ `1ad74894`（工作分支 `eval/skill-mgmt-2026-12-18`，仅加本文档） |
| 运行时 | Python 3.13.5；Node 22.23.4；`@playwright/test` 1.65.2；Chromium 1255；Linux |
| 宿主 | `minihns host --http --port 19411 --fixture shell/e2e/fixtures/turns.json --allow-auto-approval --workspace /tmp/skill-eval/ws --session-dir /tmp/skill-eval/sessions`，`MINIHNS_HOME=/tmp/skill-eval/home` |
| 壳 | `minihns web --port 19421 --upstream http://127.0.0.1:19411 --static-dir shell/dist`（`npm run build` 产物） |
| 浏览器 | 1440×900，无头 Chromium；localStorage 预置 `minihns.web.token` |

**环境偏差**：本沙箱的 PyPI 镜像缺少 `aiohttp>=3.14.5`，`uv run` 的通用解析失败；改用 `uv pip install --index-url https://pypi.org/simple -e .` 装进 `.venv`，再以 `.venv/bin/minihns` 起服务。`tests/cli_blackbox.py` 依赖 `coverage` 启动子进程，补装后测试正常。这是沙箱依赖源问题，不是产品缺陷。

**基线测试 [实测]**：`tests/test_cli_host_skills.py` 13 passed；`tests/test_skills.py` + `tests/test_skill_settings.py` 65 passed；`shell/tests/components/SkillsSettings.test.tsx` 8 passed。测试全绿只说明既有契约成立，不覆盖本文 §2 的首用闭环与规模场景。

---

## 1. 现状盘点

### 1.1 能力地图

| 能力 | 支持什么 | 缺什么 | 取证 |
|---|---|---|---|
| 发现 | 四级根：项目内向上逐级 `.mini-harness/skills` / `.minihns/skills`、项目共享 `.agents/skills`、用户级 `$MINIHNS_HOME/skills`、内置 `builtin_skills`；目录式 `SKILL.md` 或扁平 `<name>.md`；同名 rank 小者胜；坏文件告警跳过 | 设置页只按**宿主默认发现根**扫描；每个会话自己的 `workspace` 项目技能不在设置页；preset 子代理层不列出 | [代码] `src/mini_harness/skills.py:235-251`、`298-315`；[实测] 见 §1.3 的 ws2 场景 |
| 创建 | **无 UI、无 API**。内置 `skill-creator` 以 `SKILL.md` + `scripts/` 提供工程流程；理论上由模型在对话中调用 `write` / `bash` 落盘 | 无「新建技能」入口；`skill-creator` 要求的 `generate_skill_id` 工具在产品里不存在；它把 `_meta.json` 当必填、且拒绝 mini 自己的策略键；产物 `.skill` 进不了导入 | [代码] `src/mini_harness/builtin_skills/skill-creator/SKILL.md:164-178`、`scripts/init_skill.py:5-7,80,107`、`scripts/quick_validate.py:18-25,68-110,142-146`；[实测] §1.3-2/§1.3-3 |
| 导入 | `POST /skills/import`，请求体 `{path}`；只收 `.zip`；单顶层 kebab-case 目录 + `SKILL.md`；拒绝 `..`、符号链接、超 8 MiB / 解压 4 MiB / 200 文件；不覆盖同名；不合格回滚；落到用户级 | 只收宿主本机绝对路径，无上传 / 文件选择器；只收 `.zip` 不收 `.skill`；不校验「同名是否已被更高层遮住」；无成功提示与版本 / 覆盖语义 | [代码] `src/mini_harness/cli/host.py:781-816`、`292-326`、`117-119`；[实测] §1.3 |
| 管理 | `GET /skills`（含禁用项、`layer`）、`GET /skills/{name}`（去 frontmatter 正文）、`PATCH /skills/{name}`（仅 `enabled`）；设置页列表、层徽标、来源、描述、详情、开关、重新扫描 | 无编辑正文、无删除、无重命名、无搜索 / 筛选 / 分组、无打开目录、无「内置层只读」提示；详情只读 `<pre>` | [代码] `host.py:458-461`、`730-779`；`shell/src/components/SkillsSettings.tsx:59-159`；[实测] §1.3 |
| 生效范围 | 开关写 `$MINIHNS_HOME/skills.json`（0600），缺省全开；禁用项不进模型目录 / `skill` 工具 / 命令面；已装配会话不变，新会话生效 | 设置页不提示「只影响新会话」的具体会话范围；删除目录不清理 `skills.json`，同名再导入会静默继承禁用态 | [代码] `skills.py:258-287`、`src/mini_harness/skill_providers.py:97-140`；[实测] §1.3-6/§1.3-7 |

### 1.2 代码取证

- **发现与容错**：`skills.py:97-113`（只认四个 frontmatter 键）、`144-178`（缺 `name` / `description` / 非法策略值即丢弃）、`298-315`（合并与排序）。内置根在 `249`，所以内置 `skill-creator` 始终存在。
- **启停**：`skills.py:258-287` 只持久化 `disabled` 名单，坏文件 fail-open；`skill_providers.py:122-134` 在合并之后过滤，禁用一个名字不会让被遮住的层顶上来。
- **端点**：`host.py:458-461` 只注册 `GET /skills`、`GET /skills/{name}`、`PATCH /skills/{name}`、`POST /skills/import`。**没有** `POST /skills`、`PUT/PATCH` 正文、`DELETE /skills/{name}`。
- **导入**：`host.py:782` 的 docstring 写「`.skill` / `.zip`」，实际 `790` 只接受后缀 `.zip`；`798` 固定写到用户层；`799` 只检查**用户层目录**是否已存在；`805` 用 `_find_skill(name)` 校验，而它返回的是全局胜出层。于是项目层同名时，导入会 201、写入用户层隐藏副本、返回项目层对象。
- **壳**：`SkillsSettings.tsx:87-108` 导入框只有路径输入 + 「导入」；`110-146` 行内只有开关与「详情」；`148-152` 空态；`154-158` 错误文本。`stores/app.ts:741-755` 导入成功后直接 `[...skills, response.skill]` 追加，不按名字去重；`718-737` 开关只发 `PATCH`；`90-93` 错误文案为 `` `${code}: ${detail}` ``。
- **命令面**：`commands.py:210-218` 的 `/skills` 直接打印 `` `rank {skill.rank}` ``；`shell/src/components/Composer.tsx:285-292` 的斜杠菜单最多 `slice(0, 8)`。
- **内置创作器**：`SKILL.md:164-178` 要求 `python scripts/package_skill.py` 并交付 `.skill`；`package_skill.py:44` 确实输出 `f"{root.name}.skill"`；`quick_validate.py:18-25` 的白名单不含 mini 的 `disable-model-invocation` / `user-invocable`，`68-110` 要求 `_meta.json`，`142-146` 会因此拒绝 mini 合法技能；`init_skill.py:5-7,80,107` 要求先调用 `generate_skill_id`，但仓库工具注册表里没有这个工具（全仓 grep 仅命中该脚本自身）。

### 1.3 实跑取证

下表全部来自本次真实 host + web 进程（除注明外均为 `[实测]`）。

| # | 操作 | 实际结果 |
|---|---|---|
| 1 | 干净 `MINIHNS_HOME`（无自定义技能）打开设置 →「技能」 | 列表 **1 个技能**（`skill-creator`，徽标「内置」，勾选）；按钮只有「重新扫描 / 导入 / 详情」；`skills-empty` 不存在；第一张截图见 `docs/review/skill-management-eval-2026-12-18/01-first-use.png` |
| 2 | 用 `skill-creator` 的 `init_skill.py "My Demo" --path . --id 20261218-abc123` 创建 | 生成 `my-demo/SKILL.md` + `_meta.json`；提示「Next steps」为手改、`quick_validate.py`、`package_skill.py` |
| 3 | `quick_validate.py my-demo` → 手改描述 → `package_skill.py my-demo /tmp/skill-eval/packages` | 校验通过；产物 `/tmp/skill-eval/packages/my-demo.skill`（495 B）。另测：带 `disable-model-invocation` 的 mini 合法技能被校验器判 `Unexpected frontmatter keys`；只有 `SKILL.md`、无 `_meta.json` 的 mini 合法技能被判 `_meta.json not found` |
| 4 | `POST /skills/import {"path":".../my-demo.skill"}` | **400** `{"code":"INVALID_ARGUMENT","detail":"不是 .zip 文件：/tmp/skill-eval/packages/my-demo.skill"}` |
| 5 | 同一文件改名为 `my-demo.zip` 再导入 | **201**，`layer: "user"`，落到 `/tmp/skill-eval/home/skills/my-demo/SKILL.md`；列表 2 个技能 |
| 6 | `PATCH /skills/my-demo {"enabled":false}` | 200；`skills.json` 写入 `{"version":1,"disabled":["my-demo"]}`；旧会话 `/commands` 仍有 `my-demo`，新建会话 `/commands` 没有它。Web 开关一次点击后 `PATCH` 一次、`GET /skills` 计数不变 |
| 7 | 删除 `~/.mini-harness/skills/ui-import/` 后重新导入同名 zip | **201**，但返回 `enabled:false`：`skills.json` 的旧禁用项没有随目录删除清理，用户会得到「刚导入却是关闭」的技能 |
| 8 | 项目层已有 `shadow-demo` 时导入同名用户层 zip | **201**，返回 `layer:"project"` 的项目层对象；用户层隐藏副本已写入；Web 列表出现 **2 行同名 `shadow-demo`（都是「项目」）**，无错误。见 `04-shadow-duplicate.png` |
| 9 | 探测创建 / 编辑 / 删除端点 | `POST /skills` → **405**；`DELETE /skills/my-demo` → **405**；`PATCH` 带 `{"body":"..."}` → **400**「请求体需要布尔字段 enabled」。UI 中没有对应按钮 |
| 10 | 详情 | 首次展开发一次 `GET /api/skills/{name}` 并显示去 frontmatter 正文；收起再开不再请求（实测 1 次）。40 KB 正文被截断，末尾显示「…（正文超过 32768 字符，已截断；**用 read 读全文：/path**）」 |
| 11 | 102 个技能规模 | `GET /api/skills` 20 ms / 32.7 KB（host），web 代理 22–27 ms；设置页首次渲染 88 ms，重新扫描 66–79 ms（3 次）；列表无搜索框，102 行平铺；`/` 菜单只显示 8 条，`skill-creator` 不在其中；CLI `/skills` 输出 104 行，每行带 `rank`。见 `03-102-skills.png`、`05-slash-menu-102-skills.png` |
| 12 | 同名跨端：在 `/tmp/skill-eval/ws2` 放项目技能并用该 workspace 建会话 | 设置页 `GET /skills` **看不到** `ws2-skill`；该会话 `/commands` **能看到**它。设置页只反映宿主默认根，不反映会话 workspace |

---

## 2. 首次使用路径体验

### 2.1 逐步观察

| 阶段 | 用户实际要做什么 | 可发现性 | 步数（点击 / 输入） | 空状态 | 错误提示 | 危险确认 | 文案边界 |
|---|---|---|---|---|---|---|---|
| 首次进入 | 点头像 → 设置 →「技能」 | 只有设置 tab，无首页入口、无新手引导 | 3 次点击 | 不存在：内置 `skill-creator` 让列表恒为 ≥1，`skills-empty` 不可达 | — | — | 标题段 4 行技术说明 |
| 创建 | 没有产品内入口。只能（a）在对话里让模型用 `skill-creator`，或（b）自己在终端建目录 / 跑脚本 | 0 个可见 CTA；`/` 菜单 100 条技能时也看不到 `skill-creator` | 对话路径 ≥1 条消息 + 模型多轮 + 3 条终端命令；手工路径 ≥4 步且全在产品外 | — | 脚本错误为英文；`generate_skill_id` 工具不存在，模型可能卡住或编造 id | 无（无创建动作可确认） | 脚本提示是给开发者看的英文 |
| 导入 | 设置页输入「技能包 .zip 的绝对路径」→ 导入 | 在技能页内可见，但要知道宿主绝对路径；无文件选择器 / 上传 | 3 次点击进入 + 填路径 + 点导入 = 5 次交互；前置还要在宿主上先有 zip | — | 有文本，但带内部错误码；`.skill` 被拒时只说「不是 .zip 文件」 | 无（写入宿主磁盘前无摘要确认） | `INVALID_ARGUMENT:`、绝对路径、服务器目录 |
| 编辑 | 无产品内入口；只能外部编辑器改 `SKILL.md` 后回来「重新扫描」 | 详情只读，没有编辑按钮 | 产品内 0；产品外 ≥3 步（打开文件、编辑、保存）+ 重新扫描 | — | 无 | 无 | 详情截断提示「用 read 读全文」 |
| 停用 | 取消行首勾选 | 行内可见，最易发现 | 3 次点击进入 + 1 次点击 = 4 次 | — | PATCH 失败时行保留原状态并显示 `code: detail` | 可逆，无需确认；但无「仅新会话生效」的就地提示 | 顶部小字提到「上下文」 |
| 删除 | 无产品内入口；只能 `rm -rf`，若曾禁用还要手改 `skills.json` | 0 个入口 | 产品内 0；产品外 ≥3 步 | — | 无 | 无（因为没有删除动作；用户只能绕过产品做破坏性操作） | — |
| 100 个技能 | 滚动长列表逐行找 | 无搜索 / 筛选 / 分组；`/` 菜单只给 8 条 | 找到目标通常 >10 次滚动 | — | — | — | 列表内绝对路径重复出现 |

### 2.2 可发现性

- 技能管理的唯一入口是「头像 → 设置 → 技能」，共 3 次点击；主界面、空画布、新建会话对话框都没有「技能」入口 [实测 + 代码 `SettingsPanel.tsx:29-34`]。
- 创建没有按钮、没有空态引导、没有「从模板新建」。内置 `skill-creator` 只以技能行出现，描述是「当用户要求创建技能……时使用」，不是可执行动作 [实测 §1.3-1]。
- 100 个技能时，`/` 菜单按名字过滤后 `slice(0, 8)`，`skill-creator` 被 `perf-*` 挤出前 8；只有用户已经知道名字并完整输入 `/skill-creator` 才能命中 [实测 §1.3-11；代码 `Composer.tsx:285-292`]。

### 2.3 空状态

`SkillsSettings.tsx:148-152` 有「还没有发现任何技能」的空态，但内置根 `skills.py:249` 恒定提供一个 `skill-creator`，因此干净环境下列表恒为 1 条，空态在真实产品中不可达 [实测 §1.3-1]。这意味着「第一次使用」没有任何引导性空态，用户看到的第一屏是一条**内置**技能 + 一个需要宿主绝对路径的导入框，容易误以为「技能只能靠导入」。

### 2.4 错误提示

| 错误路径 | 是否有反馈 | 文案质量 | 证据 |
|---|---|---|---|
| 列表加载失败 | 有 | `code: detail`，含内部码 | `app.ts:699-716,90-93` |
| 开关失败 | 有 | 行状态保留，但含内部码 | `app.ts:718-737` |
| 非 zip / `.skill` | 有 | `INVALID_ARGUMENT: 不是 .zip 文件：<绝对路径>` | `02-import-skill-rejected.png` |
| 同名 409 | 有 | `SKILL_EXISTS: 已存在同名技能：x` | §1.3-8 前测；UI 实测 |
| 坏包 / 越界 / 超限 | 有 | 服务端中文原因，但仍带 `INVALID_ARGUMENT` 前缀 | `host.py:292-326,781-816` |
| 详情读取失败 | 有 | 错误写进正文区域，无独立重试按钮 | `SkillsSettings.tsx:40-56` |
| 正文超 32 KiB | 有 | 「用 read 读全文」是给模型的工具指令，不是给用户的 | `skills.py:418-426`；§1.3-10 |
| 导入成功 | **弱** | 无 toast / 成功文案，只靠行数 +1 与输入框清空 | §1.3-5 |
| 删除失败 / 编辑失败 | 不存在 | 因为动作不存在 | §1.3-9 |

可执行口径：**可达错误路径都有文本反馈，但 0 条做到「无内部码、可操作」的面向用户文案**；成功路径缺少显式确认。

### 2.5 危险操作确认

- 当前没有删除，所以没有「危险操作确认」这一项；反过来说，用户只能到产品外 `rm -rf`，更危险且无确认。
- 导入是「写入宿主磁盘」的正向操作，但没有预览（将写入哪些文件、落到哪一层、是否会被同名遮住）与二次确认。
- 同名跨层导入返回 201 且不报错，属于**静默的部分成功**：用户以为装上了，实际被项目层遮住，列表还多出一行重复项 [实测 §1.3-8]。
- 停用是可逆操作，无需确认；但界面没有「只影响新会话」的即时说明，用户可能在当前会话里反复开关却看不到变化。

### 2.6 文案是否越过「只给用户看」的边界

| 文案 / 现象 | 位置 | 判断 |
|---|---|---|
| `INVALID_ARGUMENT:` / `SKILL_EXISTS:` / `SKILL_NOT_FOUND:` | 技能页错误行 `[实测]` | **越界**：API 错误码直接进用户界面 |
| `- my-demo（rank 400）` | CLI `/skills` `[实测]` | **越界**：内部优先级数值 |
| `…已截断；用 read 读全文：/path` | 详情正文 `[实测]` | **越界**：给模型的工具指令与宿主路径 |
| `/workspace/.../src/mini_harness/builtin_skills/skill-creator/SKILL.md` | 内置技能来源 `[实测]` | **越界**：暴露包内安装路径；远端部署还会泄露宿主目录结构 |
| 「同名技能以更近的项目目录为准，内置层最弱」 | 技能页说明 `[实测]` | 边界：是用户可感知的覆盖规则，但用了「层 / 最弱」的实现语言 |
| 「关闭的技能不再进入新会话的上下文」 | 技能页说明 `[实测]` | 边界：「上下文」是内部术语，宜改为「新会话不再加载它」 |
| 「技能包 .zip 的绝对路径」 | 导入框 placeholder `[实测]` | **越界**：把宿主文件系统约束当作用户输入方式；远端用户无法完成 |

结论：**默认界面存在 4 处明确越界 + 2 处术语边界**；其中错误码与「用 read 读全文」直接来自内部协议 / 工具提示，属于必须在验收前修掉的文案缺陷。

### 2.7 规模体验

- 102 个技能时渲染不是瓶颈：首次 88 ms、重扫 66–79 ms、API 22–27 ms（均为本机无头 Chromium，热缓存）。真正的问题是**查找**：没有搜索、筛选、按层分组，列表是 102 行单列长列表。
- `/` 菜单只取前 8 条，内置 `skill-creator` 在 100+ 技能时不可见；CLI `/skills` 一次打印 104 行并附带 `rank`，终端不可用。

---

## 3. 成型判断

### 3.1 判决

**整体：未成型。** 判据不是「有没有技能页」，而是首用闭环能否不离开产品完成：用户无法在界面里创建、编辑、删除；`skill-creator` 的唯一产物 `.skill` 无法导入；导入只接受宿主绝对路径。三者任一都足以阻断「技能创建 / 导入 / 管理」作为产品能力成立。

**子能力：发现、查看、启停、zip 导入「基本可用但有缺口」。** 四级发现、容错、持久化开关、详情按需加载与 zip 导入的安全校验都已实测可用；缺的是闭环、跨层同名处理、文案与规模查找。

### 3.2 阻断成型的缺口（按严重度）

| 级别 | 缺口 | 证据 | 影响 |
|---|---|---|---|
| **P0-1** | `skill-creator` 交付 `.skill`，导入端点只收 `.zip`，且 `.skill` 被 400 拒绝 | `package_skill.py:44` 输出 `.skill`；`host.py:790` 只认 `.zip`；`[实测]` 400 | 内置创作路径的产物无法进入产品；用户必须手动改后缀，且不知道该这么做 |
| **P0-2** | 无创建 / 编辑 / 删除：端点只有 4 条，UI 只有开关与详情；`skill-creator` 还依赖不存在的 `generate_skill_id`，其校验器拒绝 mini 策略键、强制 `_meta.json` | `host.py:458-461`；`[实测]` POST/DELETE 405、PATCH body 400；`init_skill.py:5-7,107`；`quick_validate.py:18-25,142-146` | 首用闭环中 3/5 个动作在产品内不可完成；模型按技能指引执行可能直接卡住 |
| **P0-3** | 导入只接受宿主本机绝对路径，没有上传 / 文件选择 / 目录选择 | `SkillsSettings.tsx:87-108`；`[实测]` placeholder 与 5 步交互 | 远端宿主、容器、普通浏览器用户无法导入；这是「导入」能否成立的产品前提 |
| **P1-1** | 同名跨层导入静默 201，写入被遮住的用户层副本，UI 追加重复行 | `host.py:798-805`；`app.ts:741-755`；`[实测]` 2 行同名 | 用户看到「成功」但实际未生效；列表状态被污染，需要重新扫描才恢复 |
| **P1-2** | 删除目录不清理 `skills.json`，同名再导入静默继承禁用态 | `skills.py:258-287`；`[实测]` 201 + `enabled:false` | 用户无法理解「刚装的技能为什么是关的」；禁用名单成为孤儿状态 |
| **P1-3** | 错误码 / 内部路径 / 工具指令进入界面 | `app.ts:90-93`；`skills.py:418-426`；`[实测]` 截图与 CLI | 用户看不懂 `INVALID_ARGUMENT`，也不知道下一步该做什么；远端部署泄露宿主路径 |
| **P1-4** | 空态不可达，首次使用没有创建引导 | `skills.py:249`；`SkillsSettings.tsx:148-152`；`[实测]` 1 条内置技能 | 用户第一屏没有「我能做什么」的入口，创建能力不可发现 |
| **P1-5** | 100 条规模下无搜索 / 筛选，`/` 菜单只取 8 条，CLI 一次打印全部 | `Composer.tsx:285-292`；`commands.py:210-218`；`[实测]` 102 行、8 条菜单 | 技能越多越难找到；内置 `skill-creator` 在规模下被挤出菜单 |
| **P1-6** | 设置页只反映宿主默认根，不反映会话 workspace；项目 / 子代理层在不同界面不一致 | `host.py:726-728`；`[实测]` ws2-skill 设置页不可见、会话可见 | 用户无法在设置里管理「当前会话实际看到的技能」；跨端一致性不成立 |
| **P1-7** | `skill-config` 自身收尾四项未完成：真实端点、UAT、变异、Learning Gate 全未勾；UAT 观察表为空 | `openspec/changes/skill-config/tasks.md:54-57`；`docs/verification/skill-config-uat.md:23-38` | 按本仓流程，该能力还不能算验收通过；当前只是随 nightly 合入 |
| **P2-1** | 导入文件权限 0644、目录 0755（`skills.json` 是 0600）；无版本 / 覆盖 / 更新语义 | `[实测]` `stat`；`host.py:798-804` | 多用户或共享宿主上，技能正文与脚本可被其他用户读；无法升级已装技能 |
| **P2-2** | 无层选择（永远落用户层）、无打开目录、无重命名、无「内置只读」标识 | `host.py:798`；`SkillsSettings.tsx` 按钮集合 | 高级用户无法把技能装到项目层；内置与用户技能的操作权限没有区分 |
| **P2-3** | 成功路径无显式反馈；详情无重试；无加载骨架 | `[实测]` 导入成功只靠行数变化 | 用户不确定操作是否完成，尤其在慢宿主上 |

---

## 4. 量化验收方案

> 原则：每条指标都可由独立代理在真实 host + 壳上重复执行；判据钉**值**，证据落 JSON / 截图 / 命令输出。除特别注明外，环境为 Linux + 本机 loopback + 1440×900。

### 4.1 指标与阈值

| ID | 指标 | 度量方法 | 证据形式 | 目标值 | 当前基线 |
|---|---|---|---|---|---|
| **M1** | 端到端场景通过率 | Playwright 逐场景执行 §4.2 矩阵；每场景 PASS/FAIL；连续 3 轮 | 每轮 `results.json` + 截图 + trace；汇总表 | **100%（12/12）× 3 轮** | 首用闭环 6 个关键场景中 3 个失败（创建 / `.skill` 导入 / 删除） |
| **M2** | 错误路径明确反馈率 | 枚举 8 条可达错误路径，逐条触发；检查 1 s 内出现用户可见文本，且文本无内部码、含下一步动作 | 错误路径表 + DOM 文本 + 截图 | **8/8 有反馈；8/8 无内部码；≥6/8 含可操作建议** | 8/8 有文本；**0/8** 达到「无内部码」，0/8 含可操作建议 |
| **M3** | 关键操作步数 | Playwright 记录点击与键入事件数（从主界面计） | 步骤计数 JSON | 进入技能页 **≤3**；启停 **≤1**（页内）；导入 **≤2**（页内，文件已存在）；创建 **≤2**（入口 + 引导）；编辑 **≤2**；删除 **≤2 + 1 次确认** | 进入 3；启停 1；导入 2（页内）但需宿主绝对路径；创建 / 编辑 / 删除**无入口** |
| **M4** | 100 技能规模性能 | 落 100 个用户技能；`GET /api/skills` 10 次取 p95；设置页从点击「技能」/「重新扫描」到 100 行可见，10 次取 p95 | 计时 JSON + 截图 | API **p95 ≤150 ms**；首次渲染 **p95 ≤300 ms**；重扫 **p95 ≤300 ms**；无长任务 >100 ms | API 27 ms；首次 88 ms；重扫 66–79 ms（均 p95 量级，单机热缓存） |
| **M5** | 跨端一致性 | 固定同一 `MINIHNS_HOME` + 同一 workspace，对比 CLI `/skills`、host `GET /skills`、Web 列表的名字集合与启用态；再对比会话 `/commands` | 三份规范化 JSON 的 diff | 名字集合 **100% 相等**；启用态语义差异必须在 UI 明示；设置页与会话 workspace 的差异 **0 处未解释** | 默认根名字 104/104 相等；ws2 会话可见、设置页不可见（**FAIL**） |
| **M6** | 文案边界 | 扫描默认界面全部可见文本，匹配内部错误码、`rank \d+`、`用 read 读全文`、包内绝对路径 | DOM 文本 + 正则命中列表 | **0 处**内部码 / 内部指令 / 包内路径；宿主路径只在「查看来源」展开后出现 | 4 处明确越界 + 2 处术语边界（§2.6） |
| **M7** | 危险 / 同名操作安全 | 同名跨层导入、重复导入、删除、覆盖四类；检查确认、错误、列表行数与磁盘状态 | 请求响应 + 列表 DOM + `find` | 同名跨层 **100% 拒绝或要求确认**；重复 **409**；删除 **100% 确认**；操作后 **0 重复行 / 0 孤儿禁用项** | 同名跨层 201 + 2 行；删除缺失；孤儿禁用项存在（**FAIL**） |
| **M8** | 状态持久化 | 开关后重启宿主；删除后重建；重新导入 | 重启前后 `GET /skills` + `skills.json` | 开关重启后 **100% 保持**；删除后禁用名单 **0 残留**；重新导入启用态符合显式选择 | 开关保持（PASS）；删除残留（FAIL） |
| **M9** | 创建闭环 | 从对话触发 `skill-creator`，按技能指引创建 → 校验 → 打包 → 导入 → 新会话可用；统计人工终端步骤 | 会话日志 + 终端记录 + 截图 | **1 条自然语言指令**发起；**0 次手动改名 / 手动解压**；3/3 次成功 | 无法完成（`.skill` 被拒；`generate_skill_id` 不存在） |
| **M10** | 独立 UAT | 非实现者按 `docs/verification/skill-config-uat.md` 扩展后的场次表执行并判决 | UAT 观察表 + 截图 | **0 FAIL**；允许 `PASS WITH FINDINGS` 但 P0/P1 不得为 finding | 观察表为空（未跑） |

### 4.2 验收矩阵（场景 × 判据 × 期望值）

| # | 场景 | 判据 | 期望值 | 现状 |
|---|---|---|---|---|
| S1 | 干净环境首次进入技能页 | 首屏内容、入口点击数、空态/引导 | 1 条内置技能可见；3 次点击到达；有「新建技能」引导；无内部路径 | 3 次点击 PASS；无引导 / 内部路径 **FAIL** |
| S2 | 用 `skill-creator` 创建并导入 | 一条指令发起、产物可直接导入、新会话可用 | 0 次手动改名；导入 201；新会话目录含新技能 | `.skill` 400 **FAIL** |
| S3 | 导入合法 `.zip` | 201、行插入、输入清空、层=用户 | 1 次 POST；无错误；行数 +1 | PASS |
| S4 | 导入 `skill-creator` 的 `.skill` | 201 或产品内转换 | 不要求用户改后缀 | 400 **FAIL** |
| S5 | 重复导入 | 409、无重复行、输入保留 | 错误文案可操作、无内部码 | 409 PASS；文案含码 **FAIL** |
| S6 | 同名跨层导入 | 拒绝或确认；无重复行；无隐藏副本 | 409/确认；列表 1 行；用户层无副本 | 201 + 2 行 **FAIL** |
| S7 | 编辑技能 | 产品内保存并生效 | ≤2 次交互；详情立即更新；新会话生效 | 无入口 **FAIL** |
| S8 | 停用 / 启用 | 1 次点击、PATCH 一次、不重拉、新会话生效 | 行状态正确；旧会话有「下一会话生效」提示 | 1 次点击 PASS；提示缺失 **P1** |
| S9 | 删除技能 | 确认、仅用户层可删、清禁用项 | 1 次确认；行消失；`skills.json` 无该名字 | 无入口 **FAIL** |
| S10 | 错误路径 8 条 | 文本、1 s 内、无内部码、含建议 | 8/8 | 8/8 有文本；0/8 无码 **FAIL** |
| S11 | 100 技能规模 | API / 渲染 p95、搜索、`/` 菜单 | M4 阈值；搜索 ≤2 次交互；`skill-creator` 可发现 | 性能 PASS；搜索 / 菜单 **FAIL** |
| S12 | 跨端一致 | CLI / host / Web / 会话名字与启用态 | 同根 100% 相等；差异有明示 | 默认根 PASS；会话 workspace **FAIL** |
| S13 | 持久化 / 清理 | 重启、删除、重建 | M8 | 重启 PASS；删除 **FAIL** |
| S14 | 文案边界 | DOM 扫描 | 0 处内部码 / 指令 / 包内路径 | **FAIL** |
| S15 | 独立 UAT | 非实现者判决 | 0 FAIL | 未跑 |

> 建议把 M1 的「12/12」定义为 S1–S12；S13–S15 作为放行前附加门禁。若按当前矩阵计，S1–S12 中通过 3 个（S3、S8、S11 的性能部分），**不满足放行**。

### 4.3 度量与证据规范

- **M1/M3/M7**：Playwright 脚本记录 `click` / `fill` / `press` 事件，输出 `[{step, action, selector, t}]`；每场景截图 1 张，失败保留 trace。
- **M2/M6**：对 `[data-testid="settings-skills"]` 的 `innerText` 做正则扫描：`INVALID_ARGUMENT|SKILL_EXISTS|SKILL_NOT_FOUND|rank \d+|用 read 读全文|/workspace/.*/builtin_skills`。命中即失败，并附命中行。
- **M4**：`performance.now()` 包住「点击 → `waitForFunction(rows === 101 && count 文本不含 正在扫描)`」；10 次取 p95；API 用 `curl -w '%{time_total}'` 10 次取 p95；同时记录 payload 字节数。
- **M5**：三端各自产出 `{"names": [...], "enabled": {...}}` 的规范化 JSON，用集合差与逐项 diff；会话侧取 `GET /commands?session_id=` 并按 `user_invocable` 对齐。
- **M8**：重启宿主前后各拉一次 `GET /skills` 与 `skills.json`；删除场景额外 `find` 用户目录与 `skills.json` 对照。
- **M9**：需要真实 provider；记录完整会话日志、`command/run`、终端命令与产物路径；人工步骤单独计数。
- **M10**：UAT 观察表每行必须有原始证据（命令输出 / 响应原文 / 截图路径），判决只用 `PASS` / `PASS WITH FINDINGS` / `FAIL` / `PWF`。

### 4.4 放行规则

1. **P0-1 / P0-2 / P0-3 全修**，才可从「未成型」升到「基本可用但有缺口」。
2. M1–M8、M10 全部达标，且 M9 在真实 provider 上 3/3 通过，才可判「已成型」。
3. 任何 P0/P1 缺口不得以 `PASS WITH FINDINGS` 带入发布；UAT 必须由非实现者执行。
4. 性能指标以 p95 而非平均值判定；连续 3 轮中任一轮不达标即失败。

---

## 5. 未验证项

以下内容本次**没有**形成结论，不得并入 §3 的判决或 §4 的通过率：

1. **真实 provider 下的创建闭环**：`skill-creator` 依赖模型多轮、`write` / `bash` 工具与审批；本次只跑了它的脚本，没有接真实模型验证「一条自然语言指令能否完成创建」。
2. **三端真机**：仅在 Linux 上验证。Windows / macOS 的路径分隔符、`Path.expanduser`、zip 权限、文件名大小写、换行与 0600/0644 行为均未验证。
3. **远端 / 容器宿主**：导入要求宿主绝对路径，浏览器端没有上传；远端部署下的可用性、路径泄露与权限未验证。
4. **人工判断**：首次使用的可理解性、文案语气、视觉观感、危险操作确认是否足够，需要人跑 UAT；本次只做了自动截图与文本扫描。
5. **可访问性**：键盘导航、焦点顺序、屏幕阅读器标签、对比度未测。
6. **更大规模与极端输入**：1000 个技能、超长描述（接近 500 字符上限）、超长来源路径、非 ASCII / 含空格路径、同名大小写差异未测。
7. **并发与崩溃**：两个导入同时写同名、导入中途进程被杀、`skills.json` 写失败、磁盘满，均未测。
8. **桌面壳文件选择器**：`desktopBridge` 在浏览器下不出现；桌面壳的原生目录选择未验证。
9. **preset / 子代理技能层**：设置页不列出 `preset:<id>` 层；子代理目录与主界面的可见性差异未系统验证。
10. **`.skill` 包内脚本**：本次只验证打包与导入拒绝，没有验证用户运行包内 `scripts/` 的体验与安全边界。

---

## 6. 证据索引

| 文件 | 内容 |
|---|---|
| `docs/review/skill-management-eval-2026-12-18/01-first-use.png` | 干净环境首次进入技能页：1 条内置技能、无空态、无新建入口 |
| `docs/review/skill-management-eval-2026-12-18/02-import-skill-rejected.png` | `.skill` 被拒：`INVALID_ARGUMENT: 不是 .zip 文件：...` |
| `docs/review/skill-management-eval-2026-12-18/03-102-skills.png` | 102 条技能：无搜索 / 筛选，长列表 |
| `docs/review/skill-management-eval-2026-12-18/04-shadow-duplicate.png` | 同名跨层导入后出现两行同名「项目」 |
| `docs/review/skill-management-eval-2026-12-18/05-slash-menu-102-skills.png` | 100+ 技能时 `/` 菜单只有 8 条，`skill-creator` 不在其中 |

**关键代码位置**：`src/mini_harness/skills.py:235-251,258-287,298-315,418-426`；`src/mini_harness/cli/host.py:292-326,458-461,726-816`；`shell/src/components/SkillsSettings.tsx:59-159`；`shell/src/stores/app.ts:90-93,699-755`；`shell/src/components/Composer.tsx:285-292`；`src/mini_harness/commands.py:210-218`；`src/mini_harness/builtin_skills/skill-creator/scripts/{init_skill,quick_validate,package_skill}.py`；`openspec/changes/skill-config/tasks.md:54-57`。
