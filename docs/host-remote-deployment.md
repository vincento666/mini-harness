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

## 形态 C：控制面 + 数据面（浏览器入口，ADR-0061）

浏览器只连控制面，数据面只绑 loopback；host 一行代码不改，协议仍是 `1`。

```bash
# 数据面：只认服务令牌，只绑 loopback，不挂静态（纵深防御的浏览器面由控制面承担）
export MINIHNS_HOST_TOKEN='至少 32 字符的随机串'
minihns host --http --host 127.0.0.1 --port 19410 --os-write-deny

# 控制面：浏览器唯一入口，管登录、静态 UI、来源栅栏与 per-client 限流
export MINIHNS_WEB_TOKEN='另一串至少 32 字符的随机串'
# 轮换窗口（可选）
export MINIHNS_WEB_TOKEN_PREVIOUS='上一轮的用户 token'
minihns web --host 127.0.0.1 --port 19420 \
  --upstream http://127.0.0.1:19410 \
  --static-dir /srv/minihns/ui
```

- **两个令牌**：`MINIHNS_WEB_TOKEN`（+`_PREVIOUS`）是用户面凭据，只在控制面校验；`MINIHNS_HOST_TOKEN` 是服务面凭据，只出现在控制面→host 的请求里。用户令牌直连 host 一律 `401`。
- **按反代 peer 共享配额**：host 仍按连接 peer 计限流，而反代后所有浏览器共享控制面这一个 peer——这是「按反代 peer 共享」，不是 host 改成了全局计数。真正的 per-client 计量在控制面（120/min 变更、10/min 鉴权失败，按真实浏览器地址）。
- **静态只挂控制面**：推荐 host 不传 `--static-dir`，静态 UI 由控制面的 `--static-dir` 提供；host 的同名能力保留作纵深防御。
- **SSE**：控制面逐块回写、不缓冲。若控制面前面还有 nginx，仍需 `proxy_buffering off` 且 `proxy_read_timeout` 放宽（空闲审批可能超过小时级）。
- 控制面不拉起 host，两条命令分别启动；控制面重启不丢会话，会话仍活在 host 里。

## 网络上限与来源判定

| 项 | 值 |
|---|---|
| 请求体 | 1 MiB（超出 413 `PAYLOAD_TOO_LARGE`） |
| 变更类请求 | 120 次/分钟/IP（429 `RATE_LIMITED` + `Retry-After`） |
| 鉴权失败 | 10 次/分钟/IP（第 11 次 429） |
| SSE 连接 | 全局 8、每会话 4（超出 429 `TOO_MANY_STREAMS`） |
| 慢读者 | 队列积压 1024 条或单帧写超时后断开并写 `stream/end(slow_consumer)` |

`Origin` 必须与 `Host` 同 authority；`Origin: null`、跨站 `Sec-Fetch-Site`、不在放行名单的 `Host` 一律 403；缺 `Host` 400。服务端不读 `X-Forwarded-For` / `X-Forwarded-Proto`，限流按连接 peer 计——反代后面所有客户端共享一个桶。控制面同理，但它的 peer 是真实浏览器地址。

## 冒烟

```bash
PORT=19410
curl -sS -H "Host: app.example" https://app.example/health
curl -sS -H "Host: app.example" -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" \
  https://app.example/sessions
curl -sS -N -H "Host: app.example" -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" \
  https://app.example/sessions/<session_id>/events?snapshot=1
```

`serve` 入口不在这套远程语义里；远程浏览器入口是 `web`（控制面）+ `host`（数据面），或只用 `host` 直连调试。
