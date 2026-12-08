---
status: accepted
---

# 远程可达由「非 loopback 或 trusted-host」定义，并强制 TLS 与 OS 写拒绝

远程可达 = 绑非 loopback 或显式给了 `--trusted-host`；它强制 `--os-write-deny`，非 loopback 还强制内置 TLS（证书只在启动时读一次，坏材料不回退明文），通配地址加载期拒绝，`Origin: null` 一律拒绝，来源检查在凭据验证之前且不采信 `X-Forwarded-*`。反代既支持同机 loopback 明文 + `--trusted-host`（TLS 在代理终止），也支持跨机绑具体接口 IP + TLS（nginx 以 https 回源或 stream 透传）；token 用 current + previous 双轮换、重启生效，请求体 1 MiB、变更 120/min、鉴权失败 10/min、SSE 全局 8 / 每会话 4、慢读者队列 1024 条后断开。代价：未装 `bwrap` 的 Linux 与 Windows 无法开启远程；反代后所有客户端共享同一个按 peer 的限流桶；证书续期要重启。
