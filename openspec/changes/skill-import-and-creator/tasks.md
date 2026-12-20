# skill-import-and-creator tasks

每个任务是一个 red → green 单切片；括号里是它测的 seam。

## 1. 校验模块（③ + 纯函数）

- [x] 1.1 红：`tests/test_skill_package.py` 判据「缺 `SKILL.md` / frontmatter 未闭合 / `name` 非 kebab-case 各给一条可操作中文提示，且 code 分别是 MISSING_SKILL_MD / BAD_FRONTMATTER / BAD_NAME」→ 绿：`src/mini_harness/skill_package.py` 的 `check_skill_text` + `check_skill_directory`
- [x] 1.2 红：判据「`user-invocable` / `disable-model-invocation` 被接受，未知键被拒」「`_meta.json` 缺失合法、坏 JSON/坏 semver 被拒」「目录名与 frontmatter name 不一致被拒」→ 绿：同一模块补齐白名单、可选 meta、目录名一致
- [x] 1.3 红：判据「策略键值非法（`maybe`）被拒」→ 绿：宽松布尔校验

## 2. 内置 skill-creator 收口（③）

- [x] 2.1 红：`scripts/test_quick_validate.py` 判据「无 `_meta.json` 的 mini 合法技能通过」「带 `disable-model-invocation` 通过」「name 非法仍被拒」→ 绿：`quick_validate.py` 委托 `skill_package`
- [x] 2.2 红：判据「`package_skill.py` 产物是 `<name>.zip`，归档根是技能目录」→ 绿：改输出后缀
- [x] 2.3 红：判据「`init_skill.py` 不给 `--id` 也成功且 id 形如 `YYYYMMDD-xxxxxx`」→ 绿：本地生成 id，删除 `generate_skill_id` 提示
- [x] 2.4 绿：`SKILL.md` 全文去掉 `.skill` 唯一交付物与 `generate_skill_id` 的表述，写明可选 `_meta.json`

## 3. 宿主导入端点（⑥）

- [x] 3.1 红：判据「裸字节导入 `.zip` 与 `.skill` 都 201，分别落到用户级与项目级」→ 绿：`POST /skills/import` 收字节 + `X-Skill-Layer`
- [x] 3.2 红：判据「不看扩展名：无后缀但确实是 zip 的包也成功；非 ZIP 字节 400」→ 绿：`zipfile` 解析请求体（不看扩展名）
- [x] 3.3 红：判据「根级 `SKILL.md` 的包自动包成 `<name>/`」→ 绿：形状判定 + 自动加层
- [x] 3.4 红：判据「缺 `SKILL.md` / frontmatter 非法 / name 非法三个包 400，`detail` 不含内部码且含下一步」→ 绿：接 `skill_package`
- [x] 3.5 红：判据「同名跨层 409 且零写入；`overwrite: true` 后只在所选层留一份」→ 绿：冲突检测 + 清理同名副本 + 临时目录替换
- [x] 3.6 红：判据「8 MiB 上限 413；超 200 文件 / 超 4 MiB 解压 / `..` / 符号链接 400」→ 绿：沿用既有安全判定
- [x] 3.7 红（UAT P2）：「写失败不丢已有技能」——只读目录触发覆盖失败后，两层的旧副本、旧位置与列表计数都还在 → 绿：先写临时目录 → 备份旧副本 → 最后 replace，失败逐份还原

## 4. 壳侧（vitest + tsc）

- [x] 4.1 红：`SkillsSettings.test.tsx` 判据「说明是单句、≤ 60 字、无 `/` 与 `~`，且同含『自动安装到所选层级』『手动』『重新扫描』三个语义要点」「层级默认 user」→ 绿：`SkillsSettings.tsx` 文案与选择器
- [x] 4.2 红：判据「选文件后发一次 POST，体是文件、头带 layer/overwrite」「成功后重拉 GET 且不本地追加」→ 绿：`controller.importSkill` + store `importSkill`
- [x] 4.3 红：判据「409 弹冲突框，取消零写入、列表行数不变」「覆盖带 `overwrite: true` 重发」→ 绿：`Dialog` + store 结果三态
- [x] 4.4 红：判据「错误文案不含 `INVALID_ARGUMENT` / `SKILL_EXISTS`，含下一步」→ 绿：错误映射

## 5. 端到端（E2E + 真实端点）

- [x] 5.1 红：`shell/e2e/skill-import.spec.ts` 判据「`.skill`/`.zip` 各导入一次成功、层徽标正确、同名跨层取消后无重复行、三负例文案可操作」→ 绿：真实 host + 构建产物
- [x] 5.2 会话闭环（本机 OpenAI 兼容桩）：一句「帮我创建一个技能……」→ `skill` 工具加载 `skill-creator` → 创建 → 校验 → 打包 `.zip` → 导入成功；会话日志、终端输出与截图见 `docs/verification/skill-import-and-creator-real-endpoint.md`。**真实 provider 的自动触发记 BLOCKED（本沙箱无密钥）**

## 6. 收尾（固定四项）

- [x] 6.1 真实端点验收记录到 `docs/verification/skill-import-and-creator-real-endpoint.md`
- [x] 6.2 UAT 验收：独立代理按 `docs/verification/skill-import-and-creator-uat.md` 跑并独立判决；P2 修复后复判 U1–U7，总判决 PASS
- [x] 6.3 变异测试一轮，记录到 `docs/verification/skill-import-and-creator-mutation.md`
- [x] 6.4 Learning Gate：本轮晋升 `docs/lessons.md` 的 L-199（破坏性覆盖先备份后替换；Executor=`tests/test_cli_host_skills.py` 的两条回滚判据），非 NO-PROMOTION

## 7. 门禁

- [x] 7.1 `uv run ruff format --diff src tests`、`ruff check`、`mypy --strict src`、`coverage` 三步全绿
- [x] 7.2 `shell`: `npm run typecheck`、`npm run build`、`npm run test`、`npx playwright test` 全绿
- [x] 7.3 `npx --yes @fission-ai/openspec validate skill-import-and-creator --strict` 全绿
