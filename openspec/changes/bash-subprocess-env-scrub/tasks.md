# Tasks

## 1. 实现

- [x] 1.1 敏感名匹配改词边界（seam ②）：先写判据——`MONKEY` / `KEYSTONE` / `TOKENIZERS_PARALLELISM` 必须保留、六类漏网名必须剔除；再实现 `_SENSITIVE_ENV_NAME` 的片段边界（不用子串、不用 `\b`）
- [x] 1.2 `HOME` / `LANG` 保留判据（seam ②）：先写判据——子进程 `env` 输出逐行含 `HOME=<宿主值>` 与 `LANG=<宿主值>`；实现侧不改（判据补的是覆盖缺口，变异 M1 证明它会红）
- [x] 1.3 `PATH` 断言改逐行（seam ②）：`"PATH=" in output` → `"\nPATH=" in "\n" + output`，`LD_LIBRARY_PATH=` 不再能满足
- [x] 1.4 六类漏网名各一条判据（seam ②）：`GOOGLE_APPLICATION_CREDENTIALS` / `DOCKER_AUTH_CONFIG` / `GITHUB_PAT` / `KUBECONFIG` / `SSH_AUTH_SOCK` / `AZURE_CLIENT_CERTIFICATE`，单元层与子进程层各断言一次
- [x] 1.5 两条起进程路径同口径的判据（seam ②）：受限 `exec` 路径（假 `WriteDenyProvider`）的 `env` 输出同样不含敏感名

## 2. 文档账

- [x] 2.1 ADR `0068`：`bash` 子进程按「名字片段 + 词边界」剔除凭据变量，取代 ADR-0046；0046 标 `status: superseded by ADR-0068`
- [x] 2.2 `docs/CURRENT.md`：「子进程环境未清理」改为已关闭（C 账条数与正文一并改口）
- [x] 2.3 本 change 落盘（proposal / design / specs / tasks / 契约 / UAT 骨架）

## 3. 门禁

- [x] 3.1 `uv run --frozen pytest tests/test_command_runner.py -q` 8 passed
- [x] 3.2 `uv run --frozen ruff check src tests`、`uv run ruff format --diff src tests` 退出码 0
- [x] 3.3 `uv run --frozen mypy --strict src` 退出码 0
- [x] 3.4 `uv run --frozen pytest -q` 全量（记录见提交信息）
- [ ] 3.5 `openspec validate --all --strict`：**本沙箱不可用**（`uv run openspec` 无此依赖、PyPI 无 `openspec`、npm 的 `openspec` 是 0.0.0 空包），未能执行；归档前须在有该 CLI 的机器上补跑

## 4. 收尾（change 末尾固定）

- [ ] 4.1 真实端点验收：真实 provider 跑一场「让模型执行 `env`」的会话，核对工具结果里没有宿主凭据名与值；记 `docs/verification/bash-subprocess-env-scrub-real-endpoint.md`（**未做**：本沙箱无 provider 密钥）
- [ ] 4.2 UAT 验收（独立代理跑与独立判决，非实现者；场次手册 `docs/verification/bash-subprocess-env-scrub-uat.md`，propose 时已立骨架）（**未做**）
- [x] 4.3 变异测试一轮：M1（剔除 `HOME`/`LANG`）、M2（退回子串）、M3（砍掉新增词根）三条全部被杀死，还原后回基线；记 `docs/verification/bash-subprocess-env-scrub-mutation.md`
- [ ] 4.4 Learning Gate：教训写进 `docs/lessons.md` 收件箱，无可晋升写 `NO-PROMOTION`（**未做**）
