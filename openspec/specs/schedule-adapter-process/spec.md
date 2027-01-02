# schedule-adapter-process Specification

## Purpose

把冻结基线 `trial/agent-rd@690eed0` 的 `packages/core` 落成 mini 侧可改副本并打补丁 P1–P7，在其上实现一个独立的 Node 适配进程：副本相对基线的每个差异都登记在 `SOURCE.md` 的补丁表里、可由漂移检查逐项对账；适配进程只暴露 11 契约 §2 的端点面（state / items / projects / stages / workspace / timer / export / import / events / undo / redo），错误一律走 `error` + `errorDetail` 双形状信封，每次响应带 epoch 与 revision，已提交的写使 revision 恰好 +1。人类并发编辑在本规格中按 last-write-wins 处理（`expectedVersion` 被忽略），CAS 语义由 `schedule-adapter-cas` change 进入契约面。
## Requirements

### Requirement: 补丁逐条登记且对账范围不变

副本相对冻结基线 `690eed0` 的每个差异 SHALL 登记进 `SOURCE.md` 的「已声明补丁」表并对应 ADR-0082 §4 的 P1–P7。P2 MUST NOT 新增 core 源文件（undo 引擎写在已登记的 `schedule-service.ts` 内）。未登记的差异 MUST 判为漂移。

#### Scenario: 补丁文件判 PATCHED

- **WHEN** 运行 `python3 scripts/check-vendored-core-drift.py`
- **THEN** 已登记补丁的文件判 PATCHED 并带补丁号，其余文件判 OK，退出码为 0

#### Scenario: 未登记差异判漂移

- **WHEN** 副本里某个未登记文件被改动一个字节，再运行漂移检查
- **THEN** 退出码为 1，并判 DRIFT

#### Scenario: 补丁不新增 core 源文件

- **WHEN** 列出 `sidecar/schedule-adapter/vendor/core/` 下的全部文件
- **THEN** 仍只有 15 个 core 文件（13 个 `src/**/*.ts`、`package.json`、`tsconfig.json`），没有新增源文件

### Requirement: item 携带可选 refTaskId

`itemBaseSchema` SHALL 增加可选 `refTaskId`，正则与 item id 同款，`schemaVersion` 保持 1，缺省即未关联；MUST NOT 建索引。

#### Scenario: refTaskId 随写入往返

- **WHEN** 经适配进程创建或更新 item 并带 `refTaskId`，再读回该 item
- **THEN** 读回的 item 带同一个 `refTaskId`，`schemaVersion` 仍为 1

#### Scenario: 不带 refTaskId 的 item 不受影响

- **WHEN** 写入一个不带 `refTaskId` 的 item
- **THEN** 读回的 item 没有 `refTaskId` 字段，其余字段与写入一致

### Requirement: undo/redo 由 core 服务端权威提供

core SHALL 提供 `commitWrite`（表驱动覆盖契约面内 21 个写函数）、`undo`、`redo`。每次已提交的写 SHALL 生成一条 undo 记录（操作类型 + 前像 + 受影响 id 集）并落盘到 `<root>/undo/journal.json`；栈深度 SHALL 为 50；新写入 SHALL 清空 redo 栈；undo/redo 的逆写顺序 SHALL 为正向的逆序；中途失败 SHALL 停在中间态并返回结构化错误，MUST NOT 自动回滚。

#### Scenario: 每个写操作可撤销并重做

- **WHEN** 对 21 个写函数中的任意一个提交一次写，随后 `undo`，再 `redo`
- **THEN** undo 后受影响的文件回到写前内容，redo 后回到写后内容

#### Scenario: 级联写按逆序回放

- **WHEN** 提交一次会级联改多个文件的写（删 stage 清 items 的 `stageId`、删 project 级联删 items、timer 回写 `actualMinutes`），随后 `undo`
- **THEN** 受影响文件按正向的逆序恢复，写前内容全部复原

#### Scenario: 新写入清空 redo 栈

- **WHEN** 提交一次写、`undo`，再提交一次新写
- **THEN** redo 栈为空，`redo` 返回结构化错误且不改动数据

#### Scenario: 栈深度封顶

- **WHEN** 连续提交 51 次写
- **THEN** undo 栈只保留最近 50 条记录，最早一条已被丢弃

#### Scenario: 逆写中途失败停在中间态

- **WHEN** 一次 undo 的逆写在中途失败
- **THEN** 返回结构化错误，已完成的逆写保留（中间态），不做自动回滚

#### Scenario: 无写入不产生记录

- **WHEN** 提交一次不落盘的写（幂等 no-op 或校验失败）
- **THEN** 不生成 undo 记录，revision 不推进

### Requirement: 适配进程只暴露 11 契约面

适配进程 SHALL 只暴露 11 §2 的端点：state、items（列表内单项 GET / POST / PUT / DELETE）、projects CRUD、stages CRUD、`PATCH workspace`、timer 四动作、export、import、events（SSE）、undo、redo。MUST NOT 暴露 proposals 列表 / approve / reject、`X-Schedule-Actor: ai` 语义、AI delete 409、`aiWritePolicy` 改写、`clear-workspace`、`seed-fixtures`。

#### Scenario: 契约面外端点 404

- **WHEN** 请求 proposals 列表 / approve / reject、`clear-workspace`、`seed-fixtures` 任一路径
- **THEN** 返回 404，且响应带错误信封

#### Scenario: aiWritePolicy 不可改写

- **WHEN** `PATCH /schedule/workspace` 带 `aiWritePolicy`
- **THEN** 该字段不被写入，工作区 `aiWritePolicy` 保持原值

#### Scenario: 单项读取

- **WHEN** `GET /schedule/items/{id}` 命中已存在 item
- **THEN** 返回 `{item}`；命中不存在 id 时返回 404 `SCHEDULE_ITEM_NOT_FOUND`

### Requirement: 错误信封与 epoch/revision

每个响应 SHALL 带 `X-Schedule-Epoch` 与 `X-Schedule-Revision`；所有错误 SHALL 同时带旧 `{"error"}` 与 `errorDetail{code,detail,retryable,field,details,epoch,revision}`。已提交的写 SHALL 使 revision 恰好 +1；校验失败 / 409 / 无写入 MUST NOT 推进 revision。

#### Scenario: 已提交写推进 revision

- **WHEN** 提交一次落盘的写，再读任意端点
- **THEN** revision 比写前恰好大 1，epoch 不变

#### Scenario: 失败不推进 revision

- **WHEN** 提交一次校验失败的写
- **THEN** 返回带 `errorDetail` 的错误信封，revision 与写前相同

#### Scenario: 错误信封双形状

- **WHEN** 任一请求返回错误
- **THEN** 响应体同时含 `error` 与 `errorDetail`，且 `errorDetail` 带 `code`、`detail`、`retryable`、`epoch`、`revision`

### Requirement: SSE 事件面与重放

`GET /schedule/events` SHALL 发 `schedule/ready`、`schedule/changed`、`schedule/resync`；`changed` SHALL 带 `entity`/`action`/`id` 与 `requiresResync`；`Last-Event-ID: <epoch>:<revision>` SHALL 重放缓冲中 revision 更大的事件；缓冲 SHALL 保留最近 64 条；epoch 变化或跳号 SHALL 触发 `resync` 且 `requiresResync` 为真。undo/redo SHALL 同样发事件且 revision 各自 +1。

#### Scenario: 写入触发 changed

- **WHEN** 订阅 events 后提交一次写
- **THEN** 收到一条 `schedule/changed`，其 revision 等于响应头的 revision

#### Scenario: 断线重连重放

- **WHEN** 订阅、提交两次写、断开，再带 `Last-Event-ID` 重连
- **THEN** 收到缓冲中 revision 更大的 `changed` 事件，不重复已收到的

#### Scenario: 跳号要求 resync

- **WHEN** 带一个 epoch 不同或 revision 超出缓冲的 `Last-Event-ID` 连接
- **THEN** 收到 `schedule/resync` 且 `requiresResync` 为真

### Requirement: 人类并发编辑按 LWW

`PUT /schedule/items/{id}` 收到 `expectedVersion` SHALL 忽略该字段并按 last-write-wins 覆盖，仍返回 200。CAS / 409 `SCHEDULE_VERSION_CONFLICT` MUST NOT 在本轮实现。

#### Scenario: expectedVersion 被忽略

- **WHEN** `PUT /schedule/items/{id}` 带一个与当前版本不符的 `expectedVersion`
- **THEN** 写入生效并返回 200，revision +1，不返回 409

### Requirement: 收件箱落点由参数决定

写入 API SHALL 接受可选参数表示本次写入是否落收件箱；落＝省略 `plainDate`（更新时清除），不落＝带 `plainDate` 直接落盘。workbench 侧 proposals 端点 MUST NOT 启用。

#### Scenario: 落收件箱

- **WHEN** 带「落收件箱」参数创建或更新 item
- **THEN** 落盘 item 没有 `plainDate`（在 workbench 自带 inbox 中可见）

#### Scenario: 不落收件箱

- **WHEN** 不带该参数或显式不落，并带 `plainDate` 写入
- **THEN** 落盘 item 带该 `plainDate`

### Requirement: actor 由适配层在边界判定

适配进程 SHALL 在边界判定 actor，MUST NOT 信任转发来的 `x-schedule-actor` 头；契约面内的写一律走 human 语义直接落盘。

#### Scenario: 转发头不改变写入语义

- **WHEN** 带 `x-schedule-actor: ai` 提交一次写
- **THEN** 写入直接落盘，不生成 proposals 目录条目，不返回 409

### Requirement: 冻结源测试基线逐字节一致并纳入对账

PR-6 SHALL 把冻结源 `tests/core`（17 文件 / 2,168 行）逐字节纳入仓库，sha256 与 `690eed0` 一致，并登记进 `SOURCE.md` 清单与漂移检查的对账口径。该 PR 体积比照副本整包一次性豁免。

#### Scenario: 基线测试全绿

- **WHEN** 运行 sidecar 门禁的 `vitest run`
- **THEN** 冻结源 `tests/core` 的 92 个用例与本轮契约测试全部通过

#### Scenario: 基线文件纳入漂移检查

- **WHEN** 改动基线测试文件一个字节且未登记补丁，再运行漂移检查
- **THEN** 退出码为 1，并判 DRIFT

### Requirement: 每个 PR 受体积上限约束

除 PR-6（`tests/core` 逐字节基线，已豁免）外，本轮每个 PR SHALL ≤400 行 / ≤20 文件；超限 MUST 停下回报，MUST NOT 自行放宽。

#### Scenario: 逐 PR 核对体积

- **WHEN** 统计每个提交的 `git show --numstat`
- **THEN** 除 PR-6 外每个提交的新增+删除行数 ≤400 且文件数 ≤20

