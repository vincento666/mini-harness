# host-static-assets：UAT 场次与观察表

**性质**：ADR-0025 / ADR-0050 的第三半验收。执行者与判决者都 MUST 不是实现者；本文件只给场次。

**环境**：本机 loopback；`MINIHNS_HOST_TOKEN` ≥32 字符；不需要真实模型端点（静态路由与会话无关）。
所有文件写进临时目录，不写仓库。

## 场 0：夹具

```bash
work=$(mktemp -d)
mkdir -p "$work/static/assets/langs" "$work/sessions"
printf '<!doctype html><html><body>shell-fixture</body></html>' > "$work/static/index.html"
printf 'console.log("ok")\n' > "$work/static/assets/app.js"
printf 'console.log("zh")\n' > "$work/static/assets/langs/zh.js"
printf '<svg xmlns="http://www.w3.org/2000/svg"></svg>' > "$work/static/favicon.svg"
printf '{"name":"fixture"}' > "$work/static/manifest.webmanifest"
printf 'BINARY' > "$work/static/assets/x.bin"
printf 'TOPSECRET' > "$work/secret.txt"
ln -s "$work/secret.txt" "$work/static/assets/leak.txt"
export MINIHNS_HOST_TOKEN="uat-static-token-$(printf 'x%.0s' {1..32})"
```

启动命令统一带 `--workspace "$work" --session-dir "$work/sessions"`，端口用空闲端口。

## 场 1：未给 flag，行为不变

启动（不给 `--static-dir`）：

- `curl -i http://127.0.0.1:<p>/`（无 token）
- `curl -i http://127.0.0.1:<p>/assets/app.js`（无 token）
- `curl -i http://127.0.0.1:<p>/health`

**期望**：前两条 401；`/health` 200。

## 场 2：合法目录，首屏与资源免 token

带 `--static-dir "$work/static"` 重启，无 token：

- `curl -i http://127.0.0.1:<p>/`
- `curl -I  http://127.0.0.1:<p>/`（HEAD，用 `-I`，不要 `-X HEAD`）
- `curl -i http://127.0.0.1:<p>/assets/app.js`
- `curl -i http://127.0.0.1:<p>/assets/langs/zh.js`
- `curl -i http://127.0.0.1:<p>/favicon.svg`
- `curl -i http://127.0.0.1:<p>/manifest.webmanifest`

**期望**：`/` 200 + `text/html; charset=utf-8` + `nosniff` + `no-store`；HEAD 200 且 `Content-Length`
与文件长度一致；js 200 + `text/javascript`（含 charset）；嵌套 js 200；favicon 200；manifest 200 +
`application/manifest+json`；响应体与夹具一致。

## 场 3：越界、白名单与缺失

同一进程：

- `curl -i --path-as-is 'http://127.0.0.1:<p>/assets/..%2f..%2fsecret.txt'`
- `curl -i --path-as-is http://127.0.0.1:<p>/assets/../secret.txt`
- `curl -i http://127.0.0.1:<p>/assets/leak.txt`（夹具里的符号链接）
- `curl -i http://127.0.0.1:<p>/assets/x.bin`（白名单外，文件存在）
- `curl -i http://127.0.0.1:<p>/assets/nope.js`
- `curl -i http://127.0.0.1:<p>/nope`（无 token，不在静态路由）
- `curl -i http://127.0.0.1:<p>/assets/`（无 token）
- `curl -i --path-as-is http://127.0.0.1:<p>/assets//x`（与路由同源命中）
- `curl -i --path-as-is http://127.0.0.1:<p>/assets/app.js/`（与路由同源命中）

**期望**：前五条 404；`/nope` 与 `/assets/` 401；最后两条免 token 但 404；任何响应正文里都没有
`TOPSECRET`，也没有 `index.html` 内容。

## 场 4：来源栅栏与鉴权边界

- `curl -i -H 'Origin: https://evil.example' http://127.0.0.1:<p>/`
- `curl -i -H 'Origin: null' http://127.0.0.1:<p>/`
- `curl -i -H 'Sec-Fetch-Site: cross-site' http://127.0.0.1:<p>/`
- `curl -i -X POST http://127.0.0.1:<p>/assets/app.js`（无 token）
- `curl -i -X POST -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" http://127.0.0.1:<p>/assets/app.js`
- `curl -i http://127.0.0.1:<p>/sessions`（无 token）
- `curl -i -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" http://127.0.0.1:<p>/sessions`

**期望**：前三条 403；无 token POST 401；带 token POST 405 + 空正文 + `Allow: GET, HEAD`；
无 token `/sessions` 401；带 token `/sessions` 200。

## 场 5：坏目录启动失败且先于 bind

分别用不存在路径、普通文件、无 `index.html` 的空目录、`index.html` 指向根外的符号链接启动，
检查退出码与 stderr；会话目录应为空。

再用一个已占用的端口 + 坏目录启动：stderr 必须报静态目录错误，而不是绑定失败。

**期望**：全部退出码 2，stderr 含 `INVALID_ARGUMENT`；端口占用那次的 detail 指向静态目录。

## 观察表

| 场 | 判据 | 实测 | 判决（PASS/FAIL） | 证据 |
|---|---|---|---|---|
| 1 | `/`、`/assets/*` 无 token 401；`/health` 200 | | | |
| 2 | 首屏 200 + 三个头；HEAD 长度正确 | | | |
| 2 | 嵌套 js、favicon、manifest 200 且类型正确 | | | |
| 3 | 编码斜杠 / 符号链接 / 白名单 / 缺失都 404 且不泄漏 | | | |
| 3 | `/nope`、`/assets/` 无 token 401 | | | |
| 3 | `/assets//x`、`/assets/app.js/` 免 token 但 404 | | | |
| 4 | 三种来源拒绝 403；POST 401/405；API 401/200 正确 | | | |
| 5 | 四种坏目录退出码 2 + `INVALID_ARGUMENT`，且先于 bind | | | |
| 全局 | 静态请求后 `sessions` 目录无新日志 | | | |

## 判决规则

- 任一场 FAIL：本 change 不得归档、不得合入 `main`。
- 观察表必须由执行者填完；只写结论不写证据视为未完成。
- 需要人判断的只有「浏览器首屏观感」；本 change 没有真实壳，**不需要人专场**。
