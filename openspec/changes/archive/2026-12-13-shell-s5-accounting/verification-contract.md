# shell-s5-accounting：验证契约

判据钉「值」不钉「形状」。每条先列坏法清单，再写断言；断言里不得出现待判值自身。

## 速率

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 定稿速率 | 用字符数/4 估算；把 `0` 当无值 | 3 条 chunk 跨 2s、`output=20` 时显示 `10 tok/s`；无 usage 时该位不渲染 |
| 分列 | 不满足条件仍拆；用比例伪造 token 数 | `output=10, reasoning=4`、思考 1s、正文 2s → `思考 4 tok/s · 正文 3 tok/s`；总量仍只加 `output=10` |
| 缺边界 | 缺思考 delta 仍显示「思考」 | 只显示一个总值，DOM 无「思考」文本 |
| running | 流式中沿用上一步数字；显示 `0 tok/s` | 新步有 `model/request` 无 `model/response`/`step/end` 时文本为 `…`，`data-state=running` |
| 取消收敛 | 取消/provider 失败后仍显示 `…` | 写出无 usage 的 `model/response` 或只写 `step/end` 后，速率位不渲染，文本不是 `…` 也不是 `0 tok/s` |
| 压缩步 | 按 `step_id` 整步排除，导致该步速率消失 | 同一步先有 `purpose=compaction` 记录、后有 `output=20` 的正式响应 → 速率照常显示 |
| 分母 | composer 与轨迹页对同一步给出两个值 | 同一步 composer 总速率与 `stepSpeeds` 的 `tokensPerSecond` 相等；无 chunk 的步按 `request → response` ts 差算 |
| 只有压缩的 step | 给纯压缩事务也产出速率 | `step_id` 全部记录都是 `purpose=compaction` 时不产出速率；有任一非压缩记录时照常产出 |
| 边界 | `output=3, reasoning=5` 时正文出现负数 | 正文 token 取 `max(..., 0)`，不出现负值 |
| 不参与预算 | 把速率接进占用率/阈值 | 速率值任意变化时 occupancy 的 `data-level`、分子、reserve 线不变 |

## 窗口占用

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| hover 三元组 | 只给 `已用 / window` | `window=128000,reserve=8192,used=9600` 时 `title` 同时含 `9600`、`128000`、`8192` |
| 既有阈值 | 改动 80/95 边界 | 80% 不转琥珀、95% 不转红；81% 琥珀、96% 红（S3 既有断言保持绿） |

## 按轮账单

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 分轮 | 把整会话当一轮；按 `model/response` 条数分轮 | 2 轮 3 步的 fixture 输出 2 行轮；每行的 `step_ids` 与 `step/start` 归属一致 |
| 合计 | 同 step 两条响应累加 | 同 `step_id` 两条 usage 时轮合计只含后一条 |
| 压缩同键 | 把压缩响应额外加一次 | 同一 `step_id` 先压缩后正式响应 → 轮合计只含正式响应；只有压缩响应时计一次，与 `minihns usage` 相等 |
| 不完整 | 缺失步按 0 补齐；隐藏整轮 | 轮标记「不完整」，合计等于已报告步之和 |
| 空轮 | 无 `step/start` 的轮也出行 | 该轮不出现在账单 |
| 窗口披露 | `foldedTurns>0` 仍称整会话 | 计量条出现「窗口合计」、面板出现「已折叠 N 轮」；**零误差断言只在 `foldedTurns==0` 的 fixture 上跑**，避免长会话下自相矛盾 |

## CSV

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 列与行 | 少列；漏总计行；`index` 口径漂移 | 首行恰为 `scope,id,index,input_uncached,cache_read,cache_write,output,reasoning`；3 步 2 轮 1 总计 → 6 条数据行；步 `index` 为 1..3 全局、轮 `index` 为 1..2、总计行为空 |
| 总计来源 | 用轮和当总计，畸形日志下少算孤步 | 总计行等于全部步行之和；构造一条无 `step/start` 的孤步时，它出现在步行与总计、不出现在轮行 |
| 数值 | 写成千分位/浮点 | 每行四桶等于 core 报告对应值 |
| 编码 | 无 BOM（Excel 中文乱码） | 下载内容以 `\ufeff` 开头 |
| 转义 | id 含逗号不转义 | 含 `a,b` 的 id 输出 `"a,b"`；含 `"` 输出 `""` |
| 无网络 | 用 `fetch` 取 CSV | 点 CSV 时 `fetch` 与 `XMLHttpRequest` 调用数为 0；只调用 `URL.createObjectURL` 一次并 `revoke`（日志导出按钮另计） |
| 内容边界 | 把原始事件或 summary 塞进 CSV | 内容不含 `"type":"session/start"`、`"summary"` |

## 原始事件日志导出（ADR-0064）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 全量 | 复用壳内已加载窗口，分页会话少行 | 构造超过分页阈值的会话，导出 JSONL 行数等于 `/history/events?from=0` 帧数，且大于 `projection.records.length` |
| 内容与行序 | 序列化 `payload` 外层；按接收顺序而非 seq | 每行可 `JSON.parse` 且含 `seq/ts/type/payload`；`seq` 严格递增；`summary` 字段原样出现 |
| 文件名与编码 | 带 BOM；扩展名错 | `events-<id8>-<yyyymmdd>.jsonl`；首字节不是 `\ufeff` |
| 失败 | 非 2xx 仍下载空文件；错误吞掉 | 面板出现 `usage-log-error` 与重试；`URL.createObjectURL` 调用数为 0 |
| 隔离 | 导出打断活流/重置游标 | 导出前后 store 的 `cursor`、连接状态、回放游标不变；只打一次 history 端点 |
| 入口 | 与 CSV 混用同一按钮 | 两个独立按钮；日志按钮旁注明「含完整事件内容」 |

## 回放

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 前缀 | 回放中仍统计全量 | 游标停在第 1 轮末时，账单与 composer 合计都只含第 1 轮 usage |
| 恢复 | 停止回放后不恢复 | 停止后合计回到全量 |

## 门禁

- `cd shell && npm run test`
- `cd shell && npm run typecheck`
- `SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh`
- `npx --yes openspec validate shell-s5-accounting --strict`
- `git diff --stat main...HEAD` 中 `src/` 为 0 行
