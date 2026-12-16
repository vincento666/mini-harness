# Tasks

## 1. 实现

- [x] 1.1 Linux bwrap：`_flags()` 默认追加 `--unshare-net`，探针与实跑同一来源；`LinuxBwrapWriteDeny(allow_network=True)` 时不含该 flag（seam ②）
- [x] 1.2 macOS Seatbelt：`_macos_profile(roots, masked, allow_network)` 在 `(allow default)` 之后加 `(deny network-outbound)`，opt-in 时在 deny 之后补 `(allow network-outbound)`（seam ②）
- [x] 1.3 `write_deny_provider_for(..., *, allow_network=False)` 把 opt-in 透传给两个平台后端；未知平台仍 fail closed（seam ②）

## 2. 判据

- [x] 2.1 Linux argv 判据：默认含 `--unshare-net`；`allow_network=True` 不含；探针捕获的 argv 也含
- [x] 2.2 macOS profile 判据（跨平台可跑，`shutil.which` 打桩）：默认含 deny、不含 allow、deny 在 `(allow default)` 之后；opt-in 时 allow 在 deny 之后；工厂透传 opt-in
- [x] 2.3 真实行为判据（`skipif(not (LINUX and BWRAP and PYTHON))`）：父进程回环监听，默认子进程连不上且没有 accept；opt-in 时子进程 0 退出且 accept 到连接
- [x] 2.4 既有写 / 读判据全绿（本 change 不回归可写根、读遮蔽与探针时序）

## 3. 文档账

- [x] 3.1 ADR-0070：默认断网、opt-in 形状、全放行代价、CLI flag 欠账
- [x] 3.2 本 change 落盘（proposal / design / specs delta / tasks / 验证契约 / UAT 骨架）
- [ ] 3.3 `openspec validate --all --strict`：**本沙箱无该 CLI**（与 `s3-read-isolation` 同一限制），未执行；归档前须在有该 CLI 的机器上补跑
- [x] 3.4 `docs/CURRENT.md`：开放缺口加一条 S2 网络隔离（含证据缺口与「未合入主线」口径）

## 4. 收尾（change 末尾固定）

- [ ] 4.1 真实端点验收：真实 provider 跑一场「让模型用 `bash` 连一个回环端口」的会话，核对默认连不上、无 `error/fence`；记 `docs/verification/s2-network-isolation-real-endpoint.md`（**未做**：本沙箱无 provider 密钥）
- [ ] 4.2 UAT 验收（独立代理跑与独立判决；场次手册 `docs/verification/s2-network-isolation-uat.md`，propose 时已立骨架）（**未做**）
- [ ] 4.3 变异测试一轮（**未做**）：候选种子 M1 默认不加 `--unshare-net`、M2 opt-in 仍加、M3 macOS 删 `(deny network-outbound)`、M4 allow 排在 deny 之前、M5 工厂吞掉 `allow_network`
- [ ] 4.4 Learning Gate：教训写进 `docs/lessons.md` 收件箱，无可晋升写 `NO-PROMOTION`（**未做**）
