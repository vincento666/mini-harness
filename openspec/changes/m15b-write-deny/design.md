# Design：m15b-write-deny

## 1. 边界

写拒绝是**执行层的包装**，不是新的工具、不是新的围栏判定：

- 围栏（`judge_fence`）仍决定「能不能做」：档位、工作区边界、审批。它不变。
- `CommandRunner` 仍拥有「怎么起进程、怎么收树（M15a）」。它只多收一个事实：本次执行是否要包装。
- 新 provider 只回答「把这条 shell 命令包成什么 argv」。它不读日志、不碰审批、不看模型参数。

选 provider 而不是把 SBPL 写进 `_SubprocessRunner`：平台差异集中在一个可注入的缝里，测试可以注入 fake 而不真起沙箱；`_SubprocessRunner` 保持薄。

## 2. 形状

```
WriteDenyProvider (Protocol)
  probe() -> None                      # 失败抛 SandboxUnavailable
  confine(command: str, workspace: Path) -> ConfinedCommand
ConfinedCommand:
  argv: list[str]                      # 直接交给 create_subprocess_exec
```

拒绝方言（DSH 的 `denialSignatures` / `runnerFailureRules`）本 change **不实现**：没有消费方，不做死抽象；记为 deferred，等需要结构化归因时再加。

`CommandRunner.run` 增加 `sandbox: Sandbox` 与 `os_write_deny: bool` 两个参数（`os_write_deny` 缺省 `False`）。开启且档位为 `workspace-write` 时，runner 先用 provider 包装，再用 `create_subprocess_exec` 起进程；`danger-full-access`、`read-only` 与关闭时走现有路径（`danger-full-access` 用 `create_subprocess_shell`，`read-only` 在派发前已被围栏拒绝）。两种路径共用超时、取消与 `terminate_tree`。只传布尔而不传档位会让 `danger-full-access` 也被包装，因此档位必须一起进 runner。

`session` 主规格里 `CommandRunner` 的签名断言需要一条 delta（`(command, cwd, timeout)` → 追加 `sandbox` / `os_write_deny`）。

`SandboxUnavailable` 复用 M10 已在 `dispatch.py` 接好的映射：`DENIED_BY_FENCE` + `fence_code: SANDBOX_UNAVAILABLE`。

## 3. 机制

### 3.1 启动期

`run` / `chat` / `host` 解析到 `--os-write-deny` 后，装配期构造 provider 并调用一次 `probe()`：

- 探针失败 → `AssemblyRequest` 失败 → CLI 退出 2 / host 启动退出 2，不建日志。
- 探针成功 → provider 由启动期装配持有，随 runner 一起进入会话；**不新增 `SessionComponents` 条目**（组件清单仍 10 项）。子会话经父组合拿到同一个 runner，因此也拿到同一个 provider。

探针命令必须真的执行一次受限包装（不是「文件存在即认为可用」）：macOS 跑 `sandbox-exec -p <最小 profile> /bin/true`；Linux 跑与实跑同一组 flag 的 `bwrap --ro-bind / / --dev /dev --proc /proc --unshare-pid --die-with-parent --tmpfs /tmp --setenv TMPDIR /tmp -- /bin/true`（不跑完整 profile 的探针不能证明 PID 隔离与临时区可用）。host 的探针时机是在 `bind()` 之前（`host_main` / `_serve` 启动段），不是第一次 `POST /sessions` 的装配期；装配期复用同一 provider。

### 3.2 每次 `bash`

`run_bash` 把 `context.sandbox` 与 `context.os_write_deny` 交给 runner。`workspace-write` + 开启时：

- 工作区根取 `path_key(workspace, ".")` 的真实路径；
- 临时目录取 `tempfile.gettempdir()` 的真实路径（macOS 上通常是 `/private/var/folders/...`；`/tmp` 另按 realpath 规范化后加入）；
- 额外固定放行 `/dev/null`。

### 3.3 平台 profile

**macOS（darwin）**：`sandbox-exec -p <profile> /bin/sh -c <command>`。SBPL 形状：

```
(version 1)
(allow default)
(deny file-write*)
(allow file-write* (subpath "<workspace>") (subpath "<temp>") (literal "/dev/null"))
```

每个根先 `os.path.realpath`，因为 Seatbelt 匹配解析后的路径；插进 SBPL 字符串前 SHALL 转义 `\` 与 `"`（DSH 的 `sbplString` 同做法），否则路径里的引号会让 profile 失效、换行可注入额外规则。`sandbox-exec` 是 Apple 已标弃用但仍随系统提供的私有策略引擎；不可用时探针失败、fail closed（ADR 记录这条依赖）。

**Linux**：`bwrap --ro-bind / / --dev /dev --proc /proc --unshare-pid --die-with-parent --tmpfs /tmp --setenv TMPDIR /tmp --bind <workspace> <workspace> -- /bin/sh -c <command>`。`--unshare-pid` 是必须的：没有私有 PID 命名空间时，命令可经 `/proc/<host-pid>/root` 绕过只读根绑定；`--die-with-parent` 保证宿主退出时收掉沙箱；`--setenv TMPDIR /tmp` 让命令的临时文件落在 tmpfs 而不是宿主 TMPDIR。临时区用 `--tmpfs /tmp` 而不是 bind 宿主临时目录——DSH 的 `sandbox-local` 也这么做；代价是在沙箱里写的临时文件不落宿主（UAT 只断言命令成功，不断言宿主可见）。`bwrap` 不存在或探针失败 → `SandboxUnavailable`。Landlock 不做。

**Windows**：`probe()` 直接抛 `SandboxUnavailable`（未实现 ACL 受限令牌）。

### 3.4 结果语义

两类失败必须分开：

- **命令没有跑起来**（provider 探针失败、受限 runner 在 spawn 前失败）→ `SandboxUnavailable` → M10 的 `DENIED_BY_FENCE` + `error/fence(code: SANDBOX_UNAVAILABLE)`，回合终止，绝不回退到未受限执行。
- **命令跑起来了、其中一次写被 OS 拒** → 命令自己的非零退出码与 stderr，`tool/result` 仍是 `OK`，日志没有 `error/fence`，回合继续。这与「命令自己的退出码不是 harness 失败」一致。

**已知边界**：包装器自己启动后、在 exec 命令之前失败（例如 bwrap 拒绝 profile）与命令自己以非零退出在结果上不可区分；本 change 靠启动探针保证包装器可用，不解析包装器的失败方言。DSH 的 `runnerFailureRules` 能分这一层，mini 记为 deferred；代价是这类基础设施故障会显示成普通命令失败，而不是 `SANDBOX_UNAVAILABLE`。

本 change **不**解析拒绝方言、不新增结果词、不区分「沙箱坏了」与「命令被策略拒」之外的更多类别；代价是模型与人看到的是 `Operation not permitted`，不是结构化的 `WRITE_DENIED`。拒绝归因留给需要 UI 卡片的阶段。

## 4. 不变量核对

- **B**：写拒绝不可用是结果，不是异常（复用 M10 的 `DENIED_BY_FENCE` 映射）。
- **E**：围栏两轴与工作区边界不变；OS 层是**额外的**强制，不放宽任何既有轴。`danger-full-access` 仍绕过边界，因此也绕过 OS 层。
- **F**：开关进 `session/start`，事后能回答「这次会话到底有没有 OS 强制」。

## 5. 测试策略（七缝）

- **seam ②（工具管线）**：注入 fake `WriteDenyProvider`，断言 `workspace-write` 走包装、`danger-full-access` 不走、关闭时不走；provider 抛 `SandboxUnavailable` 时结果是 `DENIED_BY_FENCE` 且 `fence_code` 正确；argv 里包含工作区、临时目录与 `/dev/null`。
- **seam ⑤ 不涉及**：provider 不碰模型调用。
- **seam ⑥（CLI 黑盒）**：macOS 上真跑 `sandbox-exec`：工作区内写成功、工作区外写失败、临时目录写成功、符号链接不扩大边界；非 macOS 跳过。启动探针失败用「强制平台为 win32」或注入 fake assembler 的等价桩，断言退出码 2 且无日志。
- **不改**：日志折叠、provider、委派缝的形状。

## 6. DSH 十项（一手：commit `841f76d3c51966375ebed9b25512ebce4ac02079`）

| # | 项 | DSH | mini | 结论 |
|---|---|---|---|---|
| 1 | 形状 | `ctx.sandbox.confine(argv, policy) -> ConfinedArgv`，含 `enforcement` 与两套分类器（`packages/sandbox/sandbox/src/index.ts`） | `confine(command, workspace) -> ConfinedCommand`，只含 argv | simplified（代价：无 enforcement/方言） |
| 2 | 机制 | 消费方（bash-sandbox）每次调用解析策略再包装（`packages/shell/bash-sandbox`） | runner 在每次 `bash` 时按档位与开关包装 | aligned（触发点同为每次执行） |
| 3 | 语义 | 无后端 `SANDBOX_UNAVAILABLE`，禁止静默透传（https://deepseek-harness.github.io/deepseek-harness/reference/subsystems/sandbox 的「提供方与 fail-closed 错误」） | 同；运行期失败复用 M10 的围栏终止 | simplified（代价：基础设施故障终止整轮） |
| 4 | 不变量 | 沙箱只管文件效果（同上「模式与强制执行」） | 同；网络/进程/读取明确不做 | aligned |
| 5 | 面 | 模型看 bash 结果；消费方另见 `denied` 与拒绝标记（`packages/shell/bash-sandbox/README.zh.md`） | 只有 bash 结果里的退出码与 stderr | simplified（代价：无结构化归因） |
| 6 | 失败 | 先分 runner 失败（命令未跑）与策略拒绝（命令被拒）（同上「包装后的 argv 与分类方言」） | 只有「命令未跑」塌成 `SANDBOX_UNAVAILABLE`；执行期写拒绝是普通非零退出 | simplified（代价：不区分沙箱损坏与命令被拒之外的类别） |
| 7 | 组合 | `dsh-sandbox` seam + 平台 provider + 按工具挂载（`packages/sandbox/sandbox-local/README.zh.md`） | 单 provider + runner 内包装 | simplified（代价：换后端要动 runner） |
| 8 | 资源 | 探针 5 s 超时；可写根含工作区、额外根与后端临时区（同上「最小配置」） | 探针无显式超时（跟随启动）；可写根工作区 + 系统临时 + `/dev/null`；不收额外根 | simplified（代价：探针挂起会拖启动；包管理器写用户缓存会被拒） |
| 9 | 信任 | OS 层是唯一挡恶意 bash 的一层；`danger-full-access` 绕过（`docs/reference/host-security-threat-model.md` 层 4 + 上面 sandbox 页） | 同；默认关闭，远程绑定前强制开 | aligned（触发条件更晚） |
| 10 | 回放 | 策略按调用解析，不落日志；模式有日志事件（`packages/sandbox/sandbox-policy/src/index.ts` 的 `overrideOf` 读最后一条日志） | 开关进 `session/start.os_write_deny`，无 per-call 事件 | simplified（代价：会话中途不能换策略） |

## 7. 风险与未决

- **macOS 私有 API**：`sandbox-exec` 若被移除，provider 探针失败、fail closed。ADR 记录这条依赖。
- **`.git` 与工具缓存**：`workspace-write` 只放行工作区；`git` 写 `.git` 在工作区内，没问题；包管理器写用户缓存（如 `~/.cache`）会被拒。这是有意的边界，UAT 要观察真实命令是否因此不可用。
- **探针超时**：本 change 先不设，等出现挂起再加；记为已知限制。
