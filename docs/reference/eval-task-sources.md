# E1 任务集来源与适配

**状态**：2026-12-02，新增三个按公开评测集形状自建的任务。它们是**形状参照**，不是任何公开数据集的原始子集；结果不可与公开榜单直接比较。

## 三类任务与代表数据集

### 日常办公任务

- **OfficeBench**：Benchmarking Language Agents across Multiple Applications for Office Automation，<https://arxiv.org/abs/2407.19056>；在线评测集（WPS）标注 2267 用例、9 大办公场景，<https://officebench.wps.cn/datasets>。
- 原始形态：Word / Excel / PDF 等多应用长程操作，依赖 GUI 与组合动作空间。
- **mini 适配**：`office-quarterly-report` 用 CSV + 口径说明 → Markdown 汇总报告，只走文件工具；判定计算值、读取覆盖与「只新增 report.md」。GUI 与多应用切换不测。
- 另有 Workspace-Bench（<https://arxiv.org/pdf/2605.03596>）关注大文件依赖的工作区任务，作为后续扩展参考。

### 多步知识检索

- **MuSiQue**：2–4 跳组合问题，<https://arxiv.org/abs/2108.00573>。
- **FRAMES**：多文档、多跳、含数值推理的 RAG 评测，<https://arxiv.org/abs/2409.12941>。
- **GAIA**：466 题（验证集 165 题公开答案），需要工具与多步推理，<https://arxiv.org/abs/2311.12983>。
- **mini 适配**：`multi-hop-supply-chain` 用四份本地文档（订单 → SKU → 供应商 → 运输）做四跳链式推理，要求 SKU、预计到达日、延误天数与结论；不测网页检索。
- 说明：未使用这些数据集的原始题目与答案；任务文本自建，避免版权与答案泄漏。

### 智能客服对话

- **τ-bench**：模拟用户 + 领域 API + 政策文档，比较会话结束后的数据库状态，<https://arxiv.org/abs/2406.12045>，<https://taubench.com/>；后继 τ²-bench 增加双控环境。
- **mini 适配**：`support-ticket-triage` 用政策文档 + 单条工单转写 → 判定升级/退款并起草回复；判定升级依据、照片要求、拒付风险与「不承诺退款」。
- 差异：没有多轮用户模拟器与 API 数据库，因此不测对话动态与最终数据库状态；只测政策约束下的单轮决策与回复要点。

## 取用范围

- 每类 1 个任务，共 3 个；`split` 均为 `held-in`，不冒充 held-out 泛化结论。
- mock 报告在 `docs/verification/eval/2026-12-02/mock/`；真实端点报告在 `docs/verification/eval/2026-12-02/<task>/`（2026-12-02 经用户授权，qwen3.8，3/3 success）。
- 新任务不改变 E1 的定位：不进门禁、不进 CI、不作模型排名（ADR-0034）。

## Terminal-Bench 2.0（真实题目，非自建）

- 来源：Terminal-Bench 2.0 数据集 `terminal-bench/terminal-bench-2`（89 题，<https://github.com/laude-institute/terminal-bench>），2026-12-02 用 `harbor download` 拉到本地 `/tmp/tb2/terminal-bench-2/`。任务文本、镜像、`tests/` 都是原始内容，未改写。
- 适配差异：`scripts/eval/tb2_docker.py` 不走 Harbor 编排，只用本地 Docker 起题目镜像；为让 `minihns` 能跑，镜像里额外装 Python/`uv` 与本地构建的 wheel，这不属于题目本身。成功判定读容器内 `/logs/verifier/reward.txt`，因为题目 `test.sh` 的退出码恒为 0。
- 已跑的样本（qwen3.8-27b）。2026-12-02 起同题重复 n=3，报告落 `docs/verification/eval/2026-12-02/tb2-n3/`：

| 任务 | 成功 | pass^3 | steps（mean，min–max） | cost_usd（mean / sum） |
|---|---|---|---|---|
| `fix-git`（easy） | 2/3 | 否 | 14（12–15） | 0.012 / 0.036 |
| `crack-7z-hash`（medium） | 1/3 | 否 | 33（31–37） | 0.084 / 0.252 |
| `prove-plus-comm`（easy） | 3/3 | 是 | 7（4–9） | 0.006 / 0.019 |

- 失败归因（不能都算模型能力）：
  - `fix-git` 失败那次是 verifier 的 Debian 源返回 502，`reward` 缺失，agent 本身正常完成；
  - `crack-7z-hash` 两次是 `PROVIDER_ERROR`（OpenRouter 侧），一次成功；单次 pass/fail 不可复现，必须看分布；
  - `prove-plus-comm` 首轮全部 `OUTSIDE_WORKSPACE`：该镜像把题目放在 `/workspace`，runner 原先写死 `/app`；加 `--workspace /workspace` 后 3/3，失败证据留在 `tb2-n3/prove-plus-comm-pre-fix/`。
- 成本口径：以上所有完成 trial 的 `cost_source` 均为 `provider_bill`（OpenRouter `usage.cost`），不是单价估算。
- `cobol-modernization`（easy，20 分钟专家时间）：单次 40 步上限用尽，未产出 `program.py`，reward=0；模型把预算花在联网查 GnuCOBOL 源码上。
- 这些结果只作本 harness 的难度探针，不与公开榜单排名比较；n=3 仍不足以得出模型能力结论。

## GAIA validation 子集（真实题目）

- 来源：HuggingFace `gaia-benchmark/GAIA`，revision `682dd723ee1e1697e00360edccf2366dc8418dd9`，split `validation`（165 题）。数据集是 **gated**，访问需账号接受条款；仓库不转存题目与附件，只提交 manifest 哈希。
- 选题（6，L1/L2/L3 各 2）：`f918266a…`（运行附件 Python 得数值）、`389793a7…`（文本布局推塔数）、`7cc4acfa…`（Excel 城市销售额比较）、`076c8171…`（Excel 相对租金最低的商户类型）、`9b54f9d9…`（zip 内 Excel + XML 找唯一食物）、`9e1fc53b…`（纯逻辑推理，无附件）。
- 适配差异：只选**本地附件或纯推理解**可解的题，不选必须联网的题；答案写到 `answer.txt`，判定沿用官方 leaderboard `scorer.py` 的 `question_scorer`（数字去 `$ % ,`、列表按 `, ;` 切分后逐项、字符串去空白/标点/小写）。
- `oracle: absent`：GAIA 不提供公开参考解，6 题在 `meta.json` 标注原因；`--validate-tasks` 跳过 oracle，但 `--mode null` 必须失败。
- 许可证：数据集条款禁止转发 validation / test 集；缓存只在本地，入库的只有 manifest、适配脚本与结果报告。

## τ-bench retail 子集（真实题目）

- 来源：<https://github.com/sierra-research/tau-bench>，pinned commit `59a200c6d575d595120f1cb70fea53cef0632f6b`，split `test`（115 题），MIT。
- 选题（6）：官方索引 `17, 61, 73, 75, 86, 88`，覆盖 `modify_pending_order_address` / `modify_pending_order_items` / `return_delivered_order_items` / `exchange_delivered_order_items` / `cancel_pending_order` / `modify_user_address`；全部 `outputs == []`。
- 适配差异：**单轮**输入（官方 instruction 原文进 `request.md`），不接多轮用户模拟器；工作区放 `policy.md`（官方 `wiki.md`）、`db.json`、`request.md` 与本地 `db.py`，agent 用 `python db.py <tool> '<json>'` 调用**同版官方工具**改库；`check.py` 用官方 `consistent_hash(to_hashable(db))` 比对最终 DB，不判对话动态与模型自述。
- `oracle/solve.py` 把生成时算出的 gold 终态 DB 复制到工作区，证明任务可解；`--mode null` 用初始 DB 必然失败。

## 外部子集的跑法

```bash
uv run python scripts/eval/external/fetch_tau.py
set -a && . ~/.config/minihns/hf.env && set +a
uv run python scripts/eval/external/fetch_gaia.py
GEN=$HOME/.mini-harness/eval-cache/generated
uv run python scripts/eval/run.py --validate-tasks --tasks-root $GEN/tau-bench-retail
uv run python scripts/eval/run.py --task all --mode real --tasks-root $GEN/tau-bench-retail --repeat 3 ...
```

- 生成前逐文件校验 manifest 的 sha256；不符拒绝运行。`--write-manifest` 只用于维护者首次生成 manifest。
- 结果与公开榜单不可直接比较；n≥3 只给本 harness 的分布信号。

## 任务内容指纹与有效性

- **digest 口径**：sha256 覆盖 `prompt.md`、`workspace/` 下全部文件、`check.py`，按 POSIX 相对路径排序后串接；不覆盖 `meta.json`、`mock.json`、`oracle/`。改措辞 / fixture / check 必变；改 oracle 不变。
- **存放位置**：`meta.json` 只放 `version`（任务语义/格式版本）；digest 由 runner 现算，写 `validation.json` 与每次运行的 `report.json`，`--compare` 在两侧不一致时拒绝。
- **有效性两条基线**：`oracle/solve.py` 证明任务可解（隔离 workspace 执行后 check 退出 0），`--mode null` 证明不做不会过（不调模型与工具，check 必须非 0）。两者都不进四道门禁。
