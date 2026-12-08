# m15b-write-deny：给 `bash` 加一层可选的 OS 文件写拒绝

## Why

`docs/CURRENT.md` 的 C 账写着：**M15b 文件写拒绝未做**，而 v1 单用户远程（2026-12-07 人裁）把「绑非 loopback 前必须完成」写成了硬门槛。现状只有 harness 自己的路径判定：`write` / `edit` 受工作区边界约束，`bash` 只受档位轴约束（ADR-0008），一条 `--sandbox workspace-write --yes` 的命令可以直接改写工作区外的任意文件。威胁模型第 4 层指出：**OS 写拒绝是唯一能挡住恶意 `bash` 的一层**。

本 change 只做这一层，并保持默认关闭：它不改变现有默认行为，只在显式开启（以及后续 `host-single-user-remote` 的非 loopback 绑定）时生效。

## What Changes

- **新增执行层的写拒绝缝**：在既有 `CommandRunner` 之下增加 `WriteDenyProvider`——`confine(command, workspace) -> ConfinedCommand`（包装后的 shell argv），并提供一次性功能探针。provider 只回答「怎么把这条命令包起来」；进程仍由既有 runner 起，收容仍走 M15a。
- **macOS 后端（本 change 的实现目标）**：`sandbox-exec -p` + Seatbelt SBPL：`(deny file-write*)` 后只放行工作区根（realpath 后）、系统临时目录（`/tmp` → `/private/tmp` 规范化）与 `/dev/null`。读写以外（网络、进程可见性、环境变量）**不在本层**。
- **Linux 后端（尽力而为）**：`bwrap` 存在且探针通过时用只读根绑定 + 工作区/临时目录可写绑定；没有可用 `bwrap` 时报 `SANDBOX_UNAVAILABLE`，**绝不静默回退到未受限执行**。Landlock 不在本 change。
- **Windows**：本 change 不实现 ACL 受限令牌；`--os-write-deny` 在 Windows 上启动即 `SANDBOX_UNAVAILABLE`（退出码 2，不建日志）。代价与触发条件见「待裁决」。
- **开关与审计**：`run` / `chat` / `host` 新增 `--os-write-deny`（默认关）；`session/start` 记录开关请求值 `os_write_deny`。开启后，`workspace-write` 下所有 `bash` 都经 provider 包装；`danger-full-access` 直接原样 spawn（DSH 同构：该档位不调用沙箱）；`read-only` 原本就在围栏层拒绝 `bash`。
- **失败语义**：启动时探针失败 → 退出码 2 / `SANDBOX_UNAVAILABLE`，不建日志；运行期 provider 报不可用 → 复用 M10 已落地的 `DENIED_BY_FENCE` + `error/fence(code: SANDBOX_UNAVAILABLE)`，命令不执行、回合终止。
- **明确不做**：网络与进程隔离、读取限制、文件工具自身的 OS 强制（仍走 harness 路径判定）、Landlock / Windows ACL、拒绝方言的结构化归因、`serve` 入口、按调用提权重试。

**DSH 对照**（一手资料，commit `841f76d3c51966375ebed9b25512ebce4ac02079`）：DSH 的 `ctx.sandbox.confine(argv, policy)` 返回 `ConfinedArgv`，携带 `enforcement`（`full`/`partial`）与两套 stderr 分类器；无可用后端时以 `SANDBOX_UNAVAILABLE` fail closed，**禁止静默无隔离透传**。`dsh-sandbox-local` 在 macOS 用 Seatbelt SBPL（默认允许、`(deny file-write*)` + 可写根 allow-list，路径 realpath 规范化），Linux 用 bwrap → Landlock，Windows 用 ACL 受限令牌；`workspace-write` 放行工作区、显式额外根与后端临时区。mini 本 change 只取「macOS Seatbelt + Linux bwrap + fail closed」这一条最小路径，`enforcement` 与方言归因不暴露。

## Impact

- 代码：`tools/command_runner.py`（协议与包装点）、新增 `tools/write_deny.py`、`tools/bash_tools.py`（把开关传进 runner）、`loop/settings.py`、`cli/main.py`（三个入口 flag）、`session/assembly.py`（探针与组件装配）、`events/record.py` / `session/start` 载荷。
- 规格：`fences` MODIFIED（「围栏不做 OS 级强制」被取代）+ ADDED（写拒绝的作用域、可写根、fail-closed）；`bash-tool` ADDED（开关与结果语义）。
- 测试：seam ②（注入 fake provider：包装/绕过/fail-closed）、seam ⑥（CLI 黑盒：macOS 真 `sandbox-exec` 写内成功、写外失败；非 macOS 跳过）。
- 文档：`docs/adr/` 新增一份 ADR（只做 bash、平台梯度、失败塌成围栏终止）；`docs/CURRENT.md` 的 C 账在归档时更新。

## Non-goals

不做 `read-only` 下的读限制；不做文件工具的 OS 强制；不做网络隔离；不做 Landlock / Windows ACL；不做 per-call 提权；不做 `serve`；不改变 `danger-full-access` 与审批/路径判定语义；不把拒绝归因成新的结果词。

## 待裁决

1. **平台梯度**（推荐 A）：
   - **A**：本件只交付 macOS Seatbelt；Linux 有 `bwrap` 就用、没有就 fail closed；Windows 明确不可用。代价：Windows / 无 bwrap 的 Linux 上远程绑定不可用，直到后续 M15b 扩展。触发条件：这些平台上要跑远程或不可信内容。
   - **B**：本件同时补 Landlock 或 Windows ACL。代价：范围翻倍，需新依赖/原生二进制，超出「最简实现」。
2. **开关面**（推荐 A）：
   - **A**：`run` / `chat` / `host` 的 `--os-write-deny`（默认关），`session/start` 记开关请求值。理由：服务器级显式断言，避免工作区配置绕过远程门槛。
   - **B**：写进 `mini.config.toml`。代价：配置随工作区变化，远程门槛要在会话创建时二次校验。
3. **`serve` 是否一并覆盖**（推荐否）：本件只覆盖 `run` / `chat` / `host`；`serve` 是一次性单会话，等远程/无人值守进入它的判据时再补。
4. **运行期不可用的处置**（推荐沿用 M10）：命令不执行、`DENIED_BY_FENCE` + `SANDBOX_UNAVAILABLE`、回合终止；代价是沙箱基础设施故障会终止整轮，而不是可重试错误。
5. **探测时机与档位无关**（推荐 A）：A = 只要传了 `--os-write-deny` 就在启动期探测，即使本次会话用 `danger-full-access`；不支持的后端平台直接拒绝启动。代价：Windows / 无 bwrap 的 Linux 上即使只想用最高档位也不能开这个 flag。B = 只在 `workspace-write` 会话创建时探测；代价：host 的会话可以各自选档位，启动期无法给出确定门槛。

**起草状态**：specs / design / tasks 按推荐项（A、A、否、沿用 M10、探测与档位无关）起草；人裁改选时整份 delta 重写。UAT 骨架已立，关键场次（写拒绝与远程门槛）按 ADR-0050 先问人「代跑还是人跑」。
