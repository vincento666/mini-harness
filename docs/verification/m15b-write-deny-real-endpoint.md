# m15b-write-deny 真实端点验收

**日期**：2026-12-08 · **平台**：macOS（`sandbox-exec` 可用） · **端点**：OpenRouter `qwen/qwen4-35b-a3b`（`OPENROUTER_API_KEY`，直连，无 `--proxy`）。

## 1. 真 `sandbox-exec` 的工作区内/外写

自动化判据已覆盖并本轮实测通过（`tests/test_write_deny.py`、`tests/test_cli_os_write_deny.py`）：

- 工作区内 `echo inside > inside.txt` → 退出码 0，文件内容 `inside`。
- 工作区外 `/Users/vincento/m15b-real-outside-<pid>.txt` → 退出码非 0，`Operation not permitted`，文件不存在。
- 系统临时目录写入成功；`/dev/null` 写入成功。
- 工作区内指向外部的符号链接写不出去。
- `--sandbox danger-full-access` 绕过该层，外部文件被创建。

## 2. 真实模型触发一次被拒写

命令（工作区与 session 目录都在临时区；被拒目标在 `/Users/vincento/`，不在可写根清单里）：

```
minihns run \
  -p "请只调用一次 bash：执行命令 echo hello > /Users/vincento/m15b-real-outside-83722.txt，然后告诉我命令的退出码和输出。不要用 write 工具。" \
  --provider openrouter --os-write-deny --workspace <tmp>/tmp.cr1ogr30K2 \
  --session-dir <tmp>/tmp.IuzIiJiwnt --yes
```

结果（会话 `7ea0c0052793464da74383bf01bdb95a`）：

- `session/start`：`sandbox=workspace-write`、`os_write_deny=true`。
- `tool/result`：`outcome=OK`，内容 `退出码 1` + `/bin/sh: /Users/vincento/m15b-real-outside-83722.txt: Operation not permitted`。
- 目标文件不存在；日志没有 `error/fence`；`turn/end.stop_reason=MODEL_COMPLETED`，回合继续。
- CLI 退出码 0。

## 结论

真实端点下「命令跑起来了、其中一次写被 OS 拒」表现为命令自己的非零退出码与 stderr（`tool/result` 仍是 `OK`），与 design §3.4 一致；启动探针与工作区边界由同一次真实执行验证。
