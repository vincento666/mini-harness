# 验证契约：skill-import-and-creator

**日期**：2026-12-18。人审的这一页；通过后进入 apply。

## 目标

用户不离开产品就能把一个技能包装进所选层级，并且从一句自然语言让 `skill-creator` 产出的包能直接装上。

## 可观察行为

1. 设置 →「技能」的说明是一句话（≤ 60 字），不含内部路径与优先级细节，且必须含「自动安装到所选层级」「手动」「重新扫描」三个语义要点。
2. 选择 `.zip` / `.skill` 包并选层级后点导入：文件字节上传到宿主，包落到所选层级，列表刷新后层徽标正确；默认层级是用户级。
3. 缺 `SKILL.md`、frontmatter 非法、`name` 非法的三个包被拒，界面给可操作中文提示且不含内部错误码。
4. 目标名字已在另一层时出现显式冲突框；取消后列表无重复行、磁盘零写入；确认覆盖后只在所选层留一份。
5. 一句「帮我创建一个技能……」会话里 `skill-creator` 被加载，产物 `<name>.zip` 通过同一套校验并成功导入。

## 判据（seam 映射 + 证据等级）

| 行为 | 判据 | 证据等级 |
|---|---|---|
| 1 | `shell/tests/components/SkillsSettings.test.tsx` 断言 `skills-desc` 文本无 `/`、无 `~`、按句号切分只有一句且长度 ≤ 60，并同时含「自动安装到所选层级」「手动」「重新扫描」（换一句同长度但不同义的文案必须红）；`shell/e2e/skill-import.spec.ts` 在真实页面上重复同一断言 | 跑到 |
| 2 | `tests/test_cli_host_skills.py`：`.zip` 落用户级、`.skill` 落项目级、默认层是 user；E2E 断言层徽标与成功提示；`GET /skills` 的 `source` 指向目标目录 | 跑到 |
| 3 | `tests/test_cli_host_skills.py` + `tests/test_skill_package.py`：三个负例 400、`detail` 不含 `INVALID_ARGUMENT` 且含下一步；E2E 断言 `skill-import-error` 文本 | 跑到 |
| 4 | `tests/test_cli_host_skills.py`：409 零写入、`overwrite` 后旧副本消失；E2E 冲突框出现、取消后同名行数仍为 1 | 跑到 |
| 5 | 真实端点会话日志 + 终端输出 + 截图；产物 `package_skill.py` 输出 `.zip`，导入返回 201 | 真实应用复现 |

## 坏法清单（变异种子）

1. 仍按扩展名收包（`.txt` 里塞 zip 被拒 / `.skill` 被拒）
2. 冲突时静默 201 写入隐藏副本（列表出现两行同名）
3. 覆盖只写目标层、不清其它层同名副本（新包被遮住）
4. 根级 `SKILL.md` 直接散写到技能根目录
5. 校验放行未知 frontmatter 键 / 误拒 `user-invocable`
6. 覆盖失败后丢旧副本或留下半成品（P2 已由 `test_a_failed_overwrite_keeps_every_existing_copy` / `test_a_failed_stage_restores_the_overwritten_target` 钉住）目录
7. 前端把 `code: detail` 原样显示
8. 成功后本地追加响应而不是重拉列表

## 不验什么

- 编辑 / 删除 / 远程市场 / 搜索与分组（明确不做）
- `.skill` 与 `.zip` 的字节差异（没有差异，只验两条都收）
- 三端真机差异（Windows 路径分隔、大小写、权限位）——由 CI 三端 `gates` 兜底，不在本机另测
- 100+ 技能的查找体验（另一组缺口）

## 待裁决

- 独立验收由测试工程师新会话执行；本 change 不合并。
