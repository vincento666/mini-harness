# skill-config tasks

每个任务是一个 red → green 单切片；括号里是它测的 seam。

## 1. 发现：多级根与来源路径（③）

- [x] 1.1 红：`tests/test_skills.py` 加「项目技能从启动目录向上逐级发现」与「更近的项目目录同名胜出」两条判据 → 绿：`skill_roots` 改为按祖先目录生成，rank `100 + 2d`，两个根同 rank，向上最多 20 层
- [x] 1.2 红：判据「同目录里新根 `.mini-harness` 胜过旧根 `.minihns`」→ 绿：同 rank + 既有路径字典序裁决
- [x] 1.3 红：判据「来源路径可追溯」（`Skill.path` 是 `SKILL.md` 绝对路径）→ 绿：`skill_roots` 用 `os.path.abspath` 归一
- [x] 1.4 红：判据「`.agents/skills` 只在启动目录、仍排在用户级之前」→ 绿：保持 rank 200

## 2. 容错：警告通道与未闭合 frontmatter（③）

- [x] 2.1 红：`caplog` 判据「坏条目记一条 warning 且好条目仍在」→ 绿：`_read_skill` 返回原因并 `warning`
- [x] 2.2 红：判据「frontmatter 未闭合被跳过」→ 绿：`_frontmatter` 区分「未闭合」与「没有 frontmatter」
- [x] 2.3 红：判据「坏 `skills.json` 记 warning 且不崩」→ 绿：`load_skill_toggles` 的坏文件分支

## 3. 开关存储与过滤（②③）

- [x] 3.1 红：`tests/test_skill_settings.py` 判据「缺省全部启用 / 坏文件按全部启用 + warning / 禁用名单排序」→ 绿：`load_skill_toggles` + `save_skill_toggles`（原子写 0600）
- [x] 3.2 红：判据「禁用的技能不进目录消息、`skill` 工具给 `TOOL_ARGS_INVALID`、命令面没有它」→ 绿：`FilesystemSkillCatalog` 持 `disabled`，快照与 `get` 都过滤
- [x] 3.3 红：判据「禁用名字不复活被遮蔽的层」→ 绿：过滤在 `SkillRegistry.snapshot()` 合并之后

## 4. 宿主端点（⑥）

- [x] 4.1 红：`tests/test_cli_host_skills.py` 判据「`GET /skills` 回 name/description/source/enabled 且含禁用项」→ 绿：新增路由与 handler
- [x] 4.2 红：判据「`PATCH` 往返 + 重启后仍为 false」→ 绿：写 `skills.json`
- [x] 4.3 红：判据「404 `SKILL_NOT_FOUND` / 400 `INVALID_ARGUMENT` 且不写盘」→ 绿：先校验后落盘
- [x] 4.4 红：判据「`protocol` 仍 1、`capabilities` 键集合不变」→ 绿：零改动（回归）

## 5. 壳侧（vitest + tsc）

- [x] 5.1 红：`shell/tests/components/SkillsSettings.test.tsx` 判据「切到技能页才 GET、行显示来源/描述/勾选态」→ 绿：`runtime/types.ts` + `controller.ts` + `stores/app.ts` + `SkillsSettings.tsx`
- [x] 5.2 红：判据「切换发一次 PATCH 且不重拉整表；失败保留原状态并显示错误」→ 绿：`setSkillEnabled`
- [x] 5.3 红：判据「重新扫描重发 GET；空列表显示空态」→ 绿：`loadSkills` + 空态
- [x] 5.4 红：判据「设置里出现技能 tab，未选中时不发请求」→ 绿：`SettingsPanel` 加 tab 与挂载（既有段零改动）

## 6. 内置 skill-creator（③④）

- [x] 6.1 红：判据「内置层出现在清单里：`rank == 600`、`source == bundled`、路径在包内」→ 绿：把技能落进 `src/mini_harness/builtin_skills/skill-creator/`
- [x] 6.2 红：判据「同名时项目技能仍胜出」「同名只出现一次」→ 绿：零改动（既有裁决已是项目 > 用户 > 内置）
- [x] 6.3 红：判据「内置技能可以被禁用」→ 绿：零改动（开关按名字过滤，不分层）
- [x] 6.4 绿：包内 `scripts/` 修到 ruff + `mypy --strict` 干净；覆盖率 `omit` 记在 `pyproject.toml` 并写明理由

## 7. 技能管理缺口（⑥ + vitest）

- [x] 7.1 红：判据「`GET /skills` 带 `layer`，内置项为 `bundled`」→ 绿：`_skill_entry` 加 `layer`
- [x] 7.2 红：判据「详情回剥掉 frontmatter 的正文 + 未知名字 404」→ 绿：`GET /skills/{name}`
- [x] 7.3 红：判据「导入合法包落进用户层 / 重名 409 / 越界 400 / 不合格回滚 400 / 非 zip 400」→ 绿：`POST /skills/import` + `_archive_files`
- [x] 7.4 红：壳判据「层徽标」「详情按需拉且缓存」「导入发一次 POST 并插行」→ 绿：`SkillsSettings` + `importSkill`

## 8. 收尾（固定四项）

- [ ] 8.1 真实端点验收：宿主起真实进程，`GET /skills` → `PATCH` → 新会话目录消息里确实少一个技能（记录到 `docs/verification/skill-config-real-endpoint.md`）
- [ ] 8.2 UAT 验收：独立代理按 `docs/verification/skill-config-uat.md` 跑并独立判决
- [ ] 8.3 变异测试一轮：至少 6 条，逐条记录到 `docs/verification/skill-config-mutation.md`
- [ ] 8.4 Learning Gate：把可复用教训写进 `docs/lessons.md` 收件箱，或写 `NO-PROMOTION`

