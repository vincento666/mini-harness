# issue-watch 巡检摘要 · vincento666/mini-harness · 20261225-0620

- 轮次：`20261225-0620`
- 检查时间（UTC）：2026-12-24T22:21:56Z（本地 2026-12-25 06:22 Asia/Shanghai）
- 读取方式：**已认证 GitHub REST API 只读 GET**（环境存在 `GITHUB_TOKEN`；全程仅 GET，无任何写操作，未触发限流）
- 仓库：`vincento666/mini-harness`（PR 不在处理范围，仅用于编号闭合计数）
- 基线轮次：`20261225-0520`

## 1. 开放 issue 清单（共 2 条，按编号去重）

| # | 标题 | 状态 | 作者 | labels | comments | created_at | updated_at | 正文 sha256 前 8 位 | 与基线对比 |
|---|---|---|---|---|---|---|---|---|---|
| 9 | 性能问题 | open | Jboy-H | [] | 0 | 2026-12-17T09:01:06Z | 2026-12-17T09:01:06Z | `d49af851` | 无变化（基线 `d49af851`，updated_at 未变） |
| 8 | 接入外部apikey问题 | open | Jboy-H | [] | 0 | 2026-12-17T08:51:04Z | 2026-12-17T08:51:04Z | `4df89d72` | 无变化（基线 `4df89d72`，updated_at 未变） |

- 正文全文与完整 sha256：
  - #8 正文：「接入外部模型apikey无法选择模型和思考强度」——`4df89d72d14e243da6db9e55e8a06128a7c06db593fa09b30630af8dfcded3a5`（57 bytes）
  - #9 正文：「执行任务过程中，程序界面容易卡死，无任何反应。」——`d49af851b64b223ce5eeb61e72892d6e7e8924c4fb55e899d8ff343a3f68ec18`（69 bytes）
- 本轮新增 issue：**无新增**
- 本轮关闭 issue：**无**
- 内容变化（正文 / labels / comments / updated_at / state / title）：**无**
  - 两条均 `state=open`、`labels=[]`、`comments=0`、`comments` 接口返回 `[]`、`updated_at` 仍为 2026-12-17、正文 sha256 与基线逐字节一致。
  - #8（外部 apikey 无法选择模型与思考强度）与 #9（执行中界面卡死）分别对应 0.1.5 provider / UI 任务，按任务要求不重复分析结论，仅确认上述字段均未变化。
- 正文不可读条目：**无**（两条均经 detail 端点取到正文；无被跳过项）

## 2. 编号闭合校验（issue 与 PR 共享编号）

- `state=all` 分页枚举：共 206 项（page1 100 + page2 100 + page3 6），编号 1..206，唯一 206 个，重复 0，缺口 0。
- 构成：PR 204（open 142 + closed 62，其中 merged 20、closed-only 42）+ issue 2（#8、#9）= 206 = 最大编号 #206。
- issue/PR 编号交集：[]（空）。开放列表 144 项（142 PR + 2 issue）中非 PR 项恰为 #8、#9。
- search 交叉校验：`is:issue`=2、`is:issue is:open`=2、`is:issue is:closed`=0、`is:pr`=204，`incomplete_results` 均为 false，与分页枚举一致。
- 结论：**204 + 2 = 206 = max #206 → 闭合**，不存在被同号 PR 掩盖的 issue。
- 相对基线（上轮 max #204）的编号增量（仅计数，不展开 PR 内容）：
  - #205 PR，closed，created 2026-12-24T22:08:13Z，标题「[auto] change/n2-plus-shell-encoding」
  - #206 PR，open，created 2026-12-24T22:08:14Z，标题「change(n2+shell): 组合 N2 覆盖率收口与壳 vitest 编码修复（承 #203 + #204）」
  - 相对基线：PR 202→204（open 141→142、closed-only 41→42、merged 20→20），issue 2→2；204+2=206=#206 仍闭合。

## 3. delta（基线 `20261225-0520` → 本轮 `20261225-0620`）

- 新增编号：无
- 关闭：无（`closed_total=0`，`is:issue is:closed`=0）
- 正文变化：无
- labels 变化：无
- comments 变化：无（均 0；评论列表接口均返回 `[]`）
- updated_at 变化：无
- 未变化：#8、#9

## 4. 状态机

- 结论：**normal (heartbeat)**。本轮读取成功且有客观证据（全量分页 + 详情 + 评论 + search 交叉校验，15 次 GET 全部 200）；issue 侧零变化（无新增、无关闭、无编辑、无新评论），按规则只写心跳、不升级。
- 连续无客观证据计数：0；无在飞任务、无待验收/待推进项。

## 5. 请求与限流

- 请求数：15 次，全部 HTTPS GET、全部 HTTP 200（明细见 `request_log.txt`）；无任何 POST/PATCH/PUT/DELETE。
- 限流余量（最终 `/rate_limit`）：core 4961/5000（used 39），search 26/30（used 4）；未遇 429/403。
- 说明：首次探测时出口代理返回 502 Forwarding error（请求未到达 GitHub API），清空本轮目录后重跑，最终 `request_log.txt` 记录的是成功那一轮的 15 次 GET。

## 6. 只读合规声明

- 全部请求均为 HTTPS GET（GitHub REST API v3，仅 `rate_limit`、`/repos/.../issues`、`/repos/.../issues/{n}`、`/repos/.../issues/{n}/comments`、`/search/issues`），无 POST/PATCH/PUT/DELETE，未建/推分支、未合并、未关闭 issue、未写标签或评论。
