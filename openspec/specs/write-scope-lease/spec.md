# write-scope-lease Specification

## Purpose

多个会话共用同一工作区时，同一条路径上的写操作要有互斥：会改动且有目标路径的调用必须先取得该路径的写租约才能进入执行段；冲突在有限等待后以 `DENIED_BY_FENCE` 结果词返回，但不套用围栏拒绝的终止语义；读操作、`bash` 与无会话运行时的派发都不取租。

## Requirements

### Requirement: 会改动且有目标路径的调用在持有写租约前不得执行

系统 SHALL 在工具派发的「围栏与 approval 都通过、执行尚未开始」这一时点为每次调用获取写租约；只有租约获准的调用 SHALL 进入执行段。判据 MUST 复用既有的「这次调用会不会改动」（`ToolDefinition.mutates` 与 `ToolArgs.mutates()`）与「这次要动哪个路径」（`ToolArgs.target_path()`）：会改动且 `target_path()` 非空的调用持租，其余 MUST NOT 取租。`read`、`glob`、`grep` MUST NOT 因任何租约而等待或失败。

#### Scenario: 两个成员同时写同一文件只有一个成功

- **WHEN** 两个会话共用一张租约表，同一时刻各自派发一次 `write` 到同一路径，持有者的执行段停住超过等待上限（默认 5 s）
- **THEN** 恰有一次 `tool/result` 的 `outcome` 为 `OK`、另一次为 `DENIED_BY_FENCE`；磁盘上该文件的内容恰等于成功那一次写入的内容；两次调用都没有抛异常

#### Scenario: 读不等写

- **WHEN** 一个会话的 `write` 在飞时，另一个会话对同一路径派发 `read`
- **THEN** `read` 的结果是 `OK`，它 MUST NOT 进入等待，也 MUST NOT 产出 `DENIED_BY_FENCE`

#### Scenario: 无会话运行时的派发不取租

- **WHEN** 在没有 `SessionEnv` 的派发上下文里直接派发一次 `write`
- **THEN** 结果与加租约之前逐点一致（`OK` 或该文件自身的失败词），不因缺少租约表而失败

### Requirement: 租约键复用既有的规范化路径键

租约的粒度 SHALL 是**文件级**，键 MUST 是 `path_key(workspace, raw_path)` 的结果（realpath 解析符号链接与 `..`、按文件系统实测折叠大小写），MUST NOT 使用未经解析的入参写法，也 MUST NOT 对目录或行区间取租。同一文件的不同写法 MUST 落到同一把锁；不同文件 MUST 互不阻塞。

#### Scenario: 两种写法同一文件互斥

- **WHEN** 一个会话写 `a.md`，另一个会话同一时刻写 `./sub/../a.md`（`sub` 存在）
- **THEN** 两次调用互斥（一次 `OK`、一次 `DENIED_BY_FENCE`）；文件内容恰等于成功那一次

#### Scenario: 不同文件不互斥

- **WHEN** 两个会话同一时刻分别写 `a.md` 与 `b.md`，两次执行都会先停住 ≥ 0.2 s
- **THEN** 两次 `tool/result` 都是 `OK`，两次执行区间重叠（互不等待）

### Requirement: 租约在调用结束时释放

持有期 SHALL 是**这一次工具调用**：调用正常返回、以结果词失败、抛 `OSError`、超时或被打断时，租约 MUST 都在同一 `finally` 里释放；MUST NOT 跨调用持有，MUST NOT 依赖会话结束或后台清扫来释放。释放 MUST 只作用于本次调用持有的那一条，MUST NOT 误放其他持有者的租约。

#### Scenario: 同一会话连续写同一文件

- **WHEN** 同一会话先后两次 `write` 同一路径（第一次返回后第二次才开始）
- **THEN** 两次 `tool/result` 都是 `OK`，第二次 MUST NOT 被第一次的租约拒绝

#### Scenario: 执行期异常也释放

- **WHEN** 一次 `write` 在执行段抛 `OSError`，随后另一会话立刻写同一路径
- **THEN** 第一次结果是 `TOOL_IO_FAILED`，第二次是 `OK`（MUST NOT 被残留租约挡住）

#### Scenario: 取消也释放

- **WHEN** 一次 `write` 在执行段被打断（`TOOL_CANCELLED`），随后另一会话写同一路径
- **THEN** 第二次是 `OK`

### Requirement: 冲突是有界等待后的 DENIED_BY_FENCE 结果

租约冲突 SHALL 先做有界等待（上限 `LEASE_WAIT_SECONDS`，默认 5 s），等待期间持有者释放则 SHALL 直接获准并照常执行；到上限仍不可用 SHALL 产出 `tool/result(outcome: DENIED_BY_FENCE)`。该拒绝 MUST NOT 写 `error/fence`（`fence_code` 为空）、MUST NOT 终止回合、MUST NOT 改变退出码，MUST NOT 新增 tool 结果词。拒绝文案 SHALL 含持有者会话标识与等待时长，足以让模型决定「稍后重试」或「换别的路径」。

#### Scenario: 超时是结果词且回合继续

- **WHEN** 一个会话持有某路径的租约超过等待上限（执行段停住不返回），另一会话写同一路径
- **THEN** 后者的 `tool/result` 是 `DENIED_BY_FENCE`，文案含持有者会话标识；日志里**没有** `error/fence`；该轮继续派发后续调用；会话的 `stop_reason` 不是 `FENCE_DENIED`

#### Scenario: 等待期间释放则转为成功

- **WHEN** 一个会话持租 0.2 s 后释放，另一会话在 5 s 上限内到达同一路径
- **THEN** 后者的 `tool/result` 是 `OK`，MUST NOT 先产出一个被拒的结果再产出一个成功的结果（一次调用只有一个结果）

#### Scenario: 拒绝不是围栏拒绝

- **WHEN** 一次调用因租约冲突产出 `DENIED_BY_FENCE`
- **THEN** 该调用的 `tool/result` 之后没有 `error/fence`，日志不以围栏拒绝方式收尾，进程退出码不为 3

### Requirement: 同一会话树共用一张表且父会话优先

租约表 SHALL 在会话树内共享：子会话 MUST 使用父会话的那一张表，宿主 MUST 让同一宿主进程内的工作区共用一张表。租约 MUST NOT 授予或收回写权限（档位与工作区边界仍是唯一权限来源，且先于租约判定）。当请求者是持有者的**直接父会话**（委派深度上限 `MAX_DEPTH = 1`，不存在更远的祖先）时，系统 SHALL 立即抢占：作废原租约、让请求者不必等待即可执行；当请求者是持有者的**直接子会话**时 MUST NOT 抢占，只按有界等待处理。抢占 MUST NOT 把已在执行的那次调用判成失败。

#### Scenario: 父抢占子

- **WHEN** 子会话持有 `a.md` 的租约正在执行（执行段停住 0.3 s），父会话同一时刻写 `a.md`
- **THEN** 父的 `tool/result` 是 `OK`，且父的调用**不等待**该租约释放（耗时远小于 `LEASE_WAIT_SECONDS`）；子那次写仍照常跑完（不被回滚）

#### Scenario: 子不抢占父

- **WHEN** 父会话持有 `a.md` 的租约正在执行（执行段停住 0.3 s），子会话同一时刻写 `a.md`
- **THEN** 子要么等到父释放后得到 `OK`、要么在 `LEASE_WAIT_SECONDS` 后得到 `DENIED_BY_FENCE`；父的 `tool/result` 恒为 `OK`，MUST NOT 因子而失败

#### Scenario: 兄弟之间只有等待

- **WHEN** 同一父会话下的两个子会话同一时刻写同一路径
- **THEN** 一次 `OK`、一次 `DENIED_BY_FENCE`（或等到释放后 `OK`），不存在「谁优先」的抢占

#### Scenario: 宿主两个根会话互斥

- **WHEN** 宿主进程里两个根会话各自派发 `write` 到同一工作区同一路径
- **THEN** 两次调用互斥（一次 `OK`、一次 `DENIED_BY_FENCE`）

### Requirement: 租约不扩事件与词表，且范围有界

租约 SHALL 是**进程内易失**状态：MUST NOT 追加任何事件（含 `error/fence`）用于记录获取、释放或过期，MUST NOT 改变事件 schema、`protocol` 版本、`ToolOutcome` 词表与 `error/fence.code` 词表。租约 MUST NOT 覆盖 `bash`（`target_path()` 为 `None`）、记忆存储工具与跨调用的读后写窗口；这些范围外的事实 MUST NOT 因本能力改变。

#### Scenario: 日志里没有租约事件

- **WHEN** 跑完一次发生租约冲突的会话
- **THEN** 日志的事件类型集合与加本能力之前相同；只有 `tool/result` 的 `outcome` 与文案体现冲突

#### Scenario: bash 不取租

- **WHEN** 一个会话用 `bash` 写一个文件，另一个会话同一时刻 `write` 同一文件（`--sandbox workspace-write --yes`）
- **THEN** `bash` 的调用不因租约而等待或失败；两者之间没有租约判定（已知缺口，不在此处承诺互斥）

#### Scenario: 过期兜底可被接管

- **WHEN** 一条租约的持有时间超过 `LEASE_HOLD_SECONDS` 且未被释放
- **THEN** 下一个请求者获准执行，MUST NOT 被这条过期租约挡住
