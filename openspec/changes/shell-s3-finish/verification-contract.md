# shell-s3-finish：验证契约

判据钉「值」不钉「形状」。每条先列坏法清单，再写断言；断言里不得出现待判值自身。

## 计量

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 同 step 替换 | 把同一步的两条响应累加；按事件条数当 steps | 同 `step_id` 两条 usage 后总量只含后一条；steps 数等于不同 `step_id` 数 |
| 四桶口径 | 把 reasoning 再加一次；把 `input_tokens` 再减缓存 | total 四桶逐项等于 `minihns usage` 输出；`reasoning_tokens` 只作子集提示 |
| 缺字段 | 缺 `input_tokens` 时按 0；缺 `output_tokens` 时按 `prompt_tokens` 兜底 | 缺 `input_tokens` 时按 `prompt_tokens - cache_read`；缺 output 时取 `completion_tokens` |
| compaction | 把 compaction 那次响应漏计 | 含 compaction 的日志与 CLI 逐桶相等 |
| 无 usage | 显示 0 或估算值 | 显示 `—`，占用条不渲染 |

## 窗口预算

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 分子 | 用累计 token 当占用；漏 cache 部分 | 分子 = 最近一次 usage 的 `input_uncached + cache_read + cache_write + output` |
| 分母/保留线 | 分母写死；reserve 线画在 0 | 分母取 `session/start.window`；线位置 = `reserve/window` |
| 阈值 | 80% 仍绿色；95% 不变红 | 81% 为琥珀、96% 为红并带超窗提示；`> 0.8` / `> 0.95` 严格大于 |

## 记忆

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 当前轮 | 把整会话所有注入累加 | 新一轮 `turn/start` 后只计该轮记录 |
| 计数 | 计入重复 topic；把正文当 topic | 同 slug 多行只计 1；只匹配 `topics/<slug>.md` 链接 |
| 非索引 | 强行显示 topic=0 | 只显示文件名，不显示 topic 数 |
| 坏 payload | 抛异常使画布白屏 | 徽标降级、画布其余节点仍渲染 |

## 压缩与上下文

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 不替换 transcript | 压缩行吞掉上方消息 | 压缩行前已有的消息/工具行数量不变 |
| 条数与 token | 用 range 下标当条数；显示反了 | 头行条数 = `shadowed_range` 覆盖条数；`tokens_before → tokens_after` 顺序正确 |
| 非法 range | 展开时崩溃 | 显示「已压缩」且不可展开 |
| context 横幅 | 同时出现通用 error-row | `error/context` 专用横幅 1 条，通用 `error-row` 0 条 |

## 轨迹与回放

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 分组 | compaction 请求算 Step；工具行落在错 Step | 步数不含 compaction；每个工具行的 Step 与其 `tool/call` 所在步一致 |
| chips | 轮数用 `turn/end`；工具数用结果数 | 轮数 = `turn/start` 数；工具数 = `tool/call` 数 |
| 回放 | 一次性跳到末尾；回放改游标或发请求 | 中间态显示记录数严格介于 0 与总数之间；连接 `lastSeq` 不变；零新增请求 |
| 恢复 | 停止后丢 live 帧 | 停止后画布包含回放期间到达的最新帧 |
| 只读 | 回放中 composer 可发送 | composer 禁用且 placeholder 说明「回放中」 |

## 设置与主题

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 密钥边界 | 出现密钥值输入框；`api_key_env` 存值 | 面板无密钥值控件；持久化 JSON 只含变量名 |
| 预填 | 设置保存后新建面板仍为空 | 新建面板五个字段等于档案值 |
| 主题 | system 不响应系统变化；刷新丢失 | 切换系统配色后根 `data-theme` 变化；刷新后保持所选主题 |
| 坏值 | 坏主题/坏 preset 使面板崩溃 | 回落 `system` / `standard`，面板可操作 |
| 自动折叠 | 开关不改变轮末可见性 | 关闭后过程行可见，开启后折叠 |
| 宿主状态 | 从会话事件猜 capabilities | 数值来自 `/health.capabilities`，缺字段显示 `—` |
