---
status: accepted
---

# 启动窗口（spawn 窗口）里的 Ctrl-C 优雅退出 130，而不是 -2/-15

`#214` 在 macOS 三端门禁偶发：`tests/test_cli_chat.py::test_sigint_at_the_prompt_ends_the_session_cleanly` 等到 `session/start` 落盘就发 `SIGINT`，子进程却以 `-2` 结束。根因不是会话循环本身：信号可以落在 `_chat` 装好处理器之前（装配阶段），也可以落在处理器已装、提示符/主循环 `try` 还没接住的那段窗口（例如 `start_session` 之后、`readline` 之前）；这些窗口里的 `KeyboardInterrupt` 没被接住，CPython 3.12 在未处理 `KeyboardInterrupt` 退出时会再向自己发一次 `SIGINT`，父进程读到的 `returncode` 就是 `-2`（`SIGTERM` 同类窗口是 `-15`）。裁决：**从 CLI `main` 入口到 `chat` 第一次打出提示符（以及 `run` / `serve` 等入口接管信号之前）都属于启动窗口，窗口内的 Ctrl-C 一律优雅退出，退出码 130（128 + SIGINT），不打印 traceback**。会话已写出 `session/start` 就补写 `session/end` 再以 130 退出；会话还没开始就由 `main` 兜底返回 130，不留下半开会话。第一次提示符打出去之后语义不变：提示符上 Ctrl-C 仍是写 `session/end`、退出码 0；轮进行中仍是只取消当前轮、会话继续；`run` / `serve` 会话进行中仍是 `ABORTED`、退出码 5。不改协议版本，不 fork 监督进程。

Considered options：**只改测试等提示符**——否，测试稳定了，但真实用户在启动窗口按 Ctrl-C 仍会得到 `-2` 和 traceback，且没有回答窗口内期望行为；**只在 `_chat` 里把 `signal.signal` 提前到装配之前**——不够，处理器装好到主循环接住之间仍有窗口，且 `run` / `serve` 的启动窗口没有覆盖；**启动窗口置 `SIG_IGN`**——否，Ctrl-C 会被吞掉而不是退出，违背「优雅退出」；**起一个父进程做监督/转发信号**——否，本次约束明确不 fork，且增加进程树与收尾复杂度。

代价与边界：① 130 是 POSIX 约定（128 + 2），Windows 的 Ctrl-C 退出码口径不同，沿用既有 Windows Ctrl-C 黑盒 skip 边界；② `main` 层的兜底把任何未接住的 `KeyboardInterrupt` 都映射成 130，包括 `run` / `serve` / `host` / `web` 的启动窗口，这是有意的统一语义；③ Python 解释器开始执行 `main` 之前的极短窗口（进程刚 exec、解释器还没装默认处理器）由 OS 默认处置，进程内无法拦截，本 ADR 不声称覆盖；④ 既有 `test_sigint_at_the_prompt_ends_the_session_cleanly` 改为等 stdout 提示符出现再发信号（确定性屏障），另加一条用 FIFO 配置卡住启动装配的回归判据，确定性地命中启动窗口并断言 130 且无 traceback；⑤ 回滚即 revert 对应提交，无数据或格式迁移。
