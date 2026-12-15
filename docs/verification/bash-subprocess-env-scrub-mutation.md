# bash-subprocess-env-scrub：变异记录（2026-12-15）

基线：`uv run --frozen pytest tests/test_command_runner.py -q` → **8 passed**。每次变异都只改 `src/mini_harness/tools/command_runner.py` 一处、跑同一文件、然后从备份还原并复跑回基线（还原前先看 `git status`，没有把本轮未提交的改动一起回滚）。

## M1（F1：`HOME` / `LANG` 保留判据）

- **改法**：`subprocess_env` 的过滤条件追加 `name not in {"HOME", "LANG"}`——模拟「清理顺手把运行必需变量也丢了」。
- **结果**：**2 failed / 6 passed**，被杀死。
  - `test_subprocess_env_drops_sensitive_names_and_keeps_the_rest`：`KeyError: 'HOME'`
  - `test_bash_child_process_does_not_see_sensitive_environment`：`assert '\nHOME=/tmp/minihns-home\n' in ...` 失败
- **结论**：`HOME` / `LANG` 的保留不再只靠实现自述，判据会红。

## M2（F4：词边界，不许误伤）

- **改法**：`_SENSITIVE_ENV_NAME` 退回子串匹配 —— 去掉 `(?:^|[^A-Za-z0-9])` 与 `(?:[^A-Za-z0-9]|$)` 两侧边界（词根表保持不变，所以这不是 dud：它改变的是「哪些名字被丢」这一可观察行为）。
- **结果**：**2 failed / 6 passed**，被杀死。
  - `test_subprocess_env_drops_sensitive_names_and_keeps_the_rest`：`KeyError: 'MONKEY'`（`PATH` 也被连坐丢掉）
  - `test_bash_child_process_does_not_see_sensitive_environment`：`assert '\nMONKEY=banana\n' in ...` 失败
- **结论**：F4 的三条「必须保留」判据真的钉住了词边界；照 DSH 的子串口径搬过来会红。

## M3（F3：六类漏网名）

- **改法**：词根表砍回四种旧词根 `(?:KEY|PASSWORD|SECRET|TOKEN)`，边界语法保留——模拟「只扩了判据没扩词根表」。
- **结果**：**2 failed / 6 passed**，被杀死。
  - `test_subprocess_env_drops_sensitive_names_and_keeps_the_rest`：`AssertionError: assert 'GOOGLE_APPLICATION_CREDENTIALS' not in {...}`
  - `test_bash_child_process_does_not_see_sensitive_environment`：`assert '\nGOOGLE_APPLICATION_CREDENTIALS=' not in ...` 失败
- **结论**：`GOOGLE_APPLICATION_CREDENTIALS` 这一条足以杀死「词根表没扩」；`DOCKER_AUTH_CONFIG` / `GITHUB_PAT` / `KUBECONFIG` / `SSH_AUTH_SOCK` / `AZURE_CLIENT_CERTIFICATE` 与之共用同一份词根表，判据同样逐条存在。

## 还原确认

三条变异还原后跑同一文件均回到 **8 passed**；`git status --short` 只有本轮预期的改动（实现 + 测试 + 文档 + change 目录），没有变异残留。
