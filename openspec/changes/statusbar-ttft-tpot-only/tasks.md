# Tasks

> 本 change 只改规格与文档，不产生产代码，因此不新增测试缝；「红 → 绿」在这里是「规格与实现不一致（红）→ 规格追认实现（绿）」，验证手段是 `openspec validate` 与引用检查。

## 1 规格

- [x] 1.1 `specs/web-shell/spec.md`：MODIFIED「计量、窗口预算与压缩呈现」，统计行段改为 `usage-group-metrics`（`usage-tpot` / `usage-ttft`），删除 `usage-rate`
- [x] 1.2 同需求内速率段改写：TPOT 会话均值 + TTFT 会话均值 + 流式 `…` + 无样本不渲染 + 压缩步仍计入；轨迹步级只给总数
- [x] 1.3 五个速率场景按新口径重写，场景名保持不变（MODIFIED 不允许丢场景）：`速率分列`（改为 TPOT · TTFT 两项同组）、`速率缺边界不分列`、`流式中显示省略号`、`取消后省略号收敛`、`压缩发生的步仍可算速率`
- [x] 1.4 `openspec validate statusbar-ttft-tpot-only` 通过；`--strict` 只剩「需求文本 >500 字符」的既有告警（主规格同一需求本就有）

## 2 文档

- [x] 2.1 `docs/prd-web-shell.md` F12：`{轮} 轮 {步} 步` 之后的速率段改为 `TPOT <N> tok/s · TTFT <值>`，删掉「最近 3s 指数平滑、reasoning 与正文分列」；头部补 v0.17
- [x] 2.2 新增 `docs/adr/0077-statusbar-rate-is-ttft-tpot-only.md`；`docs/adr/0063-shell-stream-rate-at-step-end.md` 标 `superseded` 并指向新份
- [x] 2.3 `docs/prototype/scenes/` 八个页面（07/08/09/10/12/13/14/16）静态速率行改为 `TPOT 43 tok/s · TTFT 820 ms`

## 3 原型删页（与速率口径同批）

- [x] 3.1 逐页核对 17 个场景页在壳里的实现，结论表进 `docs/prototype/README.md`
- [x] 3.2 删除无实现页（17 新建会话浮窗）及其专属截图；清掉 16 个页面的场景切换器、`index.html` 卡片与 README 引用
- [x] 3.3 全树引用检查 198 条、0 断链

## 收尾四项

- [x] 4.1 真实端点验收：**不适用**——本 change 无产品代码改动，无新行为可跑；端点侧证据沿用既有壳 E2E（`usage-tpot` / `usage-ttft`）
- [x] 4.2 UAT 验收：**不适用**——界面行为未变（壳早已只显示 TTFT/TPOT），删除的只是原型里未被实现的一页；原型本身不做 UAT 判决
- [x] 4.3 变异测试一轮：**不适用**——无实现代码可变异；改为反向核对：delta 的每个锚点（`usage-tpot` / `usage-ttft` / `usage-group-metrics` / `step-speed` / `data-state`）都在 `UsageBar.tsx`、`metering.ts`、`TrajectoryView.tsx` 中存在
- [x] 4.4 Learning Gate：可执行项为「改规格前先 `grep` 确认锚点在实现里存在」；判断项不新增
