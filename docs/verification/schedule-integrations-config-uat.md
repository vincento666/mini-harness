# schedule-integrations-config UAT 场次

**状态**：**已执行并判决（2027-01-01；独立子代理执行与判决，非实现者；总判决 `PASS WITH FINDINGS`）**（骨架在 propose 时立，ADR-0025 / ADR-0050）。执行者与判决者都不得是实现者。
**实现状态（2026-12-30 立，2027-01-01 更新）**：apply 已落地（分支 `change/schedule-integrations-config-impl`，自 `origin/main@6917a46f` 切出；已推 origin、PR #291 已开、未合入）；U1–U5 的判据已在实现分支落成自动化测试（`tests/test_cli_config.py` 6 条 seam ⑥ 黑盒、`tests/test_schedule_tools.py` 3 条 seam ②），**本文件已于 2027-01-01 由独立子代理执行并判决**（见文末「执行记录」与「总判决」）。
**判据来源**：`openspec/changes/schedule-integrations-config/specs/config-layering/spec.md`（MODIFIED 1 条 + ADDED 3 条，含把原 `[memory]` 规则拆成独立 Requirement）。
**前置**：proposal 与 ADR-0082 人审通过；P-1..P-4 已于 2026-12-30 裁并写入 design §5。**本文件是 proposal 阶段的骨架，不是实现验收记录。**

## 人专场次

预计 0 个——纯配置层，无 tty 交互、无屏幕观感。若实测出现需要人眼的场次，先问人「继续代跑还是人来跑」。

## 不在本 UAT 判据内

- **审批门内容对齐（A-7 已采纳）**：写操作仍 `mutates=True` 走 mini 既有审批门；`schedule_*` 写操作进入审批时，审批内容 SHALL 齐备状态 / schema / 上下文 / 改动理由（11 §7.1 / ADR-0082 §2.2）；现状缺口待实现阶段补齐，补法归属由实现 change 决定并记录、不作硬判据；本场次不改不验，不据此判通过或失败。（2026-12-30 更新：缺口已在本轮实现并落判据，见 `openspec/changes/schedule-integrations-config/tasks.md`「A-7 补法归属（实现记录）」；本场次范围不变。）
- **proposals 不暴露与壳收件箱收窄**：契约面不暴露 proposals / approve / reject；壳按 11 §7 方案 A 保留 `Inbox.tsx:5-18` 待排期区、只删待确认子区及数据链路，归后续壳 change，不属本配置 UAT。
- **工具侧对齐**：A-8 已裁（2026-12-30，23:16 补充决定）——确认入口是专属日程管理助手在会话里发出的消息卡片，形态同 mini 现有审批卡片，属于 mini 侧「选择类询问消息卡片」（询问人类并收集选择与意见的消息）；实质是一张表格，每条日程写入一行，行内两个互相独立的开关——「是否采纳」与「是否落 inbox」，默认两个都勾选；未采纳＝不执行（不写入）、采纳且落 inbox＝生成收件箱条目由人在 workbench 自带 inbox 挑落点、采纳但不落 inbox＝直接落盘写入；agent 按两个开关的结果调用写入 API（落 inbox 用可选「是否落收件箱」参数）；卡片支持「全盘否定」：填写意见后整批作废、一条都不执行（含已勾选），agent 依意见重新生成新的提案卡片并重新走勾选；契约面只要求「整批否决 + 填写意见 + 重新生成」，更细否决粒度、意见是否必填、重生成轮次上限由实现 change 定；卡片即 mini 审批门呈现；A-7 四类信息按 2026-12-31 18:3x 已裁口径保留给非确认卡路径的逐条 mini 审批门，确认卡路径豁免展示（A-7 缺口只对非确认卡路径成立，已在本轮实现补齐）；不新增独立面板页、不恢复壳待确认区（11 §7 不变）；承载方式由实现 change 定；归后续 change，不属本 UAT。

## 跑前准备

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/sched-cfg-uat && mkdir -p /tmp/sched-cfg-uat/sessions /tmp/sched-cfg-uat/ws
cat > /tmp/sched-cfg-uat/mini.config.toml <<'TOML'
provider = "mock"

[integrations.schedule]
enabled = true
url = "http://127.0.0.1:3210"
timeout = 5
TOML
```

## 场次

| 场次 | 做法 | 观察表 |
| --- | --- | --- |
| U1 缺省工具面 | 配置不写 `[integrations.schedule]`，启动一个 mock 会话并读 `session/start.payload.tools`（及实现 change 暴露的缺省生效值观察面） | 含六个 `schedule_*` 工具名；缺省 url/timeout 生效值为 `http://127.0.0.1:3210` / 10.0 秒（P-1 已裁 2026-12-30：`enabled` 缺省 `true`，此场判据为含） |
| U2 关闭门控 | 配置写 `[integrations.schedule] enabled = false` 启动会话 | `session/start.payload.tools` 与模型工具面都不含六个工具名 |
| U3 合法值 | 配置按跑前准备写三键合法值启动会话 | 退出码 0，无配置错误 |
| U4 未知键/子段/非表 | 分别写 `[integrations.schedule] retries = 3`、`[integrations.calendar]`、`integrations = true` | 退出码 2、stderr 含 `INVALID_ARGUMENT`、未知键/子段为 `CONFIG_UNKNOWN_KEY`、非表为 `CONFIG_INVALID_VALUE`、不建日志 |
| U5 非法 url/timeout/enabled | 分别写 `url = "http://10.0.0.5:3210"`、`url = "http://127.0.0.1:3210/api"`、`timeout = true`、`timeout = 0`、`timeout = -1`、`enabled = "yes"` | 均退出码 2、`CONFIG_INVALID_VALUE`、不建日志 |
| U6 关闭仍校验 | `enabled = false` + `timeout = 0` | 退出码 2、`CONFIG_INVALID_VALUE`，不是静默忽略 |

## 观察表（判决栏待独立代理填）

| 场次 | 原始证据（命令输出/日志片段） | 判决 |
| --- | --- | --- |
| U1 | 配置仅 `provider = "mock"`（不写 `[integrations.schedule]`）；命令 `uv run --frozen --project <repo> python -m mini_harness.cli.main run -p 任务 --provider mock --fixture tests/fixtures/scenarios/hello/turns.json --config /tmp/sched-cfg-uat/cases/U1/mini.config.toml --workspace /tmp/sched-cfg-uat/cases/U1/ws --session-dir /tmp/sched-cfg-uat/cases/U1/sessions --yes` → `EXIT=0`，stderr 仅 `工作区 /tmp/sched-cfg-uat/cases/U1/ws`。<br>session/start.payload.tools 含六个工具：`['schedule_get_state', 'schedule_list_items', 'schedule_get_item', 'schedule_create_item', 'schedule_update_item', 'schedule_delete_item']`；model/request.tools 同样含这六个。<br>缺省生效值（config 装配面，payload 未暴露 url/timeout）：`build_schedule_integration(None) = ScheduleIntegration(enabled=True, url=None, timeout=10.0)`；`schedule_base_url() = http://127.0.0.1:3210`（`url=None` 回落 `DEFAULT_SCHEDULE_URL`）。 | PASS |
| U2 | 配置 `[integrations.schedule] enabled = false`，同命令（case U2）→ `EXIT=0`，stderr 仅 `工作区 /tmp/sched-cfg-uat/cases/U2/ws`。<br>session/start.payload.tools 的 schedule 项：`[]`；model/request.tools 的 schedule 项：`[]`（两处均只剩 16 个非 schedule 工具：`read ... memory_write_topic`）。<br>session 日志已建：`5e67c2615fea43a1acef761630311802.jsonl`。 | PASS |
| U3 | 配置按跑前准备写三键合法值（`enabled = true`、`url = "http://127.0.0.1:3210"`、`timeout = 5`），同命令（case U3）→ `EXIT=0`，stderr `工作区 /tmp/sched-cfg-uat/cases/U3/ws`（无配置错误）；stdout session id `bcf028d235114d94892ea2d74ceb87e8`；session/start.payload.tools 含六个 `schedule_*`。 | PASS |
| U4 | `[integrations.schedule] retries = 3` → `EXIT=2`；stderr `INVALID_ARGUMENT: [integrations.schedule] 里有未知的键：retries（CONFIG_UNKNOWN_KEY）`；sessions 目录无日志。<br>`[integrations.calendar] enabled = true` → `EXIT=2`；stderr `INVALID_ARGUMENT: [integrations] 里有未知的子段：calendar（CONFIG_UNKNOWN_KEY）`；sessions 目录无日志。<br>`integrations = true` → `EXIT=2`；stderr `INVALID_ARGUMENT: 键 integrations 的值类型不对：bool`；sessions 目录无日志；stderr 不含 `CONFIG_INVALID_VALUE` 字面量（经 `load_config` 观察内部 `ConfigFailure.code` 为 `CONFIG_INVALID_VALUE`）。<br>对照 `[integrations] schedule = 1` → `EXIT=2`；stderr `INVALID_ARGUMENT: [integrations.schedule] 必须是一张表（CONFIG_INVALID_VALUE）`；sessions 目录无日志。 | PASS WITH FINDINGS |
| U5 | `url = "http://10.0.0.5:3210"` → `EXIT=2`；stderr `INVALID_ARGUMENT: [integrations.schedule] url 无效：日程服务地址只接受 loopback 的 scheme://host[:port]：http://10.0.0.5:3210（CONFIG_INVALID_VALUE）`；无日志。<br>`url = "http://127.0.0.1:3210/api"` → `EXIT=2`；stderr `INVALID_ARGUMENT: [integrations.schedule] url 无效：日程服务地址只接受 loopback 的 scheme://host[:port]：http://127.0.0.1:3210/api（CONFIG_INVALID_VALUE）`；无日志。<br>`timeout = true` / `timeout = 0` / `timeout = -1` → 三例均 `EXIT=2`；stderr 均为 `INVALID_ARGUMENT: [integrations.schedule] timeout 必须是正有限秒数（CONFIG_INVALID_VALUE）`；无日志。<br>`enabled = "yes"` → `EXIT=2`；stderr `INVALID_ARGUMENT: [integrations.schedule] enabled 必须是 true 或 false（CONFIG_INVALID_VALUE）`；无日志。 | PASS |
| U6 | 配置 `[integrations.schedule] enabled = false` + `timeout = 0` → `EXIT=2`；stderr `INVALID_ARGUMENT: [integrations.schedule] timeout 必须是正有限秒数（CONFIG_INVALID_VALUE）`；sessions 目录无日志（不是静默忽略）。 | PASS |

## 执行记录

- **执行者与判决者**：本次独立子代理（Worker 会话 `mvs_59444ede256246949aaa3f662618ec0f`），非实现者；执行与判决由同一独立子代理完成。
- **执行日期**：2027-01-01
- **运行环境**：macOS 15.4.1（darwin 24.4.0 arm64），bash 3.2.57；`uv 0.12.1`。
- **命令入口**：`uv run --frozen --project <工作树> python -m mini_harness.cli.main run ...`（`UV_CACHE_DIR=<工作树>/.tmp/uv-cache`；`MINIHNS_HOME=/tmp/sched-cfg-uat/home`；mock fixture 取 `tests/fixtures/scenarios/hello/turns.json`）。
- **跑场方式**：先按「跑前准备」建 `/tmp/sched-cfg-uat`（含 `mini.config.toml`、`sessions/`、`ws/`）；各场次在 `/tmp/sched-cfg-uat/cases/<场次>/` 下各放自己的 `mini.config.toml`、`ws/`、`sessions/`，通过 `--config` / `--workspace` / `--session-dir` 显式指定。
- **观察面说明**：U1 的 url/timeout 生效值在 `session/start.payload` 中无字段，改用 config 装配函数 `build_schedule_integration(None)` 与 `schedule_base_url()` 观察；工具面读自会话日志的 `session/start.payload.tools` 与 `model/request.payload.tools`。

## 总判决

配置形状校验、缺省工具面与关闭门控整体符合规格；**PASS WITH FINDINGS**。

Findings：
1. **U4（`integrations = true`）stderr 未含 `CONFIG_INVALID_VALUE` 字面量**：实际为 `INVALID_ARGUMENT: 键 integrations 的值类型不对：bool`。原因是顶层类型在 `config/load.py::validate_config` 就被拒，其 detail 不带码后缀（内部 `ConfigFailure.code` 实测为 `CONFIG_INVALID_VALUE`）；`build_schedule_integration` 的 detail 才带码后缀。退出码 2、`INVALID_ARGUMENT`、不建日志均符合，仅可判码性证据缺失。若要求 stderr 可判码，需给顶层类型错误补码后缀，或放宽观察表措辞。
