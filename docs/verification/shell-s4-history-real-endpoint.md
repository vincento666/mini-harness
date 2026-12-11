# shell-s4-history — 真实端点验收

- **日期**：2026-12-11
- **环境**：真实 `minihns host --http --port 19451`（`--session-dir /tmp/s3-uat/sessions`，`--workspace /tmp/s3-real/ws`，`--allow-auto-approval`）+ `minihns web --port 19461 --static-dir shell/dist`（当次构建产物）+ OpenRouter 真实模型（`qwen/qwen4-35b-a3b`）。
- **驱动**：Playwright 直连（预置 `minihns.web.token`），非 browser_use 代理。
- **被测会话**：`e311899f53f94797b6a2cd4f5ed3dd57`（1 轮 / 末 seq 23，`ended` → resume 后 `idle` / 2 轮 / 末 seq 79）。

## 1. 只读回放态

| 观察 | 结果 |
|---|---|
| 会话头徽标 | `只读回放` |
| composer 输入 | `disabled` |
| 发送/停止按钮 | 均不存在（`count = 0`） |
| 唯一主动作 | `继续此会话` 可点 |

## 2. 续聊（真实端点 + 真实模型）

- 点击「继续此会话」→ `POST /sessions/{id}/resume` 200；`resume-error` 未出现；徽标消失；输入框恢复可编辑。
- 发送「只回复两个字：继续」→ 真实模型完成：日志 `step/end`（`MODEL_COMPLETED`，`input_tokens 7814 / output_tokens 90`，`first_token_ms 3111.2`）→ `turn/end`（`MODEL_COMPLETED`，1 step）。
- 列表：该会话 `idle`、`turns 1 → 2`、`last_seq 23 → 79`。
- 结论：resume 成功走的是活会话两段式；后续帧来自 `/events`，未再请求 `/history/events`（E2E 判据同款断言已覆盖）。

## 3. 响应式（真实数据，三视口）

| 视口 | 中栏宽 | 左栏 | 「会话」按钮 | 横向溢出 |
|---|---|---|---|---|
| 375×900 | **335px** | 隐藏 | 可见 | 无 |
| 900×900 | 620px | 常显 | 隐藏 | 无 |
| 1440×900 | 1160px | 常显 | 隐藏 | 无 |

## 4. 对比度（浅色主题，真实页面）

采样左栏次级/更次级文本：`--n-500` 类 7.81:1，`--n-600` 类 5.74:1，均 ≥ 4.5:1。暗色值由 `shell/tests/theme-contrast.test.ts` 从 CSS 变量计算守门（5.89 / 4.61）。

## 5. 其它观察

- 控制台：首次脚本运行出现 2 条 `404` 资源错误；换新会话复跑未复现（无任何 ≥400 响应）。判断为构建产物替换瞬间的旧哈希请求，未影响功能，记入 lessons 观察项。
- 会话切换/刷新竞态与 snapshot 缺失两个既有缺陷在本轮修复（`sessionsRequest` 序号守卫、`snapshot === null` 不再提前 return），真实端点下打开 1214 seq 的历史会话回放正常。

## 6. 结论

真实端点下，只读回放 → 续聊 → 真实模型回答 → 列表状态与轮次更新全部符合规格；窄屏中栏可用、宽屏布局不回归；对比度达标。**PASS**。
