# e1-container-resources — UAT 场次手册

**状态**：2026-12-02 独立执行代理完成三场，判决见 `docs/verification/e1-container-resources-judgment-independent.md`；证据见 `docs/verification/e1-container-resources-uat-evidence/`。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 同一 TB2 任务 1x / 3x 各 3 次 | env 与结果差异被记录 | 资源字段是否够解释 |
| 2 | 停 docker 后跑 | `infra_error>0` 且不记为模型失败 | 是否还能信 success |
| 3 | 人读报告 | 能区分没跑成与跑失败 | 是否需要重跑策略 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | 2026-12-02 | 独立执行代理 | 审计 `e1-container-resources-evidence/{1x,3x,1x-repeat3,3x-repeat3}`；并复跑 `tb2_docker.py --resources 1x --max-steps 30`（out=`uat-evidence/scene1/fresh-1x`） | 既有 1x=`cpu 1.0/2048m`、3x=`cpu 3.0/6144m`，digest 均非空、infra_error=0；复跑 exit 0、env 五键齐全、infra_error=0、success=true（18 steps） | PASS |
| 2 | 2026-12-02 | 独立执行代理 | `tb2_docker.py --resources 1x --max-steps 30 --docker-binary /bin/false`（out=`uat-evidence/scene2`） | exit 3；`success=false`、`infra_error=1`、`infra_reason=docker_unavailable`、`infra_red=true`；metrics 全 0、cost/stop_reason/final_answer 为 null，未记为模型失败 | PASS |
| 3 | 2026-12-02 | 独立执行代理 | 人读 1x/3x 报告与 repeat3 汇总（副本在 `uat-evidence/scene3/`） | 能区分「没跑成」（infra_error=1、agent exit=-1、metrics 全 0）与「跑失败」（infra_error=0、verifier exit=1，如 3x trial-3）；倍率可由 `resources`/`env` 辨认；1x 3/3 vs 3x 2/3 属 n=3 波动，阅读应以 pass^k + infra_red 为准，不建议自动重跑 | PASS WITH FINDINGS |
