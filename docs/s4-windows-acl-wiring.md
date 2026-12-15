# s4-windows-acl 接线说明（S3 合入后由集成任务执行）

本 change 只交付后端与判据，**没有**改 `src/mini_harness/tools/write_deny.py`（S3 正在改它）。
接线一共三处代码级改动 + 两处文档账，全部在既有文件里，不需要新缝。

## 1. `write_deny.py`：给 `win32` 一个后端

```python
def write_deny_provider_for(platform: str | None = None) -> WriteDenyProvider:
    name = sys.platform if platform is None else platform
    if name == "darwin":
        return MacSeatbeltWriteDeny()
    if name.startswith("linux"):
        return LinuxBwrapWriteDeny()
    if name == "win32":
        # 函数内 import 不是风格问题：`write_deny_windows` 反过来 import 本模块的
        # `ConfinedCommand`，模块级 import 会成环（本模块此时还没定义它）。
        from mini_harness.tools.write_deny_windows import WindowsAppContainerWriteDeny

        return WindowsAppContainerWriteDeny()
    return UnavailableWriteDeny()
```

同时把 `UnavailableWriteDeny` 的 docstring 从「没有实现后端的平台（Windows）」改成
「没有实现后端的平台」——它此后只剩「未知平台」这一种用途。

## 2. `tests/test_write_deny.py`：平台选择断言

```python
-from mini_harness.tools.write_deny import (..., UnavailableWriteDeny, ...)
+from mini_harness.tools.write_deny_windows import WindowsAppContainerWriteDeny

 def test_platform_selection_fails_closed_outside_macos_and_linux() -> None:
     assert isinstance(write_deny_provider_for("darwin"), MacSeatbeltWriteDeny)
     assert isinstance(write_deny_provider_for("linux"), LinuxBwrapWriteDeny)
-    assert isinstance(write_deny_provider_for("win32"), UnavailableWriteDeny)
+    assert isinstance(write_deny_provider_for("win32"), WindowsAppContainerWriteDeny)
     with pytest.raises(SandboxUnavailable):
         UnavailableWriteDeny().probe()
```

`tests/test_write_deny.py::test_default_provider_on_this_platform_is_probe_safe` 的
`else` 分支（`# pragma: no cover - Windows 专属`）也要跟着从 `UnavailableWriteDeny` 改成新后端。

## 3. 无需改动的地方（已就绪）

- `cli/host.py` 的启动期探针：`write_deny_provider.probe()` 已经在 bind 之前，失败 → `SANDBOX_UNAVAILABLE` + 退出码 2。
- `session/assembly.py` 的装配期探针：同形，失败在建日志之前。
- `command_runner.py` 的 `confine()` 分支：`create_subprocess_exec(*confined.argv, cwd=..., env=child_env)` 已经满足启动器的需要（`cwd` 由启动器再显式传给 `CreateProcessW`，`env` 是清理过的那份）。
- `components.py` / `default_command_runner(write_deny)`：不需要新参数。

## 4. 接线后要跑的门禁

```bash
uv run pytest tests/test_write_deny.py tests/test_write_deny_windows.py -q
uv run ruff check src tests && uv run ruff format --diff src tests
uv run mypy --strict src
uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine
uv run coverage report --fail-under=94 --show-missing
```

Windows CI 是唯一能证明 AppContainer 那一半的地方（`windows-latest` 的 `gates.yml` 已经在跑全量）。

## 5. 文档账（集成任务顺手补）

- `docs/CURRENT.md`：新增一行 S4 状态（本 change 刻意不写，避免与 S3 在同一文件撞车）。
- `openspec/changes/s4-windows-acl/tasks.md` 的 5.1 打勾，然后按流程归档（sync delta 进
  `openspec/specs/bash-tool/spec.md` → 移进 `archive/` → `openspec validate --all --strict`）。
- `docs/verification/s4-windows-acl-uat.md` 的观察表要在 Windows 上填完才能归档。
