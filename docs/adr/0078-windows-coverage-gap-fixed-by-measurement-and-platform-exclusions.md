---
status: accepted
---

# Windows 覆盖率缺口用「修测量 + 逐行排除平台不可达」收口，不降地板也不做分平台地板

三端共用同一个 `fail_under = 94`（`pyproject.toml`），2026-12-24 的 `gates (windows-latest)` 实测 `TOTAL 92.47%`（9582 语句 / 722 未覆盖，run 51620133486），而 `ubuntu-latest` 同一提交是 94.71%（507 未覆盖）：净差 215 行里 115 行是**测量丢失**——`tests/test_cli_web.py::_stop` 在 Windows 上用 `terminate()`（`TerminateProcess`），web 子进程来不及收尾，`coverage run` 的 partial 数据文件根本不落盘，`cli/web.py` 于是只剩 164/289；其余是平台不可达。收口分两半：① 把 `_stop` 改成往子进程独占的那张控制台广播 `CTRL_BREAK_EVENT`（web / host 都把 `SIGBREAK` 收成同一个停止事件，走正常返回 0 的收尾路径），把测量拿回来；② 对确实只在一个平台可达的行，在源码里逐行标 `# pragma: no cover - <理由>`，而不是整文件 `omit`（omit 会把同文件另一端可达的语句一起扣掉，2026-12-01 实测 omit 后只有 94.65%，反而更低）。排除清单必须逐行有理由：`show_missing = true` 让每端 CI 日志逐行打出缺号，被排除的行从缺号里消失是可复核的事实。

Considered options：**降地板到 92**——否，那等于把 Windows 端的结构性欠账摊给另外两端，`main` 的 94 就不再是同一个数；**分平台地板**（windows 92 / posix 94）——否，任务明列为非目标，且会让「windows 端缺多少」永远不需要被解释；**整文件 `omit` `cli/web.py` 与 `tools/process_containment.py`**——否，两端可达的语句会一起被扣掉，实测反而更低；**补 146 行可执行未测**——不在本次范围，那是另一件（且其中 27 行属于 `cli/host.py` 的子进程记账，修了 `_stop` 会自动回到分母的分子里）。

Cost：① 被排除的行在**另一端也一样不计**（`# pragma: no cover` 是全平台生效），所以 ubuntu 会丢掉 80 条本来覆盖到的 POSIX 语句，实测由 94.71% 降到 94.7x%（仍在地板之上）；② Windows 收尾从「`TerminateProcess` 必成功」变成「控制台广播 + 15 秒兜底 kill」，广播失败时 `_stop` 会显式报错而不是静默降级，代价是每次收尾多一个一次性 helper 子进程；③ 排除按**块**做（pragma 打在 `def` / `with` 起始行上），块数而不是行数才是审计单位，逐块清单在 `docs/verification/n2-windows-coverage.md` §4；④ `cli/host.py` 的 34 行与 `session/host.py` 的 6 行**不排除**：它们是「远程会话工作区由启动期固定」的执法点（`632` / `1456` / `1557` / `1843-1848`）与远程启动校验，属于 host 子进程在 `tests/test_cli_host.py` 里被 `terminate()` 打死造成的测量丢失，不是平台派生行——排除它们等于把可执行代码藏起来，那份欠账留在 `test_cli_host.py`（本次白名单外）；⑤ 排除清单与源码行号绑定，改那几段代码时必须同步改 pragma，漂移由「行号不再命中」暴露为覆盖率下降，不是静默生效。行为与清单以 `docs/verification/n2-windows-coverage.md` 为准。
