# main-gate-fix：变异测试

**日期**：2026-12-23　**范围**：只对第 1 项（seatbelt profile 判据）做变异；第 2–4 项是脚本退出码
与实测输出，没有可「改坏一行实现」的语义判据。

**方法**：改一处实现 → 跑 `UV_FROZEN=1 uv run --frozen pytest -q tests/test_write_deny.py` →
记录红点 → 用编辑工具还原 → `git status --short` 为空 + 同一命令回到 `15 passed / 3 skipped`。
还原不经过 `git checkout --`，避免连带回滚本轮未提交改动。

| # | 变异 | 改法 | 结果 | 杀死它的判据 |
|---|---|---|---|---|
| M1 | 可写根漏 `/tmp` | `writable_roots` 的候选从 `(gettempdir(), "/tmp")` 改成 `(gettempdir(),)` | 判据内已钉 `TMPDIR`，默认环境不设变量即可观察 | `test_seatbelt_profile_lists_exactly_the_writable_roots` 的独立重算期望列表 |
| M2 | 缺 `sandbox-exec` 不再 fail closed | `confine` 里 `raise SandboxUnavailable` 改成 `executable = MACOS_SANDBOX_EXEC` | 杀 | `test_seatbelt_confine_fails_closed_without_sandbox_exec`（`DID NOT RAISE`） |
| M3 | profile 漏 `(deny file-write*)` | 删除 profile 里的 `(deny file-write*)` 行 | 杀 | 同一 profile 判据的 `assert "(deny file-write*)" in profile` |

## M1 的 dud 与收紧（重要）

首次跑 M1 时默认环境 `TMPDIR=/tmp`，`tempfile.gettempdir()` 已经是 `/tmp`，删掉 `/tmp` 候选是
**语义等价**的（dud mutant），仍 `15 passed`。当时把 `TMPDIR` 改成 `/var/tmp` 才能杀：

```
$ TMPDIR=/var/tmp UV_FROZEN=1 uv run --frozen pytest -q tests/test_write_deny.py
  Full diff:
    [
        '/var/tmp/pytest-of-trae/pytest-0/test_seatbelt_profile_lists_ex0',
        '/var/tmp',
  -     '/tmp',
    ]
1 failed, 14 passed, 3 skipped
```

独立验收后按「判据要有牙」收紧：用例内把 `TMPDIR` 钉到 `tmp_path/pinned-tmpdir`（并清掉
`tempfile.tempdir` 缓存），三个可写根在默认门禁环境里也不再重合。同一变异在**不加任何环境
变量**的默认跑法下被杀：

```
$ UV_FROZEN=1 uv run --frozen pytest -q tests/test_write_deny.py
  Full diff:
    [
        '/tmp/pytest-of-trae/pytest-1/test_seatbelt_profile_lists_ex0',
        '/tmp/pytest-of-trae/pytest-1/test_seatbelt_profile_lists_ex0/pinned-tmpdir',
  -     '/tmp',
    ]
1 failed, 14 passed, 3 skipped
```

结论：判据钉的是「三个根」而不是「gettempdir 恰好覆盖到的根」；平台差异（`gettempdir()==/tmp`）
会让变异退化成 dud，靠钉输入消除。

## 已接受 dud：`writable_roots` 的去重分支（不修实现）

钉定 `TMPDIR` 后三个根互不相同，`writable_roots` 里 `if resolved not in roots` 这条去重分支
在默认判据下不再被触发：

- 删掉去重：`d31c24b` **存活**（钉定后没有重复输入，返回值相同）；
- 同一改法在 `14c99e2` **被杀**（当时 `gettempdir() == /tmp`，去重才让返回值少一项）。

两者**执行面等价**（同一组可写根、同一 profile 语义），只有返回值形状可能不同；按「不为不可能
场景补判据、不为单次使用加分支」接受这个 dud，**不为它改实现**，也不为它新增测试。

## 结论

3 个指定变异全部被杀（M1 由判据内钉 `TMPDIR` 保证默认环境可观察），另有 1 个**已接受 dud**
（去重分支，理由见上）。还原后基线 `15 passed / 3 skipped`，工作区干净。
