# release-0.2.0 UAT 场次与观察表

- 版本：`0.2.0`，分支 `release/0.2.0`，代码基线 `42f3db25`，版本落点提交 `d55c22ce`
- 执行：独立子代理（只记录读数与证据，不宣布通过）；判决：另一独立上下文子代理（独立查日志与产物后给逐场 PASS/FAIL）；主线程填表
- 证据目录（本机临时，不入库）：`/tmp/release-0.2.0-uat/`

## 场次

- **R1 版本落点一致**：`node scripts/version.mjs` 四个落点均为 `0.2.0`；`minihns --version` 为 `0.2.0`；`shell/package.json`、`desktop/package.json` 根版本 `0.2.0`；`uv.lock` 的 `mini-harness` 为 `0.2.0`。
- **R2 构建与 web 托管 smoke**：`cd shell && npm run build` 成功且 `dist/index.html` 存在；起临时 host + web（独立端口与目录），`GET /api/health` 返回 200 且 `protocol: 1`，`GET /` 返回 200 HTML。
- **R3 真实端点流式 run**：`minihns run --provider openrouter --model qwen/qwen4-35b-a3b --stream --yes --max-steps 3`，退出码 0；会话日志 `model/response` 有 `streamed: true` 与正整数 `first_token_ms`，`stop_reason` 非错误。
- **R4 真实端点 host 往返**：临时 host 上跑 `scripts/real-endpoint-verify.py`，证据 `source=remote`、`model_count>0`、`response` 非空。
- **R5 credentials 跨端点隔离回填**：三条隔离用例全过（`test_switching_to_another_base_url_does_not_borrow_the_stored_token`、`test_switching_to_a_preset_provider_uses_the_saved_token`、`test_cross_provider_switch_sends_the_target_record_token`）。
- **R6 失败子会话兜底 + TTFT/TPOT 回填**：`test_a_failed_child_with_a_broken_log_is_still_queryable_as_ended`、`tests/test_turn_loop.py`、`shell/tests/components/UsageBar.test.tsx` 全过。

## 观察表

| 场次 | 执行读数（证据） | 执行者 | 判决 | 判决者 |
| --- | --- | --- | --- | --- |
| R1 | `node scripts/version.mjs` → pyproject / `__init__.py` / desktop / shell 全 `0.2.0`；`shell/package.json` 0.2.0、`desktop/package.json` 0.2.0；`uv.lock` `mini-harness 0.2.0`；`mini_harness.__version__` 0.2.0。注：CLI 无 `--version` 子命令，`minihns --version` 退出码 2（INVALID_ARGUMENT），版本以 `__version__` 读数为准。 | 待填 | 待判 | 待判 |
| R2 | `npm run build` rc=0，`shell/dist/index.html` 400B；host `/health` 200；web `/` 200 HTML；web `/api/health`（带 `Authorization: Bearer $MINIHNS_WEB_TOKEN`）→ 200 `{"protocol": 1, "sessions": 0, "features": ["delta","chunks"], "max_sessions": 4, "queue_depth": 1, "schedules": 20}`。注：无 token 首次请求 429 RATE_LIMITED（限流本身行为）。 | 待填 | 待判 | 待判 |
| R3 | `rc=0`，会话 `6b9b69362a294bffa38b38435b3afc1c`，两轮 `streamed: true`，`first_token_ms` 3133 / 1793，`stop_reason=MODEL_COMPLETED`。 | 待填 | 待判 | 待判 |
| R4 | `rc=0`，`source=remote`、`provider=openrouter`、`model=qwen/qwen4-35b-a3b`、`model_count=460`、`session=d6d6d1868bf94be4b4ac5f0db26798fe`、`response='可用'`。 | 待填 | 待判 | 待判 |
| R5 | `tests/test_cli_host_providers.py -k "does_not_borrow_the_stored_token or preset_provider_uses_the_saved_token or target_record_token"` → **3 passed, 32 deselected in 2.45s**。 | 待填 | 待判 | 待判 |
| R6 | `test_a_failed_child_with_a_broken_log_is_still_queryable_as_ended` + `tests/test_turn_loop.py` → **51 passed in 6.33s**；`UsageBar.test.tsx` → **13 passed**（1 file）。 | 待填 | 待判 | 待判 |
