## ADDED Requirements

### Requirement: 取消与收尾共用一份 roster 筛选

「一个根会话名下的成员」SHALL 只有一个谓词：活登记表 `HostState.children` 里 `entry.roster_root == root_session_id` 的条目。取消面（`cancel_session` 的级联）与收尾面（根会话收尾 / `DELETE`）SHALL 用同一份筛选，MUST NOT 另写近似条件。

取消面 SHALL 只置取消位（同步、不等待、不摘条目）；收尾面 SHALL 置位并等待成员收尾，等待上限是 `MEMBER_STOP_TIMEOUT_SECONDS`。

收尾面拿不到根会话句柄时，SHALL 只给成员置取消位后立即返回：MUST NOT 抛异常、MUST NOT 等待、MUST NOT 跳过置位。

`interrupt_agent` 的单目标语义 SHALL 不变：它只命中发送方 roster 里的那一个目标，MUST NOT 扩散到队友。

#### Scenario: 根句柄缺失时只置位即返回

- **WHEN** 活登记表里有某根会话的成员，但 `state.sessions` 里没有该根的句柄，直接调用收尾面
- **THEN** 不抛异常；这些成员的取消位都为真；函数在远小于 `MEMBER_STOP_TIMEOUT_SECONDS` 的时间内返回

#### Scenario: 打断单目标不扩散

- **WHEN** 一个根会话名下有三个正在跑的成员，`interrupt_agent` 只指向中间那个
- **THEN** 只有目标按取消路径收尾；另外两个的 `status` 与子日志 `last_seq` 都不变，子日志没有新增 `session/end`
