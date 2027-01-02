## ADDED Requirements

### Requirement: 控制面上游客户端不继承环境代理

控制面发往 `--upstream` 的 httpx 客户端 SHALL 以 `trust_env=False` 构造：进程环境里的 `HTTP_PROXY` / `HTTPS_PROXY` / `ALL_PROXY` / `NO_PROXY` 与 netrc MUST NOT 影响控制面的上游请求。设了环境代理的机器上，上游请求 SHALL 仍直连 `--upstream` 指向的地址，MUST NOT 交给代理。控制面 MUST NOT 因此新增显式代理参数或 CLI flag——经代理访问上游属另开一份 ADR 的事。

环境代理不可达时 MUST NOT 变成 `502 UPSTREAM_UNAVAILABLE`：该错误词只表示 `--upstream` 自己不可达。上游可达但返回错误时 MUST NOT 用 `502` 覆盖，与既有「上游不可达是控制面自己的错误」一条同口径。

#### Scenario: 设了打不通的系统代理仍直连上游

- **WHEN** 进程环境里 `HTTP_PROXY` 与 `HTTPS_PROXY` 指向一个打不通的代理（`http://127.0.0.1:1`）且 `NO_PROXY` 为空，经控制面请求 `/api/health`
- **THEN** 上游收到该请求并按自己的语义回应（此处 `200`），控制面原样回传，MUST NOT 返回 `502 UPSTREAM_UNAVAILABLE`

#### Scenario: 上游自己不可达仍是 502

- **WHEN** 进程环境里没有设任何代理，上游 host 未监听，经控制面请求 `/api/sessions`
- **THEN** 返回 `502`，正文是 `UPSTREAM_UNAVAILABLE` 的 JSON 信封——关掉环境代理不改变这一条
