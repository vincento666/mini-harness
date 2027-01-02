# Tasks: web-client-trust-env

> 定案：给 `create_app` 的 lifespan 上游客户端加 `trust_env=False`，口径同 ADR-0006 第 2 条与 08 契约 TOOL-3
> （设 `HTTP_PROXY=http://127.0.0.1:1` 仍直连目标）。不改契约面、不加显式代理开关。

## 1. 判据与实现

- [x] 1.1 seam ⑥：`tests/test_cli_web.py::test_web_client_ignores_environment_proxy`——环境
      `HTTP_PROXY` / `HTTPS_PROXY`（大小写各一）指向 `http://127.0.0.1:1`、`NO_PROXY` 显式清空，
      经控制面请求 `/api/health` 仍 `200` 且上游恰好收到 1 个请求
- [x] 1.2 实现：`src/mini_harness/cli/web.py` 的 lifespan 客户端加 `trust_env=False`（一行注释说明口径出处）
- [x] 1.3 反向判据实测：去掉 `trust_env=False` → 该用例红（`502 UPSTREAM_UNAVAILABLE`），还原 → 绿

## 2. 收尾

- [x] 2.1 真实端点验收（真 host + 真 web、设系统代理跑一遍）——证据 `docs/verification/web-client-trust-env-real-endpoint.md`（§9 是 rebase 到 `origin/main@6917a46f` 后的独立复跑：真实 openrouter 上游三情形矩阵 + 端到端 web→host→真实模型 201/202，模型答「收到」）
- [ ] 2.2 UAT 验收（独立代理跑与判决；场次手册 `docs/verification/web-client-trust-env-uat.md` 未立，本 change 未归档）
- [ ] 2.3 变异测试一轮（记录 `docs/verification/web-client-trust-env-mutation.md`）
- [ ] 2.4 Learning Gate
