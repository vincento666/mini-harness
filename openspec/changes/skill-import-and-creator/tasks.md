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
