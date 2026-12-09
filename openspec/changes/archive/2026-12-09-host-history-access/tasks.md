# Tasks

## 1. 实现

- [x] 1.1 判据：重启后 history/events 逐帧等于日志且末帧 history_complete（seam ⑥，先红）
- [x] 1.2 实现 history/events 只读回放 + 终止帧到绿
- [x] 1.3 判据+实现：游标/Last-Event-ID 半开、坏游标 400、未知 id 404、无 token 401
- [x] 1.4 判据+实现：零写入（日志 sha256/mtime/索引/status 不变）、无 ephemeral/snapshot
- [x] 1.5 判据+实现：跨重启 resume 重装配（workspace/围栏恢复、seq 续号、重装配零写盘）
- [x] 1.6 判据+实现：硬杀日志不在索引不可 host resume；WORKSPACE_MISSING / INVALID_ARGUMENT 信封
- [x] 1.7 判据+实现：LOG_UNREADABLE → stream/end(error)；读类限流与 SSE 连接上限同档
- [x] 1.8 判据+实现：WORKSPACE_MISSING 409 进错误表；远程固定根与日志 workspace 冲突 400、不静默改根（复核 A 缺口）
- [x] 1.9 判据+实现：活会话只读回放（已落盘 durable 帧 + history_complete、不接管句柄、不推后续追加）
- [x] 1.10 判据+实现：无按路径读入口（`?path=`/`?log=`/请求体路径不读任意文件）

## 2. 收尾

- [x] 2.1 真实端点验收
- [x] 2.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/host-history-access-uat.md`）
- [x] 2.3 变异测试一轮（记录 `docs/verification/host-history-access-mutation.md`）
- [x] 2.4 Learning Gate