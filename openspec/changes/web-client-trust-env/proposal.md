# web-client-trust-env：proposal

> 需求来源：`src/mini_harness/cli/web.py:288` 的上游 httpx 客户端没有 `trust_env=False`，httpx 默认 `trust_env=True` 会继承进程环境里的 `HTTP_PROXY` / `HTTPS_PROXY` / `ALL_PROXY` / `NO_PROXY` 与 netrc。设了系统代理的机器上（本机指向 `127.0.0.1:7897`），控制面发往 `--upstream` 的请求会被交给代理；CI 三端不设代理，所以不复现。
> 基线：`origin/main@17a81158`。分支 `change/web-client-trust-env`。本 change 只做这一项。

## 现状：四个 httpx 客户端里只剩这一个吃环境代理

| 客户端 | 位置 | `trust_env` |
|---|---|---|
| provider 适配器 | `src/mini_harness/provider/openai_compat.py:297`、`:772` | `False`（ADR-0006 第 2 条） |
| schedule 工具 | `src/mini_harness/tools/schedule_tools.py:140` | `False`（08 契约 TOOL-3） |
| host 的 schedule 代理 | `src/mini_harness/cli/host.py:688` | `False` |
| **web 控制面上游** | `src/mini_harness/cli/web.py:288` | **默认 `True`** |

两处后果：

1. **反代请求可能经环境代理出去。** 代理不可达时，上游错误被伪装成控制面自己的 `502 UPSTREAM_UNAVAILABLE`——诊断指向 `--upstream`，实际坏的是代理。
2. **ADR-0006 第 2 条那次故障会落在控制面启动期。** 本机 `NO_PROXY=localhost,127.0.0.1,::1,[::1]` 时，httpx 在**构造客户端**时抛 `httpx.InvalidURL: Invalid port: ':1]'`（2027-01-01 在本仓库当前 httpx 上实测复现）；它不是 `httpx.HTTPError` 的子类，`dispatch` 里对 `httpx.TransportError` 的捕获（`web.py:360`）也接不住。

## 改什么

`create_app` 的 lifespan 客户端加 `trust_env=False`（一个参数），并补一条 seam ⑥ 黑盒判据：进程环境里给一个打不通的 `HTTP_PROXY=http://127.0.0.1:1` 且显式清空 `NO_PROXY`，经控制面请求 `/api/health`，上游仍收到该请求并回 `200`。

## 不做什么

- 不动另外三个已经 `trust_env=False` 的客户端（provider / schedule 工具 / host schedule 代理）。
- 不改契约面：`--upstream` 形状、CLI flag、事件类型、错误词、`protocol` 全部不变；不新增运行时依赖。
- 不给控制面加显式代理开关——要支持「经代理访问上游」得新开一份 ADR，ADR-0006 第 2 条已写明这条代价。
- 不改 ADR-0006 文本、不重新裁决：它记的覆盖范围是 `src/mini_harness/provider/`；本 change 只是把同一口径用到控制面这一处，不改写已裁结论。

## 判据

1. seam ⑥ `tests/test_cli_web.py::test_web_client_ignores_environment_proxy`：`HTTP_PROXY` / `HTTPS_PROXY`（大小写各一）指向 `http://127.0.0.1:1`、`NO_PROXY` 显式清空 → 控制面 `/api/health` 仍 `200`，上游恰好收到 1 个请求。`NO_PROXY` 必须清空，否则上游主机被豁免、环境代理本来就不生效，这条判据杀不死 `trust_env=True`。
2. 反向（变异）判据：去掉 `trust_env=False` 该用例变红——实测得 `502 UPSTREAM_UNAVAILABLE`，改回即绿。

## 影响面与回滚

- 行为变化只发生在「进程环境里设了代理」的机器上：那里从「经代理」变成「直连 `--upstream`」。CI 三端无代理，行为逐字节不变。
- 代价与 ADR-0006 第 2 条同：处在公司代理之后、且 `--upstream` 只能经代理到达的部署会连不上；那需要显式代理能力，属另开 ADR 的事。
- 回滚 = 还原一个参数；无数据迁移、无协议面。

## 规模

`src/mini_harness/cli/web.py` +4/−1（含一行注释），`tests/test_cli_web.py` +36；openspec change 目录 3 个文件（proposal / tasks / spec delta）。
