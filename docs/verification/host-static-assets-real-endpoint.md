# host-static-assets：真实端点验收（完成判据的第二半）

**日期**：2026-12-08。**性质**：真实 host 子进程 + 真实 HTTP，不用 mock、不用模型端点
（本 change 的判据与会话/模型无关）。**环境**：macOS loopback，aiohttp 3.14.5，
`MINIHNS_HOST_TOKEN` 为 32+ 字符临时值；静态根与会话目录都在临时目录。

## 夹具

`static/` 含 `index.html`、`assets/app.js`、`assets/langs/zh.js`、`favicon.svg`、
`manifest.webmanifest`、`assets/x.bin`；根外 `secret.txt` 内容 `TOPSECRET`；
`static/assets/leak.txt` 是指向根外 `secret.txt` 的符号链接。

## 启动

```bash
minihns host --http --port 19561 --workspace <work> --session-dir <work>/sessions \
  --static-dir <work>/static
```

## 实测

| 请求 | 结果 |
|---|---|
| `GET /` | 200 `text/html; charset=utf-8` |
| `GET /index.html` | 200 `text/html; charset=utf-8` |
| `GET /assets/app.js` | 200 `text/javascript; charset=utf-8` |
| `GET /assets/langs/zh.js` | 200 `text/javascript; charset=utf-8`（嵌套） |
| `GET /favicon.svg` | 200 `image/svg+xml` |
| `GET /manifest.webmanifest` | 200 `application/manifest+json` |
| `HEAD /` | 200，`X-Content-Type-Options: nosniff`，`Content-Length: 26` |
| `GET /assets/..%2f..%2fsecret.txt` | 404；响应中 `TOPSECRET` 出现 0 次 |
| `GET /assets/leak.txt`（符号链接） | 404 |
| `GET /assets/x.bin`（白名单外） | 404 |
| `GET /nope`（无 token） | 401 |
| `GET /sessions`（无 token） | 401 |
| `POST /assets/app.js`（无 token） | 401 |
| `POST /assets/app.js`（带 token） | 405，`Allow: GET, HEAD`，`content-length: 0` |
| `GET /` + `Origin: https://evil.example` | 403 |
| `GET /assets//x` | 404 |
| `GET /assets/app.js/` | 404 |
| 静态请求后 `sessions/` 文件数 | 0 |

## 启动校验

```bash
minihns host --http --port 19563 ... --static-dir <work>/empty
# exit=2
# INVALID_ARGUMENT: --static-dir 缺少 index.html：<work>/empty
```

端口先被占住（19564 已 listen）后再用同一个坏目录启动：

```text
occupied-port exit= 2
INVALID_ARGUMENT: --static-dir 缺少 index.html：<work>/empty
```

stderr 是静态目录错误而不是绑定失败，证明校验发生在 bind 之前。

## 结论

判据全部按规格兑现；没有 mock 参与的判据也被真实进程与真实 HTTP 回执覆盖。
