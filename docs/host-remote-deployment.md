# 远程使用 host：部署依赖与两种形态

本页只讲 `minihns host` 的远程可达部署（ADR-0057）。本地 loopback 用法不需要额外安装任何东西；**不远程就不装**。

## 依赖

| 平台 | 远程是否可用 | 需要安装 |
|---|---|---|
| macOS | 可用 | 无（`sandbox-exec` 随系统提供） |
| Linux | 可用 | `bubblewrap`（提供 `bwrap`） |
| Windows | **不可用** | 无（`--os-write-deny` 探测失败即退出 2） |

Linux 安装 `bwrap` 的常见方式：

```bash
sudo apt install bubblewrap      # Debian / Ubuntu
sudo dnf install bubblewrap      # Fedora
sudo pacman -S bubblewrap        # Arch
```

`--os-write-deny` 的探针在绑定端口之前跑一次真实受限包装；`bwrap` 缺失或探针失败时进程退出 2，不会以明文或未受限方式启动。

## 环境变量

```bash
export MINIHNS_HOST_TOKEN='至少 32 字符的随机串'
# 轮换窗口（可选）：旧 token 同时可用，重启后按新值生效
export MINIHNS_HOST_TOKEN_PREVIOUS='上一轮的 token'
```

两个值相同、任一短于 32 字符，启动即退出 2。

## 形态 A：同机反代（TLS 在代理终止）

host 只绑 loopback，代理保留浏览器可见的 `Host`，用 `--trusted-host` 点名它：

```bash
minihns host --http \
  --host 127.0.0.1 --port 19410 \
  --trusted-host app.example \
  --os-write-deny \
  --workspace /srv/minihns/workspace
```

nginx（同机）示例：

```nginx
server {
  listen 443 ssl;
  server_name app.example;
  ssl_certificate     /etc/letsencrypt/live/app.example/fullchain.pem;
  ssl_certificate_key /etc/letsencrypt/live/app.example/privkey.pem;
  location / {
    proxy_pass http://127.0.0.1:19410;
    proxy_set_header Host $host;
    proxy_buffering off;          # SSE 不要缓冲
    proxy_read_timeout 1h;
  }
}
```

loopback + `--trusted-host` 仍属「远程可达」：必须开 `--os-write-deny`，且不能用 `--allow-danger-full-access`。

## 形态 B：跨机（host 自己终止 TLS）

host 绑具体接口地址（不能用 `0.0.0.0`）并提供证书与私钥；反代可用 `https://` 回源，或直接 `stream` 透传 TLS：

```bash
minihns host --http \
  --host 192.168.10.5 --port 19410 \
  --tls-cert /etc/minihns/cert.pem --tls-key /etc/minihns/key.pem \
  --trusted-host app.example \           # 若反代保留 app.example 作为 Host
  --os-write-deny \
  --workspace /srv/minihns/workspace
```

- 证书只在启动时读一次；续期后需要重启。
- 非 loopback 没给证书/私钥、或只给一项，启动即退出 2，不回退明文。
- 直接按 `https://192.168.10.5:19410` 访问时 Host 是绑定地址字面量，不需要 `--trusted-host`。
- 远程会话的工作区由启动期 `--workspace` 固定（缺省是启动目录），请求体不能换成别的路径。

## 网络上限与来源判定

| 项 | 值 |
|---|---|
| 请求体 | 1 MiB（超出 413 `PAYLOAD_TOO_LARGE`） |
| 变更类请求 | 120 次/分钟/IP（429 `RATE_LIMITED` + `Retry-After`） |
| 鉴权失败 | 10 次/分钟/IP（第 11 次 429） |
| SSE 连接 | 全局 8、每会话 4（超出 429 `TOO_MANY_STREAMS`） |
| 慢读者 | 队列积压 1024 条或单帧写超时后断开并写 `stream/end(slow_consumer)` |

`Origin` 必须与 `Host` 同 authority；`Origin: null`、跨站 `Sec-Fetch-Site`、不在放行名单的 `Host` 一律 403；缺 `Host` 400。服务端不读 `X-Forwarded-For` / `X-Forwarded-Proto`，限流按连接 peer 计——反代后面所有客户端共享一个桶。

## 冒烟

```bash
PORT=19410
curl -sS -H "Host: app.example" https://app.example/health
curl -sS -H "Host: app.example" -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" \
  https://app.example/sessions
curl -sS -N -H "Host: app.example" -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" \
  https://app.example/sessions/<session_id>/events?snapshot=1
```

`serve` 入口不在这套远程语义里；远程只用 `host`。
