# shell-ui-dsh-alignment · 验收证据索引

- 分支：`change/shell-ui-dsh-alignment`（从 `change/shell-session-start` @ `637922d` 切出）
- head：`7eace21365360f852f65af5d4bb3d35fca45fadb`
- 视觉真源：共享盘 `ui-preview` 整目录复制到 `docs/prototype/`
- 对照表：[comparison.md](comparison.md)；交互手测：[manual-checks.md](manual-checks.md)；差距：[gaps.md](gaps.md)

## 门禁实测（原文）

```text
$ npm ci
added 246 packages in 4s

$ npx tsc --noEmit
TSC_OK            # 退出码 0，无输出

$ UV_FROZEN=1 npx vitest run
Test Files  76 passed (76)
     Tests  563 passed (563)

$ UV_FROZEN=1 npx playwright test -c .tmp-playwright.start.config.ts
14 passed (25.2s)

$ UV_FROZEN=1 npx playwright test -c .tmp-playwright.config.ts
47 passed (1.2m)
```

Playwright 两个临时 config 只是因为沙箱没有自带 chromium，`executablePath` 指向系统 Chrome `/opt/google/chrome/chrome`；跑完已删除，未入库。

全量 E2E 首轮暴露过两处顺序相关抖动（`s1` 取消态瞬时 aria、`v3` 流式中量到被替换的围栏节点），已改成 MutationObserver 记录 + 实时 DOM 量测，复跑全绿。

## 截图（1440×900 / 720×900）

| 场景 | 1440 | 720 |
|---|---|---|
| 05 空会话门户 | `05-empty-1440.png` | `05-empty-720.png` |
| 07 消息流（折叠） | `07-collapsed-1440.png` | `07-collapsed-720.png` |
| 07 消息流（展开） | `07-expanded-1440.png` | `07-expanded-720.png` |
| 10 审批 | `10-approval-1440.png` | `10-approval-720.png` |
| 13 模型下拉 | `13-model-menu-1440.png` | `13-model-menu-720.png` |
| 14 底部信息栏 | `14-usage-1440.png` | `14-usage-720.png` |
| 16 受限态 | `16-restricted-1440.png` | `16-restricted-720.png` |

同目录 `metrics-*.json` 是截图时的 computed value 原始转储（token、几何、颜色、字体），`comparison.md` 的表格由它和原型同名场景实测值逐项对照得出。

## 复现方式

1. 用静态夹具起真实 host（`--http`，`--fixture e2e/fixtures/turns.json`），会话目录放 07/14/16 的静态日志；
2. `npm run build` 后起 `minihns web --static-dir dist`；
3. 浏览器注入 `minihns.web.token`；13 需要按 `runtime/prefs.ts` 的 `shell:settings:1` 结构预置 profiles（截图脚本预置 3 个）；
4. 按上表逐页截图。

审批截图用 `approval: "ask"` + `e2e/fixtures/s1-tools.json` 新建会话，发一条消息等审批卡出现；1440 点批准、720 点拒绝，两条路径都读回「输入框可用且获得焦点」。
