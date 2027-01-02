## MODIFIED Requirements

### Requirement: 人类并发编辑按 last-write-wins 或 CAS 判定

`PUT /schedule/items/{id}`（请求体）与 `DELETE /schedule/items/{id}`（查询参数）SHALL 接受可选的 `expectedVersion`（正整数）。带 `expectedVersion` 时，适配进程 SHALL 比较它与目标 item 的当前 `version`：相等才落盘，不相等 SHALL 回 **409** 且**不落盘、不写 audit、不推进 revision、不发 `schedule/changed`**；省略 `expectedVersion` 时 SHALL 保持既有 last-write-wins 语义。`expectedVersion` 非法（非正整数）SHALL 回 **400** 且零写入。

> 本 Requirement 取代 `schedule-adapter-process` 里「`PUT /schedule/items/{id}` 收到 `expectedVersion` SHALL 忽略该字段并按 last-write-wins 覆盖，仍返回 200。CAS / 409 `SCHEDULE_VERSION_CONFLICT` MUST NOT 在本轮实现。」——该条钉的是 11 契约 §3 把 CAS 列为「未来迭代」的现状；本 change 起 CAS 进入契约面（人审 D-1，2027-01-02）。
> 落点：**已裁 D-2 = B**（2027-01-02）——CAS 的「比较 + 写」落在 **core 副本补丁 P8** 的 per-root 串行队列内（`sidecar/schedule-adapter/vendor/core/src/application/schedule-service.ts`），适配层只做契约包装。本 Requirement 描述的是**可观察契约**，不依赖落点。

#### Scenario: 过期版本被拒

- **WHEN** `PUT /schedule/items/{id}` 带一个与目标 item 当前 `version` 不相等的 `expectedVersion`
- **THEN** 回 409 `SCHEDULE_VERSION_CONFLICT`，错误信封的 `errorDetail.details` 为 `{expectedVersion, actualVersion}`、`field` 为 `expectedVersion`、`retryable` 为 `false`；item 文件字节不变、audit 条数不变、响应头 revision 不前进、不发 `schedule/changed`

#### Scenario: 删除也做版本判定

- **WHEN** `DELETE /schedule/items/{id}?expectedVersion=N` 且目标 item 的当前 `version` 不等于 N
- **THEN** 回 409 `SCHEDULE_VERSION_CONFLICT` 且 item 仍在；不写 audit、不推进 revision

#### Scenario: 版本相符时写入成功

- **WHEN** `PUT /schedule/items/{id}` 带一个与目标 item 当前 `version` 相等的 `expectedVersion`
- **THEN** 写入成功并回 200，item 的 `version` 比写入前 +1，revision 比写入前 +1

#### Scenario: 省略版本保持 last-write-wins

- **WHEN** `PUT /schedule/items/{id}` 不带 `expectedVersion`
- **THEN** 写入生效并回 200、revision +1，行为与既有实现逐点等价，不返回 409

#### Scenario: 非法版本值被拒

- **WHEN** `PUT /schedule/items/{id}` 带 `expectedVersion` 为 0、负数或非整数
- **THEN** 回 400 `SCHEDULE_INVALID_INPUT`、`field` 为 `expectedVersion`，零写入、revision 不前进

#### Scenario: 创建态带版本值被拒

- **WHEN** `POST /schedule/items` 带 `expectedVersion`（对创建不适用）
- **THEN** 回 400 `SCHEDULE_INVALID_INPUT`、`field` 为 `expectedVersion`，零写入、revision 不前进（**不静默忽略**，人审 D-5）

## ADDED Requirements

### Requirement: CAS 冲突的结果形状与 revision 语义

适配进程的 CAS 冲突 SHALL 走既有双形状错误信封（11 契约 §2.1）：旧形状 `error` 与新形状 `errorDetail{code, detail, retryable, field, details, epoch, revision}` 同时给出。`code` SHALL 为 `SCHEDULE_VERSION_CONFLICT`（08 契约 §3 既有码），`detail` SHALL 形如 `version conflict for {id}: expected {expectedVersion}, found {actualVersion}`。冲突 SHALL **不推进 revision**（与 11 契约 §2.1「校验失败 / 409 / 无写入不推进」一致），SHALL **不产生 SSE `schedule/changed` 帧**。

#### Scenario: 冲突不推进 epoch/revision

- **WHEN** 一次带过期 `expectedVersion` 的写被拒
- **THEN** 响应头 `X-Schedule-Epoch` 不变、`X-Schedule-Revision` 与该次请求前相同；订阅 `GET /schedule/events` 的端在整个过程中收不到对应的 `schedule/changed` 帧

#### Scenario: 冲突信封两形状并存

- **WHEN** 一次带过期 `expectedVersion` 的写被拒
- **THEN** 响应体同时含旧形状 `error` 与 `errorDetail`，且 `errorDetail.code` 为 `SCHEDULE_VERSION_CONFLICT`、`errorDetail.details.expectedVersion` 与 `errorDetail.details.actualVersion` 分别为客户端声明值与实际值

### Requirement: 版本比较与写入不可分割

当 CAS 判定生效时，适配进程 SHALL 使「比较目标 item 当前 `version`」与「落盘」构成一个不可分割的操作：在同一目标数据根上，两个并发声明同一 `expectedVersion` 的写 SHALL 至多一个成功，另一个 SHALL 被拒。

> 本 Requirement 是**可观察契约**（并发一成一拒），实现落点已裁：**core 副本补丁 P8 的串行队列内比较**（D-2 = B）；适配层不做队列外的前置比较（避免 TOCTOU）。

#### Scenario: 并发同版本写入只有一次生效

- **WHEN** 对同一 item 并发发起两个带相同 `expectedVersion` 的写
- **THEN** 恰好一个返回成功，另一个返回 409 `SCHEDULE_VERSION_CONFLICT`；item 的 `version` 只 +1，audit 只多一条
