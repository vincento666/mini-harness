# mini-harness shell

宿主协议的纯静态 SPA：React 18 + Vite + TypeScript strict + Tailwind + Zustand。只访问同源 `/api`，不直连宿主 `19410`。

架构与硬规则见 [ARCHITECTURE.md](./ARCHITECTURE.md)：`components → stores → runtime → core`，`core` 是纯 TS 的事件投影，`runtime` 是唯一副作用边界。换 UI 栈只重写 `components/` 与 `stores/`。

## 命令（都在 `shell/` 下）

```bash
npm ci                 # 安装锁文件里的依赖
npm run dev            # 开发服务器；/api 代理到 http://127.0.0.1:19420（MINIHNS_WEB_ORIGIN 可覆盖）
npm run typecheck      # tsc --noEmit
npm run test           # vitest：core / runtime / 组件 / 内核 fold 差分
npm run build          # 产出 dist/，交给 minihns web --static-dir shell/dist 托管
npm run e2e            # 先 build，再起真 host + web 跑 Playwright
```

完整门禁（边界扫描 + 上面所有步骤）：

```bash
../scripts/shell-gates.sh
# 反复跑想跳过 npm ci：SHELL_GATES_SKIP_INSTALL=1 ../scripts/shell-gates.sh
```

## 差分夹具

`tests/fixtures/mock-turn.jsonl` 是从真实 mock 会话的无游标 `/events` 捕获的 durable 帧。重捕：

```bash
uv run --project .. python tests/capture_events.py
uv run --project .. python tests/kernel_projection.py tests/fixtures/mock-turn.jsonl
```

内核 `fold` 是权威侧，vitest 只断言两边逐条相等，不手写期望值。
