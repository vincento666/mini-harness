# path-key-case-ambiguity：变异测试（路线 A）

**基线**：`change/path-key-case-ambiguity-impl@6528a2a`（实现与判据已在同分支上）。**平台**：Linux ext4（大小写敏感）；Windows 专属分支在本机不可达，见 §3。

**方法**：把 `src/mini_harness/tools/fences.py` 备份到 `/tmp` → 每次只改一处 → 全量 `pytest -q` → 还原备份 → `git status --short` 确认回到基线（四次还原后工作区均为空）。变异都改**可观察行为**，不改进注释。

## 1. 变异与判决

| # | 变异 | 改法 | 变红的测试 | 判定 |
|---|---|---|---|---|
| M1 | 折叠不判 `samefile`（Windows 侧） | `_windows_key` 整段换成 `return os.path.normcase(resolved)`，不再做 samefile 退让 | 无（**1711 passed / 31 skipped**） | **存活**——本机没有 Windows 解释器，见 §3 |
| M2 | POSIX 不校验 | 删掉 `_folded_existing_prefix` 的 `if disk_name != name and not _same_file(...)` 退让，恢复「`casefold` 命中就折」 | `test_fences.py::test_two_real_files_differing_only_in_case_get_two_path_keys`、`test_fences.py::test_a_fold_that_cannot_be_verified_keeps_the_requested_spelling`、`test_file_write.py::test_a_case_variant_does_not_borrow_another_files_read`、`test_file_edit.py::test_a_case_variant_does_not_borrow_another_files_read`、`test_write_scope_lease.py::test_two_real_case_variants_take_two_locks`（**5 failed / 1706 passed**） | **被杀** |
| M3 | 把 `OSError` 当折叠成功 | `_same_file` 的 `except OSError:` 从 `return False` 改成 `return True` | `test_fences.py::test_a_fold_that_cannot_be_verified_keeps_the_requested_spelling`（**1 failed / 1710 passed**） | **被杀** |
| M4 | 去掉 `disk_name != name` 短路 | `if disk_name != name and not _same_file(...)` → `if not _same_file(...)` | 无（**1711 passed / 31 skipped**） | **dud**——`samefile(p, p)` 恒真，语义等价，不算存活 |

M2 的五条红正好覆盖四个观察面：键（两条）、`write`、`edit`、租约。M2 下 `test_a_fold_that_cannot_be_verified_keeps_the_requested_spelling` 变红说明「缓存陈旧时退让成不折」这条判据不是摆设：没有 samefile 复核，陈旧的 `casefold` 映射会把请求折到已删除的旧名字上。

## 2. 为什么 M2 不是「只红一条」

键是 CAS（`file_tools.py:143` / `:158`）、租约（`dispatch.py:197`）、围栏文案（`fences.py` 的 `judge_fence`）三处共用的**同一个**字符串。M2 把键的语义改回「折到候选写法」，三处消费者一起错，所以红的是三条业务判据加两条键判据，而不是其中一条。反向也成立：修好键，三处一起正确，不需要在消费者处各改一行（`git diff` 里 `file_tools.py` / `dispatch.py` 零改动）。

## 3. 残留缺口：M1 与 Windows 专属分支

`_windows_key` 标了 `# pragma: no cover - Windows 专属`（与 `pyproject.toml` 里既有的平台约定一致：Windows 专属块在 POSIX 门禁机上结构性不可达）。因此：

- M1 在 Linux 上**必然存活**，这是环境缺口，不是判据缺口。
- 它的杀手是同分支新增的 `tests/test_fences.py::test_default_ntfs_folds_while_a_case_sensitive_directory_does_not`：默认 NTFS 目录断言同键、`fsutil file setCaseSensitiveInfo` 打开的目录断言两键。这条判据只有在 Windows 解释器上才真跑；本机（Linux）上它是 `skip`，`skip` 原因写进测试输出。
- **未验证项**：M1 在 Windows 上是否真的被那条判据杀死，本次会话无法给出证据。判定归三端 CI 的 `gates (windows-latest)`，或一次 Windows 真机 UAT（`docs/verification/path-key-case-ambiguity-uat.md` 场 A7）。在此之前不要把 Windows 侧的退让当作已验证。

## 4. 还原后的基线确认

四次还原后 `git status --short` 均为空、`git diff --stat` 为空；最后一次全量跑在还原后的代码上（M4 那一轮即还原前最后一次全量，结果 1711 passed / 31 skipped，与提交时的门禁读数一致，多出的 1 条是随后补的缓存陈旧判据）。
