# 决策页（一页）

- 原文与出处见同目录 `decision-quotes.md`；本页的「判断 / 理由 / 建议」是我的判断，不是原文。
- 只读：未改仓库、未推送。

## 1. D4：一句话与它卡住的东西

**一句话**：模型分层只能是部署配置里的静态白名单（`[team.presets.*]`，默认关闭）；工具面永不接受 `model`/`tier`/`auto`，不做选择函数、不做 fallback、不按难度升降级，模型与权限/工具解耦。

**卡住什么**：Phase 3 的开工条件写的是「D4/D10 拍板」；D4 与 D10 现在都还是「待拍板」，所以 **Phase 3 整体不能开 change**——具体卡住 `team-model-tiering`（3.3 整节）与 Phase 3 里程碑。

## 2. workbench PR #1 死锁：三路各一行

| 路 | 做法 | 代价 |
|---|---|---|
| 主案（单 PR） | 把 PR #5 已验证的树（`gates.yml` + #3 + #4 的 8 个测试）直接开一支 PR 进 `main` | 跳过「trial 先行」；9 文件 227 行，workflow 与测试修复绑在一个 PR，评审面变大 |
| 备选（2 支 PR，合规优先） | 两个测试提交 rebase 到 `trial/agent-rd@a032e75`（trial 自带 `gates.yml`，故有 check）→ 绿后进 trial → 再一支 `trial → main` 带上 workflow + 测试 | 多一轮 CI（≈1.5 分钟）+ 一支 PR；`main` 上 check 名晚一步出现 |
| 明确否决 | 用 `continue-on-error` 或「先把 windows 设成非必需」绕 | `main` 长期黄灯，且制造假绿 |

我的判断：主案的唯一实质代价是流程口径（不是技术风险），值得为「先让 check 名存在」付；否决项不可取。

## 3. `simplification.md` 13 项：判类

| 项 | 判 | 一句理由 |
|---|---|---|
| D1 规格双源 → 单源 | 需用户批 | 改「哪份是行为真源」，且与「`specs/013/spec.md` 是已接受合同、不得改写」相抵 |
| D2 删 `loop/automation-spec.md` | 纯记录债，agent 可做 | 34 行自陈「不是调度器」，字段全 `UNRESOLVED`，`FLOW.md` 已有同义段 |
| D3 拆 `check-loop.py` 1409 → ≤350 行 | 需用户批 | 删的是门禁检查本身，削弱执行器；且要求先逐项留控制证据 |
| D4 删 `VERIFIERS.md` 非注册表内容 | 纯记录债，agent 可做 | 只留命令注册表，豁免挪进对应 `report.md`，不改任何判据 |
| D5 删 4 个纯流程 change 目录正文（27 文件） | 需用户批 | 删的是已接受的历史合同正文，须先立 ADR 承接裁决，链断难回看 |
| D6 删 `.omx/drafts/` 7 份草稿 | 纯记录债，agent 可做 | 结论已进 `docs/prd/`，前置只是一次 `grep` 引用检查 |
| D7 Lessons「无执行器即降级」 | 需用户批 | 改的是流程规则（什么能进 Active），属于门禁口径变更 |
| M1 三次独立复核 → 两次 | 需用户批 | 减少一道验证，直接影响交付证据强度 |
| M2 三次人审 → 一个批次窗口 | 需用户批 | 改人审节律与审批权归属，属 L3 |
| M3 `TODO.md` 产品缺陷行 → 产品 backlog | 纯记录债，agent 可做 | 只是把 8 行挪到产品 backlog 并留指针，不改内容 |
| M4 `hooks/README.md` 并入 `FLOW.md` + 脚本头注释 | 纯记录债，agent 可做 | 同一件事三处写，合并后信息不丢 |
| M5 `FLOW.md` / `VERIFICATION.md` 重复段各留一处 | 纯记录债，agent 可做 | 规则留 FLOW、方法留 VERIFICATION，各自留一行指针 |
| M6 evidence 六子目录 → 一索引 + 90 天保留期 | 需用户批 | 牵涉删证据文件与保留期政策，属留档口径 |

汇总：**6 项 agent 可直接做（D2/D4/D6/M3/M4/M5，全是记录/索引搬迁）**，**7 项需用户批（D1/D3/D5/D7/M1/M2/M6，都动到真源、门禁、历史合同或留档政策）**。

## 4. 三条待决：还算不算数

| 项 | 还算数？ | 建议 |
|---|---|---|
| N3 明文字段 vs 随记录 | **算数**。`payload` 明文那条被宿主 400 封死（`provider_id` 与 `reasoning_effort` 互斥）；记录那条的补丁不在 exp（exp 的 `Composer.tsx` 连 `applyModel` 都没有），分支 `change/shell-reasoning-effort@669988d` 仍在远端 | 走「缺陷修复自助 PR」：重基到当前 shell 基线后开 PR；它不是 OpenSpec change，就在 PR 正文里写明「不走 change」与残余缺口（P4/P5） |
| structured-receipt 取哪版 | **「取哪版」已事实上结清，change 本身仍算数**。exp 树里就是 `eff6788` 的「部分完成」版（`docs/verification/subagent-structured-receipt-real-endpoint.md:3`），R1 那份「PASS」说法不在树里 | 认 `eff6788` 版为准、R1 patch 作废；**它没有被 Phase 1 收口覆盖**——C-09 补的是 1.1 的记录与真实端点，1.3 的 `PROVIDER_ERROR`（需故障注入）仍是独立缺口，不补就不能归档 |
| credentials 两份留哪份 | **算数，且现在是两份实现加本地一份**：`change/credentials-provider-impl@6d2400d` 与 `change/credentials-provider-impl-v2@002f731` 同出 `e2f4ef1`、互不包含 | 先做一次 diff 评审再定；倾向留 **v2（`002f731`，三提交、交接记「已在远端且验收 PASS」）**，impl 与本地 patch 归档作废——但 v2 是否漏掉 impl 的能力要由 diff 说话，不靠叙事 |
