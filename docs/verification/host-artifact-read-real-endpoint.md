# host-artifact-read：真实端点验收（完成判据的第二半）

**日期**：2026-12-08。**性质**：真实 host 子进程 + 真实 HTTP；会话用 mock provider 创建
（本 change 不经过模型，判据与模型无关）。**环境**：macOS loopback，aiohttp 3.14.5，
临时 token；工作区、会话目录、静态目录都在临时目录。

## 夹具

工作区含 `docs/a.md`、`page.html`（带 `<script>`）、`pic.svg`、`img/x.png`、`raw.bin`、
`.env`、`Makefile`；根外 `secret.txt` 内容 `TOPSECRET`，`ws/leak.txt` 是指向它的符号链接；
`--session-dir` 故意设为 `ws/.sessions`（在工作区内）。

## 实测（活会话）

| 请求 | 结果 |
|---|---|
| `GET .../artifacts/docs/a.md` 无 token | 401 |
| `GET .../artifacts/docs/a.md` 带 token | 200 `text/plain; charset=utf-8` |
| `GET .../artifacts/page.html` | 200 `text/plain; charset=utf-8` |
| `GET .../artifacts/pic.svg` | 200 `text/plain; charset=utf-8` |
| `GET .../artifacts/.env` / `Makefile` | 200 `text/plain; charset=utf-8` |
| `GET .../artifacts/img/x.png` | 200 `image/png` |
| `GET .../artifacts/raw.bin` | 415 |
| `GET .../artifacts/nope.md` | 404 |
| `GET .../artifacts/docs`（目录） | 404 |
| `GET .../artifacts`（空路径） | 404 JSON |
| `GET .../artifacts/..%2f..%2fsecret.txt` | 400；响应中 `TOPSECRET` 0 次 |
| `GET .../artifacts/leak.txt`（符号链接） | 400 |
| `GET .../artifacts/a%00b.md` | 400 |
| `GET .../artifacts//x` / `a.md/` | 400 |
| `GET .../artifacts/.sessions/<sid>.jsonl` | 403；响应中 `session/start` 0 次 |
| `POST .../artifacts/docs/a.md` 无 token | 401 |
| `POST .../artifacts/docs/a.md` 带 token | 405，`Allow: GET, HEAD`，空正文 |
| `HEAD .../artifacts/docs/a.md` | 200（wire 上无 body，自动化用例覆盖） |
| 未知 32 位 id | 404 `SESSION_NOT_FOUND` |
| `..` 作 id（`--path-as-is`） | 400 `INVALID_ARGUMENT` |
| `GET /`（同进程静态路由） | 200 |

## 已结束会话

独立 `--session-dir` 下用 `run --provider mock` 造一条有 `session/end` 的会话，再启动 host，
`--workspace` 指向**另一个**目录：

```text
ended=2b6d5a983c34421893eb2164d7305e5f status=200
done
```

证明索引分支用日志里的 workspace，而不是 host 的默认 workspace。

## 结论

判据全部按规格兑现；session-dir 拒绝、主动内容降级、越界 400 / 缺失 404 / 类型 415、
405 + Allow、静态回归都由真实进程与真实 HTTP 覆盖。
