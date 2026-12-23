# Tasks: path-key-case-ambiguity（路线 A）

> 定案：路线 A（保留 `normcase` 作折叠来源，只在折叠会落到另一份真实文件时退让）。规格不动，
> 实现追上 `openspec/specs/file-tools/spec.md` 的「同一目录下 `a.md` 与 `A.MD` 是两个键」。

## 1. 键的判据

- [x] 1.1 seam ②：`tests/paths.py::case_sensitive` 探测 helper（写两份仅大小写不同的文件再看读回值），
      `test_two_real_files_differing_only_in_case_get_two_path_keys`——两份共存的两个键
- [x] 1.2 seam ②：`test_a_fold_that_cannot_be_verified_keeps_the_requested_spelling`——`samefile`
      判不出来（缓存陈旧 / 条目已删）时保留请求写法
- [x] 1.3 seam ②：`test_default_ntfs_folds_while_a_case_sensitive_directory_does_not`——默认 NTFS
      目录同键、`fsutil file setCaseSensitiveInfo` 打开的目录两键；`fsutil` 不可用即 `skip` 并留原因

## 2. 写前必读契约

- [x] 2.1 seam ③：`test_a_case_variant_does_not_borrow_another_files_read`（`test_file_write.py`）——
      读 `A.MD` 后写 `a.md` 是 `WRITE_WITHOUT_READ`，两份文件字节都不变
- [x] 2.2 seam ③：同名判据（`test_file_edit.py`）——`WRITE_WITHOUT_READ` 而不是 `STALE_EDIT`，
      `a.md` 不被改写

## 3. 写作用域租约

- [x] 3.1 seam ②：`test_two_real_case_variants_take_two_locks`——两份真实文件各一把锁，并发都 `OK` 且区间重叠
- [x] 3.2 seam ②：`test_two_members_creating_new_case_variants_still_share_one_lock`——不存在的尾部
      仍由 `normcase` 折叠，并发创建 `NewFile.txt`/`newfile.txt` 互斥（Windows 专属判据）

## 4. 实现

- [x] 4.1 `path_key` 路线 A：POSIX 逐成分折到候选写法前先 `samefile` 复核；Windows 保留 `normcase`
      只在「折叠目标是另一份真实文件」时退让；`OSError` 一律不折叠。三处消费者（CAS / 租约 / 围栏文案）
      共用同一个键，随键自动正确，逐处核对无独立改动

## 5. 收尾

- [ ] 5.1 真实端点验收（留给独立会话）
- [ ] 5.2 UAT 验收（独立代理跑与判决；场次手册 `docs/verification/path-key-case-ambiguity-uat.md`，路线 B 一组标 `N/A`）
- [x] 5.3 变异测试一轮（折叠不判 `samefile`、POSIX 不校验、`OSError` 当折叠成功、去掉短路 dud；记录 `docs/verification/path-key-case-ambiguity-mutation.md`）
- [x] 5.4 Learning Gate：`NO-PROMOTION`——收件箱已 15/15 满、本文件 259/260 行；Windows 专属分支在单端门禁机上不可达这条已由 `pyproject.toml` 的平台约定与 L-183 覆盖，不作新增，缺口记在变异文档 §3
