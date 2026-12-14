# shell-v5-permission-and-layout：验证契约

## 0. 目标与证据等级

**一句话目标**：让一个已经在跑的会话在不换会话、不丢上下文的前提下改**围栏两条轴**，且「这一轮用的是哪个档位/审批模式」在日志里可查；同时把左栏的新建入口、菜单、设置与 composer 权限控件收成主流产品的形态。

**可观察行为（按 seam）**：

1. 日志：每条 `turn/start` 带当轮实际生效的 `sandbox` / `approval`；旧日志仍可读（seam ④）。
2. 内核：切换只在轮边界生效；下一轮真的按新档位/审批执行（seam ① + ③）。
3. 协议：一个加法端点，成功回显两条轴，失败 fail-loud 且不改状态（seam ⑥）。
4. 壳：composer 能显示与切换模式（含风险确认与待生效），侧栏入口与菜单/设置是浮层（壳组件 + E2E + 量几何）。
5. 范围：`protocol` 仍为 1、没有新增 durable 事件类型、切换本身不落事件。

**证据等级**：日志/内核/端点 = 跑到（pytest，含真实 host 子进程）；壳 = 跑到（vitest + Playwright）；真实效果 = 真实端点 + UAT。

**不验什么**：

- 不验 `auto-review` 档（未实现）。
- 不验独立两轴 UI（未实现，只有三模式）。
- 不验服务端权限目录、可写默认值（未实现）。
- 不验「切了但没发消息」的可回放性——已接受代价，判据反面钉住「切换不落事件」。
- 不验 DSH 面板的 dock / 拖拽 / 搜索（未实现）。
- 不验像素级复刻 DSH：只验语义 token、行高、命中区与「浮层不撑开侧栏」。

判据钉「值」不钉「形状」。每条先列坏法清单，再写断言。

## 日志字段（`turn/start`）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 每轮都带 | 只写首轮；从 `session/start` 抄创建值；只在切换后那轮写 | mock 会话跑两轮 → 两条 `turn/start` 都有 `sandbox` / `approval` 字符串，且等于该轮设置 |
| 切换生效 | 写新值但 `env` 没换；换了 `env` 但日志仍抄旧值 | 切到 `read-only` 后下一轮 `turn/start.sandbox` 是 `"read-only"`，且该轮 `write` 是围栏拒绝 |
| 旧日志可读 | 缺字段当损坏；读取方补默认档位 | 手写只有 `{turn_id}` 的 `turn/start` → `fold` 成功、`replay` 退出码 0、壳投影不报错 |
| 不落独立事件 | 顺手写 `session/permission` 事件 | 切换前后事件类型集合不变；没有以 `permission` 命名的 durable 事件 |

## 端点（真实 host 子进程）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 成功回显 | 回显旧值；`applies` 写成 `"immediate"`；`cursor` 用 0 | `{sandbox:"read-only",approval:"ask"}` → 200，`permission` 两值等于请求，`applies:"next_turn"`，`cursor` 等于当前 `last_seq` |
| 能力门控 | 不看启动开关一律放行；返回 500；放行后围栏没变 | 宿主未开 `--allow-danger-full-access` 时请求 `danger-full-access` → 400 `PERMISSION_UNAVAILABLE`，下一轮 `turn/start.sandbox` 仍是旧值；未开 `--allow-auto-approval` 时请求 `auto` → 同样 400 |
| 形状校验 | 接受多余键；接受词表外值；接受缺键 | 分别发 `{sandbox:"workspace-write",approval:"ask",proxy:"x"}`、`{sandbox:"yolo",approval:"ask"}`、`{sandbox:"read-only"}` → 都是 400 `INVALID_ARGUMENT`，`last_seq` 不变 |
| 不存在/已结束 | 200 假装成功；404 但写日志 | 不存在 id → 404 `SESSION_NOT_FOUND`；`ended` 会话 → 404 |
| 只加一个端点 | 顺手加 `GET`；新增其它路径 | 冻结清单只多 `POST /sessions/{id}/permission`；同路径 `GET` 405；清单外路径仍 route-missing 404 |
| resume | 只读 `session/start`；读第一条 `turn/start` | 切到 `read-only` 跑完一轮 → 重启 → resume → 下一轮 `turn/start.sandbox` 是 `"read-only"` |

## 壳（vitest + Playwright）

| 判据 | 坏法清单 | 断言 |
|---|---|---|
| 派生规则 | 只读 `session/start`；取第一条 `turn/start`；缺记录时伪造默认 | 两条 `turn/start` 两轴不同 → 控件显示后者；旧日志 → 显示 `session/start` 的模式 |
| 控件形态 | 文字按钮；文档流内展开；引入新色值；与模型控件一个描边一个不描边 | `permission-select` 与模型控件是同一 chip 形态（无边框、28px、16px 图标）；菜单是 `role="menu"` 浮层；源码扫描无新十六进制色值 |
| 窄容器 | 用视口断点；只隐藏图标保留文案 | 工具行容器 460px 时 chip 内无可见文案、图标仍在，461px 时文案恢复；`aria-label`/`title` 始终是模式全名 |
| 派生与头部 | 控件读 `session/start`；头部仍读创建值；危险徽标只看 `session/start` | 切到 `read-only` 跑完一轮后，控件与会话头沙箱都是「只读」；切到 `danger-full-access` 后头部出现 `session-header-danger`，切回后消失 |
| 待生效 | 响应返回就宣称生效；失败后也显示待生效 | 成功后 `permission-pending` 存在；出现新 `turn/start` 后消失；失败无 `permission-pending` 且显示错误 |
| 风险确认 | 选 full 直接发请求；勾选前可确认；取消也发 | 勾选前确认按钮 `disabled`、无网络请求；Esc/取消后仍无请求；勾选后请求体是两条轴 |
| 当前项 | 点当前模式仍发请求或弹确认 | 点击 `data-active="true"` 的项只关闭下拉，网络里没有 `POST .../permission` |
| 侧栏入口 | 底部仍有文字按钮；只有三个图标（丢自定义入口）；图标无 `aria-label` | 标题行恰有四个图标按钮（含 `new-session-custom`）且都有可访问名；底部没有 `新建工作区` / `设置` 文字按钮 |
| 分组文案 | 组头/菜单仍写「工作区」；顺手改了存储键或请求体键 | 左栏指代实体的文案全是「分组」；`shell:workspaces:1` 与请求体 `workspace` 键不变；权限档位仍叫「工作区可写」 |
| 浮层不撑开 | 菜单仍在文档流；设置仍撑开侧栏 | 打开设置或菜单前后侧栏 `scrollHeight` 不变；菜单根节点 `position: fixed` |
| 几何 | 行高 32/40；命中区 <24 | 组头与会话行高 28±1；行内菜单按钮 ≥24×24；浮窗在视口内居中（左右边距差 ≤2px） |
| 主题 | 只在暗色可读；写死颜色 | 明暗两主题下控件/菜单文字对比度与既有判据一致；无一次性色值 |

## 独立 UAT（场次骨架）

| 场 | 操作 | 观察点 | 判决 |
|---|---|---|---|
| U1 | 打开壳，看左栏 | 「会话」标题行有新建会话 / 新建分组 / 设置三个图标按钮，底部没有大按钮 | 待填 |
| U2 | 点设置图标 | 居中浮窗出现；侧栏高度与滚动不变；Esc 关闭 | 待填 |
| U3 | 点分组「…」 | 菜单从触发点弹出（有阴影/圆角），点外部关闭；不再撑开列表 | 待填 |
| U4 | composer 看权限控件 | 显示当前模式；下拉三项；窄窗口只留图标 | 待填 |
| U5 | 切到「只读」，再发一条会写文件的消息 | 出现围栏卡说明不可写；控件显示「待生效」到该轮开始 | 待填 |
| U6 | 切回「工作区可写」，再发同一条消息 | 写成功，无审批条 | 待填 |
| U7 | 宿主双开时切「完全访问」 | 先出现风险确认复选；勾选后才切换；随后写操作不再要求审批 | 待填 |
| U8 | 宿主未双开时看「完全访问」 | 该项禁用并给出原因，不能发出请求 | 待填 |
| U9 | 刷新页面 | 权限控件仍显示最后一条 `turn/start` 的模式，不回到创建值 | 待填 |

判据：PASS / FAIL / PWF（平台或环境限制，需写证据）。UAT 由独立代理执行并独立判决；需要人眼的场次先问人。
