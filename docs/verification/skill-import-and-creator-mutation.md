# skill-import-and-creator 变异测试

**日期**：2026-12-18。**做法**：改坏一处实现 → 跑对应判据 → 记录哪些测试变红 → 还原（还原前先看 `git status`，避免把未提交改动一起回滚）。

| # | 变异 | 改法 | 变红的判据 | 结论 |
|---|---|---|---|---|
| M1 | 冲突静默放行 | `_import_skill` 里 `if not overwrite:` → `if False:` | `tests/test_cli_host_skills.py::test_a_cross_layer_conflict_is_409_until_overwrite`（期望 409，实得 201） | 杀死 |
| M2 | 覆盖不清其它层副本 | 删掉 `self._remove_skill_copies(resolved, workspace)` 调用 | 同上：新用户级副本被项目级同名遮住，`_find_skill` 拿回项目路径，端点 400 并回滚（期望 201） | 杀死 |
| M3 | 根级 `SKILL.md` 不补目录 | `if root_shape:` → `if False:` | `test_a_root_level_skill_md_is_wrapped_into_a_directory`（期望 201，实得 400「缺少 SKILL.md」） | 杀死 |
| M4 | 面板说明回到长文案 | 单句换成带 `~/.mini-harness/skills` 的旧说明 | `SkillsSettings.test.tsx::说明是一句话，且不含内部路径与优先级细节` | 杀死 |
| M5 | 成功后本地追加而不重拉 | `await get().loadSkills()` → `set({ skills: [...get().skills, response.skill] })` | `SkillsSettings.test.tsx::导入默认用户级…`（少一次 `GET /api/skills`） | 杀死 |
| M6 | 错误文案拼内部码 | `return error.detail` → ``return `${error.code}: ${error.detail}` `` | `SkillsSettings.test.tsx::导入失败只显示宿主 detail，不拼内部码` | 杀死 |

## 还原确认

- 六个变异全部还原：`git diff` 与变异前一致；`grep -rn "mutant" src shell/src` 无命中。
- 还原后基线：`tests/test_cli_host_skills.py` 23 passed；`SkillsSettings.test.tsx` 12 passed。

## 覆盖缺口

- 无存活变异。写盘 `OSError` 分支（权限不足）没有变异覆盖：本机难以稳定构造，且它只是回 500 + 清理临时目录；记在这里，后续 change 若要补，用只读父目录构造。
- 真实 provider 的「模型是否自动触发」不属于变异测试能覆盖的范围（见 `skill-import-and-creator-real-endpoint.md` 的 BLOCKED）。
