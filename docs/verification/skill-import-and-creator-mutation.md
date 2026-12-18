# skill-import-and-creator 变异测试

**日期**：2026-12-18（UAT 复判后重跑）。**基线**：`change/skill-import-s9-evidence` 的修复前树（`133ce971`）+ 本提交；判据基线 `tests/test_cli_host_skills.py` **25 passed**、`shell/tests/components/SkillsSettings.test.tsx` **12 passed**。

**做法**：改坏一处实现 → 跑对应判据 → 记录哪些测试变红 → `git checkout --` 还原（还原前先看 `git status`，避免把未提交改动一起回滚）。变异都落在**可观察行为**上；语义等价改法不记。

| # | 变异 | 改法 | 变红的判据（原始失败行） | 结论 |
|---|---|---|---|---|
| M1 | 覆盖时跳过备份 | 删掉 `_import_skill` 里 `if conflicted and overwrite:` 下的 `self._stage_skill_removals(...)` | `test_a_cross_layer_conflict_is_409_until_overwrite`：`AssertionError: {"error": {"code": "INVALID_ARGUMENT", "detail": "技能包写入后发现不到这个技能；已恢复原有技能…"}}`（1 failed / 24 passed） | 杀死 |
| M2 | 替换前先清备份 | 在 `os.replace(temporary, target)` 前插一行 `self._drop_staged_copies(staged)` | `test_a_failed_replace_restores_the_overwritten_target`：`FileNotFoundError: .../home/skills/rollback-demo/SKILL.md`（1 failed / 24 passed） | 杀死 |
| M3 | 回滚不还原 | `_restore_skill_copies` 函数体首行插 `return` | `test_a_failed_replace_restores_the_overwritten_target`：`FileNotFoundError: .../home/skills/rollback-demo/SKILL.md`（1 failed / 24 passed） | 杀死 |
| M4 | 冲突静默放行 | `if not overwrite:` → `if False:` | `test_importing_the_same_name_twice_is_409_and_writes_nothing`（`assert 500 == 409`）、`test_a_cross_layer_conflict_is_409_until_overwrite`（`assert 400 == 409`）（2 failed / 23 passed） | 杀死 |
| M5 | 根级 `SKILL.md` 不补目录 | `if root_shape:` → `if False:` | `test_a_root_level_skill_md_is_wrapped_into_a_directory`（400「技能包里缺少 SKILL.md」）、`test_archive_root_shape_returns_no_name`（`_ImportRejected`）（2 failed / 23 passed） | 杀死 |
| M6 | 成功后本地追加而不重拉 | `await get().loadSkills()` → `set({ skills: [...get().skills, response.skill] })` | `SkillsSettings.test.tsx::导入默认用户级…`（少一次 `GET /api/skills`） | 杀死 |
| M7 | 面板说明回到长文案 | 单句换成带 `~/.mini-harness/skills` 的旧说明 | `SkillsSettings.test.tsx::说明是一句话，且不含内部路径与优先级细节` | 杀死 |
| M8 | 错误文案拼内部码 | `return error.detail` → ``return `${error.code}: ${error.detail}` `` | `SkillsSettings.test.tsx::导入失败只显示宿主 detail，不拼内部码` | 杀死 |

## 复跑命令

```bash
# 每条变异：改一行 → 跑 → 还原
UV_DEFAULT_INDEX=https://pypi.org/simple uv run pytest -q tests/test_cli_host_skills.py -p no:cacheprovider
git checkout -- src/mini_harness/cli/host.py     # 还原
# 壳侧（M6–M8）在 `shell/`：
UV_DEFAULT_INDEX=https://pypi.org/simple npx vitest run tests/components/SkillsSettings.test.tsx
```

## 还原确认

- M1–M5 全部还原：`git checkout -- src/mini_harness/cli/host.py` 后 `git status --short` 只剩本轮要提交的测试文件改动；还原后 `tests/test_cli_host_skills.py` 回到 **25 passed**。
- M6–M8 未改实现文件（改完即还原同一文件），`git diff --stat shell/src` 为空。

## 覆盖缺口

- 无存活变异。三个原子性变异（M1 跳过备份、M2 替换前清备份、M3 回滚不还原）分别被「跨层只剩一份」与「替换失败后两层旧副本仍在原位置且计数不变」的判据杀死；这两条判据用「把父路径/目标路径占成普通文件」构造失败，不依赖 `chmod` 权限位（Windows 上 `0o555` 不阻止建文件，会静默变成 201）。
- 真实 provider 的「模型是否自动触发」不属于变异测试能覆盖的范围（见 `skill-import-and-creator-real-endpoint.md` 的 BLOCKED）。
- 已知且**不在本 change 修**的基线风险：`_archive_files` 用 `PurePosixPath` 判绝对路径/`..`、落盘用平台 `Path`，在 Windows 上 `C:\evil`、`\\srv\share\x`、`a\..\..\x` 可能绕过检查；同一处先整份解压再累加体积。由验收方另记。
