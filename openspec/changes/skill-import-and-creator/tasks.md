# skill-import-and-creator tasks

每个任务是一个 red → green 单切片；括号里是它测的 seam。

## 1. 校验模块（③ + 纯函数）

- [x] 1.1 红：`tests/test_skill_package.py` 判据「缺 `SKILL.md` / frontmatter 未闭合 / `name` 非 kebab-case 各给一条可操作中文提示，且 code 分别是 MISSING_SKILL_MD / BAD_FRONTMATTER / BAD_NAME」→ 绿：`src/mini_harness/skill_package.py` 的 `check_skill_text` + `check_skill_directory`
- [x] 1.2 红：判据「`user-invocable` / `disable-model-invocation` 被接受，未知键被拒」「`_meta.json` 缺失合法、坏 JSON/坏 semver 被拒」「目录名与 frontmatter name 不一致被拒」→ 绿：同一模块补齐白名单、可选 meta、目录名一致
- [x] 1.3 红：判据「策略键值非法（`maybe`）被拒」→ 绿：宽松布尔校验
