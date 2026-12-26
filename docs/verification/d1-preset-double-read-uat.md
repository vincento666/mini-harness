# D1 preset 双读：UAT 场次表（收尾证据，不是产品代码）

执行与判决：独立代理（非实现者）；只有 tty 交互与屏幕观感场次才升级给人。每场以会话日志与 stderr 原文为证据。

| 场次 | 场景 | 观察项 | 结果 |
| --- | --- | --- | --- |
| U1 | 只有 `[team.presets.*]` | 无迁移告警；成员派生与改动前逐点相同 | 待跑 |
| U2 | 两表并存（同名 + v1 独有 id） | stderr 两行告警；同名取 v2；v1 独有取自 v1 且无 persona | 待跑 |
| U3 | v1 独有 id 不在 `allowed_presets` | `team_spawn` → `TOOL_ARGS_INVALID`，不建子会话日志 | 待跑 |
| U4 | 运行中清空 `[subagent.presets]`（窗口关闭） | 重载后合并表缩回 v2；已派生成员日志不变 | 待跑 |

判决口径：三态 PASS / ISSUES / BLOCKED，失败回新委派，不回流实现方自证。
