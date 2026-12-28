# 沙箱三端：机制、术语与 mini-harness 的决策

**定位**：讲清 Linux / macOS / Windows 三端「沙箱」各自怎么工作、术语从哪来、本仓为什么这样选。它是机制说明，不是规格（规格在 `openspec/specs/bash-tool/`，取舍在 ADR-0056 / ADR-0069 / ADR-0070 / ADR-0071）。

**证据基线**：`main@dd45448`（本地工作区）、`trial/agent-rd@4ecb2f8`（含 S2–S5）、`exp/agent-team@93500bf`、`exp/agent-team-0.1.5@3da2602`，均按提交读源码与仓库文档。非代码的平台内部行为标 **inferred**（凭公开资料与通用知识，未逐条回官方文档）；未经 Windows 实测的推断在文中点明。

**图索引**：图 1 Linux：一个磁盘、两套视图（§2.1）· 图 2 macOS：每次系统调用过一次策略（§2.2）· 图 3 Windows：启动器七步（§2.3）· 图 4 一次 Windows 访问检查（§4.2）· 图 5 执行层的分流（§3.2）· 图 6 沙箱公式的四个因子（§4.1）。

**一句话**：Linux 和 macOS 是「给进程换一个世界」，进程退出世界就没了；Windows 是「给进程换一张工牌，再改几扇门的权限」，改了就留在磁盘上。所以同一个开关在 Windows 上只能叫**写拒绝**，不能叫沙箱。

---

## 🧭 0. 先建直觉：同一个目标，三种做法

目标只有一句：**让 `bash` 能写工作区，写不了工作区以外**。三端用了三种完全不同的路数：

| 端 | 一句比喻 | 动的是什么 | 进程退出后 |
|---|---|---|---|
| Linux `bwrap` | 给进程戴一副 VR 眼镜：它看到的是一个「只有工作区可写」的房间，真实房间没动 | 进程的**视图**（挂载表） | 什么都不留 |
| macOS Seatbelt | 进程身后站一个保安，每次伸手都按一张清单放行或拦下，房间没动 | 进程的**行为**（系统调用） | 什么都不留 |
| Windows AppContainer + ACL | 给工人换一张权限更少的工牌，再把工作区那扇门改成「新工牌可进」 | **真实的权限**（身份、门禁记录、门禁级别） | 工牌登记与门禁改动都留下 |

**一句话记住**：前两端改的是「进程能看到什么、能做什么」，第三端改的是「磁盘上的权限是什么」。

---

## 📖 1. 背景术语

每个术语先给一句大白话，再给定义。

### 1.1 身份与权限（Windows 为主，概念通用）

| 术语 | 大白话 | 定义 |
|---|---|---|
| **token**（访问令牌） | 进程随身携带的「工牌」 | 内核在每次访问检查时查阅的那份身份清单：主体是谁、属于哪些组、有哪些特权、处在什么完整性级别。进程每次调 `CreateProcess`，子进程默认继承一份父进程令牌的副本 |
| **SID**（安全标识符） | 工牌上的一个编号 | 形如 `S-1-5-21-…` 的可变长结构，唯一标识一个用户、组、域或计算机。令牌里装的就是一串 SID |
| **ACL** | 门上贴的「谁能进」清单 | 访问控制列表，是一组 **ACE**（访问控制项）的有序集合。每条 ACE 写明「某个 SID → 允许或拒绝 → 哪些权限」 |
| **DACL** | 「谁能进」那半张清单 | 自由访问控制列表：决定谁**允许**、谁**拒绝**访问。平时说 ACL 多半指它 |
| **SACL** | 「谁进来了要记账」那半张清单 | 系统访问控制列表：记录审计规则，也存放**完整性标签**（见下）。本仓用 `icacls /setintegritylevel` 写入的就是它 |
| **继承** | 子女随父母 | ACE 可标成可继承：`OI`（传给文件）、`CI`（传给子目录）。新建子对象自动从父目录继承 ACE；**已存在**的子对象要靠 `/T` 递归补一遍 |
| **完整性级别（IL）** | 工牌上的「密级」 | 主体和客体各有级别：Untrusted < Low < Medium < High < System。规则是**不得向上写**（Low 进程不能写 Medium 及以上的对象），读不受限。未标标签的对象按 Medium 算；提权的管理员是 High，普通用户进程是 Medium |
| **AppContainer** | 给单个进程专门做的一间「不可登录的客房」 | Windows 8 起的沙箱原语：系统为一个名字派生出一个**包 SID**，进程以它运行。它的访问判定要过两关（见 §4.2），且**恒为 Low IL**，默认没有网络、COM、注册表写权限 |
| **包 SID** | 客房门牌号 | 由 AppContainer 名字确定性派生的 SID（前缀 `S-1-15-2-…`）。它不对应任何可登录账户，只标识这一个容器身份 |
| **capability SID** | 客房额外购买的「服务券」 | 前缀 `S-1-15-3-…` 的 SID，声明容器额外获准的能力，例如 `internetClient`（出站联网）。不给券就没有对应能力 |

**一句话记住**：token 回答「以谁的身份跑」，ACL 回答「这个身份能碰什么」，IL 回答「即使 ACL 放行，级别够不够」。三者各管一段。

### 1.2 DAC 与 MAC

| | **DAC**（自主访问控制） | **MAC**（强制访问控制） |
|---|---|---|
| 大白话 | 房东自己定谁能进门 | 物业统一规定，房东改不了 |
| 策略由谁写 | 客体的属主或被授权者（`WRITE_DAC`） | 系统管理员，按进程与客体的**标签** |
| 判定依据 | 令牌里的 SID ↔ 对象的 DACL | 进程标签 ↔ 策略规则，对象 DACL 之外另判一道 |
| 同一个用户能不能拦自己 | **不能可靠地拦**：用户是属主，能改回去 | 能：策略按标签生效，不看 uid |
| 代表 | POSIX mode bits、Windows DACL | SELinux、AppArmor、macOS Seatbelt |

**一句话记住**：DAC 的约束由「被约束的人自己保管」，所以它拦得住别人、拦不住自己；MAC 的约束由系统保管，所以同一个 uid 也拦得住。这条区别是 §4.4 整段推理的起点。

### 1.3 Linux 侧

| 术语 | 大白话 | 定义 |
|---|---|---|
| **命名空间** | 把内核的某份资源「分频道」，每个频道里看到的都不同 | 内核给一组进程单独维护一份资源视图。常用四种：`user`（容器内的 uid 映射，里面的 root 在外面只是普通用户）、`mount`（独立的挂载表）、`pid`（只看得见自己的后代）、`net`（独立的网卡与协议栈） |
| **bind mount** | 把一个目录「投影」到另一个路径 | 把一个文件或目录挂到另一个挂载点，同一份数据出现两处。可加只读标志，即 `ro-bind` |
| **pivot_root** | 把「根」这个概念换掉 | 把一个目录设成新的 `/`，原根被挪到别处或卸载，进程再也找不到回去的路径。`chroot` 只是改变路径解析起点，进程持有旧根的句柄仍可逃出；`pivot_root` 把旧根从挂载树上摘掉 |
| **seccomp** | 系统调用层的过滤网 | 让内核按白名单或规则拒绝某些系统调用。它是独立的一层，可以叠在命名空间之上，本仓目前没用 |

**一句话记住**：命名空间不是「不许写」，而是「根本不给你看」。工作区外那个路径在进程的挂载表里不存在。

---

## 🐧 2. 三端机制对照

### 2.1 Linux：`bwrap`，用户命名空间 + 挂载点重排

**大白话**：`bwrap` 先给自己开几个命名空间，然后在新的挂载表里重新摆家具：整个 `/` 只读投影进来，再在工作区的位置叠一层可写投影。进程从 pivot 出来的新根启动。

```mermaid
flowchart TD
    H["minihns<br/>CommandRunner"] -->|"argv：bwrap … -- /bin/sh -c 命令"| B["bwrap"]
    B --> N["unshare：mount / pid / net<br/>无特权时再自建 user ns"]
    N --> M1["ro-bind / → /<br/>整棵树只读投影"]
    M1 --> M2["dev /proc 各自一份<br/>tmpfs 挂到 /tmp"]
    M2 --> M3["bind 工作区 → 工作区<br/>同一路径叠一层可写"]
    M3 --> M4["tmpfs 遮蔽敏感目录<br/>~/.ssh 等"]
    M4 --> P["pivot_root<br/>旧根从挂载树摘掉"]
    P --> S["/bin/sh -c 命令"]
    S --> W1["写 工作区/x"]
    S --> W2["写 ~/outside.txt"]
    W1 --> OK["命中可写绑定 → 成功"]
    W2 --> RO["落在只读投影上 → EROFS"]
```

**图 1**：`bwrap` 不改磁盘，只重排进程看到的挂载表。可写的那一层只有工作区与私有 `/tmp`。

本仓的 argv（`LinuxBwrapWriteDeny._flags()` 与 `confine()`）：

```text
bwrap --ro-bind / / --dev /dev --proc /proc --unshare-pid --die-with-parent
      --tmpfs /tmp --setenv TMPDIR /tmp [--unshare-net]      # --unshare-net 与下一行自 trial 起
      --bind <工作区> <工作区> [--tmpfs <敏感目录> …]
      -- /bin/sh -c <命令>
```

要点：

- **每条命令一份视图**：命名空间随 `bwrap` 进程建立，`--die-with-parent` 让它随父进程消失。没有「安装」「卸载」步骤，也就没有残留。
- **`/tmp` 是私有的 tmpfs**，不是系统真实的 `/tmp`。命令之间无法借 `/tmp` 传文件，这与 macOS（放行真实临时目录，见 §2.2）不同。
- **典型失败**：`bwrap` 不是 setuid 安装时，需要内核允许非特权进程建 user namespace。很多容器与 CI 环境把它关了（Debian 的 `kernel.unprivileged_userns_clone=0`、Docker 默认 seccomp 配置拦 `unshare`、部分 Ubuntu 的 AppArmor 限制）。此时 `probe()` 起不来，报 `SandboxUnavailable`。本仓的开发沙箱与 `main` 历史上的 Linux CI 都卡在这一条。

**一句话记住**：`bwrap` 的拒绝表现为「只读文件系统」或「路径不存在」，而不是「权限不足」。

### 2.2 macOS：`sandbox-exec` 是工具，Seatbelt 是机制

**大白话**：Seatbelt 是内核里常驻的 MAC 框架；`sandbox-exec` 只是一个命令行小工具，把一段策略文本交给它，然后启动目标程序。

```mermaid
sequenceDiagram
    participant R as minihns CommandRunner
    participant E as sandbox-exec<br/>命令行前端
    participant K as Seatbelt 内核策略
    participant C as /bin/sh -c 命令
    R->>E: sandbox-exec -p "SBPL profile" /bin/sh -c 命令
    E->>K: sandbox_init(编译后的 profile)
    K-->>E: 已装入本进程
    E->>C: exec，策略随进程继承
    C->>K: open(工作区里的文件, O_WRONLY)
    K-->>C: 放行（命中 allow file-write* subpath）
    C->>K: open(家目录下的 outside.txt, O_WRONLY)
    K-->>C: 拒绝（命中 deny file-write*）
    C->>K: connect() 出站
    K-->>C: 拒绝（trial 起 deny network-outbound）
```

**图 2**：策略在进程启动时装入，之后每次系统调用都过一遍。文件系统没有任何改动。

- **策略语言是 SBPL**，Scheme 风格的括号表达式。本仓的 profile 如下（顺序有意义，**后写的规则覆盖先写的**）：

  ```scheme
  (version 1)
  (allow default)
  (deny file-write*)
  (allow file-write* (subpath "<工作区>") (subpath "<临时目录>") (literal "/dev/null"))
  (deny network-outbound)                      ; trial 起
  (deny file-read* (subpath "~/.ssh"))         ; trial 起，逐个敏感目录一条
  ```

- **工具与机制是两样东西**：`sandbox-exec` 可以被替换成任何调用 `sandbox_init` 的程序，Seatbelt 不依赖它。二者不是二选一。但 `sandbox-exec` 是目前唯一能手动挂一份 profile 的入口。
- **文档状态**：Apple 没有为它提供公开文档，也没有正式的弃用公告；社区普遍把它当作「能用但无稳定性承诺」。本仓的应对是每次启动用 `probe()` 真起一次进程，而不是「文件存在即认为可用」。
- **静默放行与静默拒绝**：SBPL 的语法错误会在启动时直接失败，这反而安全。危险的是语义写错：过滤器名拼错、漏了通配符（`file-write` 与 `file-write*`）或过滤条件不命中，Seatbelt 不报错，那条规则就不生效，结果等于**静默放行**；反过来，`allow` 与 `deny` 的先后写反会**静默拒绝**。

> ⚠️ 本仓的 `probe()` 用的是最小 profile `(deny file-write*)` 加一条 `true` 命令，只证明「`sandbox-exec` 能起进程」。真正带工作区路径的那份 profile 从未被探针验证过。按代码读，一份写错的实跑 profile 不会被启动期发现（inferred，风险项，见 §3.5）。

**一句话记住**：macOS 这条路上，安全完全取决于那份文本写得对不对，而系统不会替你检查。

### 2.3 Windows：AppContainer + `icacls` + Low IL（本仓实现）

**大白话**：先去登记处领一张「不可登录」的虚拟工牌（包 SID），再把工作区那扇门的清单改成「这张工牌可以修改」，再把门的密级降到 Low，最后用工牌起子进程。

```mermaid
sequenceDiagram
    participant R as minihns<br/>CommandRunner
    participant L as 启动器<br/>python -m write_deny_windows
    participant I as icacls.exe
    participant W as 内核 SRM<br/>访问检查
    participant C as cmd.exe /c 命令
    R->>L: --workspace 目录 -- 命令
    L->>L: ① CreateAppContainerProfile<br/>或复用已有的 Minihns.WriteDeny
    L->>I: ② icacls 目录（只读查询，看包 SID 在不在）
    I->>I: ③ /grant 包SID:(OI)(CI)(M) /T<br/>对工作区与容器临时目录各一遍
    I->>I: ④ /setintegritylevel (OI)(CI)L /T<br/>同上两个目录
    L->>L: ⑤ TMP / TEMP 指向 容器临时目录
    L->>W: ⑥ CreateProcessW(STARTUPINFOEX<br/>+ PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES)
    W->>C: ⑦ 以包 SID 令牌、Low IL 运行
    C->>W: 写工作区里的文件
    W-->>C: 三关都过 → 成功
    C->>W: 写用户目录下的 outside.txt
    W-->>C: 包 SID 那关不过 → 拒绝访问
```

**图 3**：前三步改的是磁盘上的真实权限，第 ⑥ 步才起进程。`confine()` 自己不碰任何 Windows API，它只返回启动器的 argv。

七步对应的代码落点（`write_deny_windows.py`）：

| 步骤 | 代码 | 做了什么 |
|---|---|---|
| ① | `_ensure_container_sid` | `CreateAppContainerProfile("Minihns.WriteDeny")`；已存在则改用 `DeriveAppContainerSidFromAppContainerName` 取回包 SID |
| ②–④ | `_apply_acl` | 先 `icacls <目录>` 查包 SID 是否已在列表里，不在才递归补 ACE 与完整性标签。这是为了避免每条命令都递归一遍大仓库 |
| ⑤ | `_run_confined` | `TMP` / `TEMP` 写成 `%LOCALAPPDATA%\Packages\Minihns.WriteDeny\AC\Temp`，该目录同样补 ACE、降 Low |
| ⑥ | `_create_appcontainer_process` | `InitializeProcThreadAttributeList` → `UpdateProcThreadAttribute(SECURITY_CAPABILITIES)` → `CreateProcessW`，`CapabilityCount = 0`。令牌由系统根据该属性派生，**不调用 `CreateRestrictedToken`** |
| ⑦ | 同上 | 命令行是 `"<COMSPEC>" /c <命令>`，工作目录为工作区，退出码原样透传；启动器自身失败返回 **125** |

与另外两端的关键差异：

| 性质 | Linux / macOS | Windows |
|---|---|---|
| 是否改真实权限 | 否 | **是**。工作区 DACL 多一条包 SID 的 ACE，SACL 多一个 Low 标签，两者都带继承 |
| 残留 | 无 | **有**。AppContainer profile 登记项、`Packages\Minihns.WriteDeny` 目录、工作区树上的 ACE 与标签，模块里没有任何清理代码 |
| 读隔离 | trial 起遮蔽 `~/.ssh` 等五个目录 | **没有**。访问检查的第一关仍按用户身份判，用户能读的它都能读（ADR-0071） |
| 联网 | trial 起默认拒绝，可由进程内 provider API 放行 | 默认断网（无 capability SID），**没有任何放行通道** |
| 临时目录 | Linux 私有 `/tmp`；macOS 真实临时目录 | 容器 profile 下的 `AC\Temp`，不是用户的 `%TEMP%` |
| shell | `/bin/sh -c` | `cmd.exe /c`（ADR-0009） |

**降 Low IL 是全局副作用**。标签贴在工作区上，对所有 Low IL 进程生效，不限于本仓起的那个子进程。ADR-0071 把它记为已知代价。一个需要点明的细节：多出写权限的是「与用户同身份、Low IL、不在 AppContainer 里」的进程；其它 AppContainer 进程（例如浏览器渲染进程）还要过自己那一关包 SID 检查，而工作区的 ACE 只授给了 `Minihns.WriteDeny` 这一个包 SID（inferred，未实测）。

**递归 `icacls` 有延迟**。首次对某个工作区执行时会递归整个目录树，大仓库会有可感延迟；之后靠 ② 的查询跳过。

**一句话记住**：Windows 这条路线把「约束」写进了磁盘，好处是内核确实执行，代价是它不会自己消失。

### 2.4 三端能力对照表

| 能力 | Linux `bwrap` | macOS Seatbelt | Windows AppContainer + ACL |
|---|---|---|---|
| 强制力的来源 | 挂载视图（客体不存在或只读） | 内核 MAC 策略 | 令牌 + DACL + 完整性标签 |
| 模型类别 | 可见性模型（命名空间） | MAC | DAC + 完整性级别 |
| 工作区内可写 | ✅ 可写绑定 | ✅ `allow file-write*` | ✅ 补 ACE 并降 Low |
| 工作区外写被拒 | ✅ 只读投影 | ✅ `deny file-write*` | ✅ 包 SID 无 ACE |
| 读隔离 | ✅ trial 起（tmpfs 遮蔽） | ✅ trial 起（`deny file-read*`） | ❌ 未做 |
| 出站网络 | ✅ 默认拒，可放行 | ✅ 默认拒，可放行 | ✅ 默认拒，**无放行通道** |
| 改真实文件系统权限 | 否 | 否 | **是** |
| 退出后残留 | 无 | 无 | **有** |
| 对同机其它进程的影响 | 无 | 无 | **有**（Low IL 标签） |
| 需要部署 | 需安装 `bwrap`，且内核允许 user namespace | 系统自带 | 系统自带，Windows 8 及以上 |
| 典型失败方式 | 起不来，报错清楚 | 探针失败报错清楚；profile 语义写错则静默 | 准备失败返回 125；ACE、标签留在磁盘 |
| 本仓分支 | `main` 起可用；S2/S3 仅 `trial` | `main` 起可用；S2/S3 仅 `trial` | 仅 `trial/agent-rd`、`trial/s4-windows-acl` |

---

## 🔧 3. 本仓实现与开关语义

### 3.1 两个概念：策略与执行器开关

| 概念 | 是什么 | 取值 | 归属 |
|---|---|---|---|
| `sandbox` 档位 | **策略**：模型本次会话被允许做什么 | `read-only` / `workspace-write` / `danger-full-access` | `SessionSettings.sandbox`，默认 `workspace-write` |
| `os_write_deny` | **执行器开关**：写拒绝由谁强制 | `False`（默认）/ `True` | CLI `--os-write-deny`，配置文件里不能写 |

`os_write_deny` **不是**「禁止一切写」。它只回答一个问题：**工作区之外不可写这一条规则，交给操作系统强制，还是只靠 harness 在进程内查路径**。

这个名字容易被读成前者。更准确的理解接近 `os_enforced_write_deny_outside_workspace`。代码与文档保留现名是为了不动 CLI 与日志契约（ADR-0069 / ADR-0070 的口径）。

### 3.2 执行层的分流

```mermaid
flowchart TD
    A["bash 工具调用"] --> B{"档位 = read-only？"}
    B -->|是| C["围栏拒绝 SANDBOX_DENIES_WRITE<br/>不进执行层"]
    B -->|否| D{"os_write_deny<br/>且档位 = workspace-write？"}
    D -->|否| E["create_subprocess_shell<br/>命令不受任何 OS 约束"]
    D -->|是| F{"已装配<br/>写拒绝后端？"}
    F -->|否| G["SandboxUnavailable"]
    F -->|是| H["provider.confine(命令, 工作区)"]
    H --> I["create_subprocess_exec(包装后的 argv)"]
    I --> J["macOS：sandbox-exec -p …<br/>Linux：bwrap …<br/>Windows：python -m 启动器"]
```

**图 5**：条件 `os_write_deny and sandbox == "workspace-write"` 是唯一的分流点（`command_runner.py`）。两个条件缺一，命令就落到不受约束的那条分支。

分流点在 `read-only` 之下不再自防。`runner.run(…, sandbox="read-only", os_write_deny=True)` 如果被直接调用，会走未包装的分支；挡住它的是上游围栏（`bash` 的 `mutates=True` 加 `read-only` 判定），不是执行层。

### 3.3 组合矩阵：策略 × 执行器开关

| 策略 \ `os_write_deny` | **`False`（默认）** | **`True`** |
|---|---|---|
| **`read-only`** | `bash` 在派发前一律拒绝，**含工作区内的写**；文件工具的写同样拒绝 | 行为相同。额外效果：启动期探针照常执行，后端不可用则退出 2 |
| **`workspace-write`** | **只有 harness 进程内自检**。文件工具（`write` / `edit`）由围栏查路径；`bash` 不受任何路径检查，`echo x > ~/outside.txt` 一句重定向即可写到工作区外 | **工作区内可写、工作区外由操作系统拦截**。临时目录可写；平台无后端或探针失败则退出 2 |
| **`danger-full-access`** | `bash` 不受约束；文件工具也不查工作区边界 | 分流点条件不成立，**等同左格**，整体绕过。启动期探针仍会执行 |

读这张表的三个要点：

1. **左中格是默认配置**。它防的是「模型不小心」，不防「命令有意」。围栏的模块注释也写明「只由 harness 自身判定，不做 OS 级强制」。
2. **右中格是 `--os-write-deny` 唯一产生约束效果的格子**。
3. **右上格与右下格不增加任何限制**，只多了一个「后端不可用就启动失败」的副作用。

### 3.4 为什么只包 `bash`

- **文件工具的路径是工具入参**，模型必须把路径写出来。harness 在派发前就能看见它，于是可以在进程内做工作区边界校验与写前必读 CAS。这层足够，而且成本低。
- **`bash` 的入参是一段命令文本**，不是路径。命令能启动任意程序，程序能写任意位置，shell 的重定向、子进程、`cd` 都发生在 harness 看不见的地方。进程内查路径在这里无从下手。

所以 `bash` 是唯一必须交给操作系统去拦的入口，`--os-write-deny` 只作用在它上面。这也意味着文件工具与 `bash` 的保障性质不同：前者是围栏，后者才是沙箱。

### 3.5 接口事实（以代码为准）

| 事实 | 代码位置 | 说明 |
|---|---|---|
| `confine(command, workspace)` 两个参数都必填 | `WriteDenyProvider` Protocol | 返回 `ConfinedCommand(argv)` |
| `probe()` 无参 | 同上 | 启动期调用，失败抛 `SandboxUnavailable` |
| `python=None` 只是测试注入缝 | `WindowsAppContainerWriteDeny.__init__` | 生产路径由 `write_deny_provider_for()` 无参构造，使用 `sys.executable` |
| 启动器 CLI：`--workspace` 必填，其后 `-- <命令>` | `parse_launcher_args` | `add_help=False`，没有 `--help` |
| 缺命令返回 **125** | `main` → `LAUNCH_FAILURE_EXIT` | 启动器准备阶段的任何失败也是 125 |
| 外层 `--os-write-deny` 默认 `False` | `cli/main.py`、`BUILTIN_DEFAULTS` | `store_true` |
| 配置文件写 `os_write_deny` 判 `CONFIG_UNKNOWN_KEY` | `config/load.py` 的 `SETTINGS_FIELDS` | 该表没有这个键，所以开关只能每次从命令行给 |
| `LOCALAPPDATA` | `container_temp_dir` | 缺省时退回 `tempfile.gettempdir()` |
| `SYSTEMROOT` → `WINDIR` → `C:\Windows` | `_system32` | 用来定位 `icacls.exe` |
| `COMSPEC` | `_create_appcontainer_process` | 缺省时用 `System32\cmd.exe` |
| `TMP` / `TEMP` | `_run_confined` | **写入**，不是读取：启动器把它们指到容器临时目录后传给子进程 |

两个需要知道的行为：

- **125 会被当成命令的退出码**。`CommandRunner` 把启动器的返回值直接记为 `exit_code`，所以启动器失败时模型看到的是 `退出码 125` 加一行 stderr 原因，与命令自己返回 125 无法区分。启动期探针失败（退出 2）与运行期启动失败（125）是两条不同的通道。
- **Windows 的 `probe()` 会留下东西**。它用一个临时目录真跑一遍启动器，于是会创建 AppContainer profile 登记项。这与 macOS / Linux 的探针不同，后两者只证明「包装器能起进程」。

### 3.6 与既有记录的差异

以下各条，本文按代码或仓库文档的实况写，与原始记录不一致处在对应章节已标注。

| 原始记录 | 实况 | 依据 |
|---|---|---|
| 18 条用例里 16 条是「字符串层断言」 | 16 条是**不触碰 Win32 的规划层断言**，其中约 6 条是 argv 或字符串断言，其余是参数解析、版本闸、容器名约束，另有 2 条在 Linux 上真的起了一个启动器子进程并断言返回 125 | `tests/test_write_deny_windows.py` |
| 真跑 Win32 的 2 条「从未在 Windows CI 真跑过」 | 没有任何一次 Windows CI 留下这两条**通过**的记录。`docs/CURRENT.md`（trial）记有 run #517：windows 端 pytest 全量 exit 1，失败清单未能取得。该次 run 的 head 是否已含 S4 需核对 `head_sha`。UAT 观察表 O2–O6 均为「未跑」，tasks 3.3 未勾 | `docs/CURRENT.md`、`s4-windows-acl-uat.md`、`tasks.md` |
| 读取 `TMP` / `TEMP` | 代码是**写入**这两个变量 | `_run_confined` |
| `sandbox-exec`「已被 Apple 标为不推荐」 | 未找到 Apple 的正式弃用公告；更稳妥的说法是「未公开文档化，无稳定性承诺」（inferred） | 无一手出处 |
| 「0.1.5 在 Windows 上……」 | `0.1.5` 是分支名 `exp/agent-team-0.1.5`；该分支 `pyproject.toml` 的版本是 `0.1.1`，`trial/agent-rd` 是 `0.1.0` | `pyproject.toml` |
| 「降 Low IL 后浏览器渲染进程也获得写权限」（ADR-0071） | 见 §2.3：多出权限的是 Low IL 且**不在 AppContainer 内**的进程（inferred，未实测） | ADR-0071 的表述需复核 |

### 3.7 仓库现状

| 分支 | `win32` 的后端 | 证据状态 |
|---|---|---|
| `main@dd45448` | `UnavailableWriteDeny` | 开启开关即 `SANDBOX_UNAVAILABLE`，退出 2 |
| `exp/agent-team@93500bf`、`exp/agent-team-0.1.5@3da2602` | `UnavailableWriteDeny`（`write_deny.py` 的 `write_deny_provider_for` 无 `win32` 分支） | 同上；这两支也没有 S2 断网与 S3 读隔离 |
| `trial/agent-rd@4ecb2f8` | `WindowsAppContainerWriteDeny` | Linux 上规划层 16 条通过、2 条跳过；Windows 真行为无通过记录 |
| `trial/s4-windows-acl@63350ef` | 同上（该分支是 `trial/agent-rd` 的祖先） | 同上 |

`trial/agent-rd` 上的 S2–S4 三个 change 均未归档，真实端点、UAT、变异、`openspec validate` 四项收尾都未做。

---

## 🧱 4. 设计决策与边界

### 4.1 沙箱 = 受限主体 × 客体策略 × 内核执行 × 无旁路

**大白话**：要拦住一个进程，得同时满足四件事：它手里的权力确实变小了；有人写清楚了它能碰什么；拦它的人是内核而不是一句提醒；它找不到别的办法绕出去。

```mermaid
flowchart LR
    S["① 受限主体<br/>令牌 / 标签 / 视图已收紧"] --> X["×"]
    P["② 客体策略<br/>哪里可读、可写、可连"] --> X
    K["③ 内核执行<br/>判定在系统调用层"] --> X
    B["④ 无旁路<br/>没有能代它行动的通道"] --> X
    X --> R["沙箱"]
    S -.->|"缺"| R1["以用户全权运行<br/>策略只是一段说明"]
    P -.->|"缺"| R2["受了限但没说限什么<br/>等于没有限制"]
    K -.->|"缺"| R3["harness 查路径<br/>只是围栏"]
    B -.->|"缺"| R4["自己被拦住<br/>代办替它写"]
```

**图 6**：四项是相乘关系，缺任何一项，剩下的都只是约定。

逐项推理：

1. **缺①**：进程仍持有用户的完整令牌。策略再完整，进程也可以不照做。
2. **缺②**：例如一份只有 `(allow default)` 的 Seatbelt profile。进程确实装了沙箱，但沙箱什么都没限制。
3. **缺③**：这是本仓最重要的一条。harness 在代码里查路径为什么不算沙箱？因为判定发生在**被约束者所能影响的进程之内**，而不是内核。它有三个绕法：`bash` 是一段字符串，重定向目标在 shell 里展开，harness 看不到；命令可以启动子进程，子进程的行为 harness 管不到；被拦的那次调用可以换一条等价路径（符号链接、相对路径、大小写别名）再试。所以文件工具的路径校验是**围栏**，它的模块注释也这样定位自己。
4. **缺④**：进程自己被限制得很好，但它可以请一个不受限的代理去写。Windows 上这类通道很多：命名管道、COM、RPC、系统服务、计划任务、网络共享。只要有一个以更高权限运行的服务愿意替 Low IL 的客户端写文件，前三项就全部作废。

**AppContainer 的价值一半在令牌，一半在默认切断这些旁路。** 包 SID 进程默认没有 COM 激活权限、不能写注册表、不能连到别的 AppContainer 的对象；没有 capability SID 时连网络也没有。Low IL 又从完整性级别这一侧堵住了「向上写」的通道。

**一句话记住**：沙箱的强度等于四项里最弱的那一项，而 harness 自己做的路径检查在第三项上就不成立。

### 4.2 ACL 是手段，不是沙箱本身

Windows 这条路用了三件工具，每一件单独都不够：

| 组合 | 结果 | 为什么 |
|---|---|---|
| 只有受限令牌（AppContainer） | 工作区也写不了 | 包 SID 不在工作区 DACL 里，第二关过不去。安全，但不可用 |
| 只有 ACL（给用户加拒绝 ACE） | 用户自己也写不了，而且拦不住 | 用户是工作区属主，可以改回 DACL；进程仍以完整令牌运行，其它位置照样可写 |
| 令牌 + ACL，不降 IL | 工作区仍然写不了 | 工作区默认是 Medium 标签，Low IL 进程不得向上写 |
| 令牌 + ACL + 降 IL | 工作区可写，工作区外被拒 | 三关都对上了 |

```mermaid
flowchart TD
    A["进程发起一次访问<br/>令牌：用户 SID + 包 SID + IL=Low"] --> B{"第一关<br/>按用户 SID 查 DACL"}
    B -->|拒绝或无匹配| X["拒绝"]
    B -->|放行| C{"第二关<br/>按包 SID / capability SID 查 DACL"}
    C -->|拒绝或无匹配| X
    C -->|放行| D{"第三关<br/>完整性检查"}
    D -->|"要写 且 对象标签高于进程 IL"| X
    D -->|通过| OK["允许"]
```

**图 4**：三关都要过（inferred，依据 `write_deny_windows.py` 模块注释所引的 Microsoft Learn 说明）。

推理链：

1. **令牌决定「以谁身份跑」**。本仓没有选 `CreateRestrictedToken`，因为它的 deny-only SID 只能从现有 ACE 里做减法，建立不了「必须给某个 SID 显式授权」的边界；工作区里凡用户能写的位置，受限令牌照样能写。AppContainer 的双关判定提供了这个边界。
2. **ACL 决定「这个身份能碰什么」**。包 SID 在全盘都没有 ACE，所以默认全拒。要让工作区例外，必须显式加一条。本仓用 `icacls /grant *<包SID>:(OI)(CI)(M)`，带继承，带 `/T`。
3. **IL 决定「即使 ACL 放行也不能写更高级别」**。这一件不是本仓额外加的，而是 AppContainer 的捆绑条件：AppContainer 进程恒为 Low IL，而未标标签的对象按 Medium 算。要让工作区可写，只能把工作区的标签降到 Low。

所以「ACL 是手段」的意思是：真正提供强制力的是**受限主体**，ACL 只是给它开必要的口子，IL 是开这个口子时不得不付出的代价。

**一句话记住**：令牌是锁，ACL 是钥匙孔，IL 是钥匙孔的高度；三者缺一，门要么谁都打不开，要么等于没锁。

### 4.3 纠正一个误解：管理员不等于操作系统无条件放行

**误解**：「以管理员身份运行时，Windows 不做权限检查，所以沙箱对管理员无效。」

推理链如下。

1. **访问检查对每个令牌都执行**，管理员令牌也是一串 SID 加一组特权，检查流程与普通令牌完全相同。
2. **管理员「看起来畅通」的原因是默认 DACL**。系统对象的默认 DACL 把完全控制授给了 `Administrators` 组，提权后的令牌里这个 SID 是启用的。这是「ACL 授权了」，不是「ACL 没查」。
3. **拒绝 ACE 对管理员同样生效**。规范顺序的 DACL 里，显式拒绝排在显式允许之前，命中即拒。只要没有特权介入，一条针对 `Administrators` 的拒绝 ACE 照样拦住管理员。
4. **管理员真正能绕开，靠的是特权与所有权**，有四条主要途径：
   - 属主对对象隐含 `WRITE_DAC`，可以直接改写 DACL；
   - `SeTakeOwnershipPrivilege` 可以把自己变成属主，再改 DACL；
   - `SeBackupPrivilege` / `SeRestorePrivilege` 可以绕过 DACL 读写文件；
   - `SeDebugPrivilege` 可以打开并操作其它进程。
5. **由此得出强制力的来源**：一个主体被约束住，当且仅当它**没有修改「约束它自己的那份策略」的权限**。管理员身份本身不是问题，「能改策略的特权」才是。
6. **推论：用管理员身份启动 harness 不妨碍沙箱**。高权限父进程派生低权限子进程是标准做法。`CreateProcessW` 带 `SECURITY_CAPABILITIES` 时，子进程令牌由系统从该属性派生，是 Low IL 的包 SID 令牌，不继承父进程的管理员特权。

**真正致命的只有两种情况**：

- **子进程能升回去**：令牌里保留了可用的特权，或者存在提权路径。
- **有高权限代办**：一个以更高权限运行的进程愿意替它完成写操作，也就是 §4.1 的第④项。

本仓的实现里，这两种情况分别由「AppContainer 令牌不带特权」与「默认切断 COM / RPC 旁路」覆盖。这两点属于机制层面的判断，在 Windows 上尚未实测（见 §3.7）。

**一句话记住**：管理员之所以像「什么都能做」，是因为他有改规则的特权，不是因为规则对他不生效。

### 4.4 「必须先换身份」只在 DAC 模型里成立

**大白话**：在「房东自己定门禁」的世界里，想约束一个人只能给他换一张权限更小的工牌；在「物业统一规定」的世界里，不用换工牌也能拦。

推理链：

1. **DAC 下策略由客体属主保管**。如果进程仍以用户身份运行，任何针对它的约束，用户自己都能撤销（见 §1.2）。所以约束要可靠，必须让进程持有一个**改不了这份策略的身份**。
2. **Windows 的 AppContainer 正是这个身份**：包 SID 不是可登录账户，不拥有工作区，没有 `WRITE_DAC`，也没有特权。这就是所谓「受限委托人」。
3. **MAC 不需要换身份**。Seatbelt、SELinux、AppArmor 的策略按**进程的标签**生效，优先于 DAC，由系统保管。同一个 uid 的进程照样能被拦。macOS 上 `sandbox-exec` 就是以当前用户身份给自己套一份 profile。
4. **可见性模型更不需要**。命名空间不判断「能不能写」，它让那个路径在进程的世界里不存在，身份在这里没有意义。`bwrap` 在非特权模式下确实会建一个 user namespace，但那是为了获得在自己命名空间内做挂载的权限，里面的 uid 映射仍然对应外面的同一个用户。

**结论**：「受限委托人」是 **Windows 这条技术路线的必要代价**，不是沙箱的定义。把「沙箱必须换身份」当成通则，会把 macOS 与 Linux 的实现误判为「不完整的沙箱」。

**一句话记住**：换不换身份取决于谁来保管策略，而不取决于「是不是沙箱」。

### 4.5 Windows 没有非特权可用的挂载命名空间

Windows 不向普通用户提供类似 Linux 挂载命名空间的能力。可用的近似物与它们的性质如下：

| 近似物 | 是什么 | 能否做到「工作区内可写、之外不可写」 | 是否改真实权限 | 需要 |
|---|---|---|---|---|
| **AppContainer + ACL**（本仓） | 受限令牌 + 补 ACE + 降 IL | 能，只针对写 | **是** | 普通用户 |
| Job Object | 进程组的资源与生命周期控制 | 不能，它不管文件访问 | 否 | 普通用户 |
| Restricted Token | 删减 SID 与特权的令牌 | 不能可靠做到，只能做减法 | 否 | 普通用户 |
| WDAC / AppLocker | 应用控制策略 | 不能，它限制「哪些程序能运行」 | 否（策略由系统统一保管） | 管理员部署 |
| Windows Sandbox | 基于 Hyper-V 的轻量虚拟机 | 能，但每次是一个全新的系统，不共享工作区 | 否 | 系统功能与虚拟化 |
| ProjFS / 过滤驱动 | 用户态文件系统或内核过滤驱动，做写时重定向 | 能，最接近 `bwrap` 的形态 | 否 | 驱动级开发工作 |

推理链：

1. `bwrap` 的效果依赖「同一台机器上存在多份挂载视图」。Windows 没有向普通用户提供这份原语，所以无法直接照搬可见性模型。
2. 能在普通用户权限下、由内核强制文件写拒绝的现成机制，实际只有「令牌 + DACL + IL」这一组。
3. 采用它的代价是必须修改客体权限（§4.2），而这些修改落在磁盘上。
4. 要避免修改客体权限，只能让进程看到一份不同的文件系统。Windows 上这需要 ProjFS 或过滤驱动，属于驱动级工作，不在本仓范围。

**一句话记住**：Windows 上「不改磁盘就拦住写」这件事，普通权限做不到；本仓选择改磁盘，是因为那是唯一不需要驱动的路。

### 4.6 结论：Windows 上应宣称「写拒绝」，不用「沙箱」

综合 §4.1–§4.5：

1. 沙箱要求四项相乘。Windows 实现在「受限主体」「内核执行」「无旁路」三项上成立，这是它比 harness 进程内查路径更强的地方。
2. 但它的强制力来自**修改客体的真实权限**，于是必然带来三件事：工作区被降为 Low IL，对同机其它 Low IL 进程产生副作用；ACE 与标签在进程退出后留在磁盘上；大仓库首次执行有递归 `icacls` 的延迟。
3. 同时它与另外两端的能力不对等：没有读隔离，联网没有放行通道。
4. Linux 与 macOS 的实现符合「进程退出即复原、对系统零影响」的沙箱特征，Windows 的实现不符合。

**因此**：`exp/agent-team-0.1.5` 在 Windows 上对外应宣称「**写拒绝，不是文件系统隔离**」，不使用「沙箱」一词。CLI 帮助文本里「给 bash 子进程加一层 OS 沙箱」的说法，在 Windows 上应随之一并改准。

关于「三条限制是天花板」，有两种读法，需要人裁决：

- **读法 A（路线固有）**：降 Low IL 及其副作用与残留是 AppContainer 的捆绑条件（§4.2 第 3 点），采用这条路线就必然接受，属于天花板。
- **读法 B（可补但代价更大）**：读隔离与联网放行在技术上可以在 AppContainer 路线内补——前者要在敏感路径上针对包 SID 再改 DACL，等于扩大真实权限的改动范围；后者要给容器加 `internetClient` capability SID。ADR-0071 把这两项记为「已知缺口，另立 change」，而不是不可做。

本文按代码与 ADR 的记录如实呈现两者，不替人裁定。无论取哪种读法，第 4 点的结论不变。

---

## 📎 附：遗留与待核

| 项 | 性质 | 状态 |
|---|---|---|
| Windows 真行为 2 条用例无通过记录 | 证据缺口 | 等 Windows CI 实跑并留 `TOTAL`，UAT 观察表 O2–O6 待填 |
| macOS 实跑 profile 未被探针验证 | 设计缺口（inferred） | `probe()` 只用最小 profile |
| 启动器 125 与命令自身退出码 125 不可区分 | 可观测性缺口 | `CommandRunner` 不区分两者 |
| `runner.run` 在 `read-only` 下不自防 | 依赖上游围栏 | 直接调用执行层会绕过 |
| `acl_lists_sid` 用子串匹配 SID | 理论上的前缀误判（inferred） | 包 SID 很长，实际碰撞概率低 |
| Windows 探针会创建 AppContainer profile 登记项 | 残留 | 模块无清理逻辑 |
| ADR-0071 中「浏览器渲染进程」的表述 | 待复核 | 见 §2.3 与 §3.6 |
