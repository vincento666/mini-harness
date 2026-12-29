# D1 preset 双读：UAT 场次表（收尾证据，不是产品代码）

> **证据批次说明（重建）**：本批证据的原始日志在 sandbox `/tmp` 回收后，于 2026-12-26 15:21–15:23（Asia/Shanghai）用同一批驱动脚本重跑重建；重建依据 head `76544744`（本条标注提交的父提交）。脚本版本：`d1_real_run.py` sha256 前 12 位 `63a54b6ea507`、`d1_uat_run.py` `792d88632728`、`d1_u1_compare.py` `30a6bac145ae`。本记录引用的 U1 对照 json（共享盘 `d1-u1-compare.json`）属重建批次，本次标注未改其内容；`real-endpoint.md` 正文未直接引用它。

**执行与判决：测试工程师（独立于实现方，非实现者）**，2026-12-26，冻结 head `c7877e8`（PR #201 head，与 `refs/pull/201/head` 一致），证据分支 `evidence/d1-preset-double-read-6.7`。

**总判决：PASS**——U1 / U2 / U3 **PASS**，**U4 改判 PASS**（用户 2026-12-26 裁决选 (a)：期望已按 ADR-0079 修订，原场次骨架「重载后缩回 v2」作废；不改实现、不另开 change）。首轮按原骨架判 ISSUES 的过程与 sha256 证据保留在下「U4 证据」，不抹掉。

## 环境与证据位置

- 真端点场次（U1 / U2 / U4）：`--provider deepseek`，根会话 `<B> = deepseek-flash`，`explorer` 绑定 `<A> = deepseek-v4-pro`，`--proxy http://127.0.0.1:18080`；端点 `GET /models` 实测列 `["deepseek-flash", "deepseek-v4-pro"]`。会话经 `minihns host --http` 驱动（team 工具只在宿主会话挂载），HTTP 建会话后发消息，模型按提示调用 `team_spawn`。
- Mock 场次（U3，以及 U1 的「改动前」对照）：`--provider mock --fixture <json>`，确定性触发 `team_spawn(preset="legacy")`。
- 驱动脚本 `/tmp/d1_uat_run.py`（退出码 0）；每个场次的产物在 `/tmp/d1-uat/<u1|u2|u3|u4>/`：`mini.config.toml`、`host.stderr.log`、`sessions/*.jsonl`、`summary.json`。
- 场次表期望来源：issue #215 与本表骨架（实现方在 `818b838` 落盘）；冲突分析见 U4。

## 场次与判决

| 场次 | 场景 | 观察项 | 原始证据（命令 + 产物路径 + 读数） | 判决 |
| --- | --- | --- | --- | --- |
| U1 | 只有 `[team.presets.explorer]`（`tools=["read","glob"]`、`persona="新表"`、`model="deepseek-v4-pro"`），无 `[subagent.presets]` | 无迁移告警；成员派生与改动前逐点相同 | `/tmp/d1-uat/u1/host.stderr.log` 只有 `host 监听` / `工作区` 两行，`config.preset_deprecated`=0、`config.preset_conflict`=0；子 `dd755428cbaa46ffbfbfff73ea1603dc.jsonl`：`session/start` `preset=explorer`、`preset_persona="新表"`、`tools=["read","glob"]`、`model=deepseek-v4-pro`，`model/request` model=`deepseek-v4-pro`，`turn/end MODEL_COMPLETED`；两份日志 `config.preset` 计数均 0。**改动前对照**：同一 v2-only 配置（mock 下写 `model` 是装配期失败，故对照省略 `model`，只比工具面/persona/事件）+ mock fixture 在 `1140016`（`/tmp/d1-u1-base`）与 `c7877e8`（`/tmp/d1-u1-head`）各跑一次，子日志 `session/start`（含 `components` 的 `subagent/presets config_hash=9e754c6871be`）与事件序列逐字段相同。`/home/trae/evidence/d1-6.7-20261226/d1_u1_compare.log` 原文为 `root equal: False`、`child equal: True`；共享盘 `d1-u1-compare.json` 顶层只有 `base_1140016` / `head_c7877e8` 两份归一化转储，无比较字段；复核者重算（屏蔽随机子 id 后比较 root：将字符串中的 `成员已创建：<32位hex>` 掩码后比对，得 `root equal after masking child id: True`，记录见共享盘 `/home/trae/evidence/d1-6.7-20261226/d1_u1_compare_mask_recheck.log`） | **PASS** |
| U2 | 两表并存：v2 `explorer`（`tools=["read","glob"]`、`persona="新表"`、`model="deepseek-v4-pro"`）；v1 `explorer`（`tools=["read"]`、`persona="旧表"`）与 `legacy`（`tools=["read"]`）；`[subagent] allowed_presets=["explorer","legacy"]` | stderr 两行告警；同名取 v2；v1 独有取自 v1 且无 persona | `/tmp/d1-uat/u2/host.stderr.log` 恰好一行 `config.preset_deprecated`（`presets=["explorer","legacy"]`）与一行 `config.preset_conflict`（`preset="explorer"`, `winner="[team.presets]"`, `shadowed="[subagent.presets]"`）；子 `d733cd3d…`（explorer）：`preset_persona="新表"`、`tools=["read","glob"]`、`model=deepseek-v4-pro`（v2 胜出）；子 `69cc80a7…`（legacy）：`tools=["read"]`、无 `preset_persona`、`model=deepseek-flash`（取自 v1 并继承父）；两子均 `turn/end MODEL_COMPLETED`；三份日志 `config.preset` 计数均 0 | **PASS** |
| U3 | v1 独有 `legacy` 不在 `allowed_presets`：`[team.presets.explorer]`；v1 `other` 与 `legacy`；`allowed_presets=["other"]`；mock fixture 强制调用 `team_spawn(name="legacy1", preset="legacy", task="只回复 OK")` | `team_spawn` → `TOOL_ARGS_INVALID`，不建子会话日志 | `/tmp/d1-uat/u3/sessions/` 只有根日志 `9020d522a17a48da93103d7fab252100.jsonl`（`session_files` 单文件，无子日志）；根日志 `tool/result`：`outcome=TOOL_ARGS_INVALID`、`content="未知的 preset：legacy"`；`turn/end MODEL_COMPLETED`；stderr 一行 `config.preset_deprecated`（`presets=["legacy","other"]`）；日志 `config.preset` 计数 0 | **PASS** |
| U4 | 两表并存（同 U2）；运行中清空 `[subagent.presets]`（保留 `[team.presets.explorer]` 与 `[subagent] allowed_presets=["explorer","legacy"]`），触发重载后再派生 | **期望已按 ADR-0079 修订（原骨架作废）**：重载被拒（`CONFIG_INVALID_VALUE`）并保持上一张好表；已派生成员日志不变 | 见下「U4 证据」：重载 `outcome=rejected`（`detail="重载候选删掉了装配期已授权的 preset：legacy"`），旧表保留、`legacy2` 仍可派生；`legacy1` 日志截至 `turn/end` 的日志前缀（不含 `session/end`）sha256 在重载前/后/第三轮后三次相同（`12c75c4a…`，6326 B）；导出完整文件 6532 B / `dbc044ca…`（`SHA256SUMS:52`），差 206 B 即 `session/end` 一行。首轮按原骨架「缩回 v2」判 **ISSUES**，用户裁决修订期望后改判 **PASS** | **PASS**（期望已按 ADR-0079 修订，原场次骨架作废） |

## U4 证据（首轮按原骨架判 ISSUES → 用户裁决修订期望后改判 PASS）

首轮实测 `legacy1` 日志 sha256 `fcfa710dd8ca520765ccfcdd2387ba0c0f1c85d8d8564ebd0dbc36d7cfa4c0e9`（6326 B；原始 `/tmp` 已回收，完整文件哈希不可复算；无法确认首轮是否含 `session/end`，只保留记录值与不可复算）。重建批次：截至 `turn/end` 的日志前缀（不含 `session/end`）sha256 `12c75c4a9e33ec887266ad66cb10b0a695bd20bf0f2a99bca5c1de4f417d712f`（6326 B）；导出完整文件 `6532 B` / `dbc044ca97ebd73eede77249b6584b54a10cb7c49d8203423169ff670cb0cf24`（`SHA256SUMS:52`），两者差 206 B 即 `session/end` 一行。

1. **首轮派生**：`POST /sessions/{id}/messages` 要求 `team_spawn(name="legacy1", preset="legacy", …)` → 子日志 `dd2e93cf16f54ae491ceb885d44f83c1.jsonl`：`session/start preset=legacy`、`tools=["read"]`、`model=deepseek-flash`，`turn/end MODEL_COMPLETED`；此时截至 `turn/end` 的日志前缀（不含 `session/end`）`sha256 = 12c75c4a9e33ec887266ad66cb10b0a695bd20bf0f2a99bca5c1de4f417d712f`、`size = 6326`；导出完整文件 6532 B / `dbc044ca97ebd73eede77249b6584b54a10cb7c49d8203423169ff670cb0cf24`（`SHA256SUMS:52`），差 206 B 即 `session/end` 一行。
2. **运行中清空 v1 表**：`/tmp/d1-uat/u4/config-after.toml`（删去 `[subagent.presets.explorer]` 与 `[subagent.presets.legacy]`）。
3. **触发重载**：下一轮 `team_spawn(name="explorer2", preset="explorer", …)` 使 `TeamPresetCatalog.snapshot()` 重读配置；`/tmp/d1-uat/u4/host.stderr.log` 新增一行：

```json
{"event": "team.presets.reload", "outcome": "rejected", "code": "CONFIG_INVALID_VALUE", "detail": "重载候选删掉了装配期已授权的 preset：legacy", "active_revision": "29cbe38c7d2a", "candidate_hash": "bcc39c4ab945adf90a2e090c413ea1dff38ea10646fc02dcb6118592aadf26e2"}
```

4. **重载后的可选面**：第三轮 `team_spawn(name="legacy2", preset="legacy", …)` 仍 `tool/result OK` 并建出子日志 `297dc6bda2e54ea591a4d8ddce1b1a84.jsonl`（`preset=legacy`、`tools=["read"]`、`model=deepseek-flash`）——旧表被保留，未缩回 v2。
5. **已派生成员日志不变**：`legacy1` 截至 `turn/end` 的日志前缀（不含 `session/end`）`sha256` 在重载前、重载后、第三轮后均为 `12c75c4a9e33ec887266ad66cb10b0a695bd20bf0f2a99bca5c1de4f417d712f`（`size=6326`）；导出完整文件 6532 B / `dbc044ca97ebd73eede77249b6584b54a10cb7c49d8203423169ff670cb0cf24`（`SHA256SUMS:52`），差 206 B 即 `session/end` 一行。

**冲突判定（首轮记录，保留）**：issue #215 与场次骨架写「重载后合并表缩回 v2」，而 `docs/adr/0079-preset-double-read-migration-window.md` 的 Cost ⑤ 明确写「热重载沿用合并尺，装配期已授权的 v1 缺口若在候选里消失，仍按既有语义保持上一张好表而不是静默缩表」；实现赋值点 `TeamPresetCatalog._candidate` 的 `missing` 检查（装配期 `allowed = team_table.ids()` 含 `legacy`，候选表缺 `legacy` → `_invalid(...)` → `_reject` 保留旧表）与 ADR 一致、与场次期望相反。首轮按 ISSUES 记录并上报。

**用户裁决（2026-12-26）**：选 (a)——把 U4 期望修订为 ADR-0079 的语义，不改实现、不另开 change。理由：ADR-0079 已定「保持上一张好表、不静默缩表」，运行中清空 v1 表触发 `CONFIG_INVALID_VALUE` 并保留旧表正是该决策的执行结果；issue 里的「重载后缩回 v2」场次骨架写在 ADR 之前，属过期期望；要缩表需新开会话 + 清理 `allowed_presets` 中只指向 v1 的 id。据此 **U4 改判 PASS**；ADR-0079 Cost ⑤ 已补写「运行中缩表不受支持，需新开会话 + 清理 `allowed_presets` 中只指向 v1 的 id」。

## 判决口径

三态 PASS / ISSUES / BLOCKED，失败回新委派，不回流实现方自证。本轮：U1 PASS、U2 PASS、U3 PASS、U4 PASS（期望按 ADR-0079 修订，原骨架作废）→ **UAT 整体 PASS**；6.7 可勾选（证据分支 `evidence/d1-preset-double-read-6.7@0acd84e`）。
