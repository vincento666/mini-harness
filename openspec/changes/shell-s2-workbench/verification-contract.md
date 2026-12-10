# shell-s2-workbench：验证契约

判据钉「值」不钉「形状」。每条先列坏法清单，再写断言；断言里不得出现待判值自身。

## Todo

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 整表替换 | 累加两份；把 `session/projection` 当第二真源覆盖 durable 值 | 先 3 项后 1 项，最终计数只含 1 项；注入 projection 帧后计数不变 |
| 轮清空 | 新 `turn/start` 后上一轮 todos 残留 | `turn/start` 后计划条隐藏 |
| 零投影请求 | 回放时请求 `GET /projections/todos`（ended 会 404） | 刷新/回放网络记录中该请求数 0 |
| 计数省略 | 0 段照渲染；用颜色而非文案计数 | 头部文本严格等于 `1 完成 · 2 进行中`（无 `0 待办`） |
| 状态图标 | completed 用绿勾/删除线；in_progress 不加粗 | `aria-label` / class 断言形状与字重，无 green/line-through |

## Goal

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 轮次 | 用 `revision` 当轮次；`cap` 取错；轮号从 0 起 | 7 轮回放得到 `[轮 1/8]`…`[轮 7/8]`；`revision` 不变时轮次仍递增 |
| 终态 | `blocked{round-limit}` 显示完成态；`paused` 显示已用尽；为不可观测的 stalled 编横幅 | 四类 durable 态横幅逐字相等：目标已暂停 / 已用尽 / 目标已阻塞 / 目标已完成 |
| 清除 | `goal:null` 后仍显示旧目标；普通轮仍带 `[轮 n/cap]` | 摘要条消失，普通轮无轮次分隔 |
| goal 气泡 | `source.kind=="goal"` 渲染成用户气泡或 `<goal_round>` 原文 | 用户气泡数 0、`<goal_round>` 文本 0，只有 `[轮 n/cap]` |
| 进度 | `rounds_started` 用事件条数代替 | 快照 `3/8` 时 UI 为 `3/8` |

## Diff

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| write | 无基线时虚构删除行；after 取错；窗口读取被当全文 | 无基线：删除行数 0、提示「没有读取基线，无法比较」；有基线：`+3 −1` 精确；`offset=2` 与 capped 结果都视为无基线 |
| edit | 在 after 上再替换；忽略 `replace_all` | `replace_all=true` 时两处 `foo` 都变 `bar`；`false` 且两处时显示无 diff（工具报 `EDIT_TARGET_AMBIGUOUS`），未改行不变 |
| 路径归一 | `./a.md` 与 `a.md` 各自为基线 | 两次 read 归一到同一键，只出现 1 个变更文件 |
| 多次编辑 | 每次编辑各自对原始 before 比较 | 同路径两次编辑后，总览只 1 个文件，最终 after 为最后一次 |
| bash 排除 | bash 写入进入变更集合 | 仅 bash 的轮变更列表为空，但顶部提示仍在 |
| 截断 | 大文件卡死 UI | >2000 行时显示「Diff 已截断」，交互仍在 1s 内响应 |

## 围栏

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 共存 | 教学卡替换工具卡；全局横幅吞掉 | 同 `tool_call_id` 的工具卡与教学卡同时可见，`[data-testid="error-row"]` 数量 0 |
| 双来源 | 只认 `error/fence`，漏掉 `WRITE_WITHOUT_READ`/`STALE_EDIT` | `tool/result` 单独返回这两个 outcome 时也出现教学卡 |
| 文案 | 码→文案错位 | 七条（五 fence 码 + 两 outcome）逐字相等 |
| 越界触发 | 用 `read` 造越界（read 不判边界） | 越界示例用 `write`，落 `OUTSIDE_WORKSPACE` |
| 路径 | `path` 缺失时不回落 `raw_path` | 只给 `raw_path` 时卡片仍显示该路径 |

## 工件

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| present 卡 | 卡不显示 title；点击不切页 | 卡文本含 title 与 path；点击后 `rightRailTab=="artifact"` |
| 鉴权 | 请求漏 Bearer；路径未编码或把 `/` 编掉 | 请求头含 Bearer；`a/b c.md` 的 URL 中 `/` 保留、空格为 `%20` |
| 图片 | 用 data URI/innerHTML | `<img src>` 以 `blob:` 开头；无 `innerHTML`；同路径两次打开只创建 1 个 object URL |
| 错误 | 415 显示空白；400 与 404 混淆 | 400「路径越界」、403「拒绝访问」、404「文件不存在」、415「不支持的类型，在终端打开」逐字相等 |
| 未知类型 | 按文本渲染二进制/空内容 | 只显示 415 文案，不渲染源码 |

## 内链

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 相对路径 | `#L10` 不滚；路径被当外链 | 文件页渲染后第 10 行有高亮/滚动目标 |
| 危险协议 | `javascript:` 可点；`data:` 渲染 | 链接元素不存在（纯文本），点击零副作用 |
| 外链 | 缺 `rel`；同标签打开 | `target="_blank"`，`rel` 同时含 `noopener`、`noreferrer` |
| 裸路径 | 自动链接化 | 文本 `docs/a.md` 不产生 `<a>` |

## `@`

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 零请求 | 触发文件列举请求 | 输入 `@` 后网络记录中无新增请求 |
| 关闭 | Escape 清空输入 | 浮层消失且输入值仍为 `@docs/a.md` |

## 右栏

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 自动展开 | 点击后不展开或选错页 | 四类入口分别落到文件/变更/工件/工具详情 |
| 按会话保存 | 切会话后重置 | A 展开→B→A，A 仍展开且页签不变 |
| 回放 | 回放里出现可写按钮 | 只读回放中提交/保存类按钮数量为 0 |
