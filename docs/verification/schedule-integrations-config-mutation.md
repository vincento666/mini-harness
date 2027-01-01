# 变异测试：schedule-integrations-config

**日期**：2027-01-02（首轮 2027-01-01，M7 补跑与补判据 2027-01-02）。
**范围**：本 change 的两条判据文件 —— `tests/test_cli_config.py`（seam ⑥ CLI 黑盒）与 `tests/test_schedule_tools.py`（seam ② 工具契约）。
**方法**：每个变异只改一处可观察行为，跑上述两个文件的全部用例；**改动只发生在临时副本 `.tmp/mutation/src`**，仓库源码不被写入（`PYTHONPATH` 指向副本，`pristine/` 存原始副本，每条变异前还原）。还原后复跑回到基线绿。

## 种子

种子的来源是 `verification-contract.md` 的「坏法清单（变异种子）」四条，再按已裁口径 P-1..P-4 与实现面展开到 15 条：

| 种子来源 | 覆盖的变异 |
|---|---|
| 坏法 1：`enabled` 缺省当 `false` / 非 bool 当 truthy | M1、M10 |
| 坏法 2：`enabled = false` 时跳过 `url`/`timeout` 校验 | M2 |
| 坏法 3：`url` 接受非 loopback 或带路径的地址 | M5、M6、M7 |
| 坏法 4：顶层 `integrations` 未知子段被静默接受 | M3、M4 |
| 坏法 1 的第二个面：关闭时六个工具仍注册 | M11 |
| P-2（`enabled` 同时门控宿主 `/schedule/*` 代理） | M12 |
| P-4（迁移窗口配置 `url` 优先、env 兜底） | M13 |
| P-3（`timeout` 为正有限浮点、缺省 10.0） | M8、M9 |
| P-3 的接线面：`timeout` 真的传到工具与宿主代理 | M14、M15 |

## 结果

基线读数：`uv run pytest tests/test_cli_config.py tests/test_schedule_tools.py -q` → **46 passed**（补判据前 46，补判据后仍 46 —— 新增的是既有用例表的参数，不是新用例）。

| # | 变异 | 改法 | 变红的判据 | 判决 |
|---|---|---|---|---|
| M1 | `ScheduleIntegration.enabled` 缺省改成 `false` | `enabled: bool = True` → `= False` | `test_cli_config.py::test_no_config_file_means_builtin_defaults`、`::test_the_same_cli_under_two_config_files_yields_different_payloads`、`::test_schedule_integration_defaults_keep_the_six_tools`、`test_schedule_tools.py::test_host_schedule_proxy_passthrough_and_sse`、`::test_schedule_integration_section_shape`、`::test_schedule_integration_gates_the_catalog_and_the_read_timeout`（6 failed, 40 passed） | 杀死 |
| M2 | `enabled = false` 时提前返回，跳过 `url`/`timeout` 形状校验 | 在 `enabled` bool 校验后插入 `if not enabled: return ScheduleIntegration(enabled=False)` | `test_cli_config.py::test_schedule_integration_bad_shapes_are_argument_errors`、`test_schedule_tools.py::test_schedule_integration_section_shape`（2 failed, 44 passed） | 杀死 |
| M3 | 顶层 `[integrations]` 的未知子段不再判 | `unknown = sorted(set(raw) - _INTEGRATIONS_KEYS)` → `unknown = []` | `test_cli_config.py::test_schedule_integration_bad_shapes_are_argument_errors`、`test_schedule_tools.py::test_schedule_integration_section_shape`（2 failed, 44 passed） | 杀死 |
| M4 | `[integrations.schedule]` 的未知键不再判 | `unknown = sorted(set(section) - _SCHEDULE_KEYS)` → `unknown = []` | 同 M3 两条（2 failed, 44 passed） | 杀死 |
| M5 | `url` 不再要求 loopback | `p.hostname not in {"127.0.0.1", "localhost", "::1"}` → `False` | `test_cli_config.py::test_schedule_integration_bad_shapes_are_argument_errors`、`test_schedule_tools.py::test_schedule_tools_writes_409_and_network`、`::test_schedule_integration_section_shape`（3 failed, 43 passed） | 杀死 |
| M6 | `url` 允许带路径 | `p.path not in ("", "/")` → `False` | `test_cli_config.py::test_schedule_integration_bad_shapes_are_argument_errors`、`test_schedule_tools.py::test_schedule_integration_section_shape`（2 failed, 44 passed） | 杀死 |
| M7 | `url` 不再拒 userinfo / query / fragment | 删掉 `or p.username or p.password or ... or p.query or p.fragment`（保留路径检查） | 首轮 **存活**（46 passed，exit 0）→ 补判据后 `test_cli_config.py::test_schedule_integration_bad_shapes_are_argument_errors`（1 failed, 45 passed） | 杀死（补判据后） |
| M8 | `timeout` 把 bool 当数字 | `not isinstance(timeout, bool) and isinstance(timeout, int \| float)` → `isinstance(timeout, int \| float)` | `test_cli_config.py::test_schedule_integration_bad_shapes_are_argument_errors`、`test_schedule_tools.py::test_schedule_integration_section_shape`（2 failed, 44 passed） | 杀死 |
| M9 | `timeout` 不再拒 0 与负数 | 去掉 `or timeout <= 0` | `test_cli_config.py::test_schedule_integration_bad_shapes_are_argument_errors`、`test_schedule_tools.py::test_schedule_integration_section_shape`、`::test_host_schedule_proxy_follows_the_config_switch`（3 failed, 43 passed） | 杀死 |
| M10 | `enabled` 不再要求 bool | `if not isinstance(enabled, bool):` → `if enabled is None:` | `test_cli_config.py::test_schedule_integration_bad_shapes_are_argument_errors`、`test_schedule_tools.py::test_schedule_integration_section_shape`（2 failed, 44 passed） | 杀死 |
| M11 | 工具目录不再被 `enabled` 门控 | `if integration.enabled` → `if True` | `test_cli_config.py::test_schedule_integration_disabled_drops_the_six_tools`、`::test_schedule_tools_in_the_whitelist_require_the_switch`、`test_schedule_tools.py::test_schedule_integration_gates_the_catalog_and_the_read_timeout`（3 failed, 43 passed） | 杀死 |
| M12 | 宿主 `/schedule/*` 代理不再被 `enabled` 门控 | `if integration is not None and integration.enabled:` → `if integration is not None:` | `test_schedule_tools.py::test_host_schedule_proxy_follows_the_config_switch`（1 failed, 45 passed） | 杀死 |
| M13 | 迁移窗口优先级反了 | `integration.url or os.environ.get(SCHEDULE_URL_ENV) or DEFAULT` → `os.environ.get(...) or integration.url or DEFAULT` | `test_schedule_tools.py::test_host_schedule_proxy_follows_the_config_switch`（1 failed, 45 passed） | 杀死 |
| M14 | 宿主代理读超时不取配置 | `self._schedule_read_timeout = (integration or ScheduleIntegration()).timeout` → `= 10.0` | `test_schedule_tools.py::test_host_schedule_proxy_follows_the_config_switch`（1 failed, 45 passed） | 杀死 |
| M15 | 工具客户端读超时不取配置 | `self._timeout = _TIMEOUT if timeout is None else httpx.Timeout(...)` → `self._timeout = _TIMEOUT` | `test_schedule_tools.py::test_schedule_integration_gates_the_catalog_and_the_read_timeout`（1 failed, 45 passed） | 杀死 |

## 存活者的处置

**M7（唯一存活者）**：首轮施加失败 —— 锚点写成 `p.username or p.password or p.query or p.fragment`，源码实际是合并条件行 `or p.username or p.password or p.path not in ("", "/") or p.query or p.fragment`，锚点出现 0 次；2027-01-02 用真实锚点补跑，**存活（46 passed，exit 0）**：现有判据只覆盖了非 loopback 与带路径两种坏 url，没有钉 userinfo / query / fragment。

按「存活者要么补一条判据杀死、要么写明为什么保留」的规则，补判据：在 `tests/test_cli_config.py::test_schedule_integration_bad_shapes_are_argument_errors` 的既有用例表里新增三条参数（`http://user:pw@127.0.0.1:3210`、`http://127.0.0.1:3210?x=1`、`http://127.0.0.1:3210#frag`），断言仍是退出码 2 + `CONFIG_INVALID_VALUE` + 不建日志。补判据后复跑 M7：**杀死**（`1 failed, 45 passed`），还原后复跑回到 `46 passed`。

**未改实现**：M7 暴露的是判据缺口而非实现缺陷 —— 实现本来就拒这三种 url，补的是守住它的判据。既有判据原文、契约判据表与已裁结论均未改动。

## 结论

- 15 条变异最终 **15/15 杀死**（M7 补判据后）；过程中存活 1 条（M7），已按规则补判据并复验。
- 变异种子覆盖了 `verification-contract.md` 的四条坏法清单，以及 P-2 / P-3 / P-4 的接线面；未被任何变异杀死的「接线漏点」在本次范围内没有发现。
- 变异在临时副本 `.tmp/mutation/src` 内完成，仓库源码未被写入；每条变异前从 `pristine/` 还原，收尾复跑为 `46 passed`。
- 本轮只覆盖本 change 的两条判据文件，**不代表全量回归**；全量回归与真实端点验收不在本文件范围。
