# Tasks

## 1. 实现

- [ ] 1.1 判据：`host --help` 出现 `--approval-timeout`；`run` / `chat` / `serve` 给该参数退出 2（seam ⑥，先红）
- [ ] 1.2 实现：CLI 注册 `--approval-timeout`（int，缺省 300）；负数在 bind 前 `INVALID_ARGUMENT` 退出 2，非整数由解析器退出 2（seam ⑥）
- [ ] 1.3 判据：`--approval-timeout 5` 时约 5 s 后写 `approval/response(UNAVAILABLE)` + `tool/result(DENIED_BY_APPROVAL)` + `error/fence(APPROVAL_UNAVAILABLE)`，不自动批准（seam ⑥，先红）
- [ ] 1.4 实现：`_wire_handle` 把 `HostState.approval_timeout_seconds` 传给两道门；门类型 `float | None`（seam ⑥）
- [ ] 1.5 判据：`HostState(approval_timeout_seconds=0)` 建出的审批门 `_timeout is None`，缺省为 `300.0`（先红）
- [ ] 1.6 实现：`0 → None` 的构造点映射（`asyncio.timeout(None)`）；取消/关停收尾不变
- [ ] 1.7 判据：`--approval-timeout 0` 触发审批，等日志出现 `approval/request` 后再等 0.2 s 批准 → 200、`APPROVED`、`OK`（seam ⑥，先红）
- [ ] 1.8 判据：`HostState(approval_timeout_seconds=0)` 建出的问答门 `_timeout is None`（配置 5 时为 5.0）；`timeout=None` 0.2 s 后仍 pending、应答后返回；`timeout=0.05` 约 50 ms 返回 `None`（先红）
- [ ] 1.9 判据：`--approval-timeout 120` / `0` 两次 `GET /health` 的 `approval_timeout_seconds` 分别为 int 120 / 0，`protocol` 仍 1（seam ⑥，先红）
- [ ] 1.10 实现：capabilities 由启动 flag 驱动（既有字段语义，只兑现）
- [ ] 1.11 判据：in-process + `monkeypatch HEARTBEAT_SECONDS=0.05`，空闲 `/events` 收到 `: keepalive`（无 id/event/data）；日志不变；心跳后的 durable 记录 seq 正确；`/history/events` 无心跳；常量等于 15.0（先红）
- [ ] 1.12 实现：`_events` 空闲心跳（`last_write` + 固定常量），只在活事件流
- [ ] 1.13 判据：seam ⑥ 真实 15 s 间隔下 20 s 内读到 `: keepalive`（先红）
- [ ] 1.14 规格同步：`fences` delta（host 门等待上限跟随配置），确认 `openspec validate --all --strict` 全绿

## 2. 收尾

- [ ] 2.1 真实端点验收
- [ ] 2.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/host-approval-timeout-uat.md`）
- [ ] 2.3 变异测试一轮（记录 `docs/verification/host-approval-timeout-mutation.md`）
- [ ] 2.4 Learning Gate
