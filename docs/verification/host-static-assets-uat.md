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
| 1 | `/`、`/assets/*` 无 token 401；`/health` 200 | `/` 401 `UNAUTHORIZED`；`/assets/app.js` 401 `UNAUTHORIZED`；`/health` 200 `{"protocol": 1, "sessions": 0, "features": ["delta"]}` | PASS | 未给 `--static-dir` 启动后：`curl -i :60462/` → `401`；`curl -i :60462/assets/app.js` → `401`；`curl -i :60462/health` → `200` |
| 2 | 首屏 200 + 三个头；HEAD 长度正确 | `GET /` 200，`Content-Type: text/html; charset=utf-8`，`X-Content-Type-Options: nosniff`，`Cache-Control: no-store`，`Content-Length: 54`；`HEAD /` 200 且 `Content-Length: 54`（index.html 实测 54 B） | PASS | `curl -i :60468/`；`curl -I :60468/`；`wc -c static/index.html` → 54 |
| 2 | 嵌套 js、favicon、manifest 200 且类型正确 | `app.js` 200 `text/javascript; charset=utf-8` 18 B；`langs/zh.js` 200 `text/javascript; charset=utf-8` 18 B；`favicon.svg` 200 `image/svg+xml` 46 B；`manifest.webmanifest` 200 `application/manifest+json` 18 B；正文逐字与夹具一致 | PASS | `curl -i :60468/assets/app.js`、`.../assets/langs/zh.js`、`.../favicon.svg`、`.../manifest.webmanifest`；四个夹具文件 `wc -c` 分别 18/18/46/18 |
| 3 | 编码斜杠 / 符号链接 / 白名单 / 缺失都 404 且不泄漏 | 五条全 404 且 `Content-Length: 0`：`assets/..%2f..%2fsecret.txt`、`assets/../secret.txt`、`assets/leak.txt`（符号链接）、`assets/x.bin`（白名单外）、`assets/nope.js`；正文扫描无 `TOPSECRET`、无 `shell-fixture` | PASS | 同一进程：`curl -i --path-as-is ':60484/assets/..%2f..%2fsecret.txt'`、`curl -i --path-as-is ':60484/assets/../secret.txt'`、`curl -i :60484/assets/leak.txt`、`curl -i :60484/assets/x.bin`、`curl -i :60484/assets/nope.js` 均 `404`；九条路径正文 `case` 扫描无泄漏命中 |
| 3 | `/nope`、`/assets/` 无 token 401 | `/nope` 401 `UNAUTHORIZED`；`/assets/` 401 `UNAUTHORIZED` | PASS | `curl -i :60484/nope`、`curl -i :60484/assets/` → 均 `401` |
| 3 | `/assets//x`、`/assets/app.js/` 免 token 但 404 | 两条均 404、`Content-Length: 0`，未带 token 即未触发 401 | PASS | `curl -i --path-as-is ':60484/assets//x'`、`curl -i --path-as-is ':60484/assets/app.js/'` → 均 `404`（无 `Authorization`） |
| 4 | 三种来源拒绝 403；POST 401/405；API 401/200 正确 | `Origin: https://evil.example` 403 `FORBIDDEN`；`Origin: null` 403；`Sec-Fetch-Site: cross-site` 403；无 token `POST /assets/app.js` 401；带临时 token 的 `POST /assets/app.js` 405 + `Allow: GET, HEAD` + 空正文；`/sessions` 无 token 401、带 token 200 `{"sessions": []}` | PASS | 同一进程：`curl -i -H 'Origin: https://evil.example' :60503/`、`-H 'Origin: null'`、`-H 'Sec-Fetch-Site: cross-site'`；`curl -i -X POST :60503/assets/app.js`；`curl -i -X POST -H "Authorization: Bearer <临时 token>" :60503/assets/app.js`；`curl -i :60503/sessions` 与带 token 版 |
| 5 | 四种坏目录退出码 2 + `INVALID_ARGUMENT`，且先于 bind | 不存在路径 → 2 + `--static-dir 不存在`；普通文件 → 2 + `不是目录`；空目录 → 2 + `缺少 index.html`；`index.html` 指向根外 → 2 + `指向目录外`。占用端口（先 socket listen）+ 坏目录 → 2，detail 指向静态目录而非绑定失败；对照（占用端口 + 好目录）→ 2 且 detail 为 `绑定失败…address already in use`，证明静态校验先于 bind | PASS | 四例均 `MINIHNS_HOST_TOKEN=<临时 token> uv run python -m mini_harness.cli.main host --http --workspace $work --session-dir $work/sessions --port 60515 --static-dir <坏目录>`，`echo $?` → 2，stderr 均含 `INVALID_ARGUMENT`；占端口用例同命令换 `--static-dir $work/no-such-dir`；对照换 `--static-dir $work/static` |
| 全局 | 静态请求后 `sessions` 目录无新日志 | 每场结束与全部场次结束后 `sessions` 均为空目录（`total 0`），无新建日志 | PASS | 场内与场末 `ls -la $work/sessions` → `total 0`；`$work` 为 `mktemp -d` 临时目录 |

## 判决规则

- 任一场 FAIL：本 change 不得归档、不得合入 `main`。
- 观察表必须由执行者填完；只写结论不写证据视为未完成。
- 需要人判断的只有「浏览器首屏观感」；本 change 没有真实壳，**不需要人专场**。

## 执行记录

- 执行者：独立 UAT 代理（非实现者）；判决：独立作出。
- 环境：macOS 本机 loopback；仓库根 `/Users/vincento/work/develop/mini-harness`；分支 `change/host-static-assets`。
- 夹具：`work=$(mktemp -d /tmp/uat-host-static.XXXXXX)`（本次为 `/tmp/uat-host-static.RzFecI`），按场 0 原文建 `static/`、`sessions/`、`secret.txt` 与 `leak.txt` 符号链接；未写仓库。
- Token：`MINIHNS_HOST_TOKEN` 用临时随机值（48 hex，≥32 字符），仅存于临时文件，未写入本文件、未出现在报告中。
- 端口：每场用 python socket 取空闲端口，实测依次为 60462 / 60468 / 60484 / 60503 / 60515；场 3 与场 4 复用场 2 已起的同一进程（场 2 进程在场 3 前已被执行环境回收，故场 3 重新起同配置进程，路由配置一致）。
- 代理：全部 curl 加 `--noproxy '*'`，不采信环境 `HTTP_PROXY`；HEAD 用 `curl -I`，编码斜杠与异常形状用 `--path-as-is`。
- 收尾：每场结束 `kill` 掉 host 进程并 `wait`；场 5 的占端口用例用独立 python socket 先 `listen` 再启动 host，结束后关闭。
- 与预期的观察偏差：无。唯一方法性说明是执行环境的沙箱会在单次命令结束后回收后台进程，因此每个场次把「启动 → 探测 → 收进程」放在同一次 shell 调用内完成，不影响判据与结论。
- **总判定：全部 PASS（场 1–5 与全局行均 PASS），无 FAIL、无 BLOCKED。**
