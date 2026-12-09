# Spec Delta

## MODIFIED Requirements

### Requirement: 非 CLI 入口的 approval 门由入口提供

`ask` 档位的提问 SHALL 由一个可替换的 approval 门承担：CLI 入口的门读 stdin，host 入口的门读 HTTP 回程；门 SHALL 只返回 `APPROVED`、`DENIED` 或 `UNAVAILABLE`，MUST NOT 默认批准，MUST NOT 让非 CLI 入口读 stdin。门拿到的 `tool_call_id` SHALL 足以让入口把应答对回那条 `approval/request`。host 门的等待上限 SHALL 来自启动配置 `--approval-timeout`：缺省 `300` 秒；`0` 表示无限等待。

#### Scenario: host 的门不读 stdin

- **WHEN** host 入口的轮因 `write` 停在审批上，stdin 是 tty 且没有任何 HTTP 应答
- **THEN** 该调用不会因为 stdin 有输入而被批准；超过宿主配置的审批超时（缺省 300 s）后以 `APPROVAL_UNAVAILABLE` 收尾；配置为 `0` 时持续等待直到应答或取消
