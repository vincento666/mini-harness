# 补验报告：`--os-write-deny` 的真实语义 与 Windows `normcase` 折叠

**判决：部分 PASS / 部分 BLOCKED —— 两项都不能据此关闭「跨平台未验」这条遗留风险；「bash 绕过租约」是已接受缺口，本轮实测确认它没有被 `--os-write-deny` 堵住。**

- 验收者：测试工程师（独立会话，未参与实现）
- 基线：`exp/agent-team-0.1.5@00d7ae4`（`chore(gates): basetemp 父目录自建；BL-05 review 判决书与 4.4 勾选合回 exp`，2026-12-22 08:06:50 +0800）
- 方式：只读。源码用 `git archive 00d7ae4` 导出到 `/tmp/exp00d7` 跑探针；产品代码、测试、分支均未改、未推送
- 环境：Linux（`sys.platform=linux`，`os.name=posix`），Python 3.13.5，`uv --frozen`；**本机没有 `bwrap`，apt 无网络，也没有任何 C 工具链**
- 证据目录：[.qa-evidence/bl-final-verify-20261222](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222)（含基线源码快照、探针、原始输出）

## 0. 结论先行

| # | 问题 | 三态 | 一句话结论 |
|---|---|---|---|
| 一 | `--os-write-deny` 是什么 | **PASS** | 启动期 CLI 开关；只包 `bash` 子进程的 OS 文件写拒绝；默认关；`workspace-write` 生效、`danger-full-access` 绕过；启动探针失败退出 2 且不建日志 |
| 一 | 造场：bash 写「正被租约持有」的文件会不会被 OS 层拒绝 | **PASS（否定结论）** | 不拒绝。租约文件在工作区内，OS 层按路径放行；bash 也不取租。缺口未闭合，且这是规格/设计明写的接受项 |
| 一 | 真 `bwrap` 后端上的实测 | **BLOCKED** | 本机无 `bwrap`、装不上；用「同一 argv 的挂载拓扑」替身层做了等价实证，但 `bwrap` 二进制本身未验 |
| 二 | `a.md` 与 `A.MD` 是否同一个键、两个成员会不会各拿一把锁 | **模拟 PASS** | 模拟 Windows 语义下同键、同一把锁；Linux 原生下是两个键（也是两个文件），对照成立 |
| 二 | Windows 真机 | **BLOCKED** | 无 Windows/macOS；realpath 的 Win32 行为、junction/UNC/8.3、按目录大小写敏感都未验 |
| 遗留 | 这条遗留风险能否关闭 | **不能整条关闭** | 可把「折叠逻辑」降级为「待 Windows CI 一条判据」；`--os-write-deny` 的 bash 路径是部署条件；`bash` 绕过租约是设计接受项，不该由它关闭 |

---

# 一、`--os-write-deny` 到底是什么

## 1.1 可直接引用的准确说明

> `--os-write-deny` 是 `run` / `chat` / `host` 的**启动期布尔开关**（CLI flag，默认 `false`；配置文件不认这个键），只给 `bash` 子进程加一层 **OS 级文件写拒绝**：在 `--sandbox workspace-write` 下，Linux 用 `bwrap`（`--ro-bind / /` + 工作区 `--bind` 可写 + `--tmpfs /tmp`）、macOS 用 `sandbox-exec` Seatbelt 把命令包起来，只允许写工作区根、系统临时目录与 `/dev/null`；`danger-full-access` 绕过该层，`read-only` 在派发前就拒绝 `bash`；`write` / `edit` 的路径判定、写前必读与 CAS 完全不受它影响。开启时在创建会话日志之前先跑一次功能探针，失败（Windows、未装 bwrap 的 Linux、探针不过）以退出码 2 结束且不建日志；运行期在启动子进程之前报不可用则塌成 `tool/result(outcome: DENIED_BY_FENCE)` + `error/fence(code: SANDBOX_UNAVAILABLE)`，绝不回退到未受限执行；命令已启动后某次写被 OS 拒绝不是围栏终止，结果是 `OK` 的 `tool/result`，非零退出码与 stderr 在内容里。它与写作用域租约**没有耦合**：租约是进程内「谁在写」的协调（只覆盖带 `target_path()` 的 `write` / `edit`；`bash` 的 `target_path()` 是 `None`，不取租），OS 写拒绝只管「能不能写」；二者都不改变对方，`--os-write-deny` 因此**不能**堵住「bash 绕过租约」的缺口。

出处（均为基线 `00d7ae4` 原文，快照链接指到本报告证据目录里的同一份文件）：

- [ADR-0056:7](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/docs/adr/0056-os-write-deny-bash-only-platform-gradient.md#L7)：
  > `--os-write-deny` 只包装 `bash` 子进程（`write` / `edit` 仍走路径判定），默认关，`workspace-write` 生效、`danger-full-access` 绕过；macOS 用已弃用但仍随系统提供的 `sandbox-exec` Seatbelt，Linux 要求部署安装 `bwrap` 才能开启，Windows 明确不可用。启动期探针失败退出 2 且不建日志，运行期包装在启动子进程之前报不可用塌成 `DENIED_BY_FENCE` + `SANDBOX_UNAVAILABLE`，绝不静默回退到未受限执行。
- [cli/main.py:230-237](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/cli/main.py#L230-L237)：
  ```
      parser.add_argument(
          "--os-write-deny",
          action="store_true",
          help=(
              "给 bash 子进程加一层 OS 文件写拒绝：只允许写工作区、系统临时目录与 /dev/null。"
              "默认关；开启时启动期探针不通过就退出 2（Windows 与未装 bwrap 的 Linux 不可用）。"
          ),
      )
  ```
- [fences/spec.md:136](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/openspec/specs/fences/spec.md#L136)：
  > 当显式开启 `--os-write-deny` 时，系统 SHALL 在既有围栏之外再加一层**只作用于 `bash` 子进程**的 OS 文件写拒绝：`workspace-write` 下的命令只被允许写工作区根、系统临时目录（`tempfile.gettempdir()` 解析后的真实路径；macOS 通常是 `/private/var/folders/.../T`，`/tmp` 另按 realpath 加入）与 `/dev/null`；`danger-full-access` MUST 绕过该层（与档位轴一致）；`read-only` 仍在派发前拒绝 `bash`，不进入该层。该层 MUST NOT 改变 `write` / `edit` 的路径判定、写前必读与 CAS，也 MUST NOT 承诺网络、进程可见性或读取限制。

## 1.2 形状：字段、默认值、生效点

| 项 | 位置（基线） | 原文/取值 |
|---|---|---|
| CLI flag | [cli/main.py:231-235](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/cli/main.py#L231-L235) | `--os-write-deny` / `action="store_true"` / 默认关 |
| 装配请求字段 | [session/assembly.py:94-95](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/session/assembly.py#L94-L95) | `os_write_deny: bool = False`，注释「CLI 的 `--os-write-deny`，默认关」 |
| 会话设置 | [loop/settings.py:111-112](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/loop/settings.py#L111-L112) | `os_write_deny: bool = False` |
| 内置默认 | [config/layering.py:49](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/config/layering.py#L49) | `"os_write_deny": False` |
| 配置文件能否打开 | [config/load.py:13-46](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/config/load.py#L13-L46) | `SETTINGS_FIELDS` 里**没有** `os_write_deny` → 写进配置文件会被 `CONFIG_UNKNOWN_KEY` 拒掉；只能由启动 flag 打开 |
| 派发上下文 | [tools/fences.py:75-76](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/fences.py#L75-L76) | 「`bash` 在执行层读它，围栏判定不读」 |
| `bash` 传导 | [tools/bash_tools.py:88-94](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/bash_tools.py#L88-L94) | `os_write_deny=context.os_write_deny` 传给 `CommandRunner.run` |
| 执行层唯一分支 | [tools/command_runner.py:82-101](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/command_runner.py#L82-L101) | `if os_write_deny and sandbox == "workspace-write":` 才走 `provider.confine(...)` + `create_subprocess_exec`；否则仍走 `create_subprocess_shell` |
| 平台后端选择 | [tools/write_deny.py:171-178](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/write_deny.py#L171-L178) | `darwin` → Seatbelt；`linux*` → bwrap；其余 → `UnavailableWriteDeny`（fail closed） |
| 日志字段 | [loop/turn_loop.py:1200-1201](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/loop/turn_loop.py#L1200-L1201) | `session/start.os_write_deny` 记「开关请求值」，不代表每次调用都真套了层 |
| host 额外门槛 | [cli/host.py:1533-1546](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/cli/host.py#L1533-L1546) | 非 loopback 或给了 `--trusted-host` 时**强制**开启；同条件禁止 `--allow-danger-full-access` |

## 1.3 生效范围（机制）

- **只包 `bash` 子进程。** `write` / `edit` 不进这一层；它们仍走围栏的路径判定、写前必读与 CAS（[fences/spec.md:136](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/openspec/specs/fences/spec.md#L136)）。
- **只在 `workspace-write` 档位生效。** `danger-full-access` 绕过；`read-only` 在派发前就以 `SANDBOX_DENIES_WRITE` 拒绝 `bash`，不进这一层。
- **可写集合**：工作区根、系统临时目录与 `/dev/null`。产品代码实际下发的形态（探针 §2/§3 原始输出）：
  - Linux：`bwrap --ro-bind / / --dev /dev --proc /proc --unshare-pid --die-with-parent --tmpfs /tmp --setenv TMPDIR /tmp --bind <workspace> <workspace> -- /bin/sh -c <command>`（[write_deny.py:113-159](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/write_deny.py#L113-L159)）
  - macOS：`(deny file-write*)` 后 `(allow file-write* (subpath "<workspace>") (subpath "<temp>") (subpath "/tmp") (literal "/dev/null"))`（[write_deny.py:48-70](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/write_deny.py#L48-L70)）
- **不承诺**：网络、进程可见性、读取限制（spec 同句）。
- **Windows**：`UnavailableWriteDeny` 探针与包装都 fail closed（[write_deny.py:161-169](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/write_deny.py#L161-L169)）。

## 1.4 拒绝时返回什么

| 时机 | 返回 | 出处 |
|---|---|---|
| 启动期探针失败（含 Windows、未装 bwrap 的 Linux） | 进程**退出码 2**，stderr 含 `SANDBOX_UNAVAILABLE`，**不建日志** | [assembly.py:483-493](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/session/assembly.py#L483-L493)、[assembly.py:63](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/session/assembly.py#L63)（`EXIT_INVALID_ARGUMENT = 2`） |
| 运行期、启动子进程**之前**报不可用 | 该次调用 `tool/result(outcome=DENIED_BY_FENCE)` + `error/fence(code=SANDBOX_UNAVAILABLE)`，命令无副作用 | [dispatch.py:251-262](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/dispatch.py#L251-L262) |
| 命令已启动、其中某次写被 OS 拒绝 | 结果仍是 **`OK` 的 `tool/result`**，内容里是非零退出码 + stderr；没有 `error/fence`，回合继续 | [bash_tools.py:100-103](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/bash_tools.py#L100-L103)、[fences/spec.md:168-171](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/openspec/specs/fences/spec.md#L168-L171) |

## 1.5 与 `write` / `edit` 租约的关系（原文）

- [dispatch.py:191-204](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/dispatch.py#L191-L204)：
  > `# 写作用域租约（BL-01）：围栏与 approval 都通过之后、执行之前取租；没有会话即不取租。`
  > `if mutates and raw_target is not None and leases is not None and context.session is not None:`
- [write-scope-lease/spec.md:100](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/openspec/changes/team-write-scope-lease/specs/write-scope-lease/spec.md#L100)：
  > 租约 MUST NOT 覆盖 `bash`（`target_path()` 为 `None`）、记忆存储工具与跨调用的读后写窗口
- [write-scope-lease/spec.md:107-110](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/openspec/changes/team-write-scope-lease/specs/write-scope-lease/spec.md#L107-L110)（Scenario「bash 不取租」）：
  > **THEN** `bash` 的调用不因租约而等待或失败；两者之间没有租约判定（已知缺口，不在此处承诺互斥）
- [team-write-scope-lease/design.md:116](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/openspec/changes/team-write-scope-lease/design.md#L116)：
  > `bash` 与 `write` 混写同一文件时仍可能丢失更新；`--os-write-deny` 只管「能不能写」，不管「谁在写」。这是本 change 明确接受的缺口。
- [team-write-scope-lease/design.md:101](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/openspec/changes/team-write-scope-lease/design.md#L101)：`bash` 的 `target_path()` 返回 `None`，跳过租约。

结论：两者是**正交**的两层。租约不是权限（ADR-0076 明确「不授予或收回写权限」），OS 写拒绝也不认识租约；`dispatch` 里两个字段各自独立读取（[fences.py:75-76](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/fences.py#L75-L76)）。

---

# 二、造场验证：bash 能否写「正被租约持有」的文件

## 2.1 环境限制（先说清能测到哪一层）

```
sys.platform      = linux
shutil.which bwrap= None
probe             = FAIL SandboxUnavailable: 找不到 bwrap：Linux 上的 OS 写拒绝需要部署安装 bubblewrap
```

- 本机没有 `bwrap`；`apt-get install bubblewrap` 因镜像无网络失败（`Could not connect to mirrors.volces.com`）；也没有 `cc/gcc/clang/make/meson`，无法自行编译。
- 因此**真 `bwrap` 后端未实测**。作为替代，我写了一个只实现产品所用 argv 子集的替身 `minibwrap.sh`（`--ro-bind / /` → 顶层目录逐个 `remount,ro`；`--tmpfs /tmp`；`--bind ws ws` → 工作区 rw 盖回），用它执行产品代码生成的 argv。替身先做了自检（工作区内可写、工作区外 `Read-only file system`、`/dev/null` 可写），见 [minibwrap-selftest.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/minibwrap-selftest.log)。
- 替身不是 `bwrap`：`/` 自身没有整体 ro、`/dev` 保持 rw、含嵌套挂载的顶层（如 `/home`）可能 ro 失败、无网络隔离。它能证明的是**同一 argv 的挂载拓扑**，不是 `bwrap` 二进制本身。

## 2.2 实测 A：真后端缺席时，CLI 直接 fail closed（真实退出码）

命令与原始输出（[cli-deny.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/cli-deny.log)）：

```
$ minihns run --os-write-deny --provider mock --fixture ... -p 你好 --workspace /tmp/qa-cli/ws --session-dir /tmp/qa-cli/sessions2 --yes
SANDBOX_UNAVAILABLE: 找不到 bwrap：Linux 上的 OS 写拒绝需要部署安装 bubblewrap
exit=2
--- 会话目录内容
total 8
drwxr-xr-x 2 trae trae 4096 12月 22 09:28 .
drwxr-xr-x 4 trae trae 4096 12月 22 09:28 ..
```

对照组（不带开关）`exit=0`，并生成会话日志（[cli-control.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/cli-control.log)）。→ 与规格 [fences/spec.md:192-199](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/openspec/specs/fences/spec.md#L192-L199) 一致。

## 2.3 实测 B：`os_write_deny=True` 但没有后端 → `DENIED_BY_FENCE` + `SANDBOX_UNAVAILABLE`，无副作用

```
===== 4. 真后端缺席时派发 bash（os_write_deny=True，不注入后端） =====
outcome     = DENIED_BY_FENCE
fence_code  = SANDBOX_UNAVAILABLE
content     = 没有可用的受限命令执行器：没有装配 OS 写拒绝后端
a.md        = 原始内容
leases      = []
```

方向是安全的（fail closed），但它证明的是「后端缺席」，不是「OS 层拒绝了租约文件」。

## 2.4 实测 C：持有者真持租 + 另一会话 `bash` 写同一文件（执行层用 fake 后端记录 argv）

```
===== 5. 持有者会话真持租 + 另一会话 bash 写同一文件（fake 后端执行） =====
持有者租约键 = ['/tmp/bl-writedeny-fziebkhn/ws/a.md']
a.md(持有者执行前存在?) = True
confine 入参 = [('/tmp/bl-writedeny-fziebkhn/ws', 'echo BASH > a.md')]
a.md(bash 返回瞬间) = BASH
bash outcome = OK
bash content = 退出码 0
write outcome= OK
a.md(最终)   = 持有者
租约表(终)   = []
```

判读：
- 持有者 `write` 在飞（执行段停 1 s）时，租约键在表里；
- `bash` 不查表、不等待、不改表：`dispatch` 里 `raw_target` 对 `bash` 是 `None`，租约分支根本没进；
- `bash` 写进去之后，持有者随后的 `write` 覆盖了它（最终 `持有者`）→ 丢更新；
- 本条只证明了**租约/派发层**，执行层是 fake（未受限）。

## 2.5 实测 D：替身 OS 层（同一 argv 挂载拓扑）下写「正被租约持有」的文件

```
===== 6. 替身 OS 层（minibwrap = 同一 argv 的挂载拓扑）下，bash 写被租约持有的文件 =====
持有者租约键 = ['/tmp/bl-writedeny-fziebkhn/ws/a.md']
shim bash outcome = OK
shim bash content = 退出码 2
/bin/sh: 1: cannot create /workspace/blw-outside-28079.txt: Read-only file system
a.md(shim 返回瞬间) = SHIM
工作区外文件存在? = False
write outcome = OK
a.md(最终) = 持有者2
```

判读：
- OS 层**确实生效**：同一条命令写工作区外（`/workspace/...`）被内核拒绝（`Read-only file system`，文件不存在，退出码 2）；
- 但写**工作区内、正被租约持有**的 `a.md` 成功（`SHIM`），随后持有者覆盖（`持有者2`）→ **OS 层不区分「这个文件有没有被租约持有」**；
- 原因在形状里：`--bind <workspace> <workspace>` 与 Seatbelt 的 `(allow file-write* (subpath "<workspace>"))` 都是**目录粒度**，租约是**文件粒度**，OS 层拿不到租约表（表是进程内状态，且 ADR-0076 明确不做 OS 级强制）。

## 2.6 第一部分的结论

- 机制说明：**PASS**（引用与实测一致）。
- 「`--os-write-deny` 是否堵住 bash 绕过租约」：**否**。工作区内文件一律可写；这不是实现漏了，而是 [ADR-0076](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/docs/adr/0076-write-scope-lease-in-process.md)、[design.md:116](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/openspec/changes/team-write-scope-lease/design.md#L116)、UAT F3 明写的接受项。
- 真 `bwrap` 后端：**BLOCKED**（环境无 bwrap / 无网络 / 无编译器）；替身层已覆盖挂载拓扑语义。

---

# 三、Windows `normcase` 折叠

## 3.1 原文（基线）

[path_key](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/fences.py#L147-L162)：

```python
def path_key(workspace: Path, raw_path: str) -> str:
    """入参路径 → 判定用的键。

    相对工作区根解析；`os.path.realpath` 解析 junction 与符号链接；Windows 上 `normcase` 折叠
    大小写，POSIX 上把**已存在的前缀**规范成磁盘上的写法——按这份文件系统自己的行为折叠，
    不按操作系统名字猜：同一个文件换一种写法不能绕过写前必读与 CAS。
    """
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = workspace / candidate
    resolved = os.path.realpath(candidate)
    if os.name == "nt":
        resolved = os.path.normcase(resolved)  # pragma: no cover - Windows 专属
    else:
        resolved = str(_folded_existing_prefix(Path(resolved)))
    return resolved
```

租约键就是它（[write-scope-lease/spec.md:24](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/openspec/changes/team-write-scope-lease/specs/write-scope-lease/spec.md#L24)：`键 MUST 是 path_key(workspace, raw_path) 的结果`）。

## 3.2 为什么 Linux 上等于没测（实测）

```
os.name                  = posix
os.path.normcase('a.md') = 'a.md'
os.path.normcase('A.MD') = 'A.MD'
```

- `os.name == "nt"` 分支在 Linux 上永远不成立；行 159 还带 `# pragma: no cover - Windows 专属`。
- 关掉 pragma 排除后，定向跑 seam ② 的两份测试文件，行 159 仍是 Missing：

```
$ coverage run --rcfile=<禁止 pragma 排除的配置> -m pytest -q tests/test_fences.py tests/test_write_scope_lease.py
28 passed, 1 skipped in 7.67s

Name                               Stmts   Miss  Cover   Missing
----------------------------------------------------------------
src/mini_harness/tools/fences.py     188     52    72%   19-21, 57, 159, 191-192, ...
```

- 现有判据在 Linux 上断言的恰是**相反**的一侧（[test_fences.py:25-36](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/tests/test_fences.py#L25-L36)：大小写敏感 FS 上 `upper != lower`）；唯一的 CLI 黑盒与 Seatbelt 判据在 Linux 上 skip。写拒绝测试本轮 `15 passed, 5 skipped`，跳过原因含「需要 Linux 上的 bwrap」（[pytest-write-deny.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/pytest-write-deny.log)）。

## 3.3 模拟方法

只在探针进程内替换 `fences.os` 的视图（产品代码与测试都不改）：

- **全真 ntpath 键**：`fences.os.name = "nt"`，`fences.os.path.normcase = ntpath.normcase`，`realpath` 用本机 `posixpath.realpath`（本机没有 Win32 API）。用于证明「同一字符串键」与「同一把锁」。
- **派发层可跑版**：`normcase` 只做小写化、不把 `/` 换成 `\`（本机 `Path()` 只认 POSIX 分隔符，围栏边界判定要在同一种表示上跑）。差异只是字符串表示，不是折叠语义。

## 3.4 结果

```
===== 1. Linux 原生：只存在 a.md，a.md 与 A.MD 是两个键（A.MD 还不存在） =====
path_key(a.md) = /tmp/bl-normcase-79igt4s1/ws/a.md
path_key(A.MD) = /tmp/bl-normcase-79igt4s1/ws/A.MD
相等?          = False

===== 2. 模拟 Windows 语义（fences.os.name='nt'，normcase=ntpath.normcase） =====
path_key(a.md) = \tmp\bl-normcase-79igt4s1\ws\a.md
path_key(A.MD) = \tmp\bl-normcase-79igt4s1\ws\a.md
相等?          = True

===== 3. 租约表：同一把锁（模拟 Windows 语义，全真 ntpath 键） =====
第一个 acquire = None
第二个 acquire = LeaseConflict(holder='s-first', tool='write', waited=0.05)
两个成员各拿一把锁? = False

===== 4. 派发层：模拟 Windows 语义下 a.md 与 A.MD 互斥（分隔符保持 POSIX） =====
模拟 Windows 语义: (first, second) = ('OK', 'DENIED_BY_FENCE')

===== 5. 对照组：Linux 原生下同样是这两个写法 =====
Linux 原生        : (first, second) = ('OK', 'OK')
```

（完整输出：[probe-normcase.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/probe-normcase.log)；探针：[probe_normcase.py](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/probes/probe_normcase.py)）

判读：
- 折叠分支被真正执行了：`a.md` 与 `A.MD` 映射到**同一个字符串键**；
- 租约表以该键为唯一键：第二个成员拿到 `LeaseConflict`，**不会各拿一把锁**；
- 派发层串起来也是互斥（一成一拒），Linux 原生对照是两次都放行（它们本来就是两个文件）。

## 3.5 模拟能证明什么 / 真机还缺什么

| 模拟**能**证明 | 依据 |
|---|---|
| `os.name == "nt"` 分支确实执行 `os.path.normcase`，且用**真实 `ntpath.normcase`** 后两个写法得到同一字符串键 | §3.4 第 2 段 |
| 租约表以这个键为唯一键，同一折叠键下第二个成员得到 `LeaseConflict`，不会各拿一把锁 | §3.4 第 3 段 |
| 派发层（围栏 → 租约 → 执行）串起来同样互斥 | §3.4 第 4 段 |
| 该分支在 Linux 原生测试里确实零覆盖 | §3.2 coverage `159` Missing |

| 真机**还缺**（模拟不能证明） | 为什么 |
|---|---|
| 真实 Windows 解释器上 `os.name == "nt"` 成立 | 模拟是替换视图；虽然确定性高，但没有在真 Windows 上跑过 |
| Win32 `os.path.realpath` 的行为：junction/符号链接解析、`\\?\` 前缀、UNC、驱动器大小写、8.3 短名 | 模拟用了 `posixpath.realpath`，这些全都没有 |
| `normcase` 是否仍是「折叠的执行者」 | 既有变异记录（[m2 变异文档:56](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/docs/verification/m2-file-tools-and-fences-mutation.md#L56)）显示真 Windows 上 `realpath` 已把**存在**路径折成磁盘写法，删 `normcase` 曾是语义等价的 dud mutant；它真正兜的是「不存在的路径」。这条只有真机能判 |
| 两成员并发写不同写法的**端到端**结果（真文件、真落盘、真租约） | 模拟里 stub 不落盘；且 Linux 上 `a.md`/`A.MD` 本来就是两个文件，无法端到端复现「同一个文件」 |
| 按目录大小写敏感（WSL 目录 / NTFS 大小写敏感标志）、网络盘 | 模拟一律按小写折叠，可能过度合并；真机才能测 |
| macOS APFS（POSIX 分支、大小写不敏感）走折叠侧 | 本机 Linux 只覆盖了「大小写敏感 FS 不折叠」一侧 |

## 3.6 第二部分的结论

模拟层面 **PASS**（同键、同一把锁、派发互斥），真机 **BLOCKED**（无 Windows/macOS）。这条分支的逻辑本身没有被证伪；被证实的只是「逻辑在模拟语义下成立」，不是「Windows 上成立」。

---

# 四、这条遗留风险是否已经可以关闭

「遗留风险」指 UAT 明确列出的那条（[team-write-scope-lease-uat.md:186](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/docs/verification/team-write-scope-lease-uat.md#L186)）：

> 4. **Windows / macOS 平台**：本机仅 Linux；`path_key` 在 Windows 的 `normcase` 折叠（`# pragma: no cover`）与 `--os-write-deny` 的 bash 路径未验。

建议**拆成三条分别判定**，不要整条关闭：

| 子项 | 现状（本轮证据） | 能否关闭 | 关闭条件 |
|---|---|---|---|
| ① Windows `normcase` 折叠 | 模拟 PASS；Linux 原生两键对照成立；分支零覆盖已量化 | **可降级，暂不关闭** | 在 Windows CI 加一条判据：文件存在时 `path_key(ws,"a.md") == path_key(ws,"A.MD")`，并让两个成员同表下写这两种写法断言「一次 OK、一次 DENIED_BY_FENCE」。跑绿即可关闭 |
| ② `--os-write-deny` 的 bash 路径（真后端） | 本机无 bwrap，CLI 退出 2 已实测；替身层证明挂载拓扑；真 bwrap/Seatbelt 未验 | **暂不关闭** | 一台装了 bubblewrap 的 Linux（或 macOS）跑一次真实 CLI：工作区内写成功、工作区外写非零退出且文件不存在（对应 [test_write_deny.py:382-409](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/tests/test_write_deny.py#L382-L409) 现有的 skip 判据） |
| ③ `bash` 绕过租约 | 已实测：未被 OS 层堵住；丢更新可复现 | **不是「待关闭风险」，是已接受缺口** | 若要关闭，必须另开 change 改判据/机制（bash 写路径枚举或 lease-aware OS 层），属 L3 决策；不能靠「打开 `--os-write-deny`」结案 |

一句话：**`--os-write-deny` 不是这个缺口的解**，把它当解会得到错误的安全感；`normcase` 折叠则已经可以被一条 Windows CI 判据收口。

---

# 五、本轮新发现（不阻断本任务，未修）

## F-A（低，文档）：租约 ADR 编号引用错了

基线两处注释把租约 ADR 写成 `ADR-0068`，但 [ADR-0068](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/docs/adr/0068-desktop-distribution-is-electron-shell.md) 是「桌面分发走 Electron 壳」，租约是 [ADR-0076](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/docs/adr/0076-write-scope-lease-in-process.md)：

- [delegation.py:54](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/session/delegation.py#L54)：`（ADR-0068）`
- [dispatch.py:206](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/dispatch.py#L206)：`（ADR-0068）`

建议随下一个碰这两行的 change 改成 `ADR-0076`；不影响行为。

## F-B（中，行为/规格冲突）：大小写敏感 FS 上两个大小写变体文件共存时，路径键塌成一个，写前必读可被绕过

场景：Linux（大小写敏感）同一目录里同时存在 `a.md` 与 `A.MD` 两个**不同的真文件**。实测（[probe-fold-edge.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/probe-fold-edge.log)）：

```
目录项          = ['A.MD', 'a.md']
path_key(a.md) = /tmp/bl-fold-edge-hkj5n5tn/A.MD
path_key(A.MD) = /tmp/bl-fold-edge-hkj5n5tn/A.MD
两个键相等?     = True
只读过 A.MD 后写 a.md → outcome = OK
a.md 内容 = 被未读覆盖
A.MD 内容 = upper
```

- 原因：`_folded_existing_prefix` 用 `{p.name.casefold(): p.name for p in iterdir()}` 建映射（[fences.py:168-202](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/fences.py#L168-L202)），两个变体 casefold 相同，后者覆盖前者；只要请求的写法 `exists()` 成立就会折。
- 后果 1：读 `A.MD` 之后写从未读过的 `a.md`，结果 `OK`（写前必读被满足在错的键上）。`read` 落盘的 prior 用的也是同一个 `path_key`（[fences.py:352](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/src/mini_harness/tools/fences.py#L352)），所以这不是探针手工构造的巧合。
- 后果 2：两个不同文件共用一把租约锁（假冲突）。
- 与规格冲突：[file-tools/spec.md:76](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/openspec/specs/file-tools/spec.md#L76) 写的是「大小写敏感的文件系统上它们是两个键」。
- 现有判据只有单文件场景（[test_fences.py:25-36](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4/tests/test_fences.py#L25-L36)），覆盖不到「两个变体共存」。
- 建议：单开一个 change（先补能复现的判据，再决定是「多候选时不折」还是「按 `exists()` 精确命中优先」）；不要在本次补验里改产品代码。

---

# 六、复现清单

基线源码快照（`git archive 00d7ae4`，报告所有 `文件:行` 引用都指向这里）：
[baseline-00d7ae4](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/baseline-00d7ae4)

探针与替身（只读，不 patch 产品代码）：

- [probe_write_deny.py](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/probes/probe_write_deny.py) — 第一部分的 6 段实测
- [probe_normcase.py](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/probes/probe_normcase.py) — 第二部分的模拟与对照
- [probe_fold_edge.py](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/probes/probe_fold_edge.py) — F-B 复现
- [minibwrap.sh](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/probes/minibwrap.sh) — bwrap 语义替身（明确标注差异）

运行方式（基线导出目录）：

```bash
mkdir -p /tmp/exp00d7 && git -C <repo> archive 00d7ae4 | tar -x -C /tmp/exp00d7
cd /tmp/exp00d7 && UV_FROZEN=1 uv run --frozen python <probe>.py
```

关键命令与退出码：

```
minihns run --os-write-deny ...                     → exit=2，stderr SANDBOX_UNAVAILABLE，无日志
minihns run ...（不带开关）                          → exit=0，生成日志
pytest tests/test_write_deny.py tests/test_cli_os_write_deny.py -rs
                                                    → 15 passed, 5 skipped（含 bwrap/Seatbelt skip）
coverage … tests/test_fences.py tests/test_write_scope_lease.py
                                                    → 28 passed, 1 skipped；fences.py:159 Missing
```

原始输出：

- [probe-write-deny.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/probe-write-deny.log)
- [probe-normcase.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/probe-normcase.log)
- [probe-fold-edge.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/probe-fold-edge.log)
- [minibwrap-selftest.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/minibwrap-selftest.log)
- [cli-deny.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/cli-deny.log) / [cli-control.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/cli-control.log)
- [pytest-write-deny.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/pytest-write-deny.log)
- [coverage-run.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/coverage-run.log) / [coverage-report.log](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/raw/coverage-report.log)

校验和：[SHA256SUMS](file:///workspace/mini-harness-jusyc0k2/.qa-evidence/bl-final-verify-20261222/SHA256SUMS)

---

## 附：证据边界声明

1. 替身 `minibwrap.sh` 不是 `bwrap`；它的作用是证明「产品生成的那条 argv 的挂载拓扑下，工作区内文件可写、工作区外不可写」。真 `bwrap` 与 Seatbelt 二进制的行为仍属未验。
2. 第一部分「bash 写租约文件」的实测依赖执行段停住 1–2 s（与 UAT F1 同样的注入手段）；自然并发下真模型极难撞出重叠，这是手段限制，不是机制差异。
3. 第二部分所有 Windows 结论都加「模拟」前缀；真机缺项见 §3.5，不得据本报告宣称 Windows 已验。
