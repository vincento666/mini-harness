# `validate --all --strict` 转绿样例（5 条，待审）

结论先行：

- 5 条样例在临时副本上全部达到「该条失败消失、无新失败」：0 个新 WARNING、0 个新 ERROR、0 个原本通过的 item 变红。
- 全仓读数 **19 passed / 30 failed（49 items）→ 21 passed / 28 failed（49 items）**；WARNING **128 → 123**（长 Requirement 114 → 111，Purpose 占位 13 → 12，缺 THEN 1 → 0）；ERROR 始终为 0。
- `change/app-auto-update` 与 `spec/assistant-tools` 由红转绿；`config-layering`、`event-log`、`memory` 仍红，因为本轮只动被挑中的那一条，其余长 Requirement 原样保留——这是预期，不是回归。
- 未提交、未推送、未改任何受版本控制的文件；工作区唯一新增是本文（未跟踪）。基线为 `exp/agent-team-0.1.5@6c8bd91`，所有改写只在 `/tmp` 的临时副本里做。

## 环境与复现

| 项 | 值 |
|---|---|
| 基线 | `exp/agent-team-0.1.5` 的 `6c8bd9147a0e830e1b4f046ad808d0a1c875d887` |
| 校验器 | `npx -y @fission-ai/openspec@2.4.1`（本机 Node v22.23.4；包解到 `/tmp/openspec-cli`，不进仓库） |
| 原样副本 | `/tmp/vs-base`（`git archive 6c8bd91` 导出） |
| 改动副本 | `/tmp/vs-edit`（只改本文 5 条） |
| 仓库状态 | 受版本控制的文件无改动（`git status --short` 只见本文 `?? validate-samples.md`），HEAD 仍为 `dd45448`；无提交、无推送 |

```bash
# 基线读数
cd /tmp/vs-base && npx -y @fission-ai/openspec@2.4.1 validate --all --strict
# 单条复核（改动副本）
cd /tmp/vs-edit && npx -y @fission-ai/openspec@2.4.1 validate config-layering --strict
```

> 说明：为取得基线，执行过一次 `git fetch --depth=1 origin exp/agent-team-0.1.5`，只写 `.git` 对象与 `FETCH_HEAD`；没有 checkout、没有改分支或工作区。

## 基线读数（改前）

- `Totals: 19 passed, 30 failed (49 items)`
- WARNING 128 条：Requirement 文本 >500 字符 **114** 条、Purpose 占位 **13** 条、Scenario 缺 THEN **1** 条；ERROR 0 条。

## 总览

| # | 类型 | 文件 : 行（改前） | 结构 | 改法 | 字数（改前 → 改后） | 该条 | 所在 item 结果 |
|---|---|---|---|---|---|---|---|
| 1 | Requirement >500 | `openspec/specs/config-layering/spec.md` : L59–L63 | 主规格，两段：键表/类型规则 + `[memory]` 子段 | 按**段落边界**拆成 2 条 Requirement，场景随归属分组 | 700 → 488 + 211 | 消失 | 仍红（剩原 `requirements[7]` 一条长，现 `[8]`） |
| 2 | Requirement >500 | `openspec/specs/event-log/spec.md` : L192–L194 | 主规格，单段四句 | 按**句子边界**拆成 2 条 Requirement，场景 4 → 2 + 2 | 537 → 295 + 242 | 消失 | 仍红（剩原 `[6]`、`[15]` 两条长，现 `[6]`、`[16]`） |
| 3 | Requirement >500（delta ADDED） | `openspec/changes/app-auto-update/specs/desktop-update/spec.md` : L98–L100 | change delta 的 `ADDED`，单段分号子句 | 按**子句边界**拆成 2 条 ADDED；场景 3 → 2 + 1，并把 release 场景归到新条 | 627 → 383 + 244 | 消失 | **转绿** |
| 4 | Purpose 占位 | `openspec/specs/assistant-tools/spec.md` : L4 | 主规格，`openspec archive` 写的占位句 | 替换为一句范围描述 | 94 → 79 | 消失 | **转绿** |
| 5 | 缺 THEN | `openspec/specs/memory/spec.md` : L153–L155 | 主规格，Scenario 只有 WHEN | 补一行 THEN，与同 Requirement 下「只读档位拒绝写」同形 | +81（新增行） | 消失 | 仍红（剩 6 条长 Requirement） |

---

## 样例 1：config-layering — 按段落边界拆

**位置**：`openspec/specs/config-layering/spec.md`，改前 L59–L63（Requirement 头 + 两段正文，L61 与 L63）；改后 L59–L61 为原条，新增 L83–L85 为 `[memory]` 段独立条。

**为什么典型**：主规格里 700 字的 Requirement，正文本来就是两个可独立阅读的行为段（允许键表/禁止项/类型校验；`[memory]` 段），且 9 个 Scenario 天然分成 5 + 4。不需要改写任何一句，只要在段边界上补一个 Requirement 头。

### 改前原文

```markdown
### Requirement: 配置文件只承载设置类字段

配置文件 SHALL 只接受这些键：`provider`、`base_url`、`model`、`api_key_env`、`max_steps`、`window`、`reserve`、`compaction_threshold_ratio`、`compaction_headroom_tokens`、`compaction_retain_ratio`、`compaction_retain_tokens`、`append_system_prompt`、`sandbox`、`approval`、`reasoning_effort`、`tools`、`session_dir`、`workspace`、`subagent`、`goal`、`memory`、`pricing`、`proxy`。`prompt` 与 `fixture` MUST NOT 出现在配置文件里；密钥的值 MUST NOT 出现在配置文件里（只有环境变量**名字**可配）。压缩参数的类型按数字校验：ratio 接受 float，tokens 接受 int；`bool` MUST NOT 被当成数字。

`[memory]` 段 SHALL 只接受一个键 `recall`（bool，缺省 `false`）；未知键 MUST 以 `CONFIG_UNKNOWN_KEY` 失败，非 bool MUST 以 `CONFIG_INVALID_VALUE` 失败，两者都在会话开始之前以退出码 2 结束且不创建日志。`recall` 只控制 `recall` 工具是否注册，MUST NOT 改变记忆注入、写入或 `replay`。
```

### 改后原文

```markdown
### Requirement: 配置文件只承载设置类字段

配置文件 SHALL 只接受这些键：`provider`、`base_url`、`model`、`api_key_env`、`max_steps`、`window`、`reserve`、`compaction_threshold_ratio`、`compaction_headroom_tokens`、`compaction_retain_ratio`、`compaction_retain_tokens`、`append_system_prompt`、`sandbox`、`approval`、`reasoning_effort`、`tools`、`session_dir`、`workspace`、`subagent`、`goal`、`memory`、`pricing`、`proxy`。`prompt` 与 `fixture` MUST NOT 出现在配置文件里；密钥的值 MUST NOT 出现在配置文件里（只有环境变量**名字**可配）。压缩参数的类型按数字校验：ratio 接受 float，tokens 接受 int；`bool` MUST NOT 被当成数字。

### Requirement: `[memory]` 段只接受 recall

`[memory]` 段 SHALL 只接受一个键 `recall`（bool，缺省 `false`）；未知键 MUST 以 `CONFIG_UNKNOWN_KEY` 失败，非 bool MUST 以 `CONFIG_INVALID_VALUE` 失败，两者都在会话开始之前以退出码 2 结束且不创建日志。`recall` 只控制 `recall` 工具是否注册，MUST NOT 改变记忆注入、写入或 `replay`。
```

### 字数

700 → 488 + 211。差 1 是原两段之间的换行符，不再计入任何一条 Requirement 正文。

### diff

```diff
--- a/openspec/specs/config-layering/spec.md
+++ b/openspec/specs/config-layering/spec.md
@@ -60,8 +60,6 @@
 
 配置文件 SHALL 只接受这些键：`provider`、`base_url`、`model`、`api_key_env`、`max_steps`、`window`、`reserve`、`compaction_threshold_ratio`、`compaction_headroom_tokens`、`compaction_retain_ratio`、`compaction_retain_tokens`、`append_system_prompt`、`sandbox`、`approval`、`reasoning_effort`、`tools`、`session_dir`、`workspace`、`subagent`、`goal`、`memory`、`pricing`、`proxy`。`prompt` 与 `fixture` MUST NOT 出现在配置文件里；密钥的值 MUST NOT 出现在配置文件里（只有环境变量**名字**可配）。压缩参数的类型按数字校验：ratio 接受 float，tokens 接受 int；`bool` MUST NOT 被当成数字。
 
-`[memory]` 段 SHALL 只接受一个键 `recall`（bool，缺省 `false`）；未知键 MUST 以 `CONFIG_UNKNOWN_KEY` 失败，非 bool MUST 以 `CONFIG_INVALID_VALUE` 失败，两者都在会话开始之前以退出码 2 结束且不创建日志。`recall` 只控制 `recall` 工具是否注册，MUST NOT 改变记忆注入、写入或 `replay`。
-
 #### Scenario: prompt 进配置文件是参数错误
 - **WHEN** 配置文件里有 `prompt = "任务"`
 - **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT` 并指出该键，且没有创建 session 日志
@@ -82,6 +80,10 @@
 - **WHEN** 配置文件写 `compaction_retain_tokens = true`
 - **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，且没有创建 session 日志
 
+### Requirement: `[memory]` 段只接受 recall
+
+`[memory]` 段 SHALL 只接受一个键 `recall`（bool，缺省 `false`）；未知键 MUST 以 `CONFIG_UNKNOWN_KEY` 失败，非 bool MUST 以 `CONFIG_INVALID_VALUE` 失败，两者都在会话开始之前以退出码 2 结束且不创建日志。`recall` 只控制 `recall` 工具是否注册，MUST NOT 改变记忆注入、写入或 `replay`。
+
 #### Scenario: memory 段默认关闭
 - **WHEN** 配置文件没有 `[memory]` 段
 - **THEN** 会话正常开始，模型工具面与 `session/start.payload.tools` 都不含 `recall`
```

### 校验读数

改前：

```text
✗ spec/config-layering
  ⚠ [WARNING] requirements[2]: Requirement text is very long (>500 characters).
  ⚠ [WARNING] requirements[7]: Requirement text is very long (>500 characters).
```

改后（退出码 1，只剩原 `[7]`，因新增一条 Requirement 而后移为 `[8]`）：

```text
Specification 'config-layering' has issues
⚠ [WARNING] requirements[8]: Requirement text is very long (>500 characters).
```

目标条消失；WARNING 2 → 1；无新条目、无 ERROR。

### 语义核对

- 两句正文逐字保留，没有新增或删除 `SHALL` / `MUST` / `MUST NOT`。
- 9 个 Scenario 全部保留，仅按归属分组：键表/类型 5 个留在原条，`[memory]` 4 个随正文进新条。
- 新条标题 `` `[memory]` 段只接受 recall `` 只是给既有段落起名，不引入约束。

---

## 样例 2：event-log — 按句子边界拆（仅超阈值 37 字）

**位置**：`openspec/specs/event-log/spec.md`，改前 L192–L194；改后 L192–L194 为原条（265→295 字），新增 L206–L208 为第二条。

**为什么典型**：单段 537 字，只比阈值多 37 字；四句话分两组（记录形状 + `seq`；不进折叠 + 追加失败），4 个 Scenario 正好 2 + 2。展示「最小拆分」而不是大改。

### 改前原文

```markdown
### Requirement: assistant/chunk 是只追加的过程记录

系统 SHALL 允许流式入口把每个 `StreamChunk` 写成一条 `assistant/chunk` 事件记录：信封沿用 `schema_version` / `type` / `session_id` / `seq` / `ts` / `payload`，`payload` 与 P2 `model/chunk` 的 `data` 逐键相同（`model/chunk` 帧在 P3 删除，仅作形状基准）。多条 chunk 记录之间 SHALL 按产生顺序递增 `seq`，MUST NOT 打包、合并或改写；同一 session 内 `seq` MUST 全局唯一且严格 +1。`assistant/chunk` MUST 只追加，MUST NOT 被 `fold`、上下文装配、窗口预算或 `replay` 当成消息或调用；`model/response` 仍是模型上下文的唯一真相。chunk 追加失败 SHALL 是 `LOG_WRITE_FAILED`：停写；`run` / `chat` / `serve` 以退出码 1 收尾，`host` 会话以 `LOG_WRITE_FAILED` 结束并按宿主既有错误路径上报，MUST NOT 静默丢弃后继续。
```

### 改后原文

```markdown
### Requirement: assistant/chunk 的记录信封与 seq

系统 SHALL 允许流式入口把每个 `StreamChunk` 写成一条 `assistant/chunk` 事件记录：信封沿用 `schema_version` / `type` / `session_id` / `seq` / `ts` / `payload`，`payload` 与 P2 `model/chunk` 的 `data` 逐键相同（`model/chunk` 帧在 P3 删除，仅作形状基准）。多条 chunk 记录之间 SHALL 按产生顺序递增 `seq`，MUST NOT 打包、合并或改写；同一 session 内 `seq` MUST 全局唯一且严格 +1。

### Requirement: assistant/chunk 只追加、不进折叠且追加失败是终止结果

`assistant/chunk` MUST 只追加，MUST NOT 被 `fold`、上下文装配、窗口预算或 `replay` 当成消息或调用；`model/response` 仍是模型上下文的唯一真相。chunk 追加失败 SHALL 是 `LOG_WRITE_FAILED`：停写；`run` / `chat` / `serve` 以退出码 1 收尾，`host` 会话以 `LOG_WRITE_FAILED` 结束并按宿主既有错误路径上报，MUST NOT 静默丢弃后继续。
```

### 字数

537 → 295 + 242（两句拼接处原样，无字符增删）。

### diff

```diff
--- a/openspec/specs/event-log/spec.md
+++ b/openspec/specs/event-log/spec.md
@@ -189,9 +189,9 @@
 - **WHEN** 会话后续继续，`fold` 重算模型上下文
 - **THEN** messages 里没有来自 `model/attempt` 的条目
 
-### Requirement: assistant/chunk 是只追加的过程记录
+### Requirement: assistant/chunk 的记录信封与 seq
 
-系统 SHALL 允许流式入口把每个 `StreamChunk` 写成一条 `assistant/chunk` 事件记录：信封沿用 `schema_version` / `type` / `session_id` / `seq` / `ts` / `payload`，`payload` 与 P2 `model/chunk` 的 `data` 逐键相同（`model/chunk` 帧在 P3 删除，仅作形状基准）。多条 chunk 记录之间 SHALL 按产生顺序递增 `seq`，MUST NOT 打包、合并或改写；同一 session 内 `seq` MUST 全局唯一且严格 +1。`assistant/chunk` MUST 只追加，MUST NOT 被 `fold`、上下文装配、窗口预算或 `replay` 当成消息或调用；`model/response` 仍是模型上下文的唯一真相。chunk 追加失败 SHALL 是 `LOG_WRITE_FAILED`：停写；`run` / `chat` / `serve` 以退出码 1 收尾，`host` 会话以 `LOG_WRITE_FAILED` 结束并按宿主既有错误路径上报，MUST NOT 静默丢弃后继续。
+系统 SHALL 允许流式入口把每个 `StreamChunk` 写成一条 `assistant/chunk` 事件记录：信封沿用 `schema_version` / `type` / `session_id` / `seq` / `ts` / `payload`，`payload` 与 P2 `model/chunk` 的 `data` 逐键相同（`model/chunk` 帧在 P3 删除，仅作形状基准）。多条 chunk 记录之间 SHALL 按产生顺序递增 `seq`，MUST NOT 打包、合并或改写；同一 session 内 `seq` MUST 全局唯一且严格 +1。
 
 #### Scenario: chunk 记录与 ephemeral 载荷同形
 
@@ -203,6 +203,10 @@
 - **WHEN** 一份含 `assistant/chunk` 的日志里任取相邻两条记录
 - **THEN** 后一条的 `seq` 比前一条大 1，chunk 不跳号、不与其他记录共用 `seq`
 
+### Requirement: assistant/chunk 只追加、不进折叠且追加失败是终止结果
+
+`assistant/chunk` MUST 只追加，MUST NOT 被 `fold`、上下文装配、窗口预算或 `replay` 当成消息或调用；`model/response` 仍是模型上下文的唯一真相。chunk 追加失败 SHALL 是 `LOG_WRITE_FAILED`：停写；`run` / `chat` / `serve` 以退出码 1 收尾，`host` 会话以 `LOG_WRITE_FAILED` 结束并按宿主既有错误路径上报，MUST NOT 静默丢弃后继续。
+
 #### Scenario: chunk 不进折叠
 
 - **WHEN** 一份含 `assistant/chunk` 的日志被 `fold` 或 `replay`
```

### 校验读数

改前：

```text
✗ spec/event-log
  ⚠ [WARNING] requirements[6]: Requirement text is very long (>500 characters).
  ⚠ [WARNING] requirements[14]: Requirement text is very long (>500 characters).
  ⚠ [WARNING] requirements[15]: Requirement text is very long (>500 characters).
```

改后（退出码 1；目标 `[14]` 消失，原 `[15]` 因新增一条而后移为 `[16]`）：

```text
Specification 'event-log' has issues
⚠ [WARNING] requirements[6]: Requirement text is very long (>500 characters).
⚠ [WARNING] requirements[16]: Requirement text is very long (>500 characters).
```

目标条消失；WARNING 3 → 2；无新条目、无 ERROR。

### 语义核对

- 四句逐字保留；`seq` 严格 +1、只追加、`LOG_WRITE_FAILED` 语义均未改。
- 4 个 Scenario 全部保留：形状/`seq` 留在原条，不进折叠/追加失败进新条。
- 标题按拆分后的实际内容改写：原条改为「assistant/chunk 的记录信封与 seq」，新条为「assistant/chunk 只追加、不进折叠且追加失败是终止结果」；只是命名，不增加约束。旧名只出现在归档 change 的历史副本里，当前规格与代码没有按该名引用。

---

## 样例 3：app-auto-update（change delta）— 按子句边界拆 ADDED

**位置**：`openspec/changes/app-auto-update/specs/desktop-update/spec.md`，改前 L98–L100；改后 L98–L100 为原条，新增 L112–L114 为 `ADDED` 第二条；「正式 release」场景（改前 L107）移到 L116，归新条。

**为什么典型**：114 条长 Requirement 中有 6 条在 change delta 里，校验路径走的是 `ADDED` 分支；这条 627 字、单段、分号串起 6 个子句，3 个 Scenario 中 2 个属「构建产物」、1 个属「发布/版本」。

### 改前原文

```markdown
### Requirement: 更新元数据与版本

构建 SHALL 产出与安装包同目录的 `latest.yml`（Windows）、`latest-mac.yml`、`latest-linux.yml` 及对应 `*.blockmap`；`electron-builder` 的 `publish` SHALL 为 `github`（正式 release、`channel: latest`），Windows 产物 SHALL 为 NSIS `setup.exe`、portable exe、zip 三者，其中只有 NSIS 参与自动更新（zip 产物写 `resources/install-channel=zip`）；NSIS SHALL 使用 per-user 安装（`perMachine: false`、`allowElevation: false`）并开启 `differentialPackage`。发布 workflow SHALL 把 `latest*.yml`、`*.blockmap` 与安装包上传到同一个正式 release（非 prerelease），构建身份 tag SHALL 形如 `nightly-<YYYYMMDD>-<7 位提交短 SHA>` 且指向实际构建提交。`pyproject.toml`、`src/mini_harness/__init__.py`、`desktop/package.json` 的版本 SHALL 由同一脚本同步，三者 MUST 相等。
```

### 改后原文

```markdown
### Requirement: 构建产物与更新元数据

构建 SHALL 产出与安装包同目录的 `latest.yml`（Windows）、`latest-mac.yml`、`latest-linux.yml` 及对应 `*.blockmap`；`electron-builder` 的 `publish` SHALL 为 `github`（正式 release、`channel: latest`），Windows 产物 SHALL 为 NSIS `setup.exe`、portable exe、zip 三者，其中只有 NSIS 参与自动更新（zip 产物写 `resources/install-channel=zip`）；NSIS SHALL 使用 per-user 安装（`perMachine: false`、`allowElevation: false`）并开启 `differentialPackage`。

### Requirement: 发布 workflow 与版本三处同步

发布 workflow SHALL 把 `latest*.yml`、`*.blockmap` 与安装包上传到同一个正式 release（非 prerelease），构建身份 tag SHALL 形如 `nightly-<YYYYMMDD>-<7 位提交短 SHA>` 且指向实际构建提交。`pyproject.toml`、`src/mini_harness/__init__.py`、`desktop/package.json` 的版本 SHALL 由同一脚本同步，三者 MUST 相等。
```

### 字数

627 → 383 + 244。子句逐字保留。

### diff

```diff
--- a/openspec/changes/app-auto-update/specs/desktop-update/spec.md
+++ b/openspec/changes/app-auto-update/specs/desktop-update/spec.md
@@ -95,25 +95,29 @@
 - **WHEN** 以 deb 安装的包启动（`resources/package-type` 内容为 `deb`）
 - **THEN** `phase === "unsupported"`，不调用 `quitAndInstall`，文案说明「deb 版请手动下载新包」
 
-### Requirement: 更新元数据与版本
+### Requirement: 构建产物与更新元数据
 
-构建 SHALL 产出与安装包同目录的 `latest.yml`（Windows）、`latest-mac.yml`、`latest-linux.yml` 及对应 `*.blockmap`；`electron-builder` 的 `publish` SHALL 为 `github`（正式 release、`channel: latest`），Windows 产物 SHALL 为 NSIS `setup.exe`、portable exe、zip 三者，其中只有 NSIS 参与自动更新（zip 产物写 `resources/install-channel=zip`）；NSIS SHALL 使用 per-user 安装（`perMachine: false`、`allowElevation: false`）并开启 `differentialPackage`。发布 workflow SHALL 把 `latest*.yml`、`*.blockmap` 与安装包上传到同一个正式 release（非 prerelease），构建身份 tag SHALL 形如 `nightly-<YYYYMMDD>-<7 位提交短 SHA>` 且指向实际构建提交。`pyproject.toml`、`src/mini_harness/__init__.py`、`desktop/package.json` 的版本 SHALL 由同一脚本同步，三者 MUST 相等。
+构建 SHALL 产出与安装包同目录的 `latest.yml`（Windows）、`latest-mac.yml`、`latest-linux.yml` 及对应 `*.blockmap`；`electron-builder` 的 `publish` SHALL 为 `github`（正式 release、`channel: latest`），Windows 产物 SHALL 为 NSIS `setup.exe`、portable exe、zip 三者，其中只有 NSIS 参与自动更新（zip 产物写 `resources/install-channel=zip`）；NSIS SHALL 使用 per-user 安装（`perMachine: false`、`allowElevation: false`）并开启 `differentialPackage`。
 
 #### Scenario: 构建产物自带 feed 元数据
 
 - **WHEN** 在 Linux 上执行 `npx electron-builder --config electron-builder.config.cjs --linux AppImage deb --x64 --publish never` 后运行 `node scripts/build-feed.mjs release`
 - **THEN** `release/` 下同时存在 `latest-linux.yml`、AppImage、deb；`latest-linux.yml` 的 `version` 等于 `desktop/package.json` 的版本，且 AppImage 条目带 `blockMapSize`
 
-#### Scenario: 正式 release 才能被 GitHub provider 看到
-
-- **WHEN** workflow 在提交 `abc1234...` 上完成打包并发布
-- **THEN** tag 为 `nightly-20261217-abc1234`、release 不是 prerelease、`latest*.yml` 与其同 release；客户端 `allowPrerelease === false` 请求 `https://github.com/<owner>/<repo>/releases/latest/download/latest*.yml` 能取到该元数据
-
 #### Scenario: Windows 三个产物、只有 NSIS 进更新通道
 
 - **WHEN** Windows runner 分别执行 `--win nsis portable` 与 `--win zip`
 - **THEN** `release/` 下有 `setup.exe`、`portable.exe`、`.zip` 各一；`latest.yml` 只列 `setup.exe`；zip 内 `resources/install-channel` 内容为 `zip`
 
+### Requirement: 发布 workflow 与版本三处同步
+
+发布 workflow SHALL 把 `latest*.yml`、`*.blockmap` 与安装包上传到同一个正式 release（非 prerelease），构建身份 tag SHALL 形如 `nightly-<YYYYMMDD>-<7 位提交短 SHA>` 且指向实际构建提交。`pyproject.toml`、`src/mini_harness/__init__.py`、`desktop/package.json` 的版本 SHALL 由同一脚本同步，三者 MUST 相等。
+
+#### Scenario: 正式 release 才能被 GitHub provider 看到
+
+- **WHEN** workflow 在提交 `abc1234...` 上完成打包并发布
+- **THEN** tag 为 `nightly-20261217-abc1234`、release 不是 prerelease、`latest*.yml` 与其同 release；客户端 `allowPrerelease === false` 请求 `https://github.com/<owner>/<repo>/releases/latest/download/latest*.yml` 能取到该元数据
+
 ### Requirement: macOS 签名公证钩子
 
 macOS 打包 SHALL 从环境读取 `CSC_LINK`、`CSC_KEY_PASSWORD`、`APPLE_ID`、`APPLE_APP_SPECIFIC_PASSWORD`、`APPLE_TEAM_ID`：齐全时启用 Developer ID 签名、`hardenedRuntime`、entitlements 与公证，嵌套 Python runtime 的 Mach-O 文件 SHALL 用同一身份签名；缺失时 MUST 保持 `identity: null`、`notarize: false`，构建产物名与证据 MUST 标注「未签名/未公证，自动更新未验证」。
```

### 校验读数

改前：

```text
✗ change/app-auto-update
  ⚠ [WARNING] desktop-update/spec.md: ADDED "更新元数据与版本": Requirement text is very long (>500 characters).
```

改后：

```text
Change 'app-auto-update' is valid
```

该条消失，item 由红转绿（退出码 0）；无新条目、无 ERROR。

### 语义核对

- 子句逐字保留：`latest*.yml`/`blockmap`、`publish: github`、Windows 三产物、NSIS per-user/differential、workflow 上传、tag 形状、三处版本同步，全部原样。
- 原条标题从「更新元数据与版本」改为「构建产物与更新元数据」，与新条「发布 workflow 与版本三处同步」各自对齐；只是命名，不增加约束。旧名只在该 delta 内出现。
- Scenario 只重排归属，不改一行正文：构建产物与 Windows 三产物留在原条，正式 release 场景归新条。
- **人审注意**：拆分改变了 delta 里的 Requirement 数（3 → 2 条 ADDED），若 `proposal.md` / `design.md` / `tasks.md` 以整条名引用「更新元数据与版本」，正式落地时要同步引用措辞。

---

## 样例 4：assistant-tools — 补一句 Purpose

**位置**：`openspec/specs/assistant-tools/spec.md` L4（`## Purpose` 下第一行）。

**为什么典型**：13 条占位里最标准的一种——`openspec archive` 写下的英文占位句，Purpose 段本身结构完整、只是没人写。补写不碰 Requirements。

### 改前原文

```markdown
## Purpose
TBD - created by archiving change m14c-personal-assistant-tools. Update Purpose after archive.
```

### 改后原文

```markdown
## Purpose
定义个人助理面：会话待办的维护与投影、计划模式与精确批准、`ask_user` 提问、`present` 交付产物，以及 CLI 与 host 共用的命令面。
```

### 字数

94 → 79（仍高于 50 字下限，且不以 `TBD` / `TODO` 开头）。

### diff

```diff
--- a/openspec/specs/assistant-tools/spec.md
+++ b/openspec/specs/assistant-tools/spec.md
@@ -1,7 +1,7 @@
 # assistant-tools Specification
 
 ## Purpose
-TBD - created by archiving change m14c-personal-assistant-tools. Update Purpose after archive.
+定义个人助理面：会话待办的维护与投影、计划模式与精确批准、`ask_user` 提问、`present` 交付产物，以及 CLI 与 host 共用的命令面。
 ## Requirements
 ### Requirement: `todo` 工具维护会话待办
 
```

### 校验读数

改前：

```text
✗ spec/assistant-tools
  ⚠ [WARNING] overview: Purpose section is still a placeholder rather than a Purpose anyone wrote ...
```

改后：

```text
Specification 'assistant-tools' is valid
```

item 由红转绿（退出码 0）；无新条目、无 ERROR。

### 语义核对

- 内容只复述该 spec 已有 Requirement 的范围（待办与投影、计划模式与批准、`ask_user`、`present`、CLI/host 命令面），不写新约束。
- 措辞可按你的偏好替换；校验只要求「非占位 + ≥50 字」。

---

## 样例 5：memory — 补一个 THEN

**位置**：`openspec/specs/memory/spec.md`，Scenario `只读档位拒绝巩固`，改前 L153–L155；改后在 L155 的 WHEN 之后新增 L156。

**为什么典型**：全仓唯一一条「Scenario 只有 WHEN」；同 Requirement 下的兄弟 Scenario 已经给出同形结论，补 THEN 属于把既有 Requirement 的结论落到该动作上。

### 改前原文

```markdown
#### Scenario: 只读档位拒绝巩固

- **WHEN** `--sandbox read-only` 下调用 `memory` 的 `consolidate`

```

### 改后原文

```markdown
#### Scenario: 只读档位拒绝巩固

- **WHEN** `--sandbox read-only` 下调用 `memory` 的 `consolidate`
- **THEN** 结果是 `DENIED_BY_FENCE`，`error/fence.code` 是 `SANDBOX_DENIES_WRITE`，文件不变

```

### 字数

新增一行 81 字符（含 Markdown 标记）。

### diff

```diff
--- a/openspec/specs/memory/spec.md
+++ b/openspec/specs/memory/spec.md
@@ -153,6 +153,7 @@
 #### Scenario: 只读档位拒绝巩固
 
 - **WHEN** `--sandbox read-only` 下调用 `memory` 的 `consolidate`
+- **THEN** 结果是 `DENIED_BY_FENCE`，`error/fence.code` 是 `SANDBOX_DENIES_WRITE`，文件不变
 
 ### Requirement: 完全相同的追加被拒
 
```

### 校验读数

改前：

```text
✗ spec/memory
  ⚠ [WARNING] requirements[3].scenarios: Requirement "记忆写入受档位、审批与计划模式约束": scenario "只读档位拒绝巩固" is missing a THEN step. ...
  （另有 6 条 Requirement text is very long）
```

改后（退出码 1，只剩 6 条长 Requirement）：

```text
Specification 'memory' has issues
⚠ [WARNING] requirements[0]: Requirement text is very long (>500 characters).
⚠ [WARNING] requirements[2]: Requirement text is very long (>500 characters).
⚠ [WARNING] requirements[6]: Requirement text is very long (>500 characters).
⚠ [WARNING] requirements[7]: Requirement text is very long (>500 characters).
⚠ [WARNING] requirements[8]: Requirement text is very long (>500 characters).
⚠ [WARNING] requirements[9]: Requirement text is very long (>500 characters).
```

目标条消失；WARNING 7 → 6；无新条目、无 ERROR。

### 语义核对

- THEN 复述同一 Requirement 已写的「`read-only` 档位 MUST 拒绝为 `DENIED_BY_FENCE`（围栏码 `SANDBOX_DENIES_WRITE`）」，并与兄弟 Scenario「只读档位拒绝写」同形。
- 「文件不变」是该 Requirement 下只读拒绝的既有观察口径，不是新约束。

---

## 汇总校验读数

### 逐 item

| item | 改前 WARNING | 改后 WARNING | 目标条 | item 状态 |
|---|---:|---:|---|---|
| `spec/config-layering` | 2 | 1 | 消失 | 仍红（另 1 条长） |
| `spec/event-log` | 3 | 2 | 消失 | 仍红（另 2 条长） |
| `change/app-auto-update` | 1 | 0 | 消失 | 红 → **绿** |
| `spec/assistant-tools` | 1 | 0 | 消失 | 红 → **绿** |
| `spec/memory` | 7 | 6 | 消失 | 仍红（另 6 条长） |

### 全仓 `--all --strict`

| 读数 | 改前 | 改后 |
|---|---|---|
| Passed / Failed / Items | 19 / 30 / 49 | 21 / 28 / 49 |
| WARNING 总数 | 128 | 123 |
| ├ Requirement >500 | 114 | 111 |
| ├ Purpose 占位 | 13 | 12 |
| └ 缺 THEN | 1 | 0 |
| ERROR | 0 | 0 |
| 由绿转红的 item | — | 无（openspec 49 项逐项比对，集合不变） |

## 待你裁决

1. **拆分粒度**：样例分别用了「按段」「按句」「按子句」；批量时统一到哪一种？按句最省改动但可能拆出 2–4 条，按段/按子句更贴行为边界。
2. **新 Requirement 的标题**：样例里是我起的名字，批量前建议定一个命名规则（例如「原条名 + 子行为」），避免 114 条各写各的。
3. **Scenario 归属重排**：样例 3 移动了一个 Scenario 块（正文未改）。是否允许在批量中重排，还是只允许「追加到末尾」？
4. **delta 引用**：`app-auto-update` 拆条后，`proposal.md` / `design.md` / `tasks.md` 若按整条名引用，需要同步改；这类连带改动算不算在「只拆 Requirement」范围内？
5. **阈值余量**：样例 1 拆出的第一条是 488/500，只剩 12 字余量；是否要求批量拆分时给每条留更大余量（例如 ≤450）？
6. **Purpose 文案**：样例 4 的 79 字是按现有 Requirement 归纳的，可替换；是否统一由各 spec 的 owner 写，而不是批量生成？

## 不做的事

- 未处理其余 109 条长 Requirement、12 条 Purpose 占位；未改任何 `src/`、`tests/`、`docs/`。
- 未提交、未推送、未建分支、未 checkout 基线；正式落地应在对应 change 分支上按本文样例逐条做，并跑 `openspec validate <id> --strict` 与全仓 `--all --strict`。
