# shell-s3-finish — UAT 场次手册

**执行者**：独立验证代理（非 S3 实现者）。**判决者**：同一代理独立判决；R2 的视觉三场（屏幕观感）由人跑，其余场次代理代跑。**环境**：真实端点 OpenRouter `qwen/qwen4-35b-a3b`；`minihns host --http` + `minihns web`（静态 `shell/dist`）；令牌见启动命令。真实端点证据另记 `docs/verification/shell-s3-finish-real-endpoint.md`。

**记录规则**：逐场填「观察 / 判决 / 证据」；判决只写 `PASS` / `FAIL` / `BLOCKED`。FAIL 必须写可复现步骤；BLOCKED 必须写缺什么。**此表未填完，change 不得归档、不得合入 main。**

## A. 功能场次（代理代跑）

| # | 场次 | 操作 | 预期 | 观察 | 判决 | 证据 |
|---|---|---|---|---|---|---|
| U1 | 记忆徽标 | 让真实会话注入记忆（有 topic 索引） | 会话头徽标按 scope 显示最新 `memory/loaded`；topic 数与最新记录一致；展开列出 scope 与 topic | 真实会话 `e311899f…` 徽标「记忆 project」，展开「2 个 topic」，列出 `topics/alpha.md`、`topics/beta.md` | PASS | 独立代理 DOM 观察；`docs/verification/shell-s3-finish-real-endpoint.md` |
| U2 | 计量与 CLI 零误差 | 对同一真实会话运行 `minihns usage` 与壳内计量 | 四桶逐项相等；steps 集合相同 | 壳内 `4542 / 0 / 0 / 18`，CLI `total.input_uncached=4542, cache_read=0, cache_write=0, output=18`，steps 同为 `t1` | PASS | 独立代理 DOM + `minihns usage` 输出（同日记录） |
| U3 | 窗口占用阈值 | 观察真实长会话的占用条；必要时用 fixture 触发 81%/96% | 阈值颜色与 reserve 线正确；无 usage 显示 `—` | 真实会话 3.6% 绿色 normal；合成会话 4560/1000（96%）红色并显示「超窗风险」，reserve 线在 10%；无 usage 的 `—` 由 `UsageBar` 组件测试覆盖 | PASS | 合成会话 `0123456789abcdef…` 观察 + `tests/components/UsageBar.test.tsx` |
| U4 | 压缩行与 context 横幅 | 触发或回放 `compaction/summary`、`error/context` | 压缩行不替换 transcript、可展开；context 为专用红色横幅 | 合成会话压缩行「已压缩 6 条 · 1000 → 220 token」展开显示「压缩摘要正文」；红色横幅「上下文超出窗口预算 CONTEXT_WINDOW_EXCEEDED：超出窗口预算」；上方消息仍在 | PASS | 独立代理 DOM 观察；`shell/e2e/s3-view.spec.ts` |
| U5 | 轨迹导航 | 打开含多轮/多工具的真实会话，切到「轨迹」 | Turn/Step 分组与 chips 正确；五种角色标签可辨；点击工具行打开右栏详情 | 合成会话 chips 轮数 2 / 步数 2 / 工具调用 1，五种角色齐全；点击 `read` 工具行右栏打开「工具详情」Summary/Payload/Result/Timing；真实目标会话（3 轮、9 步）分组正常 | PASS | 独立代理 DOM 观察（合成 + 真实目标会话） |
| U6 | 回放 | 在轨迹页点「重放」，切换 1x/2x/4x，中途停止 | 按 seq 渐进重演；期间 composer 禁用；停止后回到最新且无丢帧 | 首跑代理等 1–2 秒才查，回放已自然结束（合成会话 18 个节拍约 2.2s）而误判 FAIL；复验在点击后 1 秒内观察到「停止」与「重放中 · seq 0」，停止后切回对话可见「看完了」且两轮内容完整。控制台禁用态由 `tests/components/Replay.test.tsx` 断言 | PASS | 独立代理复验 DOM；`tests/components/Replay.test.tsx` |
| U7 | 设置与预填 | 保存档案与新建默认值，新建任务 | 新建面板预填；无任何密钥值输入；宿主状态来自 `/health` | 设置面板四组齐全；宿主状态显示 protocol 1、features delta/chunks、max_sessions 4、queue_depth、approval_timeout_seconds 300、allow_*；无 password/secret 输入；新建面板预填档案与默认值由 S3 E2E 用例 2 覆盖 | PASS | 独立代理 DOM + `shell/e2e/s3-view.spec.ts`「S3 设置预填与主题切换零主题请求」 |
| U8 | 只读回放 | 结束会话后重开 | 徽标/计量/压缩行/轨迹可重建；无写请求与提交按钮 | 已结束合成会话与真实会话均以只读回放重建；输入框「会话已结束（只读）」禁用、发送禁用；无保存/写入控件 | PASS | 独立代理 DOM；`shell/e2e/s3-view.spec.ts` |

## B. R2 视觉场次（人跑，屏幕观感）

| # | 场次 | 操作 | 预期 | 观察 | 判决 | 证据 |
|---|---|---|---|---|---|---|
| R2-1 | 轮/步/目标三层可读性 | 人工旁观一次多轮目标会话 | 默认折叠成「任务推进」一层即可读懂；轮/步标签在分隔线与轨迹渐进披露 |  |  |  |
| R2-2 | 节点折叠/展开 | 人工逐类展开思考行、工具卡、压缩行、轮摘要 | 折叠头文案与箭头清晰；展开不跳屏；自动折叠开关效果符合预期 |  |  |  |
| R2-3 | 主题观感 | 依次切跟随系统/浅色/深色 | 浅色下文本对比可读、语义色仍可辨；切换即时且刷新保持 |  |  |  |

## 结论

- 总判决：A 场次全部 PASS；R2-1–R2-3 待人工填写后给最终判决。
- 未覆盖或降级项：U7 的「档案预填新建面板」以 E2E 证据补齐，代理未在 UI 中新建档案；U3 的「无 usage 显示 `—`」以组件测试补齐。
- 需要人裁决的屏幕观感：R2-1–R2-3 由人跑并填写。
