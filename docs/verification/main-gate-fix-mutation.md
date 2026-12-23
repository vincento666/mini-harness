# main-gate-fix：变异测试

**日期**：2026-12-23　**范围**：只对第 1 项（seatbelt profile 判据）做变异；第 2–4 项是脚本退出码
与实测输出，没有可「改坏一行实现」的语义判据。

**方法**：改一处实现 → 跑 `UV_FROZEN=1 uv run --frozen pytest -q tests/test_write_deny.py` →
记录红点 → 用编辑工具还原 → `git status --short` 为空 + 同一命令回到 `15 passed / 3 skipped`。
还原不经过 `git checkout --`，避免连带回滚本轮未提交改动。

| # | 变异 | 改法 | 结果 | 杀死它的判据 |
|---|---|---|---|---|
| M1 | 可写根漏 `/tmp` | `writable_roots` 的候选从 `(gettempdir(), "/tmp")` 改成 `(gettempdir(),)` | 杀（仅在 `TMPDIR=/var/tmp` 下） | `test_seatbelt_profile_lists_exactly_the_writable_roots` 的独立重算期望列表 |
| M2 | 缺 `sandbox-exec` 不再 fail closed | `confine` 里 `raise SandboxUnavailable` 改成 `executable = MACOS_SANDBOX_EXEC` | 杀 | `test_seatbelt_confine_fails_closed_without_sandbox_exec`（`DID NOT RAISE`） |
| M3 | profile 漏 `(deny file-write*)` | 删除 profile 里的 `(deny file-write*)` 行 | 杀 | 同一 profile 判据的 `assert "(deny file-write*)" in profile` |

## M1 的 dud 判定（重要）

默认环境 `TMPDIR=/tmp` 时，`tempfile.gettempdir()` 已经是 `/tmp`，删掉 `/tmp` 候选是**语义等价**的
（dud mutant），第一次跑仍 `15 passed`。把 `TMPDIR` 改成 `/var/tmp` 后，期望列表变成
`[workspace, /var/tmp, /tmp]`，变异体少了 `/tmp`，判据红：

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

结论：该判据确实在钉「三个根」而不是「两个根恰好等于 gettempdir 的两条路径」，但杀它需要让
`gettempdir()` 与 `/tmp` 分离——这正是「族里不显眼的成员」。

## 结论

3 个变异全部被杀，还原后基线 `15 passed / 3 skipped`，工作区干净。无存活变异，不新增判据。
