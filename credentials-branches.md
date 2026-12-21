# 凭据栈八支对照（只读核对，2026-12-21）

结论先行：

1. 八支构成一条主栈 `A1 → A3 → A2 → B1a → B1b → B2-split → D3`，另有一支 `C` 从 `A2` 并列切出；共同基点是 `change/credentials-provider@a71a3fc`（规格文档分支），其下是 `exp/agent-team-0.1.5@edba530`。
2. **八支全部不在 `exp/agent-team-0.1.5@6c8bd91` 里**：exp 树上没有 `src/mini_harness/credentials.py`，也没有任何 `openspec/changes/credentials-provider*`；八支与 exp 的分叉点是 `edba530`，exp 之后已前进 86 个提交。
3. 代码判据层面，八支都拿到过独立验收的 `PASS`（B2-split 是修两轮后才 PASS，C/D3 为最终 PASS）；但**收尾四项（真实端点 / UAT / 变异 / Learning Gate）与 `openspec validate --all --strict` 八支都没跑齐**，按仓库规则都还不能归档进 `main`。
4. 持久化已覆盖（受管凭据文件 0600 + `providers.json` v2 + v1→v2 迁移 + `.bak`）；热更新只覆盖「下一次解析」（新会话 / 切模型 / resume / `/models`），**已建会话不会热换 key**（F4 明确不做 watcher）。
5. 对 #8「接入外部 apikey 无法选择模型和思考强度」：key 的保存/持久化/解析/遮蔽这条链基本齐了，**思考强度整条零覆盖**（在另外三支 reasoning-effort 分支上），跨 provider 切模型的凭据在 `change/model-switch-error`，且八支都还没进 exp / main。

## 一、栈形（`git log --format=%P` 实测）

```
exp/agent-team-0.1.5@edba530
└─ a71a3fc  change/credentials-provider（规格：proposal/design/tasks/spec delta，3 提交）
   └─ 9d77828  A1
      └─ 6df1d56  A3
         └─ 733034e  A2 接线
            └─ de42df2  A2 tip（O4 修复）
               ├─ d87e172  B1a
               │  └─ 937bc21  B1b
               │     └─ 30108b4  B2 迁移
               │        └─ 261aa76  B 修复 1（F-1/F-2/D-1/D-2）
               │           └─ 4362c7c  B 修复 2（F-1 残留）
               │              └─ d99f342  B2-split tip（判据补齐）
               │                 └─ 0d89edd  D3（keychain seam）
               └─ c0882cf  C 1.1-1.3
                  └─ 83bc483  C 修复（C-01/C-02）
                     └─ 2b86fe7  C tip（I-1/I-2 判据）
```

C 与 B 并列，互不依赖；D3 依赖 B2-split 的修复后基线（`d99f342`），不是 D/D2 原分支。

## 二、八支对照表

改动口径均为 `git diff --numstat <父支 tip>..<HEAD>` 求和（多提交支给分支累计，并在「依赖」列注明提交拆分）。

| 支 | 分支 @ HEAD | 提交标题 | 改动（文件 / +增 −删 = 合计） | 解决什么（人话） | 依赖 | 验证状态与依据（PASS 判据） | 已进 exp@6c8bd91 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | `change/credentials-provider-a1` @ `9d77828` | feat(credentials): 受管凭据读路径——三层解析、YAML 子集、dotenv 与权限判定（tasks 1.1-1.2 读侧） | 2 / +335 −0 = 335 | 新增统一的「到哪找 key」：继承 env > `$MINIHNS_HOME/.credentials.yaml` > `.env` / `--api-key-file`，坏文件与权限过宽当场报 `CREDENTIALS_UNAVAILABLE` | `a71a3fc`（规格分支，切自 exp@edba530） | **PASS**（独立验收 2026-12-20）：全量 `1570 passed / 29 skipped`、覆盖率 94.14%（地板 94）、ruff/mypy 退出码 0；自建探针 R1 7/7（三层顺序、空串下探、显式文件压 `.env`）、R2 10/10（0600/0700、0644 被拒）、R4 11/11（EACCES、坏 YAML 六形态、`has()` 只答存在性）。观察项 O1/O2（design 与实现的符号/缓存描述偏差）、O5（`credentials.py` 覆盖 90.48%） | 否 |
| A3 | `change/credentials-provider-a3` @ `6df1d56` | feat(credentials): 受管凭据写路径——0600 原子写、O_EXCL 跨进程锁与 put/delete（tasks 1.2-1.3 写侧） | 2 / +158 −6 = 164 | 受管文件能安全写/删：0600 原子写、跨进程锁、空值与非法键名拒绝，失败不留半份 | A1 | **PASS**（同上验收）：全量 `1573 passed`、覆盖率 94.11%、ruff/mypy 绿；R2 10/10（8 进程并发不丢条目、同键并发、持锁超时且不删别人的锁、坏文档不覆盖）、R4 11/11（写失败不留半份）。观察项 O3（目录先建后收紧的极短窗口）、O6（仓库缺两进程并发判据） | 否 |
| A2 | `change/credentials-provider-a2` @ `de42df2` | tip：fix(credentials): 自定义 api_key_env 也从 bash 子进程环境里移除（O4）<br>另含 `733034e` feat(credentials): 接线——build_provider 三层解析、CLI `--api-key-file` 与 bash 子进程环境清洗 | 14 / +338 −9 = 347<br>（`733034e` 8 文件 +254 −6；`de42df2` 9 文件 +89 −8） | 把凭据层接进真实主路径：`build_provider` 每次重新解析、四个 CLI 入口加 `--api-key-file`、bash 子进程剔除密钥名（含自定义 `--api-key-env`） | A3 | **PASS**（两段）：`733034e` 在 A 栈验收 PASS（`1581 passed`、94.12%、探针 R3 4/4 含真 HTTP 头），但探针发现 O4 泄漏；`de42df2` 单独复验 **PASS**（`1582 passed`、94.14%、ruff/mypy 绿；真 CLI + 真 httpx 探针证明自定义键名不进 bash 子进程，同一探针在父提交上复现泄漏）。未验：真实外部端点、UAT、变异 | 否 |
| B1a | `change/credentials-provider-b1a` @ `d87e172` | feat(credentials): 预设 provider 的 providers.json v2 与锁内写（tasks 4.1a） | 8 / +308 −80 = 388 | 壳里保存的预设 provider 密钥不再留在 `providers.json`，改存受管文件；记录只留 `api_key_env`，`has_token` 只答存在性 | A2（`de42df2`） | **自身判据通过，但栈验收判 ISSUES**：起真实 host 实测「201 且落盘 v2/无明文」「锁占用 400、5s 超时」「删共享键只在最后一个引用者消失」「坏文件 400」；全量 `1584 passed`、94.15%、ruff/mypy 绿。ISSUES 来自两处：自定义记录仍是中间态（留给 B1b），且 B1a 自己的 docs 没写「不可单独发布」，该标注只在 B2-split 树上补（D-2） | 否 |
| B1b | `change/credentials-provider-b1b` @ `937bc21` | feat(credentials): 自定义 provider 的派生键名与 CREDENTIALS_* → 500（tasks 4.1b / 4.3） | 8 / +128 −19 = 147 | 自定义 provider 也有稳定键名 `MINIHNS_PROVIDER_<ID>_API_KEY`；凭据损坏/写不进去统一 500，响应与 stderr 都不含值 | B1a | **PASS（自身判据）**：派生键落盘且无明文、共享键删除、坏文件/644/锁超时三处 500、预设无 key 仍 400（不误升 500）、`/models` 每次重新解析；全量 `1585 passed`、94.12%、ruff/mypy 绿。栈整体 ISSUES 由 B2 的 F-1/F-2 与文档缺口造成，不在 B1b | 否 |
| B2-split | `change/credentials-provider-b2-split` @ `d99f342` | tip：test(credentials): 迁移失败期间设默认/拉模型/删记录也保持 v1（F-1 残留判据）<br>另含 `30108b4` 迁移与 `.bak`、`261aa76` F-1/F-2 修复、`4362c7c` F-1 残留修复 | 13 / +473 −23 = 496<br>（按提交：259 / 145 / 59 / 45） | 老 `providers.json`（v1 明文 token）启动时迁到 v2 + 受管文件，带 `.bak` 回滚窗口；迁移失败期间所有写路径保持 v1 可服务；同键不同 token 安全失败而不是静默丢 key | B1b | **最终 PASS（修两轮）**：首轮 `30108b4` 判 **ISSUES**（F-1 迁移失败后被写成 v2 且丢 token；F-2 同键不同 token 静默合并）；`261aa76` 复验仍 **ISSUES**（F-1 残留：不带 token 改写旧记录会丢 token）；`4362c7c + d99f342` 最终 **PASS**（`1593 passed`、94.18%、ruff/mypy 绿；自建探针 39/39，同一探针在父提交 `261aa76` 上 12 项 FAIL）。注意分支累计 496 行 > 单 PR 400 行规则，交付要按提交拆 | 否 |
| C | `change/credentials-provider-c` @ `2b86fe7` | tip：test(credentials-c): 补齐 I-1/I-2 遮蔽判据（模型列表/设为默认/宿主令牌）<br>另含 `c0882cf` 只写不读、`83bc483` C-01/C-02 修复 | 8 / +379 −7 = 386<br>（按提交：263 / 98 / 63） | 壳里填的外部 key 只写不读：保存成功立即清空、错误行把本次 key 遮蔽成 `***`、不落 localStorage/sessionStorage/正文 | A2（与 B 并列，不依赖 B） | **PASS**（最终验收）：`npm ci` / `typecheck` / `test`（84 文件 **690 passed**）/ `build` 全退出码 0；逐条变异 A/B/C/G/E 均被杀死，D/F 因组件成功后即卸载判为 dud。未跑：UAT（只有骨架 `docs/verification/credentials-provider-c-uat.md`）、真实端点、变异全量、`openspec validate`（本机无 CLI） | 否 |
| D3 | `change/credentials-provider-d3` @ `0d89edd` | feat(credentials): keychain 兄弟后端 seam 与 auto 探测（tasks 6.1） | 7 / +300 −1 = 301 | 给系统钥匙串留接缝：自动探测 macOS `security` / Linux `secret-tool`，读失败或空值透明回落受管文件；**真实读写未实现（`read` 恒 `None`，属 F5）** | B2-split（`d99f342`；由 D2 `2fbb4dd` cherry-pick，零冲突） | **PASS（代码判据）**：`1601 passed`、94.20%、ruff/mypy 绿；探针 42/42、42/42、30/30、27/27、26/26（平台表、探测抛错、注入后端、与 A/B 兼容、无泄漏）。合并门禁缺口 D-1：tasks 7.1–7.4 未跑；文档基线写 `30108b4` 与实际父 `d99f342` 不符（D-2）；每次 bash 子进程多一次探测（D-4，本机约 2 ms） | 否 |

## 三、交付与 exp 对照

- 八支的远端 head 与本文一致（`git ls-remote` 核对）；A1/A3/A2/B1a/B1b/B2-split/C/D3 都是已推分支，没有本地重写。
- **进 exp 情况：八支全部「否」**。逐支 `git merge-base --is-ancestor <HEAD> 6c8bd91` 均为否；exp 树中不存在 `credentials.py` 与任何 `openspec/changes/credentials-provider*`。
- 栈与 exp 的关系：栈基 `a71a3fc` 分叉自 `edba530`（2026-12-20 02:11），exp 已到 `6c8bd91`（2026-12-21 11:46），中间 86 个提交。合入前必须 rebase/merge 并重跑门禁，不能当快进。
- 整链体量：A+B+D 栈 39 文件 +2009 −107 = 2116 行；C 链 22 文件 +1202 −14 = 1216 行——都远超单 PR 400 行，只能按 change/提交拆 PR。
- 规格侧欠账：umbrella `openspec/changes/credentials-provider/tasks.md` 的 1.1–7.4 在所有支上仍是未勾状态（实际工作由各切片 tasks 记录）；umbrella 的 `specs/host-api/spec.md` 与 B 的 delta 在 4.1–4.3 重叠，归档时需人裁以哪份为准。

## 四、对 #8「接入外部 apikey」还差什么

#8 原文（2026-12-17，OPEN，无复现信息）：`接入外部模型apikey无法选择模型和思考强度`。

**这条链已覆盖的部分**

- 外部 key 能保存、能持久化、能迁移：`providers.json` v2 只存 `api_key_env`，值落 `$MINIHNS_HOME/.credentials.yaml`（0600、原子写、跨进程锁、删除只清无引用键），v1 旧库启动迁移并留 `.bak`（A1/A3/B1a/B1b/B2-split）。
- 模型列表能拿到：宿主 `/models` 改为用「按记录键名解析到的 key」去拉（B1b），拉不到回落静态列表并给 `detail`（200，不阻断保存）。
- 保存/解析失败有明确错误面：凭据坏 → 500 `CREDENTIALS_UNAVAILABLE`、写锁超时 → 500 `CREDENTIALS_WRITE_FAILED`、预设无密钥仍 400，响应不含值（B1b）。
- 壳不回显：保存成功清空、错误 detail 遮蔽为 `***`、不落 localStorage（C）。
- 解析时机：新会话、`POST /sessions/{id}/model`、resume 重组、标题 provider、每次 `/models` 都重新解析（A2 + B1b）。

**还差的部分**

1. **思考强度：整条链零覆盖。** 这八支的 `shell/src` 里没有任何 effort / 思考等级字段，`providers.json` 不存强度，内核没有注入点。对应工作在三支另开的远端分支上：`change/model-reasoning-effort@4ea8ed7`（内核能力表 + 按 provider 注入 + 显式降级）、`change/model-reasoning-effort-config@0a51cfd`（记录持久化强度、重启保留）、`change/model-reasoning-effort-shell@6c88ad4`（模型菜单：模型一列、推理等级一列）。三支均**不在** exp@6c8bd91（已核）。
2. **跨 provider 切模型的凭据注入**在 `change/model-switch-error`（`09e465e` 会话内切模型沿用装配期凭据、`dfdb7e2` 跨 provider 取目标记录 token），同样不在本链、不在 exp。
3. **交付链未闭合**：八支都未进 exp，也未进 `main`；`main@dd45448` 上根本没有 `shell/src/components/ProviderForm.tsx`（壳的 provider 引导只在 exp 线）。用户拿到的版本里这些修复都不存在。
4. **验收未齐**：真实端点（保存 → 新会话生效 → 切模型生效 → 外部 provider 拉模型）、UAT（C 只有骨架，八支都没有判决表）、变异（只有 C 做过定向变异，其余未做）、Learning Gate、`openspec validate --all --strict` 全部未完成。D3 验收已把「7.1–7.4 未跑」明确列为合并门禁缺口。
5. **体积**：B2-split 分支累计 496 行 > 400，需按提交拆 PR（259/145/59/45）或人裁；整链 2116 行必须拆。
6. **口径坑（会被用户当成 #8 未修）**：
   - 同名环境变量永远压过受管文件（规格已定，错误信息会点名 env 赢了）；用户若把 key 也 export 在环境里，壳里保存后「不生效」。
   - 已建会话不热换 key（F4），改 key 后需新会话或切模型才用新值。
   - keychain 只有 seam，没有真实读写（F5）；期待系统钥匙串持久化的场景不满足。

## 五、热更新与持久化是否已覆盖

| 维度 | 状态 | 依据 |
| --- | --- | --- |
| 持久化：受管凭据文件 | 已覆盖 | `version: 1` + `refs`、0600/0700、`O_EXCL` 跨进程锁、临时文件 + `os.replace`、空值/非法键拒绝、坏文件不覆盖（A1/A3，独立探针 R2/R4） |
| 持久化：宿主 provider 记录 | 已覆盖 | `providers.json` v2 只存 `api_key_env`、无明文 token；v1→v2 启动迁移、`.bak` 0600、迁移那次启动绑定成功后删（B1a/B1b/B2-split） |
| 持久化：迁移失败期的安全态 | 已覆盖 | 任一记录仍带明文 token 就写 `version: 1`；同键不同 token → `CREDENTIALS_MIGRATION_CONFLICT` 且不动 v1；不带 token 改写旧记录保留旧 token（B 修复 1/2，探针 39/39） |
| 持久化：系统 keychain | 未覆盖 | 只有 `CredentialBackend` / `KeychainBackend` seam 与探测；`read` 恒 `None`，写仍走受管文件（D3，F5 延后） |
| 热更新：下一次解析 | 已覆盖 | `build_provider` 每次调用重新 `resolve`；新会话 / `POST /sessions/{id}/model` / resume / 标题 provider / 每次 `/models` 都重读；真 HTTP 探针验证改文件后新请求用新值（A2 R3-A、B 验收 s10） |
| 热更新：运行中会话 | 未覆盖（明确不做） | 已建 provider 实例不中途换 key（F4）；无文件 watcher，不做直播替换。改 key 后需新会话或切模型 |
| 热更新：key 来源优先级 | 已定但有坑 | 继承 env（只读，最高）> 受管文件 > `.env` / `--api-key-file`；同名 env 存在时保存的新值不生效 |

## 六、证据索引与只读声明

只读方式：`git show --stat` / `git log` / `git diff --numstat` / `git merge-base --is-ancestor` + 仓库内 OpenSpec 文档 + 共享盘历史验收报告；只 `fetch` 了远端只读引用（8 支 + `exp/agent-team-0.1.5` + 三支 reasoning-effort + `model-switch-error`），**未改代码、未建/移本地分支、未提交、未推送**；工作区 `git status --short` 为空。

共享盘证据根目录：`/trae/shared/agv2_51d3dbc68d74e271f017a523ead8732776018c3d/`

| 支 | 主要证据 |
| --- | --- |
| A1/A3/A2 接线 | `p2-credentials-split-20261220/REPORT.md`（diffstat、门禁原文）；`p2-credentials-acceptance-20261220/report.md`（独立 PASS、O1–O6、R1–R4 探针） |
| A2 tip（O4） | `p2-credentials-o4-reverify-20261220/report.md`（真 CLI 探针、父提交对照复现泄漏、四道门禁 1582 passed） |
| B1a/B1b/B2 首轮 | `p2-credentials-b-20261220/REPORT.md`；`p2-credentials-b-acceptance-20261220/report.md`（ISSUES、F-1/F-2/D-1/D-2、逐支 1584/1585/1588 passed） |
| B 修复 1 | `p2-credentials-b-fix-20261220/REPORT.md`；`p2-credentials-b-fix-acceptance-20261220/report.md`（F-1 残留仍判 ISSUES） |
| B 修复 2 | `p2-credentials-b-fix2-20261220/REPORT.md`；`p2-credentials-b-fix2-acceptance-20261220/report.md`（最终 PASS、1593 passed、探针 39/39、父提交 12 项 FAIL） |
| C | `p2-credentials-c-20261220/REPORT.md`、`p2-credentials-c-fix-20261221/REPORT.md`、`p2-credentials-c-fix2-20261221/REPORT.md`；`p2-credentials-c-final-acceptance-20261221/report.md`（PASS、690 passed、变异 A/B/C/G/E 杀死） |
| D3 | `p2-credentials-d3-20261220/REPORT.md`（1601 passed、94.20%）；`p2-credentials-d3-acceptance-20261220/report.md`（PASS + D-1 合并门禁缺口、D-2 文档基线偏差、D-3–D-6） |
| #8 原文与旁证 | `/trae/shared/agv2_48859e9eb9148903c07fa348fec9513962cb277c/issue-triage-2026-12-20/report.md`；reasoning-effort 三支与 `model-switch-error` 来自远端 `git log` 实测 |

事实 / 推断标注：表中标题、行数、祖先关系、exp 归属、测试与覆盖率数字均为 **measured**；#8 与各分支的因果关系（例如「B1b 的 `/models` 重解析修的是模型列表拉不到」）为 **inferred**，因为 issue 原文没有复现步骤与报错文本。
