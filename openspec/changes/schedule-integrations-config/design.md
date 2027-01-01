# schedule-integrations-config：design

> 本 design 只写配置形状、seam 边界与测试策略，**不写实现代码**；实现留给人审通过后的 apply change。
>
> **实现状态（2026-12-30 立，2027-01-01 更新）**：apply 已落地（分支 `change/schedule-integrations-config-impl`，自 `origin/main@17a81158` 切出；**已推 origin、PR #291 已开、未合入**），实现与本文的形状/失败码口径一致（`config/assembly.py::build_schedule_integration` + `session/assembly.py` 装配期失败）。下文「待实现」等措辞是 propose 阶段的快照，现状以 `tasks.md` 为准。

## 1. 目标与非目标

**目标**：把 schedule 集成的三件事——是否启用、适配层地址、超时——收进 `mini.config.toml` 的 `[integrations.schedule]`，形状与失败口径对齐 config-layering 既有规则；同时把 `integrations` 加入配置文件允许的顶层键。

**非目标**：不实现解析/门控/代理；不改 schedule API/SSE/undo；不新增 CLI flag（配置段只有配置文件一个来源，同 `[memory]`/`[team]`；`MINIHNS_SCHEDULE_URL` 兼容窗口按 §5 P-4 已裁：迁移窗口内配置 `url` 显式优先、env 兜底，窗口结束移除 env，env 优先级已写入 spec）；不改 `schedule-workbench` 或 ADR-0082 的适配层形态。

## 2. 配置形状（待实现）

```toml
[integrations.schedule]
enabled = true                 # bool，缺省 true（已裁 P-1，2026-12-30）
url = "http://127.0.0.1:3210"  # 仅 loopback 的 http(s)://host[:port]，缺省 http://127.0.0.1:3210
timeout = 10.0                 # 正有限秒数（float/int，bool 不接受），缺省 10.0（已裁 P-3，2026-12-30：秒、正有限浮点）
```

| 情形 | 码（退出码 2、不建日志） |
| --- | --- |
| 顶层未知键、`[integrations]` 下有 `schedule` 之外的子段、`[integrations.schedule]` 里的未知键 | `CONFIG_UNKNOWN_KEY` |
| 段不是表（`integrations = true` 或 `schedule = 1`） | `CONFIG_INVALID_VALUE` |
| `enabled` 非 bool | `CONFIG_INVALID_VALUE` |
| `timeout` 是 bool、非数字、`0`/负数、`nan`/`inf` | `CONFIG_INVALID_VALUE` |
| `url` 非字符串、非 `http`/`https`、非 loopback（`127.0.0.1`/`localhost`/`::1`）、带 userinfo/query/fragment、path 非空且非 `/`、端口越界 | `CONFIG_INVALID_VALUE` |

`url` 的合法性口径复用现有 `schedule_tools.normalize_schedule_url` 的 loopback 规则（measured：`schedule_tools.py:41-51`，现有实现允许 `path` 为空或 `/`），但失败从装配/调用期的 `SCHEDULE_INVALID_ARGUMENT` / `TOOL_ARGS_INVALID` 前移到配置期 `CONFIG_INVALID_VALUE`——与本表其它字段一致。`enabled = false` 时 `url` 与 `timeout` 仍校验形状，避免「关了不报、开了才炸」。

**已知既有漂移（不在本 change 修复）**：`config/load.py:28,30` 的 `network_access`、`vision` 与 `layering.py` 的 `os_write_deny` 不在主规格键表里（measured）；本 change 的 MODIFIED 沿用主规格原键表并只加 `integrations`，不顺手修既有漂移，需另立 change 或人裁。

## 3. 现状与落点（实现 change 的 seam）

- 现状（measured）：`src/mini_harness/config/load.py:13-47` 的 `SETTINGS_FIELDS` 无 `integrations`；`src/mini_harness/config/layering.py` 的 `BUILTIN_DEFAULTS` 也无对应项；`src/mini_harness/config/assembly.py:109` 无条件调用 `schedule_tool_definitions()`；宿主 `host.py:533` 用 `schedule_base_url()` 从 `MINIHNS_SCHEDULE_URL` 取地址；工具客户端超时写死 `httpx.Timeout(connect=2.0, read=10.0, write=5.0, pool=2.0)`（`schedule_tools.py:29`）。
- 落点（不写代码，只定边界）：
  - 配置层：`load.py` 接受顶层 `integrations`；新增段校验（形如既有 `[goal]`/`[team]` 的段校验器）在装配期完成，产出有效值；`layering.py` 提供缺省值，配置文件是唯一来源。
  - 装配层：`assembly.py` 的默认工具表按 `enabled` 决定是否加入 `schedule_tool_definitions()`；关闭时 `session/start.payload.tools` 不含六个工具名。
  - 宿主：`host.py` 代理地址/超时改取生效配置；已裁 P-2（2026-12-30）：`enabled = false` 时 `/schedule/*` 代理与工具同时门控（关闭时代理按既有 `_schedule_url is None` 分支返回结构化错误）。
  - 工具：`schedule_tools.py` 的客户端 base/timeout 取生效配置；loopback 规则不变。
- **不新增测试 seam**：测试落既有 seam ⑥（CLI 黑盒：配置失败退出码 2、不建日志、`session/start.payload.tools`）与 seam ②（工具注册与管线：工具表含/不含六个工具）（11 §7；config-layering 现有 `[memory]`/`[team]` 测试同址）。

## 4. 失败路径（都是结果，不是异常）

- 配置期：`CONFIG_UNKNOWN_KEY` / `CONFIG_INVALID_VALUE`，stderr 含 `INVALID_ARGUMENT` 与键名，退出码 2，不创建会话日志（与 `[memory]` 段既有口径逐字相同）。
- 运行期不新增错误码：地址不可达仍走 `SCHEDULE_UNAVAILABLE`（现有语义），只是地址来源改为配置。

## 5. 已裁（2026-12-30）

| # | 决定 | 说明 |
| --- | --- | --- |
| P-1 | `enabled` 默认 `true` | 保留现状无条件注册与现有测试/壳日程行为（已裁 2026-12-30） |
| P-2 | 同时门控工具与 `host.py` 的 `/schedule/*` 代理 | 整体集成开关；关闭时代理按既有 `_schedule_url is None` 分支返回结构化错误（已裁 2026-12-30） |
| P-3 | `timeout` 为秒、正有限浮点、缺省 `10.0` | 覆盖读超时；connect/write/pool 保持现有 2/5/2（已裁 2026-12-30） |
| P-4 | 迁移窗口内配置 `url` 显式优先、env 兜底，窗口结束移除 env | env 优先级已写进 spec；窗口结束只认配置 url 与缺省（已裁 2026-12-30） |

## 6. 与 ADR / 契约的关系

- ADR-0082 定适配层形态（Node 适配进程 + vendored core），本 change 只定 mini 侧**配置形状**；实现层如何消费 `url`/`timeout` 归后续 apply change。
- 11 契约 §7 明确本配置形状属 `config-layering` 规格变更、走 change + 人审；A-2/A-3/A-4/A-6 已于 2026-12-30 裁（见 ADR-0082 §8 / 11 §8），本 change 不实现。
