# m15b-write-deny — 契约与对齐复核

**日期**：2026-12-07。**复核者**：独立子代理（两轮，均不共享撰写上下文）。**对象**：`openspec/changes/m15b-write-deny` 的 proposal / design / tasks / specs / UAT 骨架。

**结论**：两轮均为 GAPS；第二轮列出的 blocker/major 已在修订提交 `0f347ae` 中全部处理，等待人审。遗留风险见文末。

## 第一轮（六项）

| 项 | 结论 | 主要缺口 |
|---|---|---|
| 可追溯 | GAP | 缺 `/dev/null`、read-only、Linux bwrap、host flag 判据 |
| 可证伪 | GAP | 「与加能力前逐点相同」无法断言；「额外根」无入口 |
| 坏法覆盖 | PASS | 关闭仍包装、danger 仍包装、provider 失败降级、符号链接逃逸、工作区外放行 |
| 范围 | GAP | spec 混入 `CommandRunner`/provider 内部名；`denial_signatures` 死抽象 |
| 可读 | PASS | — |
| 对齐 | GAP | 十项表缺一手锚点；第 6 项说错 |

## 第二轮（问题闭合）

| # | 问题 | 处置 |
|---|---|---|
| 1 | spec 仍写「受限 runner / 受限执行器」 | 改为「OS 写拒绝层」；bash-tool delta 去掉内部名 |
| 2 | 「命令没跑起来」与「执行期被 OS 拒」混为一谈 | design §3.4 分开两类；fences 新增「执行期被 OS 拒不是围栏终止」场景 |
| 3 | `denial_signatures` 死抽象 | 从 `ConfinedCommand` 删除，记为 deferred |
| 4 | 十项表缺一手 URL/锚点 | #3/#4/#6/#8/#9/#10 补 URL 或包路径与小节名 |
| 5 | 缺 `/dev/null`、read-only、Linux bwrap、host 探针场景 | fences/bash-tool/UAT 全部补齐（S8/S9/S10/S12） |
| 6 | 「逐点相同」不可证伪 | 改为「文件被创建、outcome=OK、无 error/fence、os_write_deny=false」 |
| 7 | danger-full-access + 无后端平台的探测时机 | 待裁决 #5；新增场景「无后端平台即使最高档位也拒绝启动」；S11 |

## 第二轮新发现（已修）

| 严重度 | 问题 | 处置 |
|---|---|---|
| major | MODIFIED 丢了主规格「拒绝只表现为结果与事件」场景 | 原样恢复（退出码 3、不改文件权限） |
| major | 新增 `SANDBOX_UNAVAILABLE` 与主规格 `error/fence` 四值封闭词表冲突 | MODIFY「error/fence 的 code 词表每个值可达」，扩为五值并加可达性判据 |
| major | design 称 provider 是会话组件、子会话继承，与组件清单封闭为 10 项冲突 | 改为启动期装配持有、随 runner 进入会话，不新增组件条目 |
| major | UAT 缺 host 绑定前探针、无后端+最高档位 | 新增 S11/S12 |
| minor | 只读档 + flag 是否探测未写 | 待裁决 #5 定为「探测与档位无关」；S11 覆盖 |
| minor | #8 简化代价缺「不收额外可写根」 | 补入（包管理器写用户缓存会被拒） |

## DSH 十项（第二轮后）

| # | 结论 |
|---|---|
| 1 | simplified（无 enforcement/方言） |
| 2 | aligned（每次执行前包装） |
| 3 | simplified（失败塌成围栏终止） |
| 4 | aligned（只管文件效果） |
| 5 | simplified（无结构化拒绝归因） |
| 6 | simplified（只分「命令未跑」与「执行期被拒」） |
| 7 | simplified（单 provider，换后端动 runner） |
| 8 | simplified（探针无超时；不收额外根） |
| 9 | aligned（danger 绕过，远程前强制开） |
| 10 | simplified（只有会话级开关，无 per-call 事件） |

## 第三轮（2026-12-08，全新独立代理）

**总判定**：GAPS。新发现与处置：

| 严重度 | 问题 | 处置 |
|---|---|---|
| blocker | 主规格「工作区边界只约束会改动的操作」仍断言两个档位对 bash 无差别；开启写拒绝后不成立 | delta 新增该 Requirement 的 MODIFIED，限定「未开启 `--os-write-deny` 时」 |
| blocker | Linux bwrap 配方缺 `--unshare-pid`，可经 `/proc/<host-pid>/root` 绕过只读根 | 补 `--unshare-pid --die-with-parent`，临时区改 `--tmpfs /tmp`；写明代价 |
| major | 运行期「包装器启动后拒绝 profile」与命令失败不可区分，却说成 fail closed | design §3.4 加「已知边界」，明确只保证执行前失败，方言归因 deferred |
| major | 主规格 `error/fence` 四值封闭词表与新增 `SANDBOX_UNAVAILABLE` 冲突 | delta MODIFY 词表为五值（上一轮已加，第三轮确认） |
| minor | 临时区词表与 `tempfile.gettempdir()` 不一致 | 规格与 design 统一为 `gettempdir()` 真实路径 + `/tmp` realpath |
| minor | `session/start.os_write_deny` 被称「生效值」，但 danger 档位会绕过 | 改为「开关请求值」，UAT S5 同步 |
| minor | 「拒绝只表现为结果与事件」与「执行期被 OS 拒不是围栏终止」退出码冲突 | 前者限定为围栏层拒绝 |
| minor | 文件工具不吃这层无 task/UAT；1.6 seam 标错；verification-contract 未填 | 补 1.2/UAT S13、1.6 改 seam ②、新增 1.8 填契约 |

**结论**：第三轮 blocker/major 已修；仍待第四轮或人审确认。

## 第四轮（2026-12-08，全新独立代理）

**总判定**：GAPS。新发现与处置：

| 严重度 | 问题 | 处置 |
|---|---|---|
| blocker | SBPL 把 realpath 直接插进 `(subpath "...")`，路径含引号/换行会破坏 profile 或注入规则 | design 要求转义 `\` 与 `"`（对齐 DSH `sbplString`）；task 1.4 增加含引号路径判据 |
| major | spec 的 fail-closed 无条件强于 design 的「包装器启动后失败不可区分」 | spec 限定为「启动子进程之前」，其余写明已知边界 |
| major | Linux 探针不带实跑的 PID/tmpfs flag，探针通过不保证可用 | 探针改用与实跑同一组 flag，并补 `--setenv TMPDIR /tmp` |
| major | host 的探针写在「装配期」，但 host 先 bind 后按请求装配 | 明确在 `host_main` / `_serve` 的 `bind()` 之前探针；装配期复用 |
| major | runner 只加布尔、不接档位，`danger-full-access` 会被误包装 | runner 入参加 `sandbox` + `os_write_deny`；注明 session 主规格签名 Scenario 需在 apply 时同步 |
| major | 「该条 MUST NOT 适用于…」被读成整个边界 Requirement 失效 | 改为只限定「bash 不被边界轴判定」这一句，`write`/`edit` 始终受约束 |
| minor | proposal 两处仍写「生效值」 | 改为「开关请求值」 |
| minor | UAT 无后端平台缺可执行模拟手段 | 明确用平台桩伪装 `win32` 或真 Windows |

**结论**：第四轮 blocker/major 已修；第五轮未跑，留给人审或按需再确认。

## 遗留风险（提请人审）

- **平台梯度**：本件只交付 macOS Seatbelt；Linux 依赖 `bwrap`，Windows 明确不可用。Windows / 无 bwrap Linux 上远程绑定不可用，需人裁是否接受（待裁决 #1-B 为补做）。
- **macOS 私有 API**：`sandbox-exec` 若被移除，探针失败、fail closed；这是硬依赖，ADR 记录。
- **真实命令误伤**：只放行工作区 + 系统临时 + `/dev/null`，包管理器写 `~/.cache` 会被拒；UAT S7 专门观察。
- **探针无超时**：启动可能被挂起的 `sandbox-exec`/`bwrap` 拖住；已知限制，出现后再加。
