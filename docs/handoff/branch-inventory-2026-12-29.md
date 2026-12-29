# mini-harness 远端分支只读盘点（相对 exp/agent-team-0.1.5@1d6c1b81）

- 盘点时间：2026-12-29T20:50:14+08:00
- 基线：`exp/agent-team-0.1.5` = `1d6c1b81cd55b86cd46aa1e70aa18a3776ca0d7d`
- 远端 heads：454 条（`git ls-remote --heads origin`）
- 相对 exp 未进提交：rev-list>0 的 296 支；其中 git cherry '+' >0 的 283 支，仅合并/补丁等价（cherry=0, rev>0）的 13 支；0 提交的 158 支

> 说明：仓库初始为浅克隆；为得到准确 `rev-list`/`cherry` 计数，执行了 `git fetch --unshallow origin +refs/heads/*:refs/remotes/origin/*`（只更新远端跟踪引用与对象，未改工作区、未建本地分支、未合并）。`release/0.2.0` 在盘点期间新出现在远端（2026-12-29 20:43），已一并纳入。

## 1. 全量 remote heads

| branch | head | cherry+ | rev-list | merge-base | PR | 主题分类 | head 主题 | 处置 |
|---|---:|---:|---:|---:|---|---|---|---|
| `accept/agent-team-0.1.5-4212ba8` | `4212ba8e` | 0 | 0 | `4212ba8e` | - | test(shell): 侧栏子会话判据对齐 1.2 已验收行为（3.3） | test(shell): 侧栏子会话判据对齐 1.2 已验收行为（3.3） | 已含（0） |
| `accept/phase1-e2e-4212ba8` | `4212ba8e` | 0 | 0 | `4212ba8e` | - | test(shell): 侧栏子会话判据对齐 1.2 已验收行为（3.3） | test(shell): 侧栏子会话判据对齐 1.2 已验收行为（3.3） | 已含（0） |
| `audit/skill-import-final` | `d406ff77` | 53 | 58 | `c3cf1ce9` | - | fix(test,spec,docs): 回滚判据改平台无关构造，补落位失败 S | fix(test,spec,docs): 回滚判据改平台无关构造，补落位失败 Scenario，UAT/变异复判收口 | 仅记录 |
| `change/214-sigint-spawn-window` | `c0f3dc20` | 2 | 2 | `65f9de2f` | #254M | change 其他 | fix(cli): 稳定启动窗口信号判据并覆盖 session/start 后 130 收口（#214） | 仅记录 |
| `change/acp-external-member-roadmap` | `60a30210` | 0 | 1 | `3da2602f` | #194C | change 其他 | docs(agent-team): ACP 外部成员支撑轨定稿路线（M0–M3）并登记进 change 表 | 仅记录 |
| `change/agent-team-c09-dsh-parity` | `6deba498` | 3 | 3 | `1cd6063e` | #131C | change 其他 | docs(agent-team): C-09 收口——真实端点 PASS、0071–0073 与三形状一手复核、1.1 三份记录重核 | 可废弃 |
| `change/agent-team-c09-dsh-parity-exp` | `d69fb93f` | 0 | 0 | `d69fb93f` | #137C | change 其他 | docs(agent-team): 在 exp 上重建 C-09 增量（真实端点 PASS、ADR/三形状一手复核） | 已含（0） |
| `change/agent-team-cancel-propagation` | `7b8e3ebe` | 0 | 0 | `7b8e3ebe` | #163C | change 其他 | docs(verification): UAT 判决列规范成裸词（PASS / PASS WITH FINDINGS），过归档检查的表格口径 | 已含（0） |
| `change/agent-team-idle-reclaim` | `23fa9e6c` | 0 | 0 | `23fa9e6c` | #164C | change 其他 | docs(openspec): BL-03 归档检查通过：review 会话的 4.4 勾选与判决书合回 change 分支 | 已含（0） |
| `change/agent-team-member-receipt-bl08` | `9194b27d` | 0 | 0 | `9194b27d` | #165C | change 其他 | docs(verification): BL-08 修 F2 文档自洽并落 UAT 判决（独立代理 PASS WITH FINDINGS） | 已含（0） |
| `change/agent-team-p4-exit-criteria` | `9d48d7be` | 21 | 24 | `c3cf1ce9` | #102C | change 其他 | docs(agent-team): Phase 4 退出判据与入口触发条件草案（P4-0，仅提案不合并） | 可废弃 |
| `change/agent-team-phase2-propose` | `cc714f12` | 2 | 2 | `1cd6063e` | #128C | change 其他 | docs(openspec): Agent Team Phase 2 立项 C-06–C-09（只 propose，不含实现） | 可废弃 |
| `change/agent-team-phase3-c10-c11-propose` | `993411d2` | 7 | 7 | `1cd6063e` | #139C | change 其他 | docs(agent-team): C-10 / C-11 与 Phase 3 的 propose 状态回填 | 可废弃 |
| `change/agent-team-phase3-c10-c11-propose-exp` | `22bd7da1` | 0 | 0 | `22bd7da1` | #141C | change 其他 | docs(agent-team): 把路线文档整套补进 exp，并回填 C-10 / C-11 与 Phase 3 的 propose 状态 | 已含（0） |
| `change/agent-team-policy-and-roster` | `668dccbd` | 0 | 0 | `668dccbd` | #144C | change 其他 | docs(team): C-10 真实端点与变异证据 | 已含（0） |
| `change/agent-team-restart-semantics` | `2e380817` | 0 | 0 | `2e380817` | #162C | change 其他 | feat: update workspace | 已含（0） |
| `change/agent-team-roadmap-baseline` | `0c9b51a6` | 20 | 23 | `c3cf1ce9` | #24C | change 其他 | docs(agent-team): 入库 Agent Team 路线文档并修订术语与基线 (C-01) | 可废弃 |
| `change/agent-team-role-addressing` | `8afda7b9` | 4 | 6 | `f0a85ce3` | #169M | change 其他 | Merge remote-tracking branch 'origin/exp/agent-team-0.1.5' into change/agent-team-role-addressing | 仅记录 |
| `change/app-auto-update` | `b6fc9487` | 0 | 0 | `b6fc9487` | #3C | change 其他 | docs(app-auto-update): 统一更新开关、落 ADR-0069 并收敛发布通道 | 已含（0） |
| `change/app-icon` | `713e5413` | 28 | 32 | `c3cf1ce9` | #33C | change 其他 | feat: update workspace | 可废弃 |
| `change/app-icon-v2` | `c25a8cfc` | 44 | 49 | `c3cf1ce9` | #69C | change 其他 | feat(brand): 图标 v2——纯色底 + 射影笑脸，替换 v1 资产 | 可废弃 |
| `change/attachments-e2e-fix` | `bfb453ef` | 20 | 23 | `c3cf1ce9` | #31C | 修复 | fix(shell): 附件 E2E 同时 mock 发送接受，修 nightly 上的契约拒绝（0.1.5 验收 P1-2） | 可废弃 |
| `change/attachments-kernel` | `2ffcef6f` | 2 | 2 | `c3cf1ce9` | #16C | change 其他 | feat(kernel): 附件上传与视觉能力内核面（tasks 1.1–1.7、2.1–2.7） | 可废弃 |
| `change/attachments-shell` | `64cf1e6e` | 2 | 2 | `c3cf1ce9` | #17C | 旧 nightly 壳/功能线 | C22 shell: 附件上传改裸字节 + X-Attachment-Name，按内核契约定 4 个上限与空正文 | 可废弃 |
| `change/attachments-upload-limit` | `c8d59692` | 20 | 23 | `c3cf1ce9` | #26C | change 其他 | fix(web): 附件上传路由放行 20 MiB 并流式计数 (P1-1) | 可废弃 |
| `change/auto-pr-base-mapping` | `9dc7d645` | 4 | 5 | `6f660014` | #30M | change 其他 | test(ci): auto-pr 空映射用例改为跨平台 Python 断言 | 仅记录 |
| `change/bl06-plan-advisory` | `68a12010` | 0 | 0 | `68a12010` | #173M | change 其他 | docs(bl06): 依对齐复核落六项修订，ADR-0077 supersede 0041（tasks 0.2-0.5/1.1-1.10/2.3-2.6/3.2/3.5/3.6） | 已含（0） |
| `change/bl06-plan-advisory-impl` | `5a41701c` | 0 | 0 | `5a41701c` | #182C | change 其他 | fix(bl06): 计划模式问人用例钉死换行，避免 Windows 行尾翻译致红 | 已含（0） |
| `change/brand-sunday` | `d964df6c` | 1 | 1 | `f0a85ce3` | #253O | 品牌 sunday | feat(brand): 对外品牌名改为 sunday | 可废弃 |
| `change/brand-sunday-packaging` | `24be310c` | 1 | 2 | `1d6c1b81` | #264O | 品牌 sunday | merge: 对齐 exp/agent-team-0.1.5 到 change/brand-sunday-packaging (#264) | 需要收编 |
| `change/brand-sunday-shell` | `a3e180bf` | 1 | 2 | `1d6c1b81` | #265O | 品牌 sunday | merge: 对齐 exp/agent-team-0.1.5 到 change/brand-sunday-shell (#265) | 需要收编 |
| `change/ci-gates-platform-green` | `680d9181` | 4 | 4 | `dd454487` | #70C | change 其他 | fix(ci): Windows 端其余常红：CRLF 读侧归一、大小写键语义、子进程编码（P1-3 续） | 可废弃 |
| `change/ci-noise-and-red` | `3c29a360` | 0 | 0 | `3c29a360` | #2C | change 其他 | ci: 壳门禁并入三端矩阵，新增真实端点验证 workflow | 已含（0） |
| `change/collapse-core` | `38d63c8f` | 71 | 80 | `c3cf1ce9` | #100C | 旧 nightly 壳/功能线 | fix(shell): 发丝线改用 var(--border-l2)，事件行去底色边框并统一 6px 间距 | 可废弃 |
| `change/collapse-e2e` | `d2edbea9` | 74 | 85 | `c3cf1ce9` | #99C | 旧 nightly 壳/功能线 | merge: 合入 change/collapse-core 的发丝线与事件行修复 | 可废弃 |
| `change/collapse-evidence` | `88358a22` | 75 | 86 | `c3cf1ce9` | #98C | 旧 nightly 壳/功能线 | docs: 重出分割线加深后的三态截图 | 可废弃 |
| `change/composer-attachments-vision` | `f854c783` | 1 | 1 | `c3cf1ce9` | - | change 其他 | docs(change): composer 附件与视觉能力方案（propose，未动实现） | 可废弃 |
| `change/credentials-provider` | `a71a3fc2` | 3 | 3 | `edba530b` | #110C | credentials-provider | docs(openspec): F7 按 dsh 一手证据纠正优先级说明 | 可废弃 |
| `change/credentials-provider-a1` | `9d778285` | 4 | 4 | `edba530b` | #116C | credentials-provider | feat(credentials): 受管凭据读路径——三层解析、YAML 子集、dotenv 与权限判定（tasks 1.1-1.2 读侧） | 可废弃 |
| `change/credentials-provider-a2` | `de42df2a` | 7 | 7 | `edba530b` | #115C | credentials-provider | fix(credentials): 自定义 api_key_env 也从 bash 子进程环境里移除（O4） | 可废弃 |
| `change/credentials-provider-a3` | `6df1d561` | 5 | 5 | `edba530b` | #117C | credentials-provider | feat(credentials): 受管凭据写路径——0600 原子写、O_EXCL 跨进程锁与 put/delete（tasks 1.2-1.3 写侧） | 可废弃 |
| `change/credentials-provider-b` | `3b8aab2c` | 8 | 8 | `edba530b` | #120C | credentials-provider | feat(credentials): providers.json v2 —— api_key_env 引用、迁移与 .bak（tasks 4.1-4.3） | 可废弃 |
| `change/credentials-provider-b1a` | `d87e1728` | 8 | 8 | `edba530b` | #122C | credentials-provider | feat(credentials): 预设 provider 的 providers.json v2 与锁内写（tasks 4.1a） | 可废弃 |
| `change/credentials-provider-b1b` | `937bc21d` | 9 | 9 | `edba530b` | #123C | credentials-provider | feat(credentials): 自定义 provider 的派生键名与 CREDENTIALS_* → 500（tasks 4.1b / 4.3） | 可废弃 |
| `change/credentials-provider-b2` | `ff443bc4` | 9 | 9 | `edba530b` | #121C | credentials-provider | feat(credentials): providers.json v1→v2 迁移与 .bak 回滚窗口（tasks 4.2） | 可废弃 |
| `change/credentials-provider-b2-split` | `d99f3423` | 13 | 13 | `edba530b` | #124C | credentials-provider | test(credentials): 迁移失败期间设默认/拉模型/删记录也保持 v1（F-1 残留判据） | 可废弃 |
| `change/credentials-provider-c` | `2b86fe70` | 10 | 10 | `edba530b` | #125C | credentials-provider | test(credentials-c): 补齐 I-1/I-2 遮蔽判据（模型列表/设为默认/宿主令牌） | 可废弃 |
| `change/credentials-provider-d` | `f5da0de2` | 11 | 11 | `edba530b` | #127C | credentials-provider | feat(credentials): keychain 兄弟后端 seam 与 auto 探测（tasks 6.1） | 可废弃 |
| `change/credentials-provider-d2` | `2fbb4ddf` | 12 | 12 | `edba530b` | #129C | credentials-provider | feat(credentials): keychain 兄弟后端 seam 与 auto 探测（tasks 6.1） | 可废弃 |
| `change/credentials-provider-d3` | `0d89edd2` | 14 | 14 | `edba530b` | #130C | credentials-provider | feat(credentials): keychain 兄弟后端 seam 与 auto 探测（tasks 6.1） | 可废弃 |
| `change/credentials-provider-impl` | `6d2400da` | 4 | 4 | `edba530b` | #114C | credentials-provider | feat(credentials): 受管凭据三层解析、0600 原子写与切片接线（tasks 1.1-1.3 / 2.1-2.2 / 3.1-3.2） | 可废弃 |
| `change/credentials-provider-impl-v2` | `002f7311` | 5 | 5 | `edba530b` | #119C | credentials-provider | fix(credentials): 同长度紧邻重写后缓存必读新值 (N1) | 回填项（已选→仅记录） |
| `change/credentials-provider-v3` | `1f09fa8f` | 12 | 12 | `edba530b` | #150C | credentials-provider | test(credentials): 覆盖钥匙串命令真跑、未找到与不可用的回落 (6.1) | 回填项（已选→仅记录） |
| `change/ctrl-c-after-session-end` | `aa4db3eb` | 0 | 0 | `aa4db3eb` | #191C | change 其他 | test(cli): 判据回到「先等 session/end、再等 teardown 标记」的确定性同步（N1） | 已含（0） |
| `change/ctrl-c-after-session-end-mutation` | `7af769e0` | 2 | 2 | `b9a8c8ae` | #192C | 变异/探针 | mutation(cli): 撤回收尾静音，判据同步到最终版（只为确证判据抓得住） | 仅记录 |
| `change/ctrl-c-after-session-end-mutation-v2` | `dd368f86` | 1 | 1 | `aa4db3eb` | #196C | 变异/探针 | mutation(cli): 只撤回收尾静音与它的顺序（判据同步到 aa4db3e，只为确证判据抓得住） | 仅记录 |
| `change/d1-preset-double-read` | `c7877e8a` | 6 | 6 | `11400163` | #201C | change 其他 | test(team): 补 _legacy_fallback 两条防御分支的判据（D1，Windows 缺口 A 类） | 可废弃 |
| `change/desktop-distribution` | `03400fac` | 0 | 0 | `03400fac` | - | change 其他 | docs(desktop): 三端产物实测、体积清单与 CI 轮次错误记录 | 已含（0） |
| `change/env-fix-exp` | `b7283e64` | 0 | 1 | `6f660014` | #249C | 修复 | fix(env): 固定项目默认 index 为官方 PyPI | 仅记录 |
| `change/feedback-token` | `fa38f06b` | 1 | 1 | `bb952d18` | #12C | change 其他 | feat(feedback): 反馈弹窗与宿主代建 issue（feedback-token 1.1-3.3） | 可废弃 |
| `change/fix-uv-index-mirror` | `2c92750b` | 1 | 1 | `dd454487` | - | main 门禁基线 | feat: update workspace | 可废弃 |
| `change/fix-uv-index-pypi` | `822d7f29` | 5 | 5 | `dd454487` | #239C | main 门禁基线 | revert(web): 将启动期信号竞态修复拆到独立 PR | 可废弃 |
| `change/full-access-capability` | `a8c80e4b` | 22 | 25 | `c3cf1ce9` | #20C | 旧 nightly 壳/功能线 | docs(openspec): 立 change full-access-capability 并记录验收 | 可废弃 |
| `change/full-access-mode` | `dbd6df43` | 65 | 71 | `c3cf1ce9` | #89M | 旧 nightly 壳/功能线 | fix(portable): 桌面版「完全访问」可用——启动器下发两个服务器级许可 | 可废弃 |
| `change/harness-feedback-loop` | `4977cf03` | 0 | 0 | `4977cf03` | - | change 其他 | test(feedback): 补三条验收判据、评测质量与收敛指标 | 已含（0） |
| `change/host-read-surface` | `22aa8636` | 5 | 5 | `dd454487` | - | change 其他 | docs(openspec): B1/B2/B6/B7 规格与冻结清单 | 可废弃 |
| `change/image-alignment-kernel` | `683620f6` | 66 | 72 | `c3cf1ce9` | #85O | 旧 nightly 壳/功能线 | feat(kernel): 附件尺寸与降级指针、按像素估算预算、data URL 缓存（切分自 9852c7c 的 b27cfd9b/963f5bf3） | 可废弃 |
| `change/image-alignment-provider` | `36479c7e` | 68 | 74 | `c3cf1ce9` | #86O | 旧 nightly 壳/功能线 | docs(uat): 独立验收方补录 U1–U6 观察表与 6.2 勾选（栈 head 1bbff7cd） | 可废弃 |
| `change/image-alignment-shell` | `05419d78` | 65 | 71 | `c3cf1ce9` | #84M | 旧 nightly 壳/功能线 | refactor(image-alignment): 壳段——原图优先、阈值降采样与降级副本（切分自 9852c7c 的 b27cfd9b/963f5bf3） | 可废弃 |
| `change/image-attachment-alignment` | `9852c7cd` | 22 | 25 | `c3cf1ce9` | #25C | change 其他 | docs(image-attachment): 记录门禁实测、变异一轮与真实端点 deferred（6.1-6.4） | 可废弃 |
| `change/interaction-summary-collapse` | `c2c7c813` | 0 | 0 | `c2c7c813` | #5C | 旧 nightly 壳/功能线 | feat: update workspace | 已含（0） |
| `change/lead-quote-reply` | `6f3fa113` | 1 | 1 | `defec11b` | #244O | AgentTeam S3 | feat(host): 引用定向回复的引用快照与定界注入 (S3-D / 卡 5 Q1-Q7·Q10·Q11) | 需要收编 |
| `change/long-text-wrap` | `cac95355` | 69 | 78 | `c3cf1ce9` | #93C | 旧 nightly 壳/功能线 | fix(shell): 折叠过程行只留标题、箭头贴标题、长文本不越界 | 可废弃 |
| `change/macos-dmg-sign` | `a2849a19` | 5 | 5 | `25a54705` | #6C | change 其他 | fix(desktop): 收尾 mac dmg 签名热修（删临时工作流，留证据与说明） | 可废弃 |
| `change/main-baseline-green` | `4753b2c4` | 6 | 6 | `dd454487` | #256C | main 门禁基线 | fix(web): 先装停止处理器再占端口，消除 -15 收尾竞态 | 可废弃 |
| `change/main-baseline-ubuntu` | `2f182dc3` | 1 | 1 | `dd454487` | #262O | main 门禁基线 | test(ubuntu): 流式取消屏障、web 启动信号顺序与 write-deny profile 跨平台 | 仅记录 |
| `change/main-baseline-windows` | `858a3904` | 4 | 4 | `dd454487` | #263O | main 门禁基线 | chore(coverage): Windows 端测量改用 CTRL_BREAK 与跨平台类型口径 | 仅记录 |
| `change/main-gate-fix` | `867ed7b2` | 0 | 0 | `867ed7b2` | - | 修复 | docs(verification): 按 delta 窄复验订正覆盖率与变异记录 | 已含（0） |
| `change/main-gates-macos` | `1773f31d` | 5 | 5 | `dd454487` | #252O | main 门禁基线 | ci(gates): main 门禁矩阵补 macos-latest | 仅记录 |
| `change/model-reasoning-effort` | `4ea8ed7a` | 65 | 71 | `c3cf1ce9` | #95M | 旧 nightly 壳/功能线 | feat(reasoning): 内核支持会话内思考强度（能力表 + 按 provider 注入 + 显式降级） | 可废弃 |
| `change/model-reasoning-effort-config` | `0a51cfd4` | 66 | 72 | `c3cf1ce9` | #96O | 旧 nightly 壳/功能线 | feat(reasoning): provider 记录持久化强度，并在重启后按最后一条请求保留 | 可废弃 |
| `change/model-reasoning-effort-shell` | `6c88ad4d` | 67 | 73 | `c3cf1ce9` | #97O | 旧 nightly 壳/功能线 | feat(shell): 模型菜单按图还原——模型一列、推理等级一列、底部进入模型设置 | 可废弃 |
| `change/model-switch-error` | `dfdb7e27` | 66 | 72 | `c3cf1ce9` | #88C | 旧 nightly 壳/功能线 | fix(host): 跨 provider 切模型取目标记录的 token | 可废弃 |
| `change/n2-windows-coverage` | `ecd49d7d` | 3 | 3 | `3da2602f` | #197C | Windows/覆盖率 | chore(coverage): 逐块排除 80 条 windows 不可达语句（process_containment / fences） | 仅记录 |
| `change/network-permission` | `d492f07e` | 18 | 23 | `1a2961f7` | #13C | change 其他 | test(tools): account for the two network outcomes in the vocabulary count | 可废弃 |
| `change/nightly-kernel-reflow` | `de8b1901` | 105 | 139 | `6f660014` | #251M | nightly 内核回流 | fix(types): WinDLL 改 getattr+cast，消除 Windows mypy unused-ignore | 仅记录 |
| `change/openspec-error-zero` | `3806fe02` | 0 | 0 | `3806fe02` | #145C | change 其他 | docs(openspec): 独立验收 3 条 ERROR 归零 + 主规格十键改对（C-03） | 已含（0） |
| `change/openspec-lint-green` | `c01284f1` | 2 | 2 | `153f1ee8` | #146C | openspec lint | docs(openspec): Purpose 占位清零、memory 补 THEN，并加 fail-on-new 门禁 | 可废弃 |
| `change/p4-line-model-rebind-v2` | `0fd4812b` | 2 | 3 | `3673af1f` | #209C | 旧 nightly 壳/功能线 | Revert "feat: update workspace" | 可废弃 |
| `change/patch-0.1.2` | `d3918adf` | 8 | 9 | `25a54705` | #7C | change 其他 | docs(verification): 发布纪律（先 prerelease 再 promote）与 U2 复验记录 | 可废弃 |
| `change/path-key-case-ambiguity` | `edbad6b3` | 0 | 1 | `00d7ae4f` | #166C | change 其他 | docs(openspec): path-key-case-ambiguity 提案与设计（两条路线，待人裁） | 仅记录 |
| `change/path-key-case-ambiguity-impl` | `4fe347fc` | 0 | 0 | `4fe347fc` | #171M | change 其他 | docs(openspec): path-key-case-ambiguity 路线 A 落地记录（tasks / 变异 / UAT 定性） | 已含（0） |
| `change/path-key-case-ambiguity-uat` | `45b05840` | 0 | 0 | `45b05840` | #174M | change 其他 | docs(openspec): path-key-case-ambiguity UAT 实跑补齐（tasks 5.1 / 5.2） | 已含（0） |
| `change/portable-bundle` | `564edac3` | 0 | 0 | `564edac3` | - | change 其他 | ci: 重试 macOS runner 获取（macos-15 容量） | 已含（0） |
| `change/portal-composer-selection-feedback` | `9ff7ce4f` | 110 | 145 | `c3cf1ce9` | #109C | 旧 nightly 壳/功能线 | fix(shell): 门户 composer 选择模型/权限即时回写并随建会话传给宿主 | 可废弃 |
| `change/portal-turn-header-spacing` | `db50b9f8` | 110 | 145 | `c3cf1ce9` | #111C | 旧 nightly 壳/功能线 | fix(shell): 门户首轮补完成用时标题，置顶消息保留首条消息上边距 | 可废弃 |
| `change/prompt-overhead-trim` | `2e305a57` | 115 | 150 | `c3cf1ce9` | #113C | 旧 nightly 壳/功能线 | feat: update workspace | 可废弃 |
| `change/provider-tls` | `261b4632` | 16 | 21 | `1a2961f7` | #11C | change 其他 | fix(provider): 自签名端点改用显式 TLS 开关，并补齐模型与思考强度配置 | 可废弃 |
| `change/release-signing` | `60d025a7` | 24 | 27 | `c3cf1ce9` | #32C | change 其他 | 拆分 PR1：只留代码/CI/测试/openspec spec delta（文档与 proposal、design 移到堆叠分支） | 可废弃 |
| `change/release-signing-docs` | `9f78d1c5` | 25 | 28 | `c3cf1ce9` | #34C | 文档 | docs(release-signing): 签名文档、UAT 场次与 proposal/design（PR2，base = PR1 head） | 可废弃 |
| `change/review-backlog-att-2` | `69e1422e` | 1 | 1 | `dd454487` | - | 验收/取证 | docs(review): 记录 0.1.5 验收遗留 P3（附件用例假 id att-2） | 仅记录 |
| `change/s3a-member-approval-gate` | `17f85f1b` | 1 | 1 | `defec11b` | #233O | AgentTeam S3 | feat(team): 成员审批通道复用 HostApprovalGate（S3-A） | 需要收编 |
| `change/s3b-ask-lead-channel` | `bdee3b4a` | 1 | 1 | `defec11b` | #235O | AgentTeam S3 | feat(team): 成员问 Lead 的问题通道 ask_lead/answer_question（S3-B B-1） | 需要收编 |
| `change/s3b-ask-lead-channel-routing` | `e9aaa8e2` | 2 | 2 | `defec11b` | #238O | AgentTeam S3 | feat(team): 提问超时、重派作废与 Lead 分流三档（S3-B B-2） | 需要收编 |
| `change/s3c1-member-resume-message` | `d1a9cd2e` | 2 | 2 | `defec11b` | #243O | AgentTeam S3 | feat(host): 续聊成员的消息入口、轮驱动与成员上限 (S3-C1b / 卡 4 P3·P4·P5·P7·P8·P9) | 需要收编 |
| `change/s3c1-member-resume-team-bound` | `927b38bc` | 1 | 1 | `defec11b` | #241O | AgentTeam S3 | feat(host): 已结束成员 resume 保留团队归属，Lead 不在世只读 (S3-C1 / 卡 4 P1·P2·P6) | 需要收编 |
| `change/scheduler-0.1.5` | `93b304a6` | 20 | 23 | `c3cf1ce9` | #35C | 日程/融合 | feat(schedule): cron/interval 表达式与时区 DST 下次运行 (tasks 1.1-1.4) | 可废弃 |
| `change/scheduler-0.1.5-docs` | `844d329a` | 32 | 35 | `c3cf1ce9` | #41C | 文档 | docs(schedule): change 提案、设计、验证契约与 UAT 骨架 | 可废弃 |
| `change/scheduler-0.1.5-host-api` | `4585ae02` | 27 | 30 | `c3cf1ce9` | #42C | 日程/融合 | feat(host): /schedules 四个端点与协议冻结面 (tasks 5.1, 5.2, 5.4) | 可废弃 |
| `change/scheduler-0.1.5-host-runner` | `5923d0cf` | 27 | 30 | `c3cf1ce9` | #46C | 日程/融合 | style(host): 执行器切片测试导入排序（门禁绿） | 可废弃 |
| `change/scheduler-0.1.5-host-tasks` | `755e980d` | 27 | 30 | `c3cf1ce9` | #40C | 日程/融合 | style(host): 路由文件导入排序（门禁绿） | 可废弃 |
| `change/scheduler-0.1.5-runtime` | `3749baa7` | 23 | 26 | `c3cf1ce9` | #38C | 日程/融合 | style(schedule): 截断切片后的导入排序（门禁绿） | 可废弃 |
| `change/scheduler-0.1.5-runtime-cases` | `891ad543` | 23 | 26 | `c3cf1ce9` | #37C | 日程/融合 | test(schedule): 忙时跳过、连续失败暂停与重启恢复 (tasks 3.3-3.5, ADR-0071) | 可废弃 |
| `change/scheduler-0.1.5-shell-core` | `d868b016` | 28 | 31 | `c3cf1ce9` | #47C | 日程/融合 | feat(shell): 定时任务核心类型、展示翻译与端点客户端 (tasks 6.1) | 可废弃 |
| `change/scheduler-0.1.5-shell-store` | `3c7f01dc` | 29 | 32 | `c3cf1ce9` | #43C | 日程/融合 | feat(shell): 定时任务 store 状态与动作 (tasks 6.2) | 可废弃 |
| `change/scheduler-0.1.5-shell-ui` | `ec61544c` | 30 | 33 | `c3cf1ce9` | #44C | 日程/融合 | feat(shell): 定时任务面板——列表、表单与权限警示 (tasks 6.3) | 可废弃 |
| `change/scheduler-0.1.5-shell-wire` | `fb3fb304` | 31 | 34 | `c3cf1ce9` | #45C | 日程/融合 | feat(shell): 左栏入口、能力门控与面板判据 (tasks 6.3, 6.4) | 可废弃 |
| `change/scheduler-0.1.5-store` | `4ea71b70` | 21 | 24 | `c3cf1ce9` | #36C | 日程/融合 | feat(schedule): 任务定义持久化与坏文件降级 (tasks 2.1-2.4) | 可废弃 |
| `change/scheduler-0.1.5-trigger` | `fc2e6158` | 24 | 27 | `c3cf1ce9` | #39C | 日程/融合 | feat(host): 定时任务触发字段 trigger 与 capabilities.schedules (tasks 4.1, 5.3) | 可废弃 |
| `change/scheduler-0.1.5-v2-expressions` | `298a6b7b` | 46 | 51 | `c3cf1ce9` | #50C | 日程/融合 | feat(schedule): 1.1–1.4 cron/interval 解析与下次运行（含 DST） | 可废弃 |
| `change/scheduler-0.1.5-v2-host-api` | `c6741362` | 58 | 63 | `c3cf1ce9` | #57C | 日程/融合 | feat(schedule): 5.1–5.4 宿主 /schedules 端点与能力键 | 可废弃 |
| `change/scheduler-0.1.5-v2-model` | `760f11bf` | 47 | 52 | `c3cf1ce9` | #53C | 日程/融合 | feat(schedule): 2.1–2.2 任务定义模型与记录解析 | 可废弃 |
| `change/scheduler-0.1.5-v2-runner` | `e9ec8558` | 54 | 59 | `c3cf1ce9` | #56C | 日程/融合 | feat(schedule): 4.2 宿主侧执行器（一次运行一条会话） | 可废弃 |
| `change/scheduler-0.1.5-v2-runtime` | `0c02fe68` | 49 | 54 | `c3cf1ce9` | #52C | 日程/融合 | feat(schedule): 3.1–3.2 调度运行时（到期判定与只补一次） | 可废弃 |
| `change/scheduler-0.1.5-v2-runtime-busy` | `c4a9de54` | 50 | 55 | `c3cf1ce9` | #62C | 日程/融合 | feat(schedule): 3.3 忙时跳过（单飞 + 两种原因码） | 可废弃 |
| `change/scheduler-0.1.5-v2-runtime-loop` | `b7c57426` | 52 | 57 | `c3cf1ce9` | #54C | 日程/融合 | feat(schedule): 3.5 重启不重跑、坏时区降级与轮询循环 | 可废弃 |
| `change/scheduler-0.1.5-v2-runtime-pause` | `67d4a287` | 51 | 56 | `c3cf1ce9` | #61C | 日程/融合 | feat(schedule): 3.4 连续失败自动暂停 | 可废弃 |
| `change/scheduler-0.1.5-v2-shell-core` | `4cdcb910` | 59 | 64 | `c3cf1ce9` | #66C | 日程/融合 | feat(shell): 6.1 定时任务纯函数（摘要 / 结果文案 / 必填 / 警示 / 能力上限） | 可废弃 |
| `change/scheduler-0.1.5-v2-shell-entry` | `783bef32` | 63 | 68 | `c3cf1ce9` | #65C | 日程/融合 | feat(shell): 6.5 侧栏入口按能力键门控 | 可废弃 |
| `change/scheduler-0.1.5-v2-shell-form` | `6db8da96` | 62 | 67 | `c3cf1ce9` | #64C | 日程/融合 | feat(shell): 6.4 新建与编辑表单（必填校验 + 权限警示） | 可废弃 |
| `change/scheduler-0.1.5-v2-shell-panel` | `e4aa531a` | 61 | 66 | `c3cf1ce9` | #60C | 日程/融合 | feat(shell): 6.3 定时任务面板的列表与行操作 | 可废弃 |
| `change/scheduler-0.1.5-v2-shell-store` | `64e23a8d` | 60 | 65 | `c3cf1ce9` | #59C | 日程/融合 | feat(shell): 6.2 定时任务的 store 动作与四个端点封装 | 可废弃 |
| `change/scheduler-0.1.5-v2-specs` | `a2a34351` | 44 | 49 | `c3cf1ce9` | #48C | 日程/融合 | docs(schedule): change scheduled-tasks 提案、设计与任务清单 | 可废弃 |
| `change/scheduler-0.1.5-v2-specs-contract` | `a0babb72` | 45 | 50 | `c3cf1ce9` | #49C | 日程/融合 | docs(schedule): 三份规格增量（host-api / host-protocol / web-shell） | 可废弃 |
| `change/scheduler-0.1.5-v2-store` | `926c97d7` | 48 | 53 | `c3cf1ce9` | #51C | 日程/融合 | feat(schedule): 2.3–2.4 任务文件持久化（原子写 + 0600） | 可废弃 |
| `change/scheduler-0.1.5-v2-task-create` | `b9c5a984` | 55 | 60 | `c3cf1ce9` | #63C | 日程/融合 | feat(schedule): 4.3 任务校验与创建（task_from_body） | 可废弃 |
| `change/scheduler-0.1.5-v2-task-patch` | `1de6ffac` | 56 | 61 | `c3cf1ce9` | #67C | 日程/融合 | feat(schedule): 4.4 PATCH：改内容即重新开始 | 可废弃 |
| `change/scheduler-0.1.5-v2-trigger` | `7533509c` | 53 | 58 | `c3cf1ce9` | #55C | 日程/融合 | feat(schedule): 4.1 触发记录透传（user/message.payload.trigger） | 可废弃 |
| `change/scheduler-0.1.5-v2-view` | `a71a4b73` | 57 | 62 | `c3cf1ce9` | #58C | 日程/融合 | feat(schedule): 4.5 任务视图（下次运行 / 最近结果 / 暂停原因） | 可废弃 |
| `change/session-continuation` | `7ebdfcb0` | 111 | 146 | `c3cf1ce9` | #112C | 旧 nightly 壳/功能线 | feat(shell): ended 会话状态文案改「可继续」并同步 web-shell 规格 | 可废弃 |
| `change/session-hierarchy-dsh` | `c047626c` | 38 | 41 | `c3cf1ce9` | #19C | change 其他 | docs(openspec): 剔除 FF 坏样本的场景限定为已定稿步 | 可废弃 |
| `change/shell-reasoning-effort` | `669988d9` | 110 | 145 | `c3cf1ce9` | #118C | 旧 nightly 壳/功能线 | fix(shell): 无会话时选的思考强度落到默认 provider 记录 (N3) | 可废弃 |
| `change/shell-session-start` | `637922d7` | 0 | 0 | `637922d7` | - | 旧 nightly 壳/功能线 | fix(shell): 清掉界面实现说明，按钮组改横向居中 | 已含（0） |
| `change/shell-ui-dsh-alignment` | `6fb8d59e` | 0 | 0 | `6fb8d59e` | - | 旧 nightly 壳/功能线 | docs(verification): 补 shell-ui-dsh-alignment 验收证据索引 | 已含（0） |
| `change/shell-ui-polish-2` | `101130c0` | 0 | 0 | `101130c0` | #4C | 旧 nightly 壳/功能线 | docs(verification): 修正旧图 tab 形态与运行态引用 | 已含（0） |
| `change/shell-ui-v10.3-s1` | `06e27858` | 3 | 3 | `65f9de2f` | #255M | 壳 UI v10.3 | fix(shell): 修复 #255 侧栏按钮外边距折叠 | 仅记录 |
| `change/shell-ui-v10.3-s2` | `54cd4a44` | 2 | 2 | `65f9de2f` | #257O | 壳 UI v10.3 | feat(shell): 左栏桌面折叠与主区展开钮（S2） | 需要收编 |
| `change/shell-ui-v10.3-s3` | `1174afbd` | 1 | 1 | `65f9de2f` | #258O | 壳 UI v10.3 | feat(shell): 三栏几何默认 264/424 与夹取范围（S3） | 需要收编 |
| `change/shell-ui-v10.3-s4` | `fa694f04` | 2 | 2 | `65f9de2f` | #259O | 壳 UI v10.3 | feat(shell): 主会话顶栏 52px 单行化（S4） | 需要收编 |
| `change/shell-ui-v10.3-s8a` | `db8b78e7` | 2 | 2 | `65f9de2f` | #260M | 壳 UI v10.3 | fix(shell): 修复 #260 验收 ISSUES | 仅记录 |
| `change/shell-ui-v10.3-s9a` | `d618db4b` | 2 | 2 | `65f9de2f` | #261M | 壳 UI v10.3 | fix(shell): 修复 #261 验收 ISSUES | 仅记录 |
| `change/shell-ui-visual-alignment` | `49f0dcaf` | 0 | 0 | `49f0dcaf` | - | 旧 nightly 壳/功能线 | style(shell): 补 DSH 主行动蓝与第四档文字 token（审计颜色 token 第二轮） | 已含（0） |
| `change/skill-config` | `5e38f03b` | 20 | 25 | `1a2961f7` | #14C | change 其他 | chore(gates): basetemp 移到仓库外，避免向上查找扫进仓库自己的技能 | 可废弃 |
| `change/skill-config-0.1.5` | `bd0d3c86` | 11 | 11 | `c3cf1ce9` | #18C | change 其他 | docs(skill-config): 补第二批的设计取舍与 seam 判据 | 可废弃 |
| `change/skill-import-and-creator` | `f360c2ce` | 49 | 54 | `c3cf1ce9` | #68C | change 其他 | feat: update workspace | 可废弃 |
| `change/skill-import-s1-validation` | `6cca754a` | 44 | 49 | `c3cf1ce9` | #71M | change 其他 | feat(skill-package): 技能包 frontmatter 与命名校验（task 1.1） | 可废弃 |
| `change/skill-import-s2-validation-meta-dir` | `1b703a8e` | 45 | 50 | `c3cf1ce9` | #72C | change 其他 | feat(skill-package): 可选 _meta.json 与目录校验（task 1.2/1.3） | 可废弃 |
| `change/skill-import-s3-creator` | `c216fb28` | 46 | 51 | `c3cf1ce9` | #73C | change 其他 | feat(skill-creator): 校验委托 skill_package，产物改 zip，id 本地生成（task 2.1-2.4） | 可废弃 |
| `change/skill-import-s4-host-archive` | `d05245d0` | 47 | 52 | `c3cf1ce9` | #75C | change 其他 | feat(host): 技能包导入改收字节并按包形状识别（task 3.1-3.3/3.6） | 可废弃 |
| `change/skill-import-s5-host-endpoint` | `178a8b6a` | 48 | 53 | `c3cf1ce9` | #74C | change 其他 | feat(host): 导入支持层级落位、同名冲突与覆盖（task 3.4/3.5） | 可废弃 |
| `change/skill-import-s6-host-atomic` | `3be49ef8` | 49 | 54 | `c3cf1ce9` | #76C | change 其他 | fix(host): 覆盖改为先备份后替换，写失败回滚（UAT P2 / task 3.7） | 可废弃 |
| `change/skill-import-s7-shell` | `669a9fcd` | 50 | 55 | `c3cf1ce9` | #78C | 旧 nightly 壳/功能线 | feat(shell): 技能页单句说明、文件选择导入、层级选择与冲突确认（task 4.1-4.4） | 可废弃 |
| `change/skill-import-s8-shell-e2e` | `6a66598b` | 51 | 56 | `c3cf1ce9` | #77C | 旧 nightly 壳/功能线 | test(e2e): 技能导入闭环 Playwright 用例与宿主 HOME 隔离（task 5.1） | 可废弃 |
| `change/skill-import-s9-evidence` | `d406ff77` | 53 | 58 | `c3cf1ce9` | #80C | 验收/取证 | fix(test,spec,docs): 回滚判据改平台无关构造，补落位失败 Scenario，UAT/变异复判收口 | 可废弃 |
| `change/statusbar-tpot-ttft-combo` | `42fc54a8` | 70 | 79 | `c3cf1ce9` | #94C | 旧壳 UI（TTFT/TPOT） | fix(shell): 状态栏 TPOT/TTFT 组合改为水平同一行 | 需要收编 |
| `change/subagent-archive-sync-1.2-1.3` | `5eeec2e8` | 0 | 0 | `5eeec2e8` | #143C | change 其他 | docs(openspec): 1.3 归档 sync——delta 进 subagent-delegation 主规格、记录与 CURRENT 同步 | 已含（0） |
| `change/subagent-live-control` | `405ef325` | 0 | 2 | `edba530b` | #108C | change 其他 | docs(openspec): 收窄 C-02 propose 到 361 行（移出 UAT 骨架） | 仅记录 |
| `change/subagent-live-control-impl` | `e952e1de` | 0 | 0 | `e952e1de` | #126C | change 其他 | docs(spec): 1.1 delta 的父流口径对齐主规格，统一 1.3 真实端点时序 | 已含（0） |
| `change/subagent-live-entry-shape` | `cc33c628` | 0 | 0 | `cc33c628` | #132C | change 其他 | docs(openspec): 回填 C-03 的门禁实测与交付记录（4.1-4.3） | 已含（0） |
| `change/subagent-live-registration` | `b2737973` | 3 | 3 | `4b7f77c6` | #22C | change 其他 | docs(verification): live registration 的 UAT/变异/真实端点记录与 tasks 勾选 (4.1-4.4) | 可废弃 |
| `change/subagent-live-registration-1.1` | `3f39083b` | 0 | 0 | `3f39083b` | #23C | change 其他 | test(host): 活子会话不占根配额并更新任务清单 (3.1) | 已含（0） |
| `change/subagent-live-registration-1.1-a` | `6ac7d789` | 0 | 0 | `6ac7d789` | #27M | change 其他 | feat(subagent): 子会话派发成功即登记活条目 (1.1/1.2) | 已含（0） |
| `change/subagent-live-registration-1.1-archive` | `fc7c6459` | 4 | 4 | `1cd6063e` | #138C | change 其他 | docs(openspec): 1.1 归档三缺项补齐——主规格 sync、UAT 观察表回填、CURRENT 同步 | 可废弃 |
| `change/subagent-live-registration-1.1-archive-rebased` | `dc081c78` | 0 | 0 | `dc081c78` | #140C | change 其他 | docs(verification): C-09 复核 §4 加后续注记（1.1 归档包 a8df7d5 已补 sync 与 UAT 回填） | 已含（0） |
| `change/subagent-live-registration-1.1-b` | `16c42aac` | 0 | 0 | `16c42aac` | #28C | change 其他 | feat(host): 会话读面合并运行中子会话 (2.1-2.3/3.2) | 已含（0） |
| `change/subagent-live-registration-1.1-c` | `d977510a` | 0 | 0 | `d977510a` | #29C | change 其他 | docs(openspec): 1.1 读面降级九键并落 DSH 一手复核 (2.4) | 已含（0） |
| `change/subagent-live-registration-archive` | `4989a5d2` | 0 | 0 | `4989a5d2` | #107C | change 其他 | docs(verification): 重建 1.1 归档证据（C-09，reconstructed） | 已含（0） |
| `change/subagent-live-visibility` | `783d00b2` | 0 | 0 | `783d00b2` | #103C | change 其他 | docs(verification): 回填 subagent-live-visibility U1/U5 独立 UAT 记录与证据 | 已含（0） |
| `change/subagent-structured-receipt` | `eff6788e` | 0 | 0 | `eff6788e` | #104C | change 其他 | docs(verification): R2c 只记回执 duration_ms，不写未核实的墙钟时间 | 已含（0） |
| `change/t4-dep-baseline` | `d07a89c3` | 3 | 3 | `153f1ee8` | #160C | change 其他 | build(deps): 钉 aiohttp==3.14.3 并把 openspec fail-on-new 接进 gates（T4） | 可废弃 |
| `change/team-budget-and-limits` | `3395a104` | 0 | 0 | `3395a104` | #134C | change 其他 | docs(verification): C-08 UAT 观察表填实测值、补墙钟真实端点 R4、声明三条 misses；proposal 白名单同步 | 已含（0） |
| `change/team-member-surface` | `bc986377` | 0 | 0 | `bc986377` | #133C | change 其他 | docs(openspec): C-06 的裁决、验收证据与三份收尾记录（4.1-4.4） | 已含（0） |
| `change/team-member-surface-uat-fill` | `1fc2c3fa` | 0 | 0 | `1fc2c3fa` | #142C | change 其他 | docs(verification): 回填 C-06 UAT 观察表（U1–U5 独立判决） | 已含（0） |
| `change/team-messaging` | `42143271` | 0 | 0 | `42143271` | #135C | change 其他 | docs(verification): 变异表补 M8（D2 opt-in 的回归变异，11 条判据杀死） | 已含（0） |
| `change/team-messaging-rebuilt` | `3d2f59a7` | 3 | 3 | `7ff88a35` | #136C | change 其他 | docs(verification): C-07 真实端点、UAT 场次与复核终值、变异一轮（4.1-4.4） | 可废弃 |
| `change/team-model-tiering` | `a2e81266` | 2 | 2 | `7df16aa3` | #148C | team-model-tiering | feat: update workspace | 可废弃 |
| `change/team-model-tiering-v2` | `4ef3cd25` | 17 | 17 | `7df16aa3` | #167C | team-model-tiering | docs(team-model-tiering): 返修订正 UAT/变异/收尾任务（4.1–4.5） | 可废弃 |
| `change/team-preset-hot-reload` | `e670382d` | 3 | 3 | `3c2d436b` | #147C | team-preset-hot-reload | docs(team-preset-hot-reload): 收紧重载边界措辞（不替换组件实例） | 可废弃 |
| `change/team-preset-hot-reload-catalog` | `491ecfff` | 6 | 6 | `7df16aa3` | #157C | team-preset-hot-reload | feat(team): TeamPresetCatalog——派生门上的整表校验与一次引用交换 | 可废弃 |
| `change/team-preset-hot-reload-docs` | `e416ec93` | 6 | 6 | `7df16aa3` | #151C | team-preset-hot-reload | docs(team-preset-hot-reload): ADR-0075、proposal/design/tasks 增量与候选场次判据 | 可废弃 |
| `change/team-preset-hot-reload-docs-v3` | `9fc16b5f` | 9 | 9 | `7df16aa3` | #159C | team-preset-hot-reload | docs(team-preset-hot-reload): 错误码两层分工进规格、版本判据措辞收口为字节哈希 | 可废弃 |
| `change/team-preset-hot-reload-impl` | `b080fbc4` | 2 | 2 | `7df16aa3` | #149C | team-preset-hot-reload | feat(team): 成员 preset 表热重载——派生门懒检查、整表交换、失败保持旧表 | 可废弃 |
| `change/team-preset-hot-reload-o1-bind` | `9bf35e5e` | 5 | 5 | `7df16aa3` | #156C | team-preset-hot-reload | feat(team): 成员派生读 [team.presets.*]，旧键按 C-10 口径映射 | 可废弃 |
| `change/team-preset-hot-reload-o1-config` | `be289806` | 4 | 4 | `7df16aa3` | #154C | team-preset-hot-reload | feat(team): O1 修正——成员 preset 的配置源改为 [team.presets.*] | 可废弃 |
| `change/team-preset-hot-reload-propose-design` | `aaf7500b` | 2 | 2 | `7df16aa3` | #155C | team-preset-hot-reload | docs(team-preset-hot-reload): propose 第二段——design | 可废弃 |
| `change/team-preset-hot-reload-propose-spec` | `fc8ab99c` | 1 | 1 | `7df16aa3` | #152C | team-preset-hot-reload | docs(team-preset-hot-reload): propose 第一段——proposal、tasks 与两个 spec delta | 可废弃 |
| `change/team-preset-hot-reload-propose-uat` | `a672f7c3` | 3 | 3 | `7df16aa3` | #153C | team-preset-hot-reload | docs(team-preset-hot-reload): propose 第三段——UAT 场次骨架 | 可废弃 |
| `change/team-preset-hot-reload-wiring` | `c5cbfce9` | 7 | 7 | `7df16aa3` | #158C | team-preset-hot-reload | feat(team): 派生门接上 catalog——快照派生、子 config_hash 锚定、idle 唤醒不回读 | 可废弃 |
| `change/team-write-scope-lease` | `091b4105` | 0 | 1 | `dd454487` | - | change 其他 | docs(openspec): propose team-write-scope-lease (BL-01 写作用域租约) | 仅记录 |
| `change/team-write-scope-lease-impl` | `98078fba` | 0 | 0 | `98078fba` | #161C | change 其他 | docs(verification): UAT 判决表补机器可读行，check-change 归档检查通过 | 已含（0） |
| `change/tiering-p1` | `d7074052` | 0 | 0 | `d7074052` | #177C | team-model-tiering | feat(team): O1 成员预设表的类型、校验器与派生读表（tiering v2 P1） | 已含（0） |
| `change/tiering-p2` | `9e11f352` | 0 | 0 | `9e11f352` | #180M | team-model-tiering | docs(team-model-tiering): 规格复验两条必修与四处口径修正 | 已含（0） |
| `change/tiering-p4-wire-model` | `43b99963` | 0 | 1 | `d07c267d` | #188C | team-model-tiering | fix(team): 派生期按绑定模型克隆 provider，模型在请求体上生效（tasks 2.1/2.2/2.5） | 仅记录 |
| `change/turn-viewport-and-rate` | `c3cf1ce9` | 0 | 0 | `c3cf1ce9` | #15C | change 其他 | C20 shell: 助手消息动作行末尾显示本回合 token 消耗 | 已含（0） |
| `change/uat-fixes-0.1.5` | `48c02ee7` | 0 | 0 | `48c02ee7` | #10C | 修复 | feat(shell): 移植联网权限并按胶囊开关暴露 (C14) | 已含（0） |
| `change/ui-dsh-leftrail-composer` | `f82b35ea` | 105 | 138 | `c3cf1ce9` | #105C | 旧 nightly 壳/功能线 | fix(shell): 收口独立验收 I-1 / I-2 / I-4 | 可废弃 |
| `change/ui-dsh-residual-alignment` | `f116fac4` | 109 | 142 | `c3cf1ce9` | #106C | 旧 nightly 壳/功能线 | docs(design): §2.4 空列表行高与 §2.5 窄屏按实测改写 | 可废弃 |
| `change/vision-wire-diagnose` | `07f2ba5a` | 22 | 25 | `c3cf1ce9` | #21C | change 其他 | docs(verification): 补齐 provider-hot-reload 门禁实测与 wire 原文 | 可废弃 |
| `change/web-sigterm-regression` | `8f6d15d0` | 0 | 1 | `6f660014` | #247C | change 其他 | test(web): 补启动期停止信号竞态回归判据 | 仅记录 |
| `change/win-baseline-green` | `c6f1dc6a` | 0 | 0 | `c6f1dc6a` | #101C | Windows/覆盖率 | fix(win): Ctrl-C 改成往控制台输入缓冲区注入键记录 | 已含（0） |
| `change/windows-coverage-n2` | `da6b1080` | 6 | 6 | `11400163` | #199C | Windows/覆盖率 | docs(coverage): N2 交付报告（验收对照、排除清单、回滚、上报项） | 仅记录 |
| `change/windows-coverage-n2-v2` | `60e2b422` | 6 | 6 | `3673af1f` | #203C | Windows/覆盖率 | docs(coverage): N2 交付报告（验收对照、排除清单、回滚、上报项） | 仅记录 |
| `chore/coverage-windows-scope` | `0b60b597` | 2 | 2 | `3da2602f` | - | Windows/覆盖率 | chore(ci): 覆盖率取数步骤在 pytest 红时也跑（always + 自合并 partial） | 仅记录 |
| `chore/prototype-trim` | `30b6b6c8` | 113 | 148 | `c3cf1ce9` | - | 旧 nightly 壳/功能线 | feat: update workspace | 可废弃 |
| `chore/release-notes` | `f9c72181` | 15 | 19 | `1a2961f7` | - | chore(ci): 删除一次性回填工作流（0.1.4 的 fix log 已补 | chore(ci): 删除一次性回填工作流（0.1.4 的 fix log 已补，常规路径由 publish job 负责） | 可废弃 |
| `docs/agent-team-05-sync-ui-shell` | `901ba32d` | 60 | 60 | `defec11b` | #222M | 文档 | docs(agent-team): R-UI-65 task route role label, header row removed | 需要收编 |
| `docs/agent-team-09-branching-and-migration` | `6ca8dc20` | 4 | 4 | `defec11b` | #232M | 文档 | docs(agent-team): 09 更新 workbench #6/#7 关闭实测状态 | 仅记录 |
| `docs/c10-closeout` | `0b9fb90d` | 2 | 2 | `6c8bd914` | - | 文档 | docs(team): C-10 变异全量复跑 | 仅记录 |
| `docs/d4-openspec-incremental-gate` | `7bd873bd` | 0 | 1 | `3673af1f` | #210M | 文档 | docs(adr): 0080 openspec 门禁收窄为本 change 全绿 + 无新增红（D4） | 仅记录 |
| `docs/lessons-compact` | `520472c7` | 0 | 0 | `520472c7` | #185M | 文档 | docs(lessons): 收件箱 15 → 10 条、全文 260 → 194 行，五条原文归档 | 已含（0） |
| `docs/prototype-sync` | `a3af33fe` | 2 | 2 | `4d7c24b6` | - | 文档 | feat: update workspace | 仅记录 |
| `docs/sandbox-three-platforms` | `95b055fc` | 0 | 0 | `95b055fc` | #195M | 文档 | docs(reference): 新增沙箱三端机制说明文档 (N3) | 已含（0） |
| `docs/schedule-fusion-prototype` | `8b54ed8b` | 6 | 6 | `defec11b` | #223M | 文档 | docs(agent-team): 同步 C 侧体积实测口径 | 仅记录 |
| `eval/skill-mgmt-2026-12-18` | `6500ffe3` | 44 | 49 | `c3cf1ce9` | - | feat: update workspace | feat: update workspace | 仅记录 |
| `evidence/subagent-live-registration-uat` | `afe73fc8` | 2 | 2 | `24040a3d` | - | 验收/取证 | docs(verify): 补两份原始输出（全局 ignore 掉 *.log，改 .txt） | 仅记录 |
| `evidence/subagent-live-visibility-uat` | `fe663843` | 1 | 1 | `bef1d926` | - | 验收/取证 | docs(verify): subagent-live-visibility UAT 独立执行与判决（6/6 PASS，真实端点 BLOCKED） | 仅记录 |
| `exp/agent-team` | `93500bf6` | 3 | 3 | `dd454487` | - | feat: update workspace | feat: update workspace | 仅记录 |
| `exp/agent-team-0.1.5` | `1d6c1b81` | 0 | 0 | `1d6c1b81` | - | [auto] change/shell-ui-v10.3-s9a (#261) | [auto] change/shell-ui-v10.3-s9a (#261) | 已含（0） |
| `feat/brand-mark-shell` | `69bd1b8a` | 1 | 1 | `defec11b` | #231O | 品牌 sunday | feat(shell): 新增 BrandMark 红点点阵品牌标组件 | 需要收编 |
| `feat/schedule-tools-proxy` | `c712f04b` | 3 | 3 | `defec11b` | #228M | 日程/融合 | fix(schedule): 收紧代理路径/端口校验与列表强制过滤 | 仅记录 |
| `feat/shell-composer-r-ui-19` | `c6aedb9e` | 1 | 1 | `defec11b` | #230O | 旧 nightly 壳/功能线 | feat(shell): Composer 与底栏按 R-UI-19 原型调整 (S4) | 需要收编 |
| `feat/shell-schedule-fusion` | `ccb5fd6a` | 6 | 6 | `defec11b` | #224M | 日程/融合 | fix(shell): 重连 ready 清空错误并收紧检查器时间字段 | 仅记录 |
| `feat/shell-schedule-fusion-a2` | `8178530f` | 8 | 11 | `beb10892` | #225M | 日程/融合 | merge: 同步 exp@beb10892 到 A2 分支 | 仅记录 |
| `fix/adr-lease-ref` | `55255770` | 0 | 1 | `00d7ae4f` | - | 修复 | fix(lease): 写租约 ADR 引用 0068 → 0076（仅注释） | 仅记录 |
| `fix/fences-case-insensitive-fixture` | `b36c165f` | 0 | 0 | `b36c165f` | #181M | 修复 | test(fences): 让「折叠无法验证」用例不再依赖大小写敏感文件系统 | 已含（0） |
| `fix/live-visibility-snapshot-and-failed-entry` | `c7be7d33` | 1 | 1 | `7df16aa3` | - | 修复 | feat: update workspace | 回填项（已选→仅记录） |
| `fix/queue-full-code` | `33b4a42d` | 2 | 2 | `defec11b` | #229M | 修复 | docs(openspec): 同步 host-api 成员收件箱满 TEAM_QUEUE_FULL | 仅记录 |
| `fix/queue-full-hint` | `045a09c2` | 0 | 1 | `defec11b` | #226M | 修复 | fix(shell): 429 提示按错误码区分收件箱满与会话忙 | 仅记录 |
| `fix/session-start-team-tools` | `2ea18ccf` | 0 | 0 | `2ea18ccf` | #184M | 修复 | fix(team): session/start 记录接线后的 Team 工具面 (ISSUE-1) | 已含（0） |
| `fix/trial-gates-job-name` | `b18f5928` | 26 | 30 | `85e58529` | #176M | trial/umbrella | ci(trial): 固定 gates job 名，避免矩阵值拼进 check 名 | 可废弃 |
| `fix/win-shell-vitest-encoding` | `39422542` | 1 | 1 | `3673af1f` | #204C | 旧 nightly 壳/功能线 | fix(shell): kernel_projection 写 utf-8 字节，修 Windows 的 vitest 编码红 | 仅记录 |
| `fix/win32-mypy-process-containment` | `4c604a3f` | 0 | 0 | `4c604a3f` | #202M | 修复 | docs(verification): 记录 process_containment win32 mypy 修复证据与回滚 | 已含（0） |
| `fix/windows-ctrl-c-injection` | `315b4ec2` | 1 | 1 | `d8cbbade` | #183C | Windows/覆盖率 | fix(cli-blackbox): 回退 Ctrl-C 投递到 trial 验证过的 GenerateConsoleCtrlEvent 方案 | 可废弃 |
| `fix/windows-ctrl-c-injection-v2` | `b0c7fded` | 0 | 0 | `b0c7fded` | #186M | Windows/覆盖率 | test(cli-blackbox): Ctrl-C 改成挂目标控制台 + 组号 0 广播的一次性 helper | 已含（0） |
| `integration/nightly-2026-12-17` | `1128d3cc` | 18 | 23 | `1a2961f7` | - | nightly 集成线 | chore(ci): release-notes.mjs 纳入打包触发路径 | 可废弃 |
| `integration/nightly-2026-12-18` | `3949d19a` | 102 | 135 | `c3cf1ce9` | - | nightly 集成线 | merge: change/ci-gates-platform-green 合入 nightly（保留跨平台 profile 文本判据，其余 CRLF/编码修入） | 需要收编 |
| `integration/nightly-2026-12-20` | `c0a16c16` | 109 | 144 | `c3cf1ce9` | - | nightly 集成线 | merge: change/ui-dsh-residual-alignment 合入 nightly（I-3 / O-1 / O-2 + 两行文档修正；含 f82b35e 历史，快进等价，无冲突） | 可废弃 |
| `integration/nightly-2026-12-21` | `a3454506` | 17 | 21 | `7df16aa3` | - | nightly 集成线 | merge: change/team-model-tiering（D4 模型分层：[team.presets.<name>].model、装配期校验、子 endpoint.model 替换）进 nightly-2026-12-21 | 可废弃 |
| `integration/nightly-2026-12-22` | `c956e4c6` | 28 | 40 | `7df16aa3` | - | nightly 集成线 | feat: update workspace | 可废弃 |
| `integration/nightly-2026-12-25` | `b5786bb2` | 0 | 1 | `11400163` | - | nightly 集成线 | merge: exp/agent-team-0.1.5 (1140016) into integration/nightly-2026-12-25 | 仅记录 |
| `integration/nightly-2026-12-26` | `defec11b` | 0 | 0 | `defec11b` | #213C | nightly 集成线 | test(host): 钉住成员收件箱的 429/400、多轮回执、工具在途与回执唤醒 (#221) | 已含（0） |
| `main` | `dd454487` | 0 | 0 | `dd454487` | - | docs(openspec): 归档已结束会话自动恢复变更 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `merge/n1-main-gate-fix` | `26102172` | 0 | 0 | `26102172` | #178M | 修复 | merge: 合入 N1 main 门禁修复（change/main-gate-fix@867ed7b） | 已含（0） |
| `ops/collect` | `0144ecf4` | 1 | 1 | `dd454487` | - | ops: collect gates on c6f1dc6 | ops: collect gates on c6f1dc6 | 仅记录 |
| `ops/report` | `5d583f5b` | 2 | 2 | `dd454487` | - | report 50470086409 | report 50470086409 | 仅记录 |
| `plan/visual-release-roadmap` | `9e1e0ca9` | 0 | 0 | `9e1e0ca9` | - | docs(plan): 发布轨 18 个工作项、D1–D3 里程碑与 D1 最小 | docs(plan): 发布轨 18 个工作项、D1–D3 里程碑与 D1 最小改动集 | 已含（0） |
| `probe/ctrl-c-diff` | `3da2602f` | 0 | 0 | `3da2602f` | - | 变异/探针 | test(cli): windows Ctrl-C 改用控制台广播投递（#186） | 已含（0） |
| `probe/ctrl-c-teardown-window` | `42a9f616` | 3 | 4 | `d07c267d` | - | 变异/探针 | probe(ci): 第二轮取证腿 = 修复 aa4db3e 与变异 dd368f8（各 25 轮） | 仅记录 |
| `probe/merge-187` | `6a722f92` | 3 | 5 | `3da2602f` | - | 变异/探针 | probe: N1 差分证据报告（逐 blob 定位 + A/B + 窗口读数） | 仅记录 |
| `probe/win-ctrl-c` | `3b055c94` | 10 | 10 | `d8cbbade` | - | 变异/探针 | test(probe): spawn 前显式清掉继承来的 ignore 位 + 三条真 Ctrl-C 判据同跑 | 仅记录 |
| `qa/live-visibility-gaps` | `a7e86020` | 1 | 1 | `7df16aa3` | - | docs(verification): 1.2 补验 LOG_UNREADABL | docs(verification): 1.2 补验 LOG_UNREADABLE 与裸 /events（真实端点，ISSUES 2 项） | 仅记录 |
| `qa/live-visibility-real-endpoint` | `a9e74534` | 0 | 0 | `a9e74534` | - | docs(verification): 1.2 subagent-live-vi | docs(verification): 1.2 subagent-live-visibility 真实端点 PASS（C1–C7） | 已含（0） |
| `qa/structured-receipt-provider-error` | `93dd4cc5` | 0 | 0 | `93dd4cc5` | - | docs(verification): 1.3 补 PROVIDER_ERROR | docs(verification): 1.3 补 PROVIDER_ERROR 真实故障注入证据（R2d，4.1/1.2 证据补齐） | 已含（0） |
| `release/0.2.0` | `72999e01` | 1 | 1 | `1d6c1b81` | - | release 版本落点 | release: 0.2.0 版本落点统一 | 需要收编 |
| `review/full-audit-2026-12-16` | `72dbda4e` | 0 | 0 | `72dbda4e` | - | 验收/取证 | docs(review): 全量代码审查与内核/外壳双线路线（只文档，不改 src/shell） | 已含（0） |
| `review/ui-dsh-leftrail-composer` | `cd5ff4ee` | 105 | 138 | `c3cf1ce9` | - | 旧 nightly 壳/功能线 | feat: update workspace | 仅记录 |
| `test/member-session-inbox-criteria` | `7ab82c91` | 2 | 3 | `360780c2` | #220C | test(host): 钉住成员收件箱的 429/400、多轮回执、工具在途与回 | test(host): 钉住成员收件箱的 429/400、多轮回执、工具在途与回执唤醒 | 可废弃 |
| `test/schedule-fusion-verification` | `96deae87` | 5 | 5 | `defec11b` | #227M | 日程/融合 | test(shell): 用 A2 2092e7a + B2 c712f04 复跑并回填自检表 | 仅记录 |
| `trae/agent-00b6281851b39dbe` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-01815d9c179d39e4` | `dbcc4a2f` | 2 | 2 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-038725e09a901c33` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-06336d7301855612` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-06642ddc47a478f2` | `61a7227b` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-06778a412c3caeef` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-07895078523e32e4` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-07f35434f3858327` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-096d2638f2b31457` | `67f4c9a1` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-0a75cc8302d01979` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-0b535b8d33b75865` | `7f4c929c` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-0de4897156562ba9` | `3438daca` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-0e0f569cf9470aef` | `63d16def` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-1015403b28c559bb` | `df90f720` | 2 | 2 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-16fa442b7437cfb8` | `449afa95` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-17cad4bc5c47f196` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-17f03ae2c1e82d55` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-18da08740a0869c5` | `af04db73` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-19e7e635c6ac7f6e` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-1b446c008aaf4282` | `dd1736c8` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-1dd35a3326e67b45` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-1e521dc8d2c08421` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-1faa05d76a74f826` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-1fd035a7ab21a1bf` | `228870c4` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-227394a927c93d0c` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-244c91609f29ce29` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-250cbb79c5df16c0` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-268754c2fe779713` | `d9580858` | 0 | 0 | `d9580858` | - | agent 快照 | chore(openspec): 归档 shell-v6-visual-alignment，同步主规格与 CURRENT（2026-12-15） | 已含（0） |
| `trae/agent-26a320706d2f449e` | `b3946ced` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-27c21524d17cfac3` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-27cb0b5db8e895de` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-27ef57decb241253` | `5d4b1236` | 2 | 2 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-289b670c56b4b2fe` | `8f2b083b` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-28a02220ab65f208` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-28ff48bc4114ec5f` | `b97f537e` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-29408008d01084db` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-2b17462b14fb82e3` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-2b46fc4616cf08ce` | `c8d9fb00` | 2 | 2 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-2c1c42f5bda0fdac` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-2d224c3dfd5feceb` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-2d3eea334399d129` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-2fb4d1028ad52201` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-305b297f11ef53b7` | `49b59c1b` | 2 | 2 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-311539b7b412e9c7` | `d9580858` | 0 | 0 | `d9580858` | - | agent 快照 | chore(openspec): 归档 shell-v6-visual-alignment，同步主规格与 CURRENT（2026-12-15） | 已含（0） |
| `trae/agent-319b070c474d99af` | `f391826b` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-331f92b56dd64eac` | `a929eb4f` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-33381db2f043be67` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-3442751922bba9a1` | `3738db0e` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-34ec92e8e58939c0` | `ba433935` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-366610e12ed0b0a2` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-36ed5efb47179838` | `22ffeb50` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-3860ff3bd60dfcc7` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-38bd3616941c4cad` | `46a490de` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-39bab725c5eafc98` | `9267e771` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-3ab5df88ca546b98` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-3c836e9a29f6f8dd` | `85e58529` | 0 | 0 | `85e58529` | - | agent 快照 | chore(openspec): 归档 shell-v5-permission-and-layout 并同步主规格 | 已含（0） |
| `trae/agent-3cc71dad48bdb1a5` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-3f3cc20d3d69eafd` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-4197a2a3f47e0d08` | `d17d2732` | 10 | 10 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-453d25e04ef57c44` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-4944d2d95e93901e` | `087fb470` | 0 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-49c8e91db85c99b1` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-49fd1f0fefb316f2` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-4b7f8e0a65c390d8` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-4d1f2821f808f7af` | `fa127012` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-4d3a2257798a16bb` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-4e115cb0317bcfd1` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-4fdb8eadccbbd328` | `9d34ce46` | 2 | 2 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-515e619de4cd799a` | `495e0609` | 2 | 2 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-51ad651edcd07b02` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-53d8291223eab08f` | `442d6d3c` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-579982a0be62a56c` | `3262557e` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-5c4979295326eaf7` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-5c9fc64d52d34ded` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-5d3a52dd4d85ee32` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-5fc1e81c97983c54` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-61dc536dc031342e` | `59648eed` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-64cc47b96b1f37b8` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-6730696491d3cf14` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-678a0efacd13675a` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-68620f32f38be9e1` | `60eab95c` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-6d2529f4e2724a33` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-6f4d1bdcd84651e6` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-70365560f23d8459` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-70923730d7a84b46` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-70d0c8abf92ed7cb` | `1029d486` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-70e290ce4f7bdd00` | `f8bb2e3e` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-7164ace3f677995a` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-71b778087b19f39b` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-733f4dc67ce12c7a` | `ade3ad88` | 3 | 3 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-73fdc6984b711103` | `37d6fe3d` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-77110a7849b11304` | `39a831ae` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-7b3a94797cdf3eae` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-7e254becfba84ed7` | `de362ffd` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-7e99bb38bf0d2c86` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-819f0c20cefefae3` | `253db836` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-8257ad91f63cde06` | `8e170f2f` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-899b166d0f4a1d5a` | `63ed7413` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-8aa8dbb5a1859f25` | `9898c012` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-8bafd27838ef7945` | `74a82cb7` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-8bc67aa31fd9952a` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-8d65f930883cb4ea` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-8fa197fc47001603` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-8faa77226f4dfcb7` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-9369bbd9942983a9` | `d9580858` | 0 | 0 | `d9580858` | - | agent 快照 | chore(openspec): 归档 shell-v6-visual-alignment，同步主规格与 CURRENT（2026-12-15） | 已含（0） |
| `trae/agent-9725b6a098c8080c` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-97811d62214886b6` | `e663fc73` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-9bc585891cbcc5e5` | `f40c1280` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-9ebb349af6420a14` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-a0f3c35c9d1da6e1` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-a2481f3395ad600c` | `d9580858` | 0 | 0 | `d9580858` | - | agent 快照 | chore(openspec): 归档 shell-v6-visual-alignment，同步主规格与 CURRENT（2026-12-15） | 已含（0） |
| `trae/agent-a2d81f80bcce7ad6` | `5d6364c5` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-a87f64b42dcf7306` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-a95c5cc5ad15133d` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-abbb8096c98e17b5` | `fed4b530` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-acc4ae65d5fdc9e8` | `a6835920` | 2 | 2 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-aee2bd255f83a62f` | `117c9f34` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-b3de0f74e3e3dd24` | `24db9031` | 2 | 2 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-b4fd3d7e65b66701` | `85e58529` | 0 | 0 | `85e58529` | - | agent 快照 | chore(openspec): 归档 shell-v5-permission-and-layout 并同步主规格 | 已含（0） |
| `trae/agent-b734563ba9825ede` | `f36a72a3` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-b90bd00f46ec9e3b` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-b96c78b6dde4ff12` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-ba6e56319aeb2de3` | `6e304f42` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-ba907c393e2e5825` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-bbcc0bc4ef96538b` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-bcf7b0b4ef5145ce` | `f54507ed` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-be3b50d243abb480` | `d9580858` | 0 | 0 | `d9580858` | - | agent 快照 | chore(openspec): 归档 shell-v6-visual-alignment，同步主规格与 CURRENT（2026-12-15） | 已含（0） |
| `trae/agent-be83800df54aebbe` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-c0352c2b4afb6e93` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-c0cc8966fb68618c` | `23bcb887` | 3 | 3 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-c21f1782476a6915` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-c34354628bafac85` | `99915bbb` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-c35cd4b997e7bed0` | `8ed16e34` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-c40dfc3299662581` | `d55d4a87` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-c94749d3c224fc50` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-c9c28141dc5df507` | `5af237a8` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-ccf4dbfeeba8d61d` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-cd7335afc7d90d6f` | `85e58529` | 0 | 0 | `85e58529` | - | agent 快照 | chore(openspec): 归档 shell-v5-permission-and-layout 并同步主规格 | 已含（0） |
| `trae/agent-cdb85102cde7d430` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-cf6ea2793dee9735` | `aa813270` | 2 | 2 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-cf7da212c6da4f1f` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-d4e785b0a13b2be7` | `54892726` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-dcbfde95a1870122` | `132ff86f` | 17 | 17 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-df2cd0639c467a30` | `1007f17e` | 3 | 3 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-df491485a06b6b73` | `0c40f763` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-dfbed21959ed3421` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-e0b209dd282dd40b` | `e17955e4` | 3 | 3 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-e105874856aa2031` | `8e0edf13` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-e13e272888ef56f6` | `49d1bfa5` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-e2985feed23833ac` | `ee44f85e` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-e54b65d48ebd06fa` | `9717c09c` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-e54eb62e332101b3` | `10f12f74` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-e5da7006a41e4322` | `db35f2a9` | 2 | 2 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-e802933c6826f04c` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-ea1656148fae450f` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-eb02a34c94ce18d4` | `45283255` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-ec656fd078187ed8` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-ec8c23a0cdc16ee9` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-f13f9e227c951703` | `e787165c` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-f3f6784a1566e786` | `d9580858` | 0 | 0 | `d9580858` | - | agent 快照 | chore(openspec): 归档 shell-v6-visual-alignment，同步主规格与 CURRENT（2026-12-15） | 已含（0） |
| `trae/agent-f4c673ac49fc1027` | `d9580858` | 0 | 0 | `d9580858` | - | agent 快照 | chore(openspec): 归档 shell-v6-visual-alignment，同步主规格与 CURRENT（2026-12-15） | 已含（0） |
| `trae/agent-f6281a255cdaf77b` | `5a886558` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-f6cee6626478cb30` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-f6e5c2171c21d5b1` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-f88d0389675708a7` | `d9580858` | 0 | 0 | `d9580858` | - | agent 快照 | chore(openspec): 归档 shell-v6-visual-alignment，同步主规格与 CURRENT（2026-12-15） | 已含（0） |
| `trae/agent-f8ab1df5f470469f` | `d9580858` | 0 | 0 | `d9580858` | - | agent 快照 | chore(openspec): 归档 shell-v6-visual-alignment，同步主规格与 CURRENT（2026-12-15） | 已含（0） |
| `trae/agent-fb84c6fb8dddc626` | `1225f649` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-fbb99c4d7595a690` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-fc9c196162340bd6` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/agent-ff41104758d091fc` | `f353fd83` | 1 | 1 | `dd454487` | - | agent 快照 | feat: update workspace | 可废弃 |
| `trae/agent-ffbe3d9a683753e0` | `dd454487` | 0 | 0 | `dd454487` | - | agent 快照 | docs(openspec): 归档已结束会话自动恢复变更 | 已含（0） |
| `trae/review-4.4-exp-7b8e3eb` | `6a8ea935` | 1 | 1 | `7b8e3ebe` | - | 验收/取证 | feat: update workspace | 仅记录 |
| `trae/review-4.4-idle-106e193` | `3bc1e6c8` | 1 | 1 | `106e1936` | - | 验收/取证 | feat: update workspace | 仅记录 |
| `trae/review-bl01-r2-00e1015` | `7324f28f` | 1 | 1 | `00e10155` | - | 验收/取证 | feat: update workspace | 仅记录 |
| `trial/agent-rd` | `4ecb2f8d` | 26 | 31 | `85e58529` | #1O | trial/umbrella | ci(gates): 给 gates job 钉死 check 名 (#176) | 可废弃 |
| `trial/s2-network-isolation` | `5e88d454` | 7 | 7 | `85e58529` | - | trial/umbrella | docs(openspec): 补 s2-network-isolation change 与 ADR-0070 (S2 3.1-3.4) | 仅记录 |
| `trial/s3-read-isolation` | `d7700a3d` | 5 | 5 | `85e58529` | - | trial/umbrella | docs(openspec): 补 s3-read-isolation change 与 ADR-0069 (S3 3.1-3.4) | 仅记录 |
| `trial/s4-windows-acl` | `63350efa` | 5 | 5 | `85e58529` | - | trial/umbrella | docs(openspec): s4-windows-acl change、ADR-0069 与接线说明 (S4 4.1-4.3) | 仅记录 |
| `trial/s5-macos-ci` | `c19f2531` | 4 | 4 | `85e58529` | - | trial/umbrella | ci(gates): 门禁矩阵加 macos-latest，S5 让 Seatbelt 判据真跑 | 仅记录 |
| `uat/subagent-live-visibility-c44714a` | `9735f1d9` | 0 | 1 | `c44714a5` | - | 验收/取证 | feat: update workspace | 仅记录 |
| `uat/team-model-tiering` | `1a72b9f6` | 3 | 3 | `aea12600` | - | team-model-tiering | docs(verification): team-model-tiering UAT 判据修正与 U3/U5/U6 复跑（ISSUE-2 / ISSUE-3） | 可废弃 |
| `uat/team-write-scope-lease-5.2` | `9b42cf64` | 2 | 2 | `7b8e3ebe` | - | 验收/取证 | docs(verification): 5.2 UAT 判决（独立代理跑，PASS WITH FINDINGS）与原始证据 | 仅记录 |
| `verify/scheduled-tasks-gates` | `b7901a56` | 69 | 74 | `c3cf1ce9` | - | 日程/融合 | docs(verification): 按 nightly 08ed1b75 修正 scheduled-tasks 基线（栈已合入） | 仅记录 |
| `verify/shell-session-start-a942ba0` | `a942ba01` | 0 | 0 | `a942ba01` | - | 旧 nightly 壳/功能线 | docs(verification): 修正 P1 断言的实际视口（1280×720，非 1214） | 已含（0） |
| `verify/ui-dsh-leftrail-composer-f82b35e` | `d9099d34` | 106 | 139 | `c3cf1ce9` | - | 旧 nightly 壳/功能线 | feat: update workspace | 仅记录 |
| `verify/win-shell-vitest-encoding-on-203` | `de622264` | 7 | 7 | `3673af1f` | - | 旧 nightly 壳/功能线 | fix(shell): kernel_projection 写 utf-8 字节，修 Windows 的 vitest 编码红 | 仅记录 |

### 分支前缀分布

- `change`: 209
- `trae`: 174
- `fix`: 11
- `docs`: 8
- `integration`: 7
- `feat`: 5
- `trial`: 5
- `probe`: 4
- `verify`: 4
- `chore`: 3
- `qa`: 3
- `uat`: 3
- `accept`: 2
- `evidence`: 2
- `exp`: 2
- `ops`: 2
- `review`: 2
- `test`: 2
- `audit`: 1
- `eval`: 1
- `main`: 1
- `merge`: 1
- `plan`: 1
- `release`: 1

## 2. 重点核对

### 2.1 integration/nightly-*（7 条）

| branch | head | cherry+ | rev-list(含 merge) | merge-base | 与 exp 关系 | 主题/结论 |
|---|---:|---:|---:|---:|---|---|
| `integration/nightly-2026-12-17` | `1128d3cc` | 18 | 23 | `1a2961f7` | ancestor-of-exp=False | 旧 main 0.1.1–0.1.4 发布/签名/CI 线；未进 exp；可废弃/仅记录 |
| `integration/nightly-2026-12-18` | `3949d19a` | 102 | 135 | `c3cf1ce9` | ancestor-of-exp=False | 旧 nightly 主集成线；内核改动由 #251 b62625a3 squash 回流；壳层旧 UI 未进（TTFT/TPOT 需从此支/statusbar 分支收编）；其余可废弃/仅记录 |
| `integration/nightly-2026-12-20` | `c0a16c16` | 109 | 144 | `c3cf1ce9` | ancestor-of-exp=False | = 12-18 + 9 个 UI dsh 对齐/文档提交；旧壳线，被 v10.3 取代；可废弃/仅记录 |
| `integration/nightly-2026-12-21` | `a3454506` | 17 | 21 | `7df16aa3` | ancestor-of-exp=False | 12-22 的真子集（21 提交 = 12-22 去掉 hot-reload 16 + TTFT 文档 2 + 0.1.1 落点 1） |
| `integration/nightly-2026-12-22` | `c956e4c6` | 28 | 40 | `7df16aa3` | ancestor-of-exp=False | 40 提交：credentials 13、hot-reload 16、lint 3、live-vis 2、tiering 3、TTFT 文档 2、0.1.1 落点 1；按用户选择回填后其余可废弃 |
| `integration/nightly-2026-12-25` | `b5786bb2` | 0 | 1 | `11400163` | ancestor-of-exp=False | 仅 1 个 merge commit（b5786bb2，父 dd45448+11400163）；内容即 exp@11400163；cherry=0；仅记录/可废弃 |
| `integration/nightly-2026-12-26` | `defec11b` | 0 | 0 | `defec11b` | ancestor-of-exp=True | head defec11b 就是 exp 第一父链历史提交（#221）；0 独有提交；仅记录（tag 指针） |

### 2.2 nightly-2026-12-22 的 40 提交构成

```text
credentials-provider     commits=12 merges= 1  nonmerge=1f09fa8f,80ddaaa5,e0866ee2,08dfc78f,77bdcbef,df73a1a4,39ea428a,002f7311,93cdbbed,8be73f8c,e2f4ef15,0f8501fb  merges=ddf49d6b
team-preset-hot-reload   commits= 8 merges= 8  nonmerge=d7e5856d,c5cbfce9,491ecfff,9bf35e5e,be289806,a672f7c3,aaf7500b,fc8ab99c  merges=5b0f39de,d95bde29,054053cc,ab2ee164,f46b5b67,675aa2a9,4440e688,79aeb913
openspec-lint            commits= 2 merges= 1  nonmerge=c01284f1,74b8daa6  merges=dbef74d1
live-visibility-fix      commits= 1 merges= 1  nonmerge=c7be7d33  merges=5e940981
team-model-tiering       commits= 2 merges= 1  nonmerge=a2e81266,e8aa3aca  merges=a3454506
ttft-tpot-docs           commits= 2 merges= 0  nonmerge=98a96f8e,ed46e560  merges=
artifact-0.1.1           commits= 1 merges= 0  nonmerge=c956e4c6  merges=
total=40 nonmerge=28 merges=12
```

### 2.3 change/credentials-provider*（16 条）

| branch | head | cherry+ | rev | in-night22? | PR | 处置 |
|---|---:|---:|---:|---|---|---|
| `change/credentials-provider` | `a71a3fc2` | 3 | 3 | NO | #110C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-a1` | `9d778285` | 4 | 4 | NO | #116C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-a2` | `de42df2a` | 7 | 7 | NO | #115C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-a3` | `6df1d561` | 5 | 5 | NO | #117C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-b` | `3b8aab2c` | 8 | 8 | NO | #120C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-b1a` | `d87e1728` | 8 | 8 | NO | #122C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-b1b` | `937bc21d` | 9 | 9 | NO | #123C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-b2` | `ff443bc4` | 9 | 9 | NO | #121C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-b2-split` | `d99f3423` | 13 | 13 | NO | #124C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-c` | `2b86fe70` | 10 | 10 | NO | #125C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-d` | `f5da0de2` | 11 | 11 | NO | #127C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-d2` | `2fbb4ddf` | 12 | 12 | NO | #129C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-d3` | `0d89edd2` | 14 | 14 | NO | #130C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-impl` | `6d2400da` | 4 | 4 | NO | #114C | 被 night22 的 v3 栈取代；可废弃 |
| `change/credentials-provider-impl-v2` | `002f7311` | 5 | 5 | YES | #119C | CANONICAL（night22 选中的 12 提交栈，回填来源；回填后仅记录） |
| `change/credentials-provider-v3` | `1f09fa8f` | 12 | 12 | YES | #150C | CANONICAL（night22 选中的 12 提交栈，回填来源；回填后仅记录） |

### 2.4 #230、#262/#263/#252 基线支、kernel-reflow、main-baseline-*

| branch | head | cherry+ | rev | PR | 内容/证据 | 处置 |
|---|---:|---:|---:|---|---|---|
| `feat/shell-composer-r-ui-19` | `c6aedb9e` | 1 | 1 | #230O | #230 OPEN 非 draft；1 提交改 7 文件（Composer/UsageBar/Styles，R-UI-19 S4）；7 文件均与 exp 不同 | 需要收编（open PR） |
| `change/main-baseline-ubuntu` | `2f182dc3` | 1 | 1 | #262O | #262 OPEN draft→main；web.py 与 exp 仅剩 CORS 新方法差异；跨平台测试栈 | 仅记录（main 基线轨；exp 已有等价/更新内容，不 cherry-pick） |
| `change/main-baseline-windows` | `858a3904` | 4 | 4 | #263O | #263 OPEN draft→main；含 #262 + 3 提交；exp 已有 CTRL_BREAK 与 N2/后续修复 | 仅记录（main 基线轨） |
| `change/main-gates-macos` | `1773f31d` | 5 | 5 | #252O | #252 OPEN draft→main；含 #263 + macos 矩阵；exp gates.yml 已有 macos-latest/timeout 45 | 仅记录（main 基线轨；macos 门禁 exp 已有） |
| `change/main-baseline-green` | `4753b2c4` | 6 | 6 | #256C | #256 CLOSED；并行基线 6 提交（web 信号顺序等） | 仅记录/可废弃（main 轨旧变体；内容被 exp 覆盖） |
| `change/fix-uv-index-pypi` | `822d7f29` | 5 | 5 | #239C | PR CLOSED；uv index 回滚旧栈 | 可废弃/仅记录（main 轨旧栈） |
| `change/nightly-kernel-reflow` | `de8b1901` | 105 | 139 | #251M | 105 cherry+/139 rev（含 34 merge）；与 exp b62625a3(#251 squash) 仅 6 个文件不同（exp 多 auto-pr/gates/uv.toml），内容已收编 | 仅记录（#251 已 squash；分支可废弃） |

main 基线相关全部 heads：`change/fix-uv-index-mirror`@2c92750b、`change/fix-uv-index-pypi`@822d7f29、`change/main-baseline-green`@4753b2c4、`change/main-baseline-ubuntu`@2f182dc3、`change/main-baseline-windows`@858a3904、`change/main-gates-macos`@1773f31d

### 2.5 integration/nightly-2026-12-26 (defec11b)

- head：`defec11b52dfa7ec5825e42e15f8971f17b6b11f`（与 tag `nightly-20261227-defec11` 同对象）
- 单父提交：parent `972fb9de`；author/committer 时间 `2026-12-27 13:32:03 +0800`；author `vincento666`，committer `GitHub <noreply@github.com>`
- subject：`test(host): 钉住成员收件箱的 429/400、多轮回执、工具在途与回执唤醒 (#221)`
- 与 exp 关系：`git merge-base --is-ancestor defec11b exp` = YES；在 exp 第一父链第 21 位；`git rev-list --count defec11b..exp` = 20；`git cherry exp defec11b` 为空
- 结论：它不是从 exp 分叉/变基出来的 nightly，而是直接指向 exp 历史提交（#221 的 squash commit）的引用/标签；无 rebase 痕迹（同一 commit 对象）。git 不记录远端建支时间，只能确认 commit/tag 时间 12-27 13:32:03。

## 3. 回填需求项后，剩余 heads 的处置

> 假设已回填：credentials-provider（v3 12 提交：0f8501fb/e2f4ef15/8be73f8c/93cdbbed/002f7311/39ea428a/df73a1a4/77bdcbef/08dfc78f/e0866ee2/80ddaaa5/1f09fa8f）、live-visibility 失败子会话兜底登记 c7be7d33、TTFT/TPOT（注意：night22 只有文档 ed46e560/98a96f8e；代码实现在 nightly-12-18 / change/statusbar-tpot-ttft-combo@42fc54a8：9f30f7ec、6611ac94、79642f13、aadf6955、42fc54a8 等）。不做 hot-reload / openspec lint。

全表 454 支处置计数：`需要收编` 17、`回填项（已选→仅记录）` 3、`可废弃` 214、`仅记录` 62、`已含（0）` 158。

### 3.1 需要收编（内容确实不在 exp，且为活跃/用户要求项）

| branch | head | cherry+/rev | 说明 |
|---|---:|---:|---|
| `release/0.2.0` | `72999e01` | 1/1 | release 版本落点统一（7 文件版本号 0.2.0）；盘点期间新推送；需人裁是否以它为准 |
| `change/statusbar-tpot-ttft-combo` | `42fc54a8` | 70/79 | TTFT/TPOT 实现来源（night22 只有文档）；需按 v10.3 UsageBar 冲突评估后收编；nightly-2026-12-18 同含 |
| `change/brand-sunday-packaging` | `24be310c` | 1/2 | #264 OPEN；brand sunday 打包段（基于 exp@1d6c1b81） |
| `change/brand-sunday-shell` | `a3e180bf` | 1/2 | #265 OPEN；brand sunday 壳段（基于 exp@1d6c1b81） |
| `change/shell-ui-v10.3-s2` | `54cd4a44` | 2/2 | #257 OPEN draft；S2 左栏折叠/展开 |
| `change/shell-ui-v10.3-s3` | `1174afbd` | 1/1 | #258 OPEN draft；S3 三栏几何默认/夹取 |
| `change/shell-ui-v10.3-s4` | `fa694f04` | 2/2 | #259 OPEN draft；S4 顶栏 52px 单行 |
| `feat/shell-composer-r-ui-19` | `c6aedb9e` | 1/1 | #230 OPEN；Composer/底栏 R-UI-19 |
| `feat/brand-mark-shell` | `69bd1b8a` | 1/1 | #231 OPEN；BrandMark 组件 |
| `change/s3a-member-approval-gate` | `17f85f1b` | 1/1 | #233 OPEN draft；S3-A 成员审批门 |
| `change/s3b-ask-lead-channel` | `bdee3b4a` | 1/1 | #235 OPEN draft；S3-B B1 |
| `change/s3b-ask-lead-channel-routing` | `e9aaa8e2` | 2/2 | #238 OPEN draft；S3-B B2（叠在 #235） |
| `change/s3c1-member-resume-team-bound` | `927b38bc` | 1/1 | #241 OPEN draft；S3-C1a |
| `change/s3c1-member-resume-message` | `d1a9cd2e` | 2/2 | #243 OPEN draft；S3-C1b（叠在 #241） |
| `change/lead-quote-reply` | `6f3fa113` | 1/1 | #244 OPEN draft；S3-D |
| `docs/agent-team-05-sync-ui-shell` | `901ba32d` | 60/60 | PR #222 已合并后分支仍有增量：4 个 docs 文件中 2 个与 exp 不同（07-ui-shell-design / README 等）；需收编文档增量或仅记录 |

### 3.2 可废弃

- `change/credentials-provider-*` 其余 14 支（除 v3/impl-v2 外的旧切片/变体栈，PR 全部 CLOSED；night22 只采纳 v3 栈）
- `change/team-preset-hot-reload*` 11 支 + `change/openspec-lint-green`（用户明确不做；且 exp 已有自己的 #180 热重载目录实现）
- `integration/nightly-2026-12-17`、`12-20`、`12-21`、`12-22` 中未选部分（hot-reload/lint/0.1.1 落点）、`12-25`、`12-26` 仅记录/可废弃
- 旧 nightly-12-18/20 壳/实验线（未选入回填）：`change/statusbar...` 之外的 UI 支、scheduler/skill-import 栈、image-alignment、model-reasoning-effort*、collapse*、ui-dsh-*、long-text-wrap、session-continuation、full-access-mode、prompt-overhead-trim（PR #113 CLOSED 未采纳）、chore/prototype-trim 等（内核已由 #251 回流；旧壳被 v10.3 取代）
- `change/brand-sunday` @d964df6c（#253 OPEN draft；被 #264+#265 拆分取代）
- `change/team-model-tiering*` / `uat/team-model-tiering`（旧 night21/22 路线；exp 已有 #180/#212 实现）
- `change/d1-preset-double-read`（PR #201 CLOSED；exp 已有 ADR 0079/双读实现）
- `change/p4-line-model-rebind-v2`（PR closed，被 #212 取代）
- `trial/agent-rd`、`fix/trial-gates-job-name`（umbrella 支，PR #1 OPEN，只作 trial 看板，不整支合入）
- `trae/agent-*`（174 支 agent 快照，多为单提交 workspace 更新；非 PR 交付）

### 3.3 仅记录（内容已在 exp：squash/祖先/cherry 等价，或无需进 exp）

- `change/nightly-kernel-reflow` @de8b1901（内容已在 #251 squash b62625a3；105 个历史提交只是未共享）
- `integration/nightly-2026-12-26` @defec11b（= exp 第一父链历史提交，0 独有）
- `change/shell-ui-v10.3-s1`@06e27858、`s8a`@db8b78e7、`s9a`@d618db4b、`change/214-sigint-spawn-window`@c0f3dc20（与 exp 改动文件 diff=0，已由 #255/#260/#261/#254 squash 收编）
- `feat/shell-schedule-fusion*`、`feat/schedule-tools-proxy`、`docs/schedule-fusion-prototype`、`test/schedule-fusion-verification`（#223–#228 已 squash 合入）
- `fix/queue-full-code` / `fix/queue-full-hint`（#229/#226 已合入；patch-id 因 squash 不同）
- `change/env-fix-exp`、`change/web-sigterm-regression`、`fix/win-shell-vitest-encoding`、`docs/d4-openspec-incremental-gate`、`fix/adr-lease-ref`、`change/acp-external-member-roadmap`、`change/tiering-p4-wire-model`、`change/path-key-case-ambiguity`、`change/team-write-scope-lease`、`change/subagent-live-control`（cherry=0 或内容 diff=0）
- `docs/agent-team-09-branching-and-migration`、`change/agent-team-role-addressing`、`change/auto-pr-base-mapping`（内容 diff=0，已收编）
- `change/main-baseline-green`、`change/main-baseline-ubuntu`、`change/main-baseline-windows`、`change/main-gates-macos`、`change/fix-uv-index-pypi`（main 门禁基线轨；exp 已有等价/更新实现，不入 exp）
- `change/windows-coverage-n2*`、`change/n2-windows-coverage`、`chore/coverage-windows-scope`（#206 已组合收编）
- `probe/*`、`change/ctrl-c-*mutation*`、`uat/*` 等取证/变异分支（仅留证）